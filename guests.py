"""Start, stop and resize containers and VMs through the Proxmox API. Part of the website process (web.py).

Only the website can read this token. The MCP server hands in a request like any other change and keeps its read-only token.
The role of the token (see `pve-mcp guest-control`) allows power, memory, CPU and snapshots, nothing else.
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
LIST_SECONDS = 15
TASK_SECONDS = 300
REUSE_SECONDS = 24 * 3600     # a snapshot this recent, e.g. the nightly one, is enough
MEMORY_MIB = (128, 4_194_304)
CORES = (1, 1024)
POWER = ("start", "shutdown", "reboot", "stop")
TOKEN_RE = re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+![A-Za-z0-9._-]+=[0-9a-f-]{36}")
NODE_RE = re.compile(r"[A-Za-z0-9-]{1,64}")


def plain(text, limit: int = 300) -> str:
    return "".join(c if c.isprintable() else " " for c in str(text))[:limit].strip()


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
            conn.request(method, "/api2/json/" + path, urllib.parse.urlencode(params) if params is not None else None, head)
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
                found.pop(self.gateway, None)  # the AI must not switch off its own guard
                self.known, self.problem = found, ""
            except (RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
                self.problem = plain(exc)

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

    async def prepare(self, vmid: int, action: dict) -> dict:
        """What the admin should see next to the question: the guest and the values before."""
        if not self.configured:
            raise ValueError("Starting, stopping and resizing guests is not set up. The admin can run `pve-mcp guest-control` on the gateway.")
        await self.refresh(force=True)
        guest = self.known.get(vmid)
        if not guest:
            raise ValueError("The gateway itself cannot be changed" if vmid == self.gateway else self.problem or f"There is no guest {vmid}")
        context = {"name": guest["name"], "type": guest["type"], "status": guest["status"]}
        if action["verb"] == "guest-power":
            if (action["action"] == "start") == (guest["status"] == "running"):
                raise ValueError(f"Guest {vmid} is already {guest['status']}")
            return context
        config = await self.config(vmid)
        before = {"memory": int(config.get("memory") or 512), "cores": int(config["cores"]) if config.get("cores") else None}
        if all(before[k] == action[k] for k in before if k in action):
            raise ValueError(f"Guest {vmid} already has these values")
        return {**context, "before": before, "digest": str(config.get("digest") or "")}

    async def config(self, vmid: int) -> dict:
        g = self.known[vmid]
        return await self.api("GET", f"nodes/{g['node']}/{g['type']}/{vmid}/config")

    async def run(self, vmid: int, action: dict, context: dict) -> dict:
        """Carry out an allowed action. Returns a result in the shape of the other tools."""
        await self.refresh(force=True)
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
        # digest: Proxmox refuses if somebody has changed the configuration since the question
        params = {k: action[k] for k in ("memory", "cores") if k in action}
        await self.api("PUT", f"{base}/config", params | ({"digest": context["digest"]} if context.get("digest") else {}))
        waiting = False
        if guest["type"] == "qemu":
            rows = await self.api("GET", f"{base}/pending")
            waiting = any(r.get("key") in params and "pending" in r for r in rows)
        return {"exit_code": 0, "before": context.get("before"), "after": params, "after_restart": waiting}

    async def snapshot_state(self, vmid: int) -> dict:
        """Is there a way back? state: recent (made in the last 24 hours, no matter by whom), possible or impossible.
        reason says why not: setup, storage, locked or error."""
        if not self.configured:
            return {"state": "impossible", "reason": "setup"}
        try:
            await self.refresh(force=True)
            guest = self.known.get(vmid)
            if not guest or guest["type"] != "lxc":
                raise RuntimeError(self.problem or f"There is no container {vmid}")
            base = f"nodes/{guest['node']}/lxc/{vmid}"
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

    async def make_snapshot(self, vmid: int, label: str) -> str:
        guest = self.known[vmid]
        name = f"ai-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{re.sub(r'[^a-z0-9-]', '', label)[:16] or 'change'}"
        task = await self.api("POST", f"nodes/{guest['node']}/lxc/{vmid}/snapshot", {"snapname": name, "description": "Before a change by the AI"})
        status = await self.wait_task(guest["node"], str(task))
        if status != "OK":
            raise RuntimeError(f"The snapshot before the change failed: {status}")
        return name

    async def delete_snapshot(self, vmid: int, name: str) -> None:
        """Only for snapshots that make_snapshot has made."""
        if not name.startswith("ai-"):
            return
        await self.refresh()
        guest = self.known.get(vmid)
        if not guest:
            raise RuntimeError(self.problem or f"There is no container {vmid}")
        await self.api("DELETE", f"nodes/{guest['node']}/{guest['type']}/{vmid}/snapshot/{urllib.parse.quote(name, safe='')}")

    async def wait_task(self, node: str, upid: str) -> str:
        path = f"nodes/{node}/tasks/{urllib.parse.quote(upid, safe='')}/status"
        end = time.monotonic() + TASK_SECONDS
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
    values = {k: action[k] for k in ("memory", "cores") if k in action}
    if not values:
        raise ValueError("Nothing to change: give memory or cores")
    for key, (low, high) in (("memory", MEMORY_MIB), ("cores", CORES)):
        if key in values and (type(values[key]) is not int or not low <= values[key] <= high):
            raise ValueError(f"{key} must be a number from {low} to {high}")
