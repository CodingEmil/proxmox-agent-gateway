"""Keeps an eye on the cluster while nobody is asking, like an administrator would. Part of the MCP server (server.py).

Only reads: the Proxmox API with the audit token, and the verb `health` of the broker in connected containers. Every group
of checks returns its problems. The website keeps them, shows them, sends the message to the phone and knows what the
admin wants to ignore. A group that fails says nothing, so an old problem does not vanish because Proxmox was away.
"""
import http.client
import re
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

FAST_SECONDS = 300
SLOW_SECONDS = 3600
SNAPSHOT_SECONDS = 6 * 3600
OLD_BACKUP_HOURS = 8 * 24
OLD_SNAPSHOT_DAYS = 14
GROUPS = ("snapshots", "cluster", "apps", "hosts", "backups", "containers", "vms")
CORE_SERVICES = ("pveproxy", "pvedaemon", "pvestatd", "pve-cluster", "pvescheduler")
KERNEL_RE = re.compile(r"-(\d+\.\d+\.\d+-\d+-pve)")

# code -> (level, text for the AI). The website has its own texts in both languages, see p_* in app.js
PROBLEMS = {
    "node_offline": ("critical", "Node {node} is offline"),
    "storage_full": ("warning", "Storage {name} is {pct} % full"),
    "guest_disk": ("warning", "The disk of guest {vmid} is {pct} % full"),
    "guest_down": ("warning", "Guest {vmid} should start at boot but is stopped"),
    "host_disk": ("warning", "The system disk of node {node} is {pct} % full"),
    "host_memory": ("warning", "Node {node} uses {pct} % of its memory"),
    "host_service": ("critical", "Service {name} on node {node} is not running"),
    "host_updates": ("info", "{count} updates are waiting on node {node}. Only the admin can install them: apt update && apt dist-upgrade"),
    "host_reboot": ("info", "Node {node} runs kernel {running}, {installed} is installed. It needs a reboot by the admin"),
    "cert": ("warning", "The certificate {name} of node {node} expires in {days} days"),
    "disk_health": ("critical", "Disk {name} in node {node} reports {health}"),
    "disk_worn": ("warning", "SSD {name} in node {node} has only {pct} % of its life left"),
    "zfs": ("critical", "ZFS pool {name} on node {node} is {health}"),
    "backup_no_jobs": ("warning", "There is no backup job at all"),
    "backup_none": ("warning", "Guest {vmid} is in no backup job"),
    "backup_old": ("warning", "The newest backup of guest {vmid} is {days} days old"),
    "backup_test": ("critical", "The backup of guest {vmid} did not pass the test: {why}"),
    "vm_disk": ("warning", "{path} in VM {vmid} is {pct} % full"),
    "backup_failed": ("warning", "The last backup on node {node} had errors"),
    "backup_unstable": ("warning", "{count} backup runs on node {node} failed or had warnings in the last 7 days, the newest one is fine"),
    "backup_unseen": ("info", "The gateway cannot see how old the backups are. Proxmox shows them only to a token that may make backups: pve-mcp guest-control --add backup"),
    "pbs_verify": ("critical", "The backup {name} on the Backup Server is damaged"),
    "app_down": ("critical", "The app {name} does not answer at {url}: {why}"),
    "ct_unreachable": ("warning", "The gateway does not reach container {vmid}"),
    "ct_units": ("warning", "Failed services in container {vmid}: {names}"),
    "ct_docker": ("warning", "Docker containers with problems in container {vmid}: {names}"),
    "ct_disk": ("warning", "{path} in container {vmid} is {pct} % full"),
    "ct_oom": ("warning", "Container {vmid} ran out of memory {count} times since its start"),
    "snapshot_old": ("info", "Guest {vmid} has a snapshot from {days} days ago ({name}). It grows and slows the storage down"),
}


def problem(code: str, key: str, vmid: int | None = None, level: str = "", **params) -> dict:
    return {"key": f"{code}:{key}"[:200], "code": code, "level": level or PROBLEMS[code][0], "vmid": vmid, "params": params}


def text_of(item: dict) -> str:
    """For the AI. A code from a newer version must not break the list."""
    try:
        return PROBLEMS[item["code"]][1].format(vmid=item.get("vmid"), **item["params"])
    except (KeyError, IndexError):
        return str(item.get("code"))


def percent(used, total) -> int | None:
    return round(100 * used / total) if isinstance(used, (int, float)) and isinstance(total, (int, float)) and total > 0 else None


class Watcher:
    def __init__(self, fetch, targets, broker_health, backup_status, pbs_backups, report, frozen, apps=list, vms=list, vm_info=dict, recheck=lambda done: False):
        self.fetch, self.targets, self.broker_health = fetch, targets, broker_health
        self.backup_status, self.pbs_backups, self.report, self.frozen = backup_status, pbs_backups, report, frozen
        self.apps_to_check, self.open_vms, self.vm_info, self.recheck = apps, vms, vm_info, recheck
        self.asked_at = -60.0
        self.boot: dict[int, bool] = {}       # guests that should start with the host
        self.reported: dict[str, set] = {}    # group -> keys of the last report
        self.once: dict[str, set] = {}        # group -> seen one time, may be just a restart
        self.running = threading.Lock()

    # ---- Groups of checks ----

    def over(self, code: str, key: str, pct: int | None, limit: int) -> bool:
        """A value that swings around the limit is one problem, not twenty."""
        known = any(f"{code}:{key}" in keys for keys in self.reported.values())
        return pct is not None and pct >= limit - (3 if known else 0)

    def cluster(self) -> list[dict]:
        found, seen = [], set()
        for r in self.fetch("cluster/resources"):
            kind, node = r.get("type"), str(r.get("node") or "")
            if kind == "node" and r.get("status") not in ("online", None):
                found.append(problem("node_offline", node, node=node))
            elif kind == "storage" and r.get("status") == "available":
                name = str(r.get("storage"))
                key = name if r.get("shared") in (1, "1") else f"{node}/{name}"
                pct = percent(r.get("disk"), r.get("maxdisk"))
                if key not in seen and self.over("storage_full", key, pct, 85):
                    found.append(problem("storage_full", key, level="critical" if pct >= 95 else "", name=name, pct=pct))
                seen.add(key)
            elif kind in ("lxc", "qemu") and not r.get("template"):
                vmid = int(r["vmid"])
                pct = percent(r.get("disk"), r.get("maxdisk"))
                if kind == "lxc" and r.get("status") == "running" and self.over("guest_disk", str(vmid), pct, 90):
                    found.append(problem("guest_disk", str(vmid), vmid, level="critical" if pct >= 97 else "", pct=pct))
                if r.get("status") == "stopped" and self.boot.get(vmid):
                    found.append(problem("guest_down", str(vmid), vmid))
        return found

    def nodes(self) -> list[str]:
        return [str(n["node"]) for n in self.fetch("nodes") if n.get("status") == "online" and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", str(n.get("node")))]

    def hosts(self) -> list[dict]:
        found = []
        for node in self.nodes():
            st = self.fetch(f"nodes/{node}/status")
            root, memory = st.get("rootfs") or {}, st.get("memory") or {}
            pct = percent(root.get("used"), root.get("total"))
            if self.over("host_disk", node, pct, 85):
                found.append(problem("host_disk", node, level="critical" if pct >= 95 else "", node=node, pct=pct))
            pct = percent(memory.get("used"), memory.get("total"))
            if self.over("host_memory", node, pct, 95):
                found.append(problem("host_memory", node, node=node, pct=pct))
            for s in self.optional(f"nodes/{node}/services"):
                name = str(s.get("service") or s.get("name"))
                if name in CORE_SERVICES and s.get("state") not in ("running", None) and s.get("unit-state", "enabled") == "enabled":
                    found.append(problem("host_service", f"{node}/{name}", node=node, name=name))
            for d in self.optional(f"nodes/{node}/disks/list"):
                name, health = str(d.get("devpath") or ""), str(d.get("health") or "UNKNOWN")
                if health.upper() not in ("PASSED", "OK", "UNKNOWN"):
                    found.append(problem("disk_health", f"{node}{name}", node=node, name=name, health=health[:40]))
                left = d.get("wearout")
                if isinstance(left, (int, float)) and not isinstance(left, bool) and left <= 10:
                    found.append(problem("disk_worn", f"{node}{name}", node=node, name=name, pct=max(0, round(left))))
            for z in self.optional(f"nodes/{node}/disks/zfs"):
                if str(z.get("health") or "ONLINE") != "ONLINE":
                    found.append(problem("zfs", f"{node}/{z.get('name')}", node=node, name=str(z.get("name")), health=str(z["health"])[:20]))
            for c in self.optional(f"nodes/{node}/certificates/info"):
                name, end = str(c.get("filename") or "").rpartition("/")[2], c.get("notafter")
                if name != "pve-root-ca.pem" and isinstance(end, (int, float)) and end - time.time() < 21 * 86400:
                    found.append(problem("cert", f"{node}/{name}", node=node, name=name, days=max(0, int((end - time.time()) // 86400))))
            if updates := self.optional(f"nodes/{node}/apt/update"):
                found.append(problem("host_updates", node, node=node, count=len(updates)))
            if reboot := reboot_needed(self.optional(f"nodes/{node}/apt/versions")):
                found.append(problem("host_reboot", node, node=node, running=reboot[0], installed=reboot[1]))
        return found

    def optional(self, path: str) -> list[dict]:
        """A list that this Proxmox version or this token may not have."""
        try:
            rows = self.fetch(path)
        except (RuntimeError, ValueError, OSError):  # OSError: e.g. sleeping disks answer too late
            return []
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    def backups(self) -> list[dict]:
        state = self.backup_status()
        if not state["storages_checked"] and state["errors"]:
            raise RuntimeError("backups are not visible")
        if not state["jobs"] and not state["latest_backups"]:
            return [problem("backup_no_jobs", "all")]
        known = {int(g["vmid"]) for g in self.fetch("cluster/resources?type=vm") if not g.get("template")}
        found = [problem("backup_none", str(g["vmid"]), int(g["vmid"])) for g in state["not_backed_up"] if g.get("vmid") in known]
        found += [problem("backup_old", v, int(v), days=round(b["age_hours"] / 24)) for v, b in state["latest_backups"].items()
                  if b["age_hours"] > OLD_BACKUP_HOURS and int(v) in known]  # also without a job: that may be on purpose, an old backup is not
        newest: dict[str, dict] = {}
        bad: dict[str, int] = {}
        for run in state["recent_backups"]:  # newest first
            node = str(run.get("node"))
            newest.setdefault(node, run)
            bad[node] = bad.get(node, 0) + (run.get("status") == "warning_or_error" and time.time() - (run.get("starttime") or 0) < 7 * 86400)
        found += [problem("backup_unstable", node, node=node, count=n) for node, n in bad.items() if n >= 2 and newest[node].get("status") != "warning_or_error"]
        found += [problem("backup_failed", node, node=node, **({"upid": run["upid"]} if run.get("upid") else {})) for node, run in newest.items()
                  if run.get("status") == "warning_or_error" and time.time() - (run.get("starttime") or 0) < 7 * 86400]
        pbs = self.pbs_backups()
        if state["storages_checked"] and not state["latest_backups"] and not pbs.get("configured"):
            found.append(problem("backup_unseen", "all"))
        found += [problem("pbs_verify", f"{p['store']}/{p['ns']}/{p['group']}", name=p["group"]) for p in pbs.get("problems") or [] if "verify_failed" in p["issues"]]
        return found

    def containers(self) -> list[dict]:
        if self.frozen():
            raise RuntimeError("emergency stop")
        up = {int(g["vmid"]) for g in self.fetch("cluster/resources?type=vm") if g.get("status") == "running"}
        connected = [int(v) for v, e in (self.targets().get("containers") or {}).items() if str(v).isdigit() and isinstance(e, dict) and e.get("access") == "ops"]

        def look(vmid: int) -> list[dict]:
            try:
                state = self.broker_health(vmid)
            except RuntimeError as exc:
                return [] if "Unknown verb" in str(exc) else [problem("ct_unreachable", str(vmid), vmid)]
            except (ValueError, PermissionError):
                return []
            found = []
            if units := state.get("failed_units"):
                found.append(problem("ct_units", str(vmid), vmid, names=", ".join(map(str, units[:8]))))
            if broken := state.get("docker"):
                found.append(problem("ct_docker", str(vmid), vmid, names=", ".join(f"{d['name']} ({d['why']})" for d in broken[:8])))
            for d in state.get("disks") or []:
                if self.over("ct_disk", f"{vmid}{d['path']}", d["pct"], 90):
                    found.append(problem("ct_disk", f"{vmid}{d['path']}", vmid, path=d["path"], pct=d["pct"]))
            if state.get("oom_kills"):
                found.append(problem("ct_oom", str(vmid), vmid, count=state["oom_kills"]))
            return found
        with ThreadPoolExecutor(4) as pool:
            return [p for part in pool.map(look, [v for v in connected if v in up]) for p in part]

    def vms(self) -> list[dict]:
        """How full a VM is only its guest agent knows. Only VMs that the admin has opened."""
        found = []
        for vmid in self.open_vms():
            try:
                disks = self.vm_info(vmid)["filesystems"]
            except (RuntimeError, ValueError, KeyError):  # the agent is not running
                continue
            for d in disks:
                pct = percent(d.get("used_gib"), d.get("total_gib"))
                if (d.get("total_gib") or 0) >= 0.5 and self.over("vm_disk", f"{vmid}{d['mount']}", pct, 90):
                    found.append(problem("vm_disk", f"{vmid}{d['mount']}", vmid, path=d["mount"], pct=pct))
        return found

    def snapshots(self) -> list[dict]:
        """Also learns which guests should start with the host, both need one look at every guest."""
        found, boot = [], {}
        for g in self.fetch("cluster/resources?type=vm"):
            if g.get("template") or g.get("status") == "unknown":
                continue
            vmid, base = int(g["vmid"]), f"nodes/{g['node']}/{g['type']}/{g['vmid']}"
            try:
                boot[vmid] = self.fetch(f"{base}/config").get("onboot") in (1, "1")
                rows = [s for s in self.fetch(f"{base}/snapshot") if s.get("name") != "current" and isinstance(s.get("snaptime"), (int, float))]
            except (RuntimeError, ValueError):
                continue
            oldest = min(rows, key=lambda s: s["snaptime"], default=None)
            if oldest and (days := int((time.time() - oldest["snaptime"]) // 86400)) >= OLD_SNAPSHOT_DAYS:
                found.append(problem("snapshot_old", str(vmid), vmid, name=str(oldest["name"])[:40], days=days))
        self.boot = boot
        return found

    def apps(self) -> list[dict]:
        """Open what the admin has entered on the website, like a person who uses it."""
        with ThreadPoolExecutor(4) as pool:
            apps = self.apps_to_check()
            return [problem("app_down", str(a["id"]), a.get("vmid"), name=a["name"], url=a["url"], why=why) for a, why in zip(apps, pool.map(lambda a: app_error(a["url"]), apps)) if why]

    # ---- Schedule ----

    def check(self, group: str, now: bool = False) -> bool:
        """Run one group and hand in its problems. now: somebody is asking, so do not wait for a second look."""
        try:
            found = getattr(self, group)()
        except Exception as exc:  # whatever a host or container answers, the watch goes on
            print(f"watch: {group} could not be checked: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr, flush=True)
            return False
        if group in ("cluster", "apps") and not now:
            # Something that restarts is away for a moment. Only what is still there five minutes later counts.
            keys = {p["key"] for p in found}
            found = [p for p in found if p["key"] in self.once.get(group, ()) or p["key"] in self.reported.get(group, ())]
            self.once[group] = keys
        try:
            self.report(group, found)
        except RuntimeError:
            return False
        self.reported[group] = {p["key"] for p in found}
        return True

    def check_all(self) -> list[str]:
        """For somebody who is waiting. Returns the groups that could not be checked."""
        with self.running:
            if time.monotonic() - self.asked_at < 20:  # nothing new since the last time
                return []
            failed = [g for g in GROUPS if not self.check(g, now=True)]
            self.asked_at = time.monotonic()
            return failed

    def run(self) -> None:
        due = dict.fromkeys(GROUPS, 0.0)
        every = {"snapshots": SNAPSHOT_SECONDS, "cluster": FAST_SECONDS, "apps": FAST_SECONDS}
        time.sleep(20)  # let the website start
        while True:
            for group, at in due.items():
                if time.monotonic() >= at:
                    with self.running:
                        good = self.check(group)
                    due[group] = time.monotonic() + (every.get(group, SLOW_SECONDS) if good else FAST_SECONDS)
            self.on_request()
            time.sleep(5)

    def on_request(self) -> None:
        """The admin has pressed "check now" on the website."""
        try:
            if self.recheck(False):
                try:
                    self.check_all()
                finally:
                    self.recheck(True)
        except (RuntimeError, KeyError):  # the website restarts
            pass


def app_error(url: str) -> str:
    """Empty if the app answers. http(s)://... counts as well with a login page or an error of the visitor, tcp://host:port only connects."""
    parts = urllib.parse.urlsplit(url)
    try:
        port = parts.port or {"https": 443, "http": 80}.get(parts.scheme, 0)
        if parts.scheme == "tcp":
            socket.create_connection((parts.hostname, port), timeout=10).close()
            return ""
        # Apps at home have certificates of their own. Nothing secret is sent, and the answer is not used
        conn = (http.client.HTTPSConnection(parts.hostname, port, timeout=15, context=ssl._create_unverified_context()) if parts.scheme == "https"
                else http.client.HTTPConnection(parts.hostname, port, timeout=15))
        try:
            conn.request("GET", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), headers={"User-Agent": "proxmox-gateway", "Accept": "*/*"})
            status = conn.getresponse().status
        finally:
            conn.close()
        return f"HTTP {status}" if status >= 500 else ""
    except (TimeoutError, socket.timeout):
        return "timeout"
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return type(exc).__name__


def reboot_needed(versions: list[dict]) -> tuple[str, str] | None:
    """(running, installed) if a newer kernel waits for a reboot. Proxmox lists the installed kernels newest first."""
    running = next((str(v["RunningKernel"]) for v in versions if v.get("RunningKernel")), "")
    installed = next((m[1] for v in versions if v.get("CurrentState") == "Installed" and (m := KERNEL_RE.search(str(v.get("Package"))))), "")
    return (running, installed) if running.endswith("-pve") and installed and running != installed else None
