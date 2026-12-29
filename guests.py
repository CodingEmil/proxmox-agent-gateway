"""Start, stop and resize containers and VMs through the Proxmox API. Part of the website process (web.py).

Only the website can read this token. The MCP server hands in a request like any other change and keeps its read-only token.
The role of the token (see `pve-mcp guest-control`) allows power, memory, CPU and snapshots. Backups, larger disks and
commands in VMs need extra rights that the admin adds one by one. Without them these actions are not offered.
"""
import asyncio
import http.client
import json
import os
import re
import ssl
import time
import urllib.parse
from pathlib import Path

HOST = os.environ.get("PVE_HOST", "")
PORT = int(os.environ.get("PVE_PORT") or 8006)
SERVER_NAME = os.environ.get("PVE_SERVER_HOSTNAME", "")
GATEWAY_VMID = int(v) if (v := os.environ.get("MCP_GATEWAY_VMID", "").strip()).isdigit() else 0
LIST_SECONDS = 15
TASK_SECONDS = 300
BACKUP_SECONDS = 12 * 3600
VM_COMMAND_SECONDS = 600
TEST_RUN_SECONDS = 45         # so long the restored copy has to keep running
FEATURE_SECONDS = 300
MAX_GROW_GIB = 100            # per request, a disk cannot shrink again
MAX_VM_OUTPUT = 32_000
REUSE_SECONDS = 24 * 3600     # a snapshot this recent, e.g. the nightly one, is enough
MEMORY_MIB = (128, 4_194_304)
CORES = (1, 1024)
POWER = ("start", "shutdown", "reboot", "stop")
DISK_RE = re.compile(r"rootfs|mp[0-9]{1,3}|(?:scsi|virtio|sata|ide)[0-9]{1,2}")
SNAPSHOT_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{1,39}")
STORAGE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,99}")
NAME_RE = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")
TEMPLATE_RE = re.compile(r"(?:[A-Za-z][A-Za-z0-9_.-]{0,99}:vztmpl/)?[A-Za-z0-9][A-Za-z0-9_.+~-]{0,150}")
ALLOW_CREATE = "pve-mcp guest-control --add create"
BRIDGE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,14}")
CREATE_LIMITS = {"cores": (1, 16), "memory": (128, 65536), "disk_gib": (1, 500), "vlan": (0, 4094)}
SIZE_RE = re.compile(r"(?:^|,)size=(\d+(?:\.\d+)?)([KMGT]?)(?:,|$)")
TOKEN_RE = re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+![A-Za-z0-9._-]+=[0-9a-f-]{36}")
NODE_RE = re.compile(r"[A-Za-z0-9-]{1,64}")


def plain(text, limit: int = 300) -> str:
    return "".join(c if c.isprintable() else " " for c in str(text))[:limit].strip()


def size_gib(volume: str) -> float | None:
    """Size of a disk in the notation of Proxmox: local-lvm:vm-1-disk-0,size=8G"""
    m = SIZE_RE.search(volume)
    return round(float(m[1]) * {"": 1 / 1024 ** 3, "K": 1 / 1024 ** 2, "M": 1 / 1024, "G": 1, "T": 1024}[m[2]], 2) if m else None


def snapshot_name(label: str) -> str:
    return f"ai-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{re.sub(r'[^a-z0-9-]', '', label)[:16] or 'change'}"


def own_macs() -> set[str]:
    found = set()
    for path in Path("/sys/class/net").glob("*/address"):
        try:
            found.add(path.read_text().strip().lower())
        except OSError:
            pass
    return found - {"", "00:00:00:00:00:00"}


class Guests:
    def __init__(self, token: str, ca_file: Path):
        self.token = token.strip()
        if self.token and not TOKEN_RE.fullmatch(self.token):
            raise ValueError("guest_token is malformed, run pve-mcp guest-control")
        self.known: dict[int, dict] = {}
        self.problem = ""
        self.fetched = -LIST_SECONDS
        self.gateway: int | None = None
        self.features: dict = {"backup": [], "disk": False, "vm": False, "options": False, "create": None}
        self.features_at = -FEATURE_SECONDS
        self.lock = asyncio.Lock()
        if self.token:
            self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            self.tls.load_verify_locations(cafile=str(ca_file))
            self.tls.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN

    @property
    def configured(self) -> bool:
        return bool(self.token)

    def call(self, method: str, path: str, params: dict | None = None):
        """One blocking API request. Errors carry the reason that Proxmox gives."""
        conn = http.client.HTTPConnection(HOST, PORT, timeout=20)
        try:
            conn.connect()
            conn.sock = self.tls.wrap_socket(conn.sock, server_hostname=SERVER_NAME)
            head = {"Authorization": f"PVEAPIToken={self.token}"}
            if params is not None:
                head["Content-Type"] = "application/x-www-form-urlencoded"
            conn.request(method, "/api2/json/" + path, urllib.parse.urlencode(params, doseq=True) if params is not None else None, head)
            res = conn.getresponse()
            raw = res.read(8_000_000)
        except (OSError, http.client.HTTPException) as exc:
            raise RuntimeError(f"Proxmox is not reachable ({type(exc).__name__})") from exc
        finally:
            conn.close()
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
        if res.status != 200:
            errors = data.get("errors") if isinstance(data, dict) else None
            detail = "; ".join(f"{k}: {v}" for k, v in errors.items()) if isinstance(errors, dict) else ""
            raise RuntimeError(plain(f"Proxmox refused this: {res.reason} {detail}"))
        return data.get("data")

    async def api(self, method: str, path: str, params: dict | None = None):
        return await asyncio.to_thread(self.call, method, path, params)

    async def refresh(self, force: bool = False) -> None:
        """Keeps the list of guests current. On errors the last list stays."""
        if not self.configured:
            return
        async with self.lock:
            if not force and time.monotonic() - self.fetched < LIST_SECONDS:
                return
            self.fetched = time.monotonic()
            try:
                rows = await self.api("GET", "cluster/resources?type=vm")
                found = {}
                for r in rows:
                    if r.get("type") in ("lxc", "qemu") and not r.get("template") and NODE_RE.fullmatch(str(r.get("node"))):
                        found[int(r["vmid"])] = {"type": r["type"], "node": r["node"], "name": plain(r.get("name") or "", 80),
                                                 "status": plain(r.get("status") or "unknown", 20)}
                if self.gateway is None and (macs := own_macs()):
                    self.gateway = await self.find_gateway(found, macs)
                found.pop(self.gateway or GATEWAY_VMID, None)  # the AI must not switch off its own guard
                self.known, self.problem = found, ""
                if force or time.monotonic() - self.features_at >= FEATURE_SECONDS:
                    self.features = await self.find_features()
                    self.features_at = time.monotonic()
            except (RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
                self.problem = plain(exc)

    async def find_features(self) -> dict:
        """What the token may do beyond the basics. The rights in Proxmox are the only switch."""
        perms = await self.api("GET", "access/permissions")
        perms = perms if isinstance(perms, dict) else {}
        guest_rights = {p for path, privs in perms.items() if path == "/" or path.startswith("/vms") for p in privs}
        storages = {path.split("/")[2] for path, privs in perms.items() if path.startswith("/storage/") and "Datastore.AllocateSpace" in privs}
        nodes = sorted(str(n["node"]) for n in await self.api("GET", "nodes") or [] if n.get("status") == "online" and NODE_RE.fullmatch(str(n.get("node"))))
        backup: set[str] = set()
        if storages and "VM.Backup" in guest_rights:
            for node in nodes:
                try:
                    rows = await self.api("GET", f"nodes/{node}/storage?content=backup&enabled=1")
                except RuntimeError:  # a node that is switched off
                    continue
                backup |= {str(r.get("storage")) for r in rows or []} & storages
        # New containers only in one pool: the right to create is also the right to delete, so it must not cover the other guests
        pools = sorted(path.split("/")[2] for path, privs in perms.items() if path.startswith("/pool/") and "VM.Allocate" in privs)
        create = None
        if pools and storages:
            bridges = sorted({path.split("/")[4] for path, privs in perms.items() if path.startswith("/sdn/zones/") and path.count("/") == 4 and "SDN.Use" in privs})
            create = {"pool": pools[0], "bridges": bridges, "templates": [], "template_storages": [], "storages": [], "allowed": sorted(storages), "node": ""}
            for node in nodes:  # the first one that is on and has everything
                here: dict[str, list] = {"templates": [], "template_storages": [], "storages": []}
                try:
                    for s in await self.api("GET", f"nodes/{node}/storage?enabled=1") or []:
                        if s.get("active", 1) not in (1, "1"):
                            continue
                        name, content = str(s.get("storage")), str(s.get("content") or "").split(",")
                        if name in storages and "rootdir" in content:
                            here["storages"].append(name)
                        if name in storages and "vztmpl" in content:
                            try:
                                rows = await self.api("GET", f"nodes/{node}/storage/{name}/content?content=vztmpl") or []
                            except RuntimeError:
                                continue
                            here["template_storages"].append(name)
                            here["templates"] += [str(v.get("volid")) for v in rows]
                except RuntimeError:
                    continue
                if sum(map(bool, here.values())) > sum(bool(create[k]) for k in here):
                    create |= {**here, "node": node}
                if all(here.values()):
                    break
        return {"backup": sorted(backup), "options": "VM.Config.Options" in guest_rights, "create": create, "disk": "VM.Config.Disk" in guest_rights,
                "vm": bool(guest_rights & {"VM.GuestAgent.Unrestricted", "VM.Monitor"})}

    async def find_gateway(self, found: dict[int, dict], macs: set[str]) -> int | None:
        complete = True
        for vmid, g in found.items():
            try:
                config = await self.api("GET", f"nodes/{g['node']}/{g['type']}/{vmid}/config")
            except RuntimeError:  # e.g. a node that is switched off: the others must still work
                complete = False
                continue
            if any(k.startswith("net") and mac in str(v).lower() for k, v in config.items() for mac in macs):
                return vmid
        return 0 if complete else None  # None: look again next time

    async def next_id(self) -> int:
        """Number for a new guest."""
        if not self.configured:
            raise ValueError("New containers are not set up. The admin can run `pve-mcp guest-control` on the gateway.")
        return int(await self.api("GET", "cluster/nextid"))

    @staticmethod
    def pick_template(wanted: str, can: dict) -> str:
        """The full name of a template. The file name alone is enough if only one storage has it."""
        found = [t for t in can["templates"] if wanted in (t, t.rpartition("/")[2])]
        if len(found) == 1:
            return found[0]
        choice = f"Choose a template: {', '.join((found or can['templates'])[:30])}"
        storage = wanted.partition(":")[0] if ":" in wanted else ""
        if not can["template_storages"] or storage and storage not in can["template_storages"]:
            which = f"the storage {storage}" if storage else "any storage with templates"
            raise ValueError(f"The gateway may not use {which} for templates. The admin can run `{ALLOW_CREATE}{' --storage ' + storage if storage else ''}` on the gateway."
                             + (f" Or: {choice}" if can["templates"] else ""))
        if not can["templates"]:
            raise ValueError(f"There is no template on {', '.join(can['template_storages'])}. The admin has to download one in Proxmox: storage, CT Templates, Templates.")
        if wanted and not found:
            raise ValueError(f"{wanted} is not on {storage or ', '.join(can['template_storages'])}. {choice}. "
                             f"If it is on another storage, the admin can run `{ALLOW_CREATE} --storage NAME` on the gateway.")
        raise ValueError(choice)

    @staticmethod
    def pick_storage(wanted: str, can: dict) -> str:
        if wanted in can["storages"]:
            return wanted
        if not wanted and len(can["storages"]) == 1:
            return can["storages"][0]
        if can["storages"] and not wanted:
            raise ValueError(f"Choose a storage: {', '.join(can['storages'][:30])}")
        raise ValueError(f"The gateway may not use {'the storage ' + wanted if wanted else 'any storage'} for disks of containers, or it cannot hold them. "
                         + (f"Choose a storage: {', '.join(can['storages'][:30])}. Or the" if can["storages"] else "The")
                         + f" admin can run `{ALLOW_CREATE}{' --storage ' + wanted if wanted else ''}` on the gateway.")

    def prepare_create(self, action: dict) -> dict:
        """Also completes the action, so that the admin sees and allows exactly what is created."""
        can = self.features["create"]
        if not can:
            raise ValueError("New containers are not set up. The admin can run `pve-mcp guest-control --add create` on the gateway.")
        action["template"] = self.pick_template(action["template"], can)
        action["storage"] = self.pick_storage(action["storage"], can)
        if not can["bridges"]:
            raise ValueError(f"The gateway may not use any network bridge. The admin can run `{ALLOW_CREATE}` on the gateway.")
        if action["bridge"] and action["bridge"] not in can["bridges"]:
            raise ValueError(f"Choose a bridge: {', '.join(can['bridges'])}. For {action['bridge']} the admin can run `{ALLOW_CREATE} --bridge {action['bridge']}` on the gateway.")
        if any(g["name"] == action["name"] for g in self.known.values()):
            raise ValueError(f"There already is a guest with the name {action['name']}")
        return {"name": action["name"], "type": "lxc", "status": "new", "bridge": action["bridge"] or can["bridges"][0], "pool": can["pool"], "node": can["node"]}

    async def prepare(self, vmid: int, action: dict) -> dict:
        """What the admin should see next to the question: the guest and the values before."""
        if not self.configured:
            raise ValueError("Starting, stopping and resizing guests is not set up. The admin can run `pve-mcp guest-control` on the gateway.")
        await self.refresh(force=True)
        if action["verb"] == "guest-create":
            return self.prepare_create(action)
        guest = self.known.get(vmid)
        if not guest:
            raise ValueError("The gateway itself cannot be changed" if vmid and vmid == (self.gateway or GATEWAY_VMID) else self.problem or f"There is no guest {vmid}")
        context = {"name": guest["name"], "type": guest["type"], "status": guest["status"], "node": guest["node"]}
        if action["verb"] == "guest-power":
            if (action["action"] == "start") == (guest["status"] == "running"):
                raise ValueError(f"Guest {vmid} is already {guest['status']}")
            return context
        base = f"nodes/{guest['node']}/{guest['type']}/{vmid}"
        if action["verb"] == "guest-snapshot":
            rows = [r for r in await self.api("GET", f"{base}/snapshot") if r.get("name") != "current"]
            if action["action"] == "create":
                if not (await self.api("GET", f"{base}/feature?feature=snapshot") or {}).get("hasFeature"):
                    raise ValueError("The storage of this guest cannot make snapshots")
                return context
            found = next((r for r in rows if r.get("name") == action["name"]), None)
            if not found or not isinstance(found.get("snaptime"), (int, float)):
                raise ValueError(f"There is no snapshot {action['name']}. Existing: {', '.join(plain(r.get('name'), 40) for r in rows[:20]) or 'none'}")
            newer = [plain(r["name"], 40) for r in rows if isinstance(r.get("snaptime"), (int, float)) and r["snaptime"] > found["snaptime"]]
            return {**context, "snaptime": found["snaptime"], "newer": newer[:20]}
        if action["verb"] == "guest-backup":
            if action["storage"] not in self.features["backup"]:
                allowed = ", ".join(self.features["backup"])
                raise ValueError(f"Backups are allowed only to: {allowed}" if allowed else
                                 "Backups are not set up. The admin can run `pve-mcp guest-control --add backup` on the gateway.")
            return context
        if action["verb"] == "guest-test-backup":
            return {**context, **await self.prepare_test(vmid, guest)}
        if action["verb"] == "vm-exec":
            if guest["type"] != "qemu":
                raise ValueError("This is a container, use run_as_root")
            if not self.features["vm"]:
                raise ValueError("Commands in VMs are not set up. The admin can run `pve-mcp guest-control --add vm` on the gateway.")
            if guest["status"] != "running":
                raise ValueError(f"VM {vmid} is not running")
            await self.agent(vmid, "POST", "ping")
            return context
        config = await self.config(vmid)
        if action["verb"] == "guest-options":
            if not self.features["options"]:
                raise ValueError("This is not set up. The admin can run `pve-mcp guest-control --add options` on the gateway.")
            if (config.get("onboot") in (1, "1")) == action["onboot"]:
                raise ValueError(f"Guest {vmid} already is set like that")
            return {**context, "digest": str(config.get("digest") or "")}
        if action["verb"] == "guest-disk":
            if not self.features["disk"]:
                raise ValueError("Larger disks are not set up. The admin can run `pve-mcp guest-control --add disk` on the gateway.")
            volume = str(config.get(action["disk"]) or "")
            size, storage = size_gib(volume), volume.split(":")[0]
            if size is None or not STORAGE_RE.fullmatch(storage) or "media=cdrom" in volume:
                disks = [k for k, v in config.items() if DISK_RE.fullmatch(k) and size_gib(str(v))]
                raise ValueError(f"{action['disk']} is not a disk that can grow. Possible: {', '.join(disks) or 'none'}")
            free = (await self.api("GET", f"nodes/{guest['node']}/storage/{storage}/status") or {}).get("avail")
            free = round(free / 1024 ** 3, 1) if isinstance(free, (int, float)) else None
            if free is not None and action["add_gib"] > free * 0.9:
                raise ValueError(f"The storage {storage} has only {free} GiB left")
            return {**context, "before": {"disk": size}, "storage": storage, "free_gib": free, "digest": str(config.get("digest") or "")}
        before = {"memory": int(config.get("memory") or 512), "cores": int(config["cores"]) if config.get("cores") else None}
        if all(before[k] == action[k] for k in before if k in action):
            raise ValueError(f"Guest {vmid} already has these values")
        return {**context, "before": before, "digest": str(config.get("digest") or "")}

    async def config(self, vmid: int) -> dict:
        g = self.known[vmid]
        return await self.api("GET", f"nodes/{g['node']}/{g['type']}/{vmid}/config")

    async def agent(self, vmid: int, method: str, command: str, params: dict | None = None):
        """One call to the QEMU guest agent."""
        try:
            return await self.api(method, f"nodes/{self.known[vmid]['node']}/qemu/{vmid}/agent/{command}", params if method == "GET" else params or {})
        except RuntimeError as exc:
            if "agent" in str(exc).lower():
                raise RuntimeError(f"The guest agent in VM {vmid} does not answer. Install qemu-guest-agent in the VM and turn it on in the options of the VM.") from exc
            raise

    async def vm_info(self, vmid: int) -> dict:
        """System, file systems and addresses of a VM. Only reads."""
        await self.refresh()
        guest = self.known.get(vmid)
        if not guest or guest["type"] != "qemu":
            raise ValueError(self.problem or f"There is no VM {vmid}")
        if not self.features["vm"]:
            raise ValueError("Access to VMs is not set up. The admin can run `pve-mcp guest-control --add vm` on the gateway.")

        def rows(data) -> list:
            found = data.get("result") if isinstance(data, dict) else data
            return found if isinstance(found, list) else []
        os_info = await self.agent(vmid, "GET", "get-osinfo")
        disks = [{"mount": plain(d.get("mountpoint"), 200), "type": plain(d.get("type"), 20),
                  **{k: round(d[b] / 1024 ** 3, 2) for k, b in (("used_gib", "used-bytes"), ("total_gib", "total-bytes")) if isinstance(d.get(b), (int, float))}}
                 for d in rows(await self.agent(vmid, "GET", "get-fsinfo"))[:50]]
        nets = [{"name": plain(n.get("name"), 40), "addresses": [plain(a.get("ip-address"), 60) for a in (n.get("ip-addresses") or [])[:10]]}
                for n in rows(await self.agent(vmid, "GET", "network-get-interfaces"))[:20]]
        info = os_info.get("result", os_info) if isinstance(os_info, dict) else {}
        return {"vmid": vmid, "os": {k: plain(info[k], 120) for k in ("id", "pretty-name", "kernel-release", "version") if k in info},
                "filesystems": disks, "network": nets}

    async def vm_exec(self, vmid: int, command: str) -> dict:
        info = await self.agent(vmid, "GET", "get-osinfo")
        info = info.get("result", info) if isinstance(info, dict) else {}
        shell = ["powershell", "-NoProfile", "-NonInteractive", "-Command"] if info.get("id") == "mswindows" else ["/bin/sh", "-c"]
        pid = (await self.agent(vmid, "POST", "exec", {"command": [*shell, command]}) or {}).get("pid")
        if type(pid) is not int:
            raise RuntimeError("The guest agent did not start the command")
        end = time.monotonic() + VM_COMMAND_SECONDS
        while time.monotonic() < end:
            state = await self.agent(vmid, "GET", f"exec-status?pid={pid}")
            if state.get("exited"):
                code = state.get("exitcode")
                return {"exit_code": code if type(code) is int else 1, "stdout": str(state.get("out-data") or "")[-MAX_VM_OUTPUT:],
                        "stderr": str(state.get("err-data") or "")[-8000:]}
            await asyncio.sleep(1)
        raise RuntimeError(f"The command still runs in the VM after {VM_COMMAND_SECONDS // 60} minutes, its result is unknown")

    async def run(self, vmid: int, action: dict, context: dict) -> dict:
        """Carry out an allowed action. Returns a result in the shape of the other tools."""
        await self.refresh(force=True)
        if action["verb"] == "guest-create":
            return await self.create(vmid, action, context)
        guest = self.known.get(vmid)
        if not guest or guest["type"] != context.get("type"):
            raise RuntimeError(self.problem or f"There is no guest {vmid} any more")
        base = f"nodes/{guest['node']}/{guest['type']}/{vmid}"
        if action["verb"] == "guest-power":
            params = {"timeout": 180} if action["action"] in ("shutdown", "reboot") else {}
            task = await self.api("POST", f"{base}/status/{action['action']}", params)
            status = await self.wait_task(guest["node"], str(task))
            await self.refresh(force=True)
            good = status == "OK" or status.startswith("WARNINGS")
            return {"exit_code": 0 if good else 1, "task": status, "status": self.known.get(vmid, {}).get("status")}
        if action["verb"] == "guest-snapshot":
            if action["action"] == "create":
                return {"exit_code": 0, "snapshot": action["name"], "task": await self.take_snapshot(vmid, action["name"], "Requested by the AI")}
            again = {"start": 1} if guest["status"] == "running" else {}
            task = await self.api("POST", f"{base}/snapshot/{action['name']}/rollback", again)
            status = await self.wait_task(guest["node"], str(task), 1800)
            await self.refresh(force=True)
            return {"exit_code": 0 if status == "OK" else 1, "task": status, "status": self.known.get(vmid, {}).get("status")}
        if action["verb"] == "guest-backup":
            task = await self.api("POST", f"nodes/{guest['node']}/vzdump", {"vmid": vmid, "storage": action["storage"], "mode": "snapshot",
                                  "compress": "zstd", "remove": 0, "notes-template": "{{guestname}}, requested by the AI"})
            status = await self.wait_task(guest["node"], str(task), BACKUP_SECONDS)
            return {"exit_code": 0 if status == "OK" or status.startswith("WARNINGS") else 1, "task": status, "storage": action["storage"]}
        if action["verb"] == "guest-disk":
            digest = {"digest": context["digest"]} if context.get("digest") else {}
            task = await self.api("PUT", f"{base}/resize", {"disk": action["disk"], "size": f"+{action['add_gib']}G", **digest})
            status = await self.wait_task(guest["node"], task) if isinstance(task, str) and task.startswith("UPID:") else "OK"
            now = size_gib(str((await self.config(vmid)).get(action["disk"]) or ""))
            return {"exit_code": 0 if status == "OK" else 1, "task": status, "size_gib": now,
                    **({"note": "The partition and file system inside the VM have to be enlarged as well"} if guest["type"] == "qemu" else {})}
        if action["verb"] == "vm-exec":
            return await self.vm_exec(vmid, action["command"])
        if action["verb"] == "guest-options":
            await self.api("PUT", f"{base}/config", {"onboot": int(action["onboot"]), **({"digest": context["digest"]} if context.get("digest") else {})})
            return {"exit_code": 0, "start_at_boot": action["onboot"]}
        # digest: Proxmox refuses if somebody has changed the configuration since the question
        params = {k: action[k] for k in ("memory", "cores") if k in action}
        await self.api("PUT", f"{base}/config", params | ({"digest": context["digest"]} if context.get("digest") else {}))
        waiting = False
        if guest["type"] == "qemu":
            rows = await self.api("GET", f"{base}/pending")
            waiting = any(r.get("key") in params and "pending" in r for r in rows)
        return {"exit_code": 0, "before": context.get("before"), "after": params, "after_restart": waiting}

    async def create(self, vmid: int, action: dict, context: dict) -> dict:
        """A new unprivileged container. Has no password: the way in is the console of Proxmox or the connection to the gateway."""
        if vmid in self.known:
            raise RuntimeError(f"The number {vmid} has been taken in the meantime, please ask again")
        vlan = f",tag={action['vlan']}" if action["vlan"] else ""
        task = await self.api("POST", f"nodes/{context['node']}/lxc", {
            "vmid": vmid, "hostname": action["name"], "ostemplate": action["template"], "unprivileged": 1, "features": "nesting=1", "pool": context["pool"],
            "cores": action["cores"], "memory": action["memory"], "swap": 512, "rootfs": f"{action['storage']}:{action['disk_gib']}",
            "net0": f"name=eth0,bridge={context['bridge']},ip=dhcp{vlan}", "onboot": 1, "start": 1, "description": "Requested by the AI, approved on the website of the gateway"})
        status = await self.wait_task(context["node"], str(task), 1800)
        await self.refresh(force=True)
        good = status == "OK" or status.startswith("WARNINGS")
        return {"exit_code": 0 if good else 1, "task": status, "vmid": vmid, "status": self.known.get(vmid, {}).get("status"),
                **({"note": f"The AI cannot enter it yet. The admin connects it with the command that the website shows for guest {vmid}."} if good else {})}

    # ---- Does a backup really work? Restore it as a copy, start that without network, delete it again ----

    async def newest_backups(self) -> dict[str, dict]:
        """The newest backup of every guest. The token for monitoring cannot see them, this one can where the admin has allowed backups."""
        await self.refresh()
        newest: dict[str, dict] = {}
        for node in sorted({g["node"] for g in self.known.values()}):
            for storage in self.features["backup"]:
                try:
                    rows = await self.api("GET", f"nodes/{node}/storage/{storage}/content?content=backup")
                except RuntimeError:  # not on this node
                    continue
                for r in rows or []:
                    vmid, taken = str(r.get("vmid")), r.get("ctime")
                    if vmid.isdigit() and isinstance(taken, (int, float)) and taken > newest.get(vmid, {"ts": 0})["ts"]:
                        size, state = r.get("size"), (r.get("verification") or {}).get("state")
                        newest[vmid] = {"ts": int(taken), "storage": storage, "size_gib": round(size / 1024 ** 3, 2) if isinstance(size, (int, float)) else None,
                                        "verified": state if state in ("ok", "failed") else None, "protected": r.get("protected") in (1, "1")}
        return newest

    async def prepare_test(self, vmid: int, guest: dict) -> dict:
        can = self.features["create"]
        if not can or not self.features["backup"]:
            raise ValueError("Testing backups is not set up. The admin can run `pve-mcp guest-control --add backup` and `--add create` on the gateway.")
        found = []
        for storage in self.features["backup"]:
            try:
                rows = await self.api("GET", f"nodes/{guest['node']}/storage/{storage}/content?content=backup&vmid={vmid}")
            except RuntimeError:  # not on this node
                continue
            found += [r for r in rows or [] if isinstance(r.get("ctime"), (int, float)) and r.get("volid")]
        if not found:
            raise ValueError(f"Found no backup of guest {vmid} on: {', '.join(self.features['backup'])}")
        newest = max(found, key=lambda r: r["ctime"])
        config = await self.config(vmid)
        size = sum(size_gib(str(v)) or 0 for k, v in config.items() if DISK_RE.fullmatch(k) and "media=cdrom" not in str(v))
        content = "rootdir" if guest["type"] == "lxc" else "images"
        rows = await self.api("GET", f"nodes/{guest['node']}/storage?enabled=1&content={content}") or []
        place = max((r for r in rows if r.get("storage") in can["allowed"] and r.get("active", 1) in (1, "1")),
                    key=lambda r: r.get("avail") or 0, default=None)
        if not place:
            raise ValueError(f"No allowed storage on {guest['node']} can hold a copy of guest {vmid}")
        storage, free = str(place["storage"]), place.get("avail")
        if isinstance(free, (int, float)) and free / 1024 ** 3 < 1.2 * size:
            raise ValueError(f"The storage {storage} has not enough space for a copy of {size:g} GiB")
        return {"volid": str(newest["volid"]), "taken": newest["ctime"], "storage": storage, "pool": can["pool"], "size_gib": size}

    async def test_backup(self, copy: int, context: dict, mark: str) -> dict:
        """copy: free number for the copy. mark: is written into it, only a guest with it is ever deleted."""
        guest = {"node": context["node"], "type": context["type"]}
        base, started = f"nodes/{guest['node']}/{guest['type']}/{copy}", time.monotonic()
        source = {"ostemplate": context["volid"], "restore": 1} if guest["type"] == "lxc" else {"archive": context["volid"]}
        # "testable": False says that Proxmox refuses the copy, which tells nothing about the backup itself
        task = await self.api("POST", f"nodes/{guest['node']}/{guest['type']}", {**source, "vmid": copy, "storage": context["storage"], "pool": context["pool"], "unique": 1, "start": 0})
        status = await self.wait_task(guest["node"], str(task), BACKUP_SECONDS)
        if status != "OK" and not status.startswith("WARNINGS"):
            return {"exit_code": 1, "restored": False, "error": f"The backup could not be restored: {status}",
                    **({"testable": False} if re.search(r"(?i)only .{0,40}root|permission|privileg", status) else {})}
        await self.api("PUT", f"{base}/config", {"description": mark})
        try:
            config = await self.api("GET", f"{base}/config")
            # Without network the copy cannot get in the way of the original
            nets = {k: ",".join([*(p for p in str(v).split(",") if not p.startswith("link_down=")), "link_down=1"]) for k, v in config.items() if re.fullmatch(r"net[0-9]+", k)}
            await self.api("PUT", f"{base}/config", {**nets, "onboot": 0})
            status = await self.wait_task(guest["node"], str(await self.api("POST", f"{base}/status/start", {})))
            runs = status == "OK" or status.startswith("WARNINGS")
            if runs:
                await asyncio.sleep(TEST_RUN_SECONDS)
                runs = (await self.api("GET", f"{base}/status/current") or {}).get("status") == "running"
            result = {"exit_code": 0 if runs else 1, "restored": True, "started": runs, **({} if runs else {"error": f"The restored copy does not run: {status}"})}
        finally:
            left = not await self.delete_copy(guest, copy, mark)
        return {**result, "minutes": max(1, round((time.monotonic() - started) / 60)), **({"note": f"The copy {copy} could not be deleted, please delete it in Proxmox"} if left else {})}

    async def delete_copy(self, guest: dict, copy: int, mark: str) -> bool:
        """The only place that deletes a guest. It must carry the mark of this very test."""
        base = f"nodes/{guest['node']}/{guest['type']}/{copy}"
        try:
            config = await self.api("GET", f"{base}/config")
            if len(mark) < 20 or mark not in str(config.get("description") or ""):
                return False
            if (await self.api("GET", f"{base}/status/current") or {}).get("status") == "running":
                await self.wait_task(guest["node"], str(await self.api("POST", f"{base}/status/stop", {})))
            return await self.wait_task(guest["node"], str(await self.api("DELETE", f"{base}?purge=1"))) == "OK"
        except RuntimeError:
            return False

    async def snapshot_state(self, vmid: int) -> dict:
        """Is there a way back? state: recent (made in the last 24 hours, no matter by whom), possible or impossible.
        reason says why not: setup, storage, locked or error."""
        if not self.configured:
            return {"state": "impossible", "reason": "setup"}
        try:
            await self.refresh(force=True)
            guest = self.known.get(vmid)
            if not guest:
                raise RuntimeError(self.problem or f"There is no guest {vmid}")
            base = f"nodes/{guest['node']}/{guest['type']}/{vmid}"
            now = time.time()
            recent = [r for r in await self.api("GET", f"{base}/snapshot") if r.get("name") != "current" and not r.get("snapstate")
                      and isinstance(r.get("snaptime"), (int, float)) and -300 <= now - r["snaptime"] < REUSE_SECONDS]
            if recent:
                newest = max(recent, key=lambda r: r["snaptime"])
                return {"state": "recent", "name": plain(newest["name"], 60), "age_hours": round(max(0.0, now - newest["snaptime"]) / 3600, 1)}
            if lock := (await self.config(vmid)).get("lock"):
                return {"state": "impossible", "reason": "locked", "detail": plain(lock, 40)}
            if not (await self.api("GET", f"{base}/feature?feature=snapshot") or {}).get("hasFeature"):
                return {"state": "impossible", "reason": "storage"}
        except RuntimeError as exc:
            return {"state": "impossible", "reason": "error", "detail": plain(exc)}
        return {"state": "possible"}

    async def take_snapshot(self, vmid: int, name: str, description: str) -> str:
        guest = self.known[vmid]
        task = await self.api("POST", f"nodes/{guest['node']}/{guest['type']}/{vmid}/snapshot", {"snapname": name, "description": description})
        status = await self.wait_task(guest["node"], str(task))
        if status != "OK":
            raise RuntimeError(f"The snapshot failed: {status}")
        return status

    async def delete_snapshot(self, vmid: int, name: str) -> None:
        """Only for snapshots of this website. Raises if Proxmox has not really deleted it."""
        if not name.startswith("ai-"):
            return
        await self.refresh()
        guest = self.known.get(vmid)
        if not guest:
            raise RuntimeError(self.problem or f"There is no guest {vmid}")
        base = f"nodes/{guest['node']}/{guest['type']}/{vmid}/snapshot"
        if all(r.get("name") != name for r in await self.api("GET", base)):
            return  # somebody has deleted it already
        status = await self.wait_task(guest["node"], str(await self.api("DELETE", f"{base}/{urllib.parse.quote(name, safe='')}")))
        if status != "OK":
            raise RuntimeError(f"The snapshot could not be deleted: {status}")

    async def wait_task(self, node: str, upid: str, seconds: float = TASK_SECONDS) -> str:
        path = f"nodes/{node}/tasks/{urllib.parse.quote(upid, safe='')}/status"
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            state = await self.api("GET", path)
            if state.get("status") == "stopped":
                return plain(state.get("exitstatus") or "unknown")
            await asyncio.sleep(1)
        return "timeout: the task is still running in Proxmox"


def validate(action: dict) -> None:
    """Called for guest actions only, after the check for unknown fields."""
    if action["verb"] == "guest-power":
        if action.get("action") not in POWER:
            raise ValueError(f"action must be one of {', '.join(POWER)}")
        return
    if action["verb"] == "guest-snapshot":
        if action.get("action") not in ("create", "rollback") or not SNAPSHOT_RE.fullmatch(str(action.get("name"))):
            raise ValueError("action must be create or rollback, with the name of a snapshot")
        return
    if action["verb"] == "guest-backup":
        if not isinstance(action.get("storage"), str) or not STORAGE_RE.fullmatch(action["storage"] or "x"):
            raise ValueError("Invalid storage")
        return
    if action["verb"] == "guest-disk":
        if not isinstance(action.get("disk"), str) or not DISK_RE.fullmatch(action["disk"]):
            raise ValueError("disk must be e.g. rootfs, mp0 or scsi0")
        if type(action.get("add_gib")) is not int or not 1 <= action["add_gib"] <= MAX_GROW_GIB:
            raise ValueError(f"add_gib must be a number from 1 to {MAX_GROW_GIB}")
        return
    if action["verb"] == "guest-test-backup":
        return
    if action["verb"] == "guest-options":
        if type(action.get("onboot")) is not bool:
            raise ValueError("on must be true or false")
        return
    if action["verb"] == "guest-create":
        for key, pattern in (("name", NAME_RE), ("template", TEMPLATE_RE), ("storage", STORAGE_RE), ("bridge", BRIDGE_RE)):
            value = action.get(key)
            if not isinstance(value, str) or not pattern.fullmatch(value) and not (value == "" and key != "name"):
                raise ValueError(f"Invalid {key}")
        for key, (low, high) in CREATE_LIMITS.items():
            if type(action.get(key)) is not int or not low <= action[key] <= high:
                raise ValueError(f"{key} must be a number from {low} to {high}")
        return
    values = {k: action[k] for k in ("memory", "cores") if k in action}
    if not values:
        raise ValueError("Nothing to change: give memory or cores")
    for key, (low, high) in (("memory", MEMORY_MIB), ("cores", CORES)):
        if key in values and (type(values[key]) is not int or not low <= values[key] <= high):
            raise ValueError(f"{key} must be a number from {low} to {high}")
