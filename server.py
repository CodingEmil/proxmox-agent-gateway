import datetime
import http.client
import json
import os
import re
import secrets
import select
import ssl
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import Response

CONFIG = Path(os.environ.get("PVE_AGENT_CONFIG_DIR", "/etc/proxmox-mcp"))
CREDS = Path(os.environ["CREDENTIALS_DIRECTORY"])
STATE_DIR = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/proxmox-mcp"))
AUDIT_LOG = STATE_DIR / "audit.jsonl"

PVE_HOST = os.environ.get("PVE_HOST", "192.0.2.10")
PVE_PORT = int(os.environ.get("PVE_PORT", "8006"))
PVE_TOKEN_ID = os.environ.get("PVE_TOKEN_ID", "ai-agent@pve!monitoring")
PVE_SNAP_TOKEN_ID = os.environ.get("PVE_SNAP_TOKEN_ID", "ai-snap@pve!snap")
PVE_SERVER_HOSTNAME = os.environ.get("PVE_SERVER_HOSTNAME", "pve.example.lan")

MCP_BIND_HOST = os.environ.get("MCP_BIND_HOST", "0.0.0.0")
MCP_PORT = int(os.environ.get("MCP_PORT", "8443"))
MCP_ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get(
        "MCP_ALLOWED_HOSTS",
        f"127.0.0.1:{MCP_PORT},localhost:{MCP_PORT}",
    ).split(",") if h.strip()
]
_raw_clients = os.environ.get("MCP_ALLOWED_CLIENTS", "127.0.0.1").strip()
MCP_ALLOWED_CLIENTS = None if _raw_clients == "*" else {c.strip() for c in _raw_clients.split(",") if c.strip()}

MAX_CAPTURE_BYTES = 512 * 1024
MAX_OUTPUT_CHARS = 32_768
MIN_SNAPSHOT_AGE_SECONDS = 24 * 3600
MAX_SNAPSHOTS_PER_24H = 12

NODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
HOST_RE = re.compile(r"^[a-zA-Z0-9.:_-]{1,253}$")
AI_SNAP_RE = re.compile(r"^ai-([0-9]{8}-[0-9]{6})-[a-z0-9_-]+$")
GUEST_CONFIG_KEYS = (
    "hostname", "name", "ostype", "arch", "cores", "sockets", "memory", "swap",
    "onboot", "startup", "unprivileged", "features", "protection", "tags",
    "timezone", "boot", "bios", "machine", "agent", "rootfs",
    "scsi0", "scsi1", "virtio0", "virtio1", "sata0", "ide0",
    "mp0", "mp1", "mp2", "net0", "net1", "nameserver", "searchdomain",
)
REDACT_PATTERNS = [
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer [REDACTED]"),
    (re.compile(r"(?i)\bPVEAPIToken=\S+"), "PVEAPIToken=[REDACTED]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|authorization|cookie|session)(\s*[:=]\s*)\S+"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)([?&](?:token|key|api_key|secret|password|auth)=)[^&\s]+"), r"\1[REDACTED]"),
    (re.compile(r"(?<![A-Za-z0-9_/.-])[0-9a-fA-F]{32,}(?![A-Za-z0-9])"), "[REDACTED_HEX]"),
]

_vmid_locks_guard = threading.Lock()
_vmid_locks: dict[int, threading.Lock] = {}

auth = b"Bearer " + (CREDS / "bearer").read_bytes().strip()
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
tls.load_verify_locations(cafile=str(CONFIG / "pve.pem"))
tls.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN


def get_vmid_lock(vmid: int) -> threading.Lock:
    with _vmid_locks_guard:
        lock = _vmid_locks.get(vmid)
        if lock is None:
            lock = threading.Lock()
            _vmid_locks[vmid] = lock
        return lock


def sanitize_text(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    truncated = len(text) > limit
    chunk = text[:limit] if truncated else text
    clean = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]", " ", chunk)
    for pattern, repl in REDACT_PATTERNS:
        clean = pattern.sub(repl, clean)
    if truncated:
        clean += "\n... [truncated]"
    return clean


def audit(verb: str, vmid: int | None, ok: bool, detail: dict | None = None) -> None:
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "verb": verb,
        "vmid": vmid,
        "ok": ok,
        "detail": detail or {},
    }
    try:
        AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def run_bounded(args: list[str], timeout: int = 75, input_bytes: bytes | None = None,
                max_bytes: int = MAX_CAPTURE_BYTES) -> tuple[int, str, str]:
    """Bounded streaming subprocess runner (prevents OOM on gateway if target floods stdout)."""
    proc = subprocess.Popen(
        args,
        stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )
    assert proc.stdout is not None and proc.stderr is not None
    if input_bytes is not None and proc.stdin is not None:
        try:
            proc.stdin.write(input_bytes)
            proc.stdin.close()
        except BrokenPipeError:
            pass

    out_buf, err_buf = bytearray(), bytearray()
    fd_map = {proc.stdout.fileno(): (proc.stdout, out_buf), proc.stderr.fileno(): (proc.stderr, err_buf)}
    deadline = time.monotonic() + timeout
    overflowed = False
    timed_out = False
    try:
        while fd_map:
            rem = deadline - time.monotonic()
            if rem <= 0:
                timed_out = True
                proc.kill()
                break
            rlist, _, _ = select.select(list(fd_map.keys()), [], [], min(rem, 0.5))
            for fd in rlist:
                _, buf = fd_map[fd]
                chunk = os.read(fd, 16384)
                if not chunk:
                    del fd_map[fd]
                    continue
                if len(buf) + len(chunk) > max_bytes:
                    buf.extend(chunk[: max(0, max_bytes - len(buf))])
                    overflowed = True
                    proc.kill()
                    fd_map.clear()
                    break
                buf.extend(chunk)
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
    finally:
        proc.stdout.close()
        proc.stderr.close()

    out = out_buf.decode("utf-8", errors="replace")
    err = err_buf.decode("utf-8", errors="replace")
    if timed_out:
        return 124, out, (err + "\ntimeout").strip()
    if overflowed:
        return 137, out + "\n... [output cap exceeded, ssh terminated]", err
    return proc.returncode, out, err


class Proxmox(http.client.HTTPSConnection):
    def connect(self):
        http.client.HTTPConnection.connect(self)
        self.sock = tls.wrap_socket(self.sock, server_hostname=PVE_SERVER_HOSTNAME)


def pve_request(method: str, path: str, token_file: str = "token", token_id: str = PVE_TOKEN_ID,
                form_data: dict[str, str] | None = None):
    cred = CREDS / token_file
    if not cred.is_file():
        raise RuntimeError(f"Proxmox credential '{token_file}' is not configured")
    token = cred.read_text().strip()
    if not token:
        raise ValueError(f"Proxmox credential '{token_file}' is empty")
    body = urllib.parse.urlencode(form_data).encode("utf-8") if form_data else None
    req_headers = {"Authorization": f"PVEAPIToken={token_id}={token}"}
    if body is not None:
        req_headers["Content-Type"] = "application/x-www-form-urlencoded"
    conn = Proxmox(PVE_HOST, PVE_PORT, timeout=15, context=tls)
    try:
        conn.request(method, "/api2/json/" + path, body=body, headers=req_headers)
        response = conn.getresponse()
        raw = response.read(4_000_000)
        if response.status != 200:
            raise RuntimeError(f"Proxmox HTTP {response.status}")
        return json.loads(raw)["data"]
    finally:
        conn.close()


def fetch(path: str):
    return pve_request("GET", path)


def validate_vmid(vmid: int) -> None:
    if isinstance(vmid, bool) or not isinstance(vmid, int) or not (100 <= vmid <= 999999):
        raise ValueError("Invalid vmid")


def load_targets() -> dict:
    path = CONFIG / "targets.json"
    if not path.is_file():
        return {"version": 1, "keep_snapshots": 5, "containers": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def require_target(vmid: int, allowed_access: tuple[str, ...]) -> tuple[dict, dict]:
    validate_vmid(vmid)
    targets = load_targets()
    entry = targets.get("containers", {}).get(str(vmid))
    if not isinstance(entry, dict) or entry.get("access", "none") not in allowed_access:
        audit("denied:target", vmid, False, {"required": list(allowed_access)})
        raise PermissionError(f"CT {vmid}: not enrolled or access denied in targets.json")
    host = str(entry.get("host", "")).strip()
    if not HOST_RE.fullmatch(host):
        raise ValueError(f"CT {vmid}: invalid target host '{host}'")
    return targets, entry


def ssh_base_args(key_cred: str, user: str, host: str) -> list[str]:
    key_path = CREDS / key_cred
    known_hosts = CONFIG / "ct_known_hosts"
    if not key_path.is_file():
        raise RuntimeError(f"SSH credential '{key_cred}' not configured on MCP gateway")
    if not known_hosts.is_file():
        raise RuntimeError(f"Pinned target host keys file missing: {known_hosts}")
    return [
        "/usr/bin/ssh",
        "-F", "/dev/null",
        "-o", "AddressFamily=inet",
        "-o", "BatchMode=yes",
        "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={known_hosts}",
        "-o", "ConnectTimeout=5",
        "-o", "ServerAliveInterval=10",
        "-o", "ServerAliveCountMax=2",
        "-i", str(key_path),
        f"{user}@{host}",
    ]


def resolve_lxc_node(vmid: int) -> str:
    match = next((g for g in fetch("cluster/resources?type=vm") if g.get("vmid") == vmid), None)
    if not match or match.get("type") != "lxc":
        raise ValueError(f"Guest {vmid} is not an LXC")
    node = match.get("node", "")
    if not NODE_RE.fullmatch(node):
        raise ValueError("Invalid node name")
    return node


def create_api_snapshot(vmid: int, label: str, keep: int) -> str:
    """Optional host-free Proxmox API snapshot (requires dedicated snap_token scoped to /vms/<vmid>)."""
    node = resolve_lxc_node(vmid)
    now = datetime.datetime.now(datetime.timezone.utc)
    existing = pve_request("GET", f"nodes/{node}/lxc/{vmid}/snapshot", token_file="snap_token", token_id=PVE_SNAP_TOKEN_ID)
    ai_snaps = []
    for s in existing:
        name = s.get("name", "")
        m = AI_SNAP_RE.fullmatch(name)
        if m:
            try:
                ts = datetime.datetime.strptime(m.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=datetime.timezone.utc)
                ai_snaps.append((name, ts))
            except ValueError:
                pass
    recent_24h = [n for n, ts in ai_snaps if (now - ts).total_seconds() < MIN_SNAPSHOT_AGE_SECONDS]
    if len(recent_24h) >= MAX_SNAPSHOTS_PER_24H:
        raise RuntimeError(f"Snapshot rate limit ({MAX_SNAPSHOTS_PER_24H}/24h) reached for CT {vmid}")

    safe_label = re.sub(r"[^a-z0-9_-]", "", label.lower())[:20] or "op"
    snap_name = f"ai-{now.strftime('%Y%m%d-%H%M%S')}-{safe_label}"
    upid = pve_request(
        "POST",
        f"nodes/{node}/lxc/{vmid}/snapshot",
        token_file="snap_token",
        token_id=PVE_SNAP_TOKEN_ID,
        form_data={"snapname": snap_name, "description": f"Auto pre-change snapshot ({safe_label})"},
    )
    # Poll UPID until stopped & OK (fail-closed)
    deadline = time.monotonic() + 60
    encoded_upid = urllib.parse.quote(str(upid), safe="")
    while time.monotonic() < deadline:
        st = pve_request("GET", f"nodes/{node}/tasks/{encoded_upid}/status",
                         token_file="snap_token", token_id=PVE_SNAP_TOKEN_ID)
        if st.get("status") == "stopped":
            if st.get("exitstatus") != "OK":
                raise RuntimeError(f"Pre-change snapshot failed (fail-closed): {st.get('exitstatus')}")
            break
        time.sleep(1)
    else:
        raise RuntimeError("Pre-change snapshot timed out (fail-closed)")

    # Age-safe pruning (>24h AND >keep)
    ai_snaps.append((snap_name, now))
    ai_snaps.sort(key=lambda pair: pair[0])
    if len(ai_snaps) > keep:
        for old_name, old_ts in ai_snaps[:-keep]:
            if (now - old_ts).total_seconds() >= MIN_SNAPSHOT_AGE_SECONDS:
                try:
                    pve_request("DELETE", f"nodes/{node}/lxc/{vmid}/snapshot/{old_name}",
                                token_file="snap_token", token_id=PVE_SNAP_TOKEN_ID)
                except RuntimeError:
                    pass
    return snap_name


def call_ct_broker(vmid: int, host: str, payload: dict[str, Any], timeout: int = 90) -> dict[str, Any]:
    raw_in = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    args = ssh_base_args("broker_key", "ai-broker", host)
    rc, out, err = run_bounded(args, timeout=timeout, input_bytes=raw_in)
    if rc != 0:
        raise RuntimeError(f"Broker SSH failed (rc={rc}): {sanitize_text(err, 300)}")
    if not out.strip():
        raise RuntimeError("Empty response from ct-ops-broker")
    data = json.loads(out.strip())
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected broker payload")
    if "error" in data:
        raise RuntimeError(f"{data['error']}: {data.get('detail') or data['error']}")
    return data


mcp = FastMCP("Proxmox", stateless_http=True, json_response=True,
              transport_security=TransportSecuritySettings(
                  enable_dns_rebinding_protection=True,
                  allowed_hosts=MCP_ALLOWED_HOSTS))


def pick(row: dict, fields) -> dict:
    return {k: row[k] for k in fields if k in row}


def select_api(path: str, fields: str) -> list[dict]:
    keys = fields.split()
    return [pick(row, keys) for row in fetch(path)]


def online_nodes() -> list[str]:
    nodes = []
    for row in fetch("nodes"):
        name = row.get("node", "")
        if row.get("status") == "online" and NODE_RE.fullmatch(name):
            nodes.append(name)
    return nodes


def normalize_task_status(status):
    if status in (None, "OK"):
        return status
    return "warning_or_error"


# ==================== Read-Only Proxmox API Tools (0 host scripts) ====================

@mcp.tool()
def list_guests() -> list[dict]:
    """List VMs and LXCs with status and resource usage. Sizes in bytes, uptime in seconds."""
    return select_api("cluster/resources?type=vm", "vmid name node type status cpu maxcpu mem maxmem disk maxdisk uptime")


@mcp.tool()
def list_nodes() -> list[dict]:
    """List node status, CPU fraction, memory and disk usage in bytes."""
    return select_api("nodes", "node status cpu maxcpu mem maxmem disk maxdisk uptime")


@mcp.tool()
def list_storage() -> list[dict]:
    """List storage capacity and usage in bytes by node."""
    return select_api("cluster/resources?type=storage", "storage node status disk maxdisk shared")


@mcp.tool()
def recent_tasks() -> list[dict]:
    """Return up to 30 recent visible tasks without raw logs or user names."""
    tasks = select_api("cluster/tasks", "node type starttime endtime status")
    for task in tasks:
        task["status"] = normalize_task_status(task.get("status"))
    return sorted(tasks, key=lambda task: task.get("starttime", 0), reverse=True)[:30]


@mcp.tool()
def get_node_health() -> dict[str, Any]:
    """Return Proxmox VE version, kernel, load average, CPU model, memory, swap, and rootfs usage per online node."""
    ver = pick(fetch("version"), ("version", "release", "repoid"))
    nodes = []
    for node in online_nodes():
        st = fetch(f"nodes/{node}/status")
        cpuinfo = st.get("cpuinfo") or {}
        kernel = (st.get("current-kernel") or {}).get("release") or st.get("kversion")
        nodes.append({
            "node": node,
            "pveversion": st.get("pveversion"),
            "kernel": kernel,
            "uptime": st.get("uptime"),
            "cpu": st.get("cpu"),
            "io_wait": st.get("wait"),
            "loadavg": st.get("loadavg"),
            "cpu_model": cpuinfo.get("model"),
            "cpus": cpuinfo.get("cpus"),
            "cores": cpuinfo.get("cores"),
            "memory": pick(st.get("memory") or {}, ("total", "used", "free", "available")),
            "swap": pick(st.get("swap") or {}, ("total", "used", "free")),
            "rootfs": pick(st.get("rootfs") or {}, ("total", "used", "free", "avail")),
            "boot_mode": (st.get("boot-info") or {}).get("mode"),
        })
    return {"cluster_version": ver, "nodes": nodes}


@mcp.tool()
def get_host_services() -> list[dict]:
    """List Proxmox host services and their systemd/active states per online node."""
    keys = ("service", "name", "state", "active-state", "unit-state", "desc")
    rows = []
    for node in online_nodes():
        for svc in fetch(f"nodes/{node}/services"):
            item = {"node": node}
            item.update(pick(svc, keys))
            rows.append(item)
    return rows


@mcp.tool()
def get_disk_health() -> dict[str, Any]:
    """Return physical disk SMART health/wearout and ZFS pool health per online node."""
    disk_keys = ("devpath", "type", "model", "size", "health", "wearout", "used", "gpt", "rpm")
    zfs_keys = ("name", "health", "size", "alloc", "free", "frag", "dedup")
    disks, zfs_pools = [], []
    for node in online_nodes():
        for disk in fetch(f"nodes/{node}/disks/list"):
            item = {"node": node}
            item.update(pick(disk, disk_keys))
            disks.append(item)
        try:
            for pool in fetch(f"nodes/{node}/disks/zfs"):
                item = {"node": node}
                item.update(pick(pool, zfs_keys))
                zfs_pools.append(item)
        except RuntimeError:
            pass
    return {"disks": disks, "zfs_pools": zfs_pools}


@mcp.tool()
def get_backup_status() -> dict[str, Any]:
    """Return scheduled backup jobs, guests not covered by backups, and up to 30 recent vzdump runs."""
    job_keys = ("id", "enabled", "schedule", "storage", "mode", "all", "vmid", "exclude", "next-run", "notification-mode")
    jobs = [pick(j, job_keys) for j in fetch("cluster/backup")]
    not_backed_up = select_api("cluster/backup-info/not-backed-up", "vmid name type")
    backups = []
    for node in online_nodes():
        for task in fetch(f"nodes/{node}/tasks?limit=30&typefilter=vzdump"):
            item = pick(task, ("node", "id", "starttime", "endtime", "status"))
            item["status"] = normalize_task_status(item.get("status"))
            backups.append(item)
    backups.sort(key=lambda t: t.get("starttime", 0), reverse=True)
    return {"jobs": jobs, "not_backed_up": not_backed_up, "recent_backups": backups[:30]}


@mcp.tool()
def get_network_status() -> list[dict]:
    """List host network interfaces and bridges per online node."""
    keys = ("iface", "type", "active", "exists", "method", "method6", "address", "cidr",
            "gateway", "bridge_ports", "bridge_vlan_aware", "autostart", "families")
    rows = []
    for node in online_nodes():
        for iface in fetch(f"nodes/{node}/network"):
            item = {"node": node}
            item.update(pick(iface, keys))
            rows.append(item)
    return rows


@mcp.tool()
def get_guest_details(vmid: int) -> dict[str, Any]:
    """Return filtered config (without free-text notes), live metrics, and snapshots for a single VM or LXC by vmid."""
    validate_vmid(vmid)
    match = next((g for g in fetch("cluster/resources?type=vm") if g.get("vmid") == vmid), None)
    if not match:
        raise ValueError(f"Guest {vmid} not found")
    node = match.get("node", "")
    gtype = match.get("type", "")
    if not NODE_RE.fullmatch(node) or gtype not in ("lxc", "qemu"):
        raise ValueError("Unsupported guest target")
    status_keys = ("status", "cpu", "cpus", "mem", "maxmem", "swap", "maxswap",
                   "disk", "maxdisk", "diskread", "diskwrite", "netin", "netout", "uptime")
    status = pick(fetch(f"nodes/{node}/{gtype}/{vmid}/status/current"), status_keys)
    config = pick(fetch(f"nodes/{node}/{gtype}/{vmid}/config"), GUEST_CONFIG_KEYS)
    snaps = [
        pick(s, ("name", "snaptime", "parent", "vmstate", "running"))
        for s in fetch(f"nodes/{node}/{gtype}/{vmid}/snapshot")
        if s.get("name") != "current"
    ]
    return {"vmid": vmid, "node": node, "type": gtype, "status": status, "config": config, "snapshots": snaps}


@mcp.tool()
def list_enrolled_containers() -> list[dict]:
    """List LXCs enrolled in targets.json with access level, protected paths, compose projects, last pve-mcp check and last audit event (no keys or secrets)."""
    status = {}
    try:
        status = json.loads((STATE_DIR / "status.json").read_text(encoding="utf-8")).get("containers", {})
    except (OSError, ValueError):
        pass
    last_audit: dict[str, dict] = {}
    try:
        with AUDIT_LOG.open("rb") as fh:
            fh.seek(max(0, AUDIT_LOG.stat().st_size - 2_000_000))
            for line in fh.read().decode("utf-8", errors="replace").splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("vmid") is not None:
                    last_audit[str(e["vmid"])] = pick(e, ("ts", "verb", "ok"))
    except OSError:
        pass
    rows = []
    for vmid, entry in sorted(load_targets().get("containers", {}).items(), key=lambda kv: int(kv[0])):
        if not isinstance(entry, dict):
            continue
        row = {"vmid": int(vmid)}
        row.update(pick(entry, ("name", "host", "access", "deny_logs", "snapshot_before_change", "protect_paths")))
        row["compose_projects"] = sorted((entry.get("compose") or {}).keys())
        check = status.get(vmid)
        row["last_check"] = pick(check, ("ts", "tcp22", "ssh", "broker", "ok")) if isinstance(check, dict) else None
        row["last_audit"] = last_audit.get(vmid)
        rows.append(row)
    return rows


# ==================== Direct CT SSH Tools (host-free!) ====================

@mcp.tool()
def run_in_container(vmid: int, command: str) -> dict[str, Any]:
    """Run a shell command inside an enrolled LXC via direct SSH as unprivileged 'ai-ops' (no sudo/docker, protected folders blocked by ACL, 60s timeout)."""
    if not isinstance(command, str) or not command.strip() or len(command) > 2000 or "\x00" in command:
        raise ValueError("Invalid command")
    _, entry = require_target(vmid, ("unprivileged", "ops"))
    lock = get_vmid_lock(vmid)
    if not lock.acquire(blocking=False):
        raise RuntimeError(f"CT {vmid} already has an active command running")
    try:
        args = ssh_base_args("ai_ops_key", "ai-ops", entry["host"]) + [command]
        rc, out, err = run_bounded(args, timeout=75)
        audit("exec", vmid, rc == 0, {"cmd_preview": sanitize_text(command, 120), "rc": rc})
        return {
            "vmid": vmid,
            "user": "ai-ops",
            "exit_code": rc,
            "stdout": sanitize_text(out),
            "stderr": sanitize_text(err, 8192),
        }
    finally:
        lock.release()


@mcp.tool()
def restart_service(vmid: int, service: str) -> dict[str, Any]:
    """Restart a non-critical .service unit inside an 'ops'-enrolled LXC via ct-ops-broker (ssh/networking/targets blocked)."""
    _, entry = require_target(vmid, ("ops",))
    with get_vmid_lock(vmid):
        res = call_ct_broker(vmid, entry["host"], {"verb": "restart", "service": service}, timeout=45)
        audit("restart", vmid, res.get("exit_code") == 0, {"service": res.get("service")})
        return res


@mcp.tool()
def update_container(vmid: int) -> dict[str, Any]:
    """Run apt-get update & upgrade inside an 'ops'-enrolled LXC via ct-ops-broker. Takes an API snapshot first if snapshot_before_change=true."""
    targets, entry = require_target(vmid, ("ops",))
    with get_vmid_lock(vmid):
        snap = None
        if entry.get("snapshot_before_change", False):
            snap = create_api_snapshot(vmid, "update", int(targets.get("keep_snapshots", 5)))
        res = call_ct_broker(vmid, entry["host"], {"verb": "update"}, timeout=330)
        res["snapshot"] = snap
        audit("update", vmid, res.get("exit_code") == 0, {"snapshot": snap, "rc": res.get("exit_code")})
        return res


@mcp.tool()
def compose_action(vmid: int, project: str, action: str, service: str = "") -> dict[str, Any]:
    """Run ps|logs|pull|up|restart for a registered Docker Compose project inside an 'ops'-enrolled LXC via ct-ops-broker."""
    targets, entry = require_target(vmid, ("ops",))
    with get_vmid_lock(vmid):
        snap = None
        if action in ("pull", "up") and entry.get("snapshot_before_change", False):
            snap = create_api_snapshot(vmid, f"compose-{project}-{action}", int(targets.get("keep_snapshots", 5)))
        res = call_ct_broker(
            vmid, entry["host"],
            {"verb": "compose", "project": project, "action": action, "service": service},
            timeout=240 if action in ("pull", "up") else 45,
        )
        res["snapshot"] = snap
        audit(f"compose-{action}", vmid, res.get("exit_code") == 0, {"project": project, "snapshot": snap})
        return res


@mcp.tool()
def check_container_policy(vmid: int) -> dict[str, Any]:
    """Verify ACLs, parent directories, ai-ops groups, and compose permissions inside an 'ops'-enrolled LXC."""
    _, entry = require_target(vmid, ("ops",))
    with get_vmid_lock(vmid):
        return call_ct_broker(vmid, entry["host"], {"verb": "check"}, timeout=30)


app = mcp.streamable_http_app()


async def secured(scope, receive, send):
    if scope["type"] == "http":
        client_ip = scope["client"][0]
        if MCP_ALLOWED_CLIENTS is not None and client_ip not in MCP_ALLOWED_CLIENTS:
            return await Response(status_code=403)(scope, receive, send)
        headers = dict(scope["headers"])
        if not secrets.compare_digest(headers.get(b"authorization", b""), auth):
            return await Response(status_code=401)(scope, receive, send)
    await app(scope, receive, send)


if __name__ == "__main__":
    uvicorn.run(secured, host=MCP_BIND_HOST, port=MCP_PORT, proxy_headers=False,
                access_log=False, ssl_keyfile=str(CREDS / "key"),
                ssl_certfile=str(CONFIG / "server.crt"))
