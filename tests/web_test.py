#!/usr/bin/env python3
"""Website and approvals end to end: the real web.py over HTTPS, the real server.py tools and the real signature check
of ct-ops-broker. Only SSH into a container is replaced, and Proxmox by a small HTTPS server with the same paths.

    pip install 'mcp>=1,<2' uvicorn && python3 tests/web_test.py
    python3 tests/web_test.py --serve    # keep the website running with example data, password: test-password
"""
import asyncio
import base64
import hashlib
import http.client
import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "test-password"
TMP = Path(tempfile.mkdtemp(prefix="web-test-"))
(CONFIG := TMP / "config").mkdir()
(CREDS := TMP / "creds").mkdir()
(STATE := TMP / "state").mkdir()


def load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import connect  # noqa: E402  (needs the path above)
import guests  # noqa: E402

cli, broker = load("pve_mcp", ROOT / "pve-mcp"), load("broker", ROOT / "ct-ops-broker")
PORT = free_port()
cli.CONFIG_DIR = CREDS  # container keys
guests.HOST = guests.SERVER_NAME = "127.0.0.1"
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc", "-days", "2",
                "-subj", "/CN=test", "-addext", "subjectAltName=IP:127.0.0.1", "-keyout", CREDS / "key", "-out", CONFIG / "server.crt"],
               check=True, capture_output=True)
(CONFIG / "mcp-ca.crt").write_bytes((CONFIG / "server.crt").read_bytes())
(CONFIG / "pve.pem").write_bytes((CONFIG / "server.crt").read_bytes())
(CREDS / "bearer").write_text("b" * 64)
(CREDS / "approval_key").write_text("5e" * 32 + "\n")
(CREDS / "web_password").write_text(cli.hash_password(PASSWORD))
CONTAINERS = {
    "105": {"name": "immich", "host": "198.51.100.5", "access": "ops", "app_update": True,
            "protect_paths": ["/opt/immich", "/var/lib/postgresql"], "open_paths": []},
    "110": {"name": "web", "host": "198.51.100.10", "access": "unprivileged", "deny_logs": True, "protect_paths": ["/home/max"]},
    "121": {"name": "nas-tools", "host": "198.51.100.21", "access": "ops", "shell": False, "compose": {"app": "/opt/app"}},
}
(CONFIG / "targets.json").write_text(json.dumps({"containers": CONTAINERS}))


class FakeProxmox(http.server.BaseHTTPRequestHandler):
    """Containers and VMs with a state that the website can change."""
    token = "ai-control@pve!gw=" + "0" * 8 + "-0000-0000-0000-" + "0" * 12
    guests = {105: {"type": "lxc", "name": "immich", "status": "running", "config": {"memory": 4096, "cores": 2, "digest": "d1"}},
              110: {"type": "lxc", "name": "web", "status": "running", "config": {"memory": 512, "digest": "d1"}},
              121: {"type": "lxc", "name": "nas-tools", "status": "running", "config": {"memory": 512}, "no_snapshots": True},
              199: {"type": "lxc", "name": "proxmox-mcp", "status": "running", "config": {}},
              300: {"type": "qemu", "name": "homeassistant", "status": "stopped", "config": {"memory": "2048", "cores": 1, "digest": "d1"}},
              101: {"type": "qemu", "name": "on-another-node", "status": "unknown", "node": "offline", "config": {}},
              900: {"type": "qemu", "name": "template", "status": "stopped", "template": 1, "config": {}}}
    nodes = [{"node": "pve", "status": "online"}, {"node": "offline", "status": "offline"}]
    storages = {
        "pve": [
            {"storage": "backups", "content": "backup,vztmpl", "active": 1, "avail": 50 * 1024 ** 3},
            {"storage": "local-lvm", "content": "rootdir", "active": 1, "avail": 50 * 1024 ** 3},
            {"storage": "vm-store", "content": "images", "active": 1, "avail": 80 * 1024 ** 3},
            {"storage": "not-allowed", "content": "backup,rootdir,vztmpl,images", "active": 1, "avail": 100 * 1024 ** 3},
        ],
    }
    backups_for = {"105": [100, 300, 200]}
    writes: list[tuple] = []
    snapshots: dict[int, list] = {105: [], 121: []}
    fail_task = ""
    create = False
    broken_copy = False
    extras = False  # rights that the admin adds later

    def answer(self, data, status: int = 200, reason: str = "") -> None:
        raw = json.dumps(data).encode()
        self.send_response(status, reason or None)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self) -> None:
        body = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
        params, path = {k: v[0] if len(v) == 1 else v for k, v in body.items()}, urllib.parse.unquote(self.path.removeprefix("/api2/json/"))
        if self.headers["Authorization"] != f"PVEAPIToken={self.token}":
            return self.answer({"data": None}, 401)
        if "/offline/" in path:
            return self.answer({"data": None}, 595, "No route to host")
        if path == "nodes":
            return self.answer({"data": self.nodes})
        if path == "cluster/resources?type=vm":
            return self.answer({"data": [{"vmid": v, "node": g.get("node", "pve"), **{k: x for k, x in g.items() if k not in ("config", "node", "no_snapshots")}} for v, g in self.guests.items()]})
        if path == "access/permissions":
            more = {"VM.Backup": 1, "VM.Config.Disk": 1, "VM.GuestAgent.Unrestricted": 1, "VM.Config.Options": 1} if self.extras else {}
            pool = {"/pool/ai": {"VM.Allocate": 1}, "/sdn/zones/localnetwork/vmbr0": {"SDN.Use": 1}} if self.create else {}
            return self.answer({"data": {**pool, "/vms": {"VM.Audit": 1, **more}, **({"/storage/backups": {"Datastore.AllocateSpace": 1}, "/storage/local-lvm": {"Datastore.AllocateSpace": 1}, "/storage/vm-store": {"Datastore.AllocateSpace": 1}, "/storage/broken-tpl": {"Datastore.AllocateSpace": 1}} if self.extras else {})}})
        parts = path.split("/")
        if path == "cluster/nextid":
            return self.answer({"data": "131"})
        if parts[0] == "nodes" and len(parts) == 3 and parts[2].startswith("storage?"):
            rows = self.storages.get(parts[1], [])
            q = urllib.parse.parse_qs(parts[2].partition("?")[2])
            if want := q.get("content", [""])[0]:
                rows = [r for r in rows if want in str(r.get("content") or "").split(",")]
            return self.answer({"data": rows})
        if path == "nodes/pve/storage/broken-tpl/content?content=vztmpl":
            return self.answer({"data": None}, 500, "Storage offline")
        if path == "nodes/pve/storage/backups/content?content=vztmpl":
            return self.answer({"data": [{"volid": "backups:vztmpl/debian-13.tar.zst"}]})
        if path == "nodes/pve/storage/backups/content?content=backup":
            return self.answer({"data": [{"volid": "backups:backup/a", "vmid": 105, "ctime": 100}, {"volid": "backups:backup/b", "vmid": 105, "ctime": 300, "size": 2 * 1024 ** 3}]})
        if parts[2] == "storage" and "content=backup&vmid=" in path:
            taken = self.backups_for.get(path.rpartition("=")[2], [])
            return self.answer({"data": [{"volid": f"backups:backup/x-{c}.tar.zst", "ctime": c} for c in taken]})
        if path == "nodes/pve/lxc" and "restore" in params:
            FakeProxmox.writes.append((self.command, path, params))
            if not self.fail_task:
                self.guests[int(params["vmid"])] = {"type": "lxc", "name": "copy", "status": "stopped", "config": {"net0": "name=eth0,bridge=vmbr0,ip=dhcp"}, "broken": self.broken_copy}
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if path == "nodes/pve/qemu" and "archive" in params:
            FakeProxmox.writes.append((self.command, path, params))
            if not self.fail_task:
                self.guests[int(params["vmid"])] = {"type": "qemu", "name": "copy", "status": "stopped", "config": {"net0": "virtio=AA:BB:CC:DD:EE:FF,bridge=vmbr0"}, "broken": self.broken_copy}
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if path == "nodes/pve/lxc":
            FakeProxmox.writes.append((self.command, path, params))
            self.guests[int(params["vmid"])] = {"type": "lxc", "name": params["hostname"], "status": "running", "config": {}}
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if parts[2] == "storage":
            return self.answer({"data": {"avail": 50 * 1024 ** 3}})
        if parts[2] == "vzdump":
            FakeProxmox.writes.append((self.command, path, params))
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if parts[2] == "tasks":
            return self.answer({"data": {"status": "stopped", "exitstatus": self.fail_task or "OK"}})
        if self.command == "DELETE" and parts[3].endswith("?purge=1"):
            FakeProxmox.writes.append((self.command, path, params))
            del self.guests[int(parts[3].partition("?")[0])]
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        guest = self.guests[int(parts[3])]
        assert parts[2] == guest["type"], path
        if len(parts) == 4 or parts[3].endswith("?purge=1"):
            raise AssertionError(path)
        if self.command == "GET" and path.endswith("status/current"):
            return self.answer({"data": {"status": guest["status"]}})
        if self.command == "GET" and parts[4].startswith("feature"):
            return self.answer({"data": {"hasFeature": 0 if guest.get("no_snapshots") else 1}})
        if parts[4] == "agent":
            if guest.get("no_agent"):
                return self.answer({"data": None}, 500, "QEMU guest agent is not running")
            FakeProxmox.writes += [(self.command, path, params)] if parts[5] == "exec" else []
            return self.answer({"data": {"ping": {}, "exec": {"pid": 7}, "exec-status?pid=7": {"exited": 1, "exitcode": 0, "out-data": "up 3 days, password=hunter2"},
                                         "get-osinfo": {"result": {"id": "debian", "pretty-name": "Debian 13"}},
                                         "get-fsinfo": {"result": [{"mountpoint": "/", "type": "ext4", "used-bytes": 2 ** 30, "total-bytes": 2 ** 33}]},
                                         "network-get-interfaces": {"result": [{"name": "eth0", "ip-addresses": [{"ip-address": "192.0.2.30"}]}]}}[parts[5]]})
        if parts[4] == "resize":
            FakeProxmox.writes.append((self.command, path, params))
            guest["config"][params["disk"]] = guest["config"][params["disk"]].replace("size=8G", "size=12G")
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if parts[4] == "snapshot" and parts[-1] == "rollback":
            FakeProxmox.writes.append((self.command, path, params))
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if parts[4] == "snapshot":
            snaps = self.snapshots.setdefault(int(parts[3]), [])
            if self.command == "GET":
                return self.answer({"data": [*snaps, {"name": "current"}]})
            FakeProxmox.writes.append((self.command, path, params))
            if self.command == "DELETE" and self.fail_task:
                pass
            elif self.command == "DELETE":
                snaps[:] = [s for s in snaps if s["name"] != parts[5]]
            elif not self.fail_task:
                snaps.append({"name": params["snapname"], "snaptime": time.time()})
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if self.command == "GET":
            return self.answer({"data": guest["config"] if parts[4] == "config" else [{"key": "memory", "value": 2048, "pending": 4096}]})
        FakeProxmox.writes.append((self.command, path, params))
        if parts[4] == "config":
            if "digest" in params and params.pop("digest") != guest["config"]["digest"]:
                return self.answer({"data": None}, 500, "detected modified configuration - file changed by other user? Try again.")
            guest["config"].update(params)
            return self.answer({"data": None})
        if not self.fail_task:
            guest["status"] = "running" if parts[5] in ("start", "reboot") and not guest.get("broken") else "stopped"
        self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})

    do_GET = do_POST = do_PUT = do_DELETE = handle_request

    def log_message(self, *_args) -> None:
        pass


(CREDS / "guest_token").write_text(FakeProxmox.token + "\n")
MACS = sorted(guests.own_macs())
if MACS:
    FakeProxmox.guests[199]["config"]["net0"] = f"name=eth0,hwaddr={MACS[0].upper()},bridge=vmbr0"
PUSHED: list[dict] = []


class FakeNtfy(http.server.BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        (HOOKED if self.path == "/hook" else PUSHED).append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args) -> None:
        pass


ntfy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeNtfy)
threading.Thread(target=ntfy.serve_forever, daemon=True).start()
proxmox = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeProxmox)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(CONFIG / "server.crt", CREDS / "key")
proxmox.socket = tls.wrap_socket(proxmox.socket, server_side=True)
threading.Thread(target=proxmox.serve_forever, daemon=True).start()
guests.PORT = proxmox.server_port
HOOKED: list[dict] = []
ENV = {**os.environ, "MCP_PROBLEM_HOOK": f"http://127.0.0.1:{ntfy.server_port}/hook", "MCP_NTFY_SERVER": f"http://127.0.0.1:{ntfy.server_port}", "PVE_HOST": "127.0.0.1", "PVE_PORT": str(proxmox.server_port), "PVE_SERVER_HOSTNAME": "127.0.0.1", "PVE_AGENT_CONFIG_DIR": str(CONFIG), "CREDENTIALS_DIRECTORY": str(CREDS), "STATE_DIRECTORY": str(STATE),
       "MCP_WEB_SOCKET": str(TMP / "sock"), "MCP_WEB_PORT": str(PORT), "MCP_HOST_IP": "127.0.0.1", "MCP_BIND_HOST": "127.0.0.1",
       "PYTHONDONTWRITEBYTECODE": "1"}
web = subprocess.Popen([sys.executable, str(ROOT / "web.py")], env=ENV)
os.environ.update(ENV)
server = load("server", ROOT / "server.py")
server.WEB_STATE, server.JOB_WAIT_SECONDS = STATE, 1
server.get_cluster_host_ips = lambda: {"192.0.2.10"}

ran: list[tuple[int, dict]] = []
jobs: dict[str, dict] = {}


def check(vmid: int, action: dict, request_id: str, approval) -> None:
    broker.APPROVAL_KEY = TMP / f"key-{vmid}"
    broker.APPROVAL_KEY.write_text(cli.container_key(vmid))
    broker.check_approval(action, request_id, approval)


def fake_container(vmid: int, _host: str, payload: dict, timeout: int = 0, request_id: str | None = None) -> dict:
    """The container side: checks the approval with the real code of the broker, then pretends to do the work."""
    del timeout
    verb = payload["verb"]
    if verb == "start":
        job = payload["job"]
        check(vmid, job, request_id, payload.get("approval"))
        ran.append((vmid, job))
        jobs[request_id] = {"verb": job["verb"], "polls": 0}
        return {"job_id": request_id, "state": "running", "request_id": request_id}
    if verb == "plan-service":
        if payload["service"] == "ssh":
            raise RuntimeError("policy_denied: Service 'ssh.service' is protected")
        return {"service": payload["service"]}
    if verb == "plan-file-edit":
        if payload["old"] == "typo":
            raise RuntimeError("invalid_argument: old_text does not occur in the file")
        return {"ok": True, "checked": True}
    if verb == "job":
        job = jobs[payload["job_id"]]
        job["polls"] += 1
        done = job["polls"] > 1
        return {"job_id": payload["job_id"], "verb": job["verb"], "request_id": request_id, "state": "finished" if done else "running",
                **({"result": {"exit_code": 0, "stdout": "all good", "changed": {"immich": ["2.1.0", "2.2.0"]}}} if done else {})}
    action = {k: v for k, v in payload.items() if k != "approval"}
    if broker.changes_something(action):
        check(vmid, action, request_id, payload.get("approval"))
    ran.append((vmid, action))
    return {"exit_code": 0, "healthy": True, "service": payload.get("service"), "request_id": request_id}


server.call_ct_broker = fake_container


class Browser:
    def __init__(self):
        self.cookie = ""

    def call(self, path: str, body=None, method="", **headers) -> tuple[int, dict, dict]:
        conn = http.client.HTTPSConnection("127.0.0.1", PORT, timeout=20, context=ssl.create_default_context(cafile=str(CONFIG / "server.crt")))
        head = {"Host": f"127.0.0.1:{PORT}", "Origin": f"https://127.0.0.1:{PORT}", "Content-Type": "application/json", "Cookie": self.cookie}
        head |= {k.replace("_", "-"): v for k, v in headers.items()}
        conn.request(method or ("GET" if body is None else "POST"), path, None if body is None else json.dumps(body), head)
        res = conn.getresponse()
        raw = res.read()
        if "set-cookie" in res.headers:
            self.cookie = res.headers["set-cookie"].split(";")[0]
        return res.status, json.loads(raw) if raw[:1] == b"{" else {}, dict(res.headers)

    def post(self, path: str, **body) -> tuple[int, str | None]:
        status, data, _ = self.call(path, body)
        return status, data.get("error")


def wait_for(probe, what: str, timeout: float = 15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if result := probe():
                return result
        except OSError:
            pass
        time.sleep(0.1)
    raise AssertionError(f"Timeout: {what}")


def denied(fn, *args, **kw) -> str:
    try:
        res = fn(*args, **kw)
    except (PermissionError, ValueError, RuntimeError) as exc:
        return str(exc)
    raise AssertionError(f"not refused: {res}")


def test_access(b: Browser) -> None:
    status, _, headers = b.call("/")
    assert status == 200 and "script-src 'self'" in headers["content-security-policy"] and "unsafe" not in headers["content-security-policy"]
    assert b.call("/api/state")[0] == 401 and b.post("/api/freeze", on=True) == (401, "login")
    assert b.call("/", Host="evil.example")[0] == 421, "DNS rebinding"
    assert b.call("/api/login", {"password": PASSWORD}, Origin="https://evil.example")[0] == 403
    assert b.call("/api/login", {"password": PASSWORD}, Content_Type="text/plain")[0] == 403
    assert b.post("/api/login", password="x") == (403, "password_wrong") and b.post("/api/login") == (403, "password_wrong")
    assert b.call("/api/login", [1])[0] == 400
    assert b.call("/../web.py")[0] == 404 and b.call("/web.py")[0] == 404
    status, _, headers = b.call("/api/login", {"password": PASSWORD})
    cookie = headers["set-cookie"].lower()
    assert status == 200 and all(x in cookie for x in ("httponly", "secure", "samesite=strict", "__host-")), cookie
    assert b.call("/api/state")[0] == 200
    assert (STATE / "web.sqlite").stat().st_mode & 0o077 == 0


def test_automatic(b: Browser) -> None:
    res = server.restart_service(105, "nginx")
    assert res["healthy"] and ran[-1] == (105, {"verb": "restart", "service": "nginx"}), ran
    res = server.update_container(105)
    assert res["state"] == "running" and ran[-1][1] == {"verb": "update"}
    wait_for(lambda: server.job_status(105, res["job_id"])["state"] == "finished", "job end is reported without the AI asking")
    recent = b.call("/api/state")[1]["recent"]
    assert [r["state"] for r in recent] == ["done", "done"] and all(r["auto"] for r in recent), recent
    # The page loads long output only when somebody opens it
    assert recent[0]["has_output"] and "stdout" not in recent[0]["result"], recent[0]
    assert b.call(f"/api/requests/{recent[0]['id']}")[1]["result"]["stdout"] == "all good"


def test_approval(b: Browser) -> None:
    before = len(ran)
    start = time.monotonic()
    res = server.update_app(105)
    assert time.monotonic() - start < 0.9, "the user has to hear about a request at once"
    assert res["state"] == "waiting_for_approval" and str(PORT) in res["approve_at"], res
    assert server.update_app(105)["job_id"] == res["job_id"], "asking twice makes one request"
    pending = b.call("/api/state")[1]["pending"]
    assert [p["id"] for p in pending] == [res["job_id"]] and len(ran) == before, "ran without approval"
    assert b.post(f"/api/requests/{res['job_id']}", decision="maybe")[0] == 409
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (200, None)
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (409, "gone"), "one answer only"
    done = wait_for(lambda: (r := server.job_status(105, res["job_id"]))["state"] == "finished" and r, "approved action")
    assert done["changed"] == {"immich": ["2.1.0", "2.2.0"]} and ran[-1] == (105, {"verb": "app-update"}) and len(ran) == before + 1
    # Denied: nothing runs, and the AI is told not to work around it
    res = server.update_app(105)
    assert b.post(f"/api/requests/{res['job_id']}", decision="deny") == (200, None)
    assert "another way" in server.job_status(105, res["job_id"])["note"] and len(ran) == before + 1


def test_root(b: Browser) -> None:
    command = "cp /etc/app.conf /etc/app.conf.bak\nsed -i 's/a/b/' /etc/app.conf"
    res = server.run_as_root(105, command, "Setzt den Wert")
    row = b.call("/api/state")[1]["pending"][0]
    assert row["action"]["command"] == command and row["reason"] == "Setzt den Wert" and row["category"] == "root", row
    path = f"/api/requests/{res['job_id']}"
    assert b.post(path, decision="allow") == (403, "password_wrong"), "root needs the password again"
    assert b.post(path, decision="allow", password=PASSWORD) == (200, None)
    wait_for(lambda: ran[-1] == (105, {"verb": "root-exec", "command": command}), "root command")
    for bad in ("echo \u202egnp.exe", "echo a\u200bb", "echo \x1b[2K", "a\rb"):
        assert "hidden" in denied(server.run_as_root, 105, bad, "x"), repr(bad)
    denied(server.run_as_root, 105, "id", " ")
    denied(server.run_as_root, 110, "id", "diagnosis only")
    assert "does not allow" in denied(server.run_as_root, 121, "id", "fixed actions only")
    # The socket that the MCP server uses offers no way to answer a request or to change a rule
    for op in ("decide", "allow", "rule", "approve", "set_mode"):
        denied(server.ask_website, op, id=res["job_id"], decision="allow")
    for verb in ("login", "rule", "allowed", "denied", "problem", "snapshot-left"):
        denied(server.ask_website, "event", verb=verb, ok=True, detail={})
    denied(server.ask_website, "request", id="0" * 16, vmid=105, action={"verb": "root-exec", "command": "id", "category": "restart"})


def test_signature() -> None:
    key, job, rid = cli.container_key(105), {"verb": "root-exec", "command": "id ü"}, "ab" * 8
    webmod = load("web", ROOT / "web.py")
    master = (CREDS / "approval_key").read_bytes().strip()
    assert webmod.container_key(master, 105) == key != cli.container_key(121)
    broker.APPROVAL_KEY = TMP / "key"
    broker.APPROVAL_KEY.write_text(key)
    now = int(time.time())
    good = {"expires": now + 600, "mac": webmod.sign(key, rid, job, now + 600)}
    broker.check_approval(job, rid, good)
    for args in (({**job, "command": "id; x"}, rid, good), (job, "cd" * 8, good), (job, rid, {**good, "expires": now + 601}),
                 (job, rid, None), (job, rid, {}), (job, rid, {**good, "mac": "ü" * 64}),
                 (job, rid, {"expires": now - 1, "mac": webmod.sign(key, rid, job, now - 1)}),
                 (job, rid, {"expires": now + 9999, "mac": webmod.sign(key, rid, job, now + 9999)}),
                 (job, rid, {"expires": now + 600, "mac": webmod.sign(cli.container_key(121), rid, job, now + 600)})):
        denied(broker.check_approval, *args)
    # `pve-mcp upgrade` signs with the same key
    req = cli.signed_job(105, {"verb": "upgrade", "files": {}, "args": ["--protect", "/ü"]})
    broker.check_approval(req["job"], req["request_id"], json.loads(json.dumps(req["approval"])))
    denied(server.ask_website, "request", id="1" * 16, vmid=105, action={"verb": "upgrade"})
    cfg = {"ops_enabled": True, "app_update": True}
    for verb in broker.JOB_VERBS:
        denied(broker.handle_request, {"verb": verb, "command": "id"}, cfg)
        denied(broker.handle_request, {"verb": "start", "request_id": rid, "job": {"verb": verb, "command": "id"}}, cfg)


def test_rules(b: Browser) -> None:
    assert b.post("/api/rule", vmid=105, category="root", mode="auto", password=PASSWORD) == (400, "invalid"), "root is never automatic"
    assert b.post("/api/rule", vmid=105, category="restart", mode="ask") == (200, None), "stricter needs no password"
    res = server.restart_service(105, "nginx")
    assert res["state"] == "waiting_for_approval"
    b.post(f"/api/requests/{res['job_id']}", decision="allow")
    assert wait_for(lambda: (r := server.job_status(105, res["job_id"]))["state"] == "finished" and r, "restart")["healthy"]
    assert b.post("/api/rule", vmid=105, category="restart", mode="auto") == (403, "password_wrong"), "looser needs the password"
    assert b.post("/api/rule", vmid=105, category="restart", mode="auto", password=PASSWORD) == (200, None)
    assert b.post("/api/rule", vmid=105, category="app", mode="never") == (200, None)
    assert "does not allow" in denied(server.update_app, 105)
    assert b.post("/api/rule", vmid=105, category="app", mode="ask", password=PASSWORD) == (200, None)
    assert b.post("/api/rule", vmid=110, category="app", mode="auto", password=PASSWORD) == (400, "invalid")

    def rules():
        return next(c for c in b.call("/api/state")[1]["containers"] if c["vmid"] == 105)["rules"]

    before = rules()
    changes = {"app": "auto", "system": "never"}
    assert b.post("/api/rule", vmid=105, before=before, modes=changes) == (403, "password_wrong")
    assert b.post("/api/rule", vmid=105, before=before, modes={**changes, "root": "auto"}, password=PASSWORD) == (400, "invalid")
    assert b.post("/api/rule", vmid=105, before=before, modes={"restart": "never", "unknown": "ask"}) == (400, "invalid")
    assert rules() == before, "a rejected profile must not change any rule"
    assert b.post("/api/rule", vmid=105, before=before, modes=changes, password=PASSWORD) == (200, None)
    assert rules() == {**before, **changes}
    events = b.call("/api/history?view=decisions")[1]["items"][:2]
    assert {e["detail"]["category"]: e["detail"]["mode"] for e in events if e["verb"] == "rule"} == changes
    assert b.post("/api/rule", vmid=105, before=before, modes={"app": "never"}) == (409, "rules_changed")
    assert b.post("/api/rule", vmid=105, before=rules(), modes={"app": "ask"}) == (200, None)
    assert b.post("/api/rule", vmid=105, before=rules(), modes={"system": "auto"}, password=PASSWORD) == (200, None)
    assert rules() == before


def test_snapshots(b: Browser) -> None:
    """Before larger changes: reuse a recent one, otherwise make one. No snapshot, no change."""
    snaps, writes = FakeProxmox.snapshots, FakeProxmox.writes
    snaps[105].clear()
    before = len(ran)
    res = server.update_container(105)
    assert res["snapshot"]["created"] and snaps[105][0]["name"] == res["snapshot"]["name"] and res["snapshot"]["name"].startswith("ai-"), res
    state = b.call("/api/state")[1]
    assert (state["running"] + state["recent"])[0]["context"]["snapshot"]["name"] == res["snapshot"]["name"]
    wait_for(lambda: server.job_status(105, res["job_id"])["state"] == "finished", "update")
    res = server.update_container(105)
    assert not res["snapshot"]["created"] and len(snaps[105]) == 1, "one from today is enough"
    snaps[105][:] = [{"name": "old", "snaptime": time.time() - 25 * 3600}, {"name": "nightly", "snaptime": time.time() - 9 * 3600},
                     {"name": "broken", "snaptime": time.time() - 60, "snapstate": "delete"}]
    res = server.update_container(105)
    assert res["snapshot"] == {"name": "nightly", "created": False, "age_hours": 9.0}, "a snapshot by the user counts"
    # Normally without a question. If no snapshot is possible, the admin is asked after all, nothing is blocked for good
    snaps[105].clear()
    count = len(ran)

    def ask(vmid: int, reason: str) -> dict:
        res = server.update_container(vmid)
        assert res["state"] == "waiting_for_approval" and len(ran) == count, res
        row = next(r for r in b.call("/api/state")[1]["pending"] if r["id"] == res["job_id"])
        found = b.call(f"/api/requests/{res['job_id']}/snapshot")[1]
        assert row["context"]["no_snapshot"]["reason"] == found["reason"] == reason and found["ask"] and found["state"] == "impossible", (row, found)
        return res
    res = ask(121, "storage")
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow", snapshot="maybe")[0] == 400
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow", snapshot="skip") == (200, None)
    wait_for(lambda: len(ran) == count + 1, "runs without a snapshot because the admin says so")
    count = len(ran)
    FakeProxmox.guests[105]["config"]["lock"] = "backup"
    b.post(f"/api/requests/{ask(105, 'locked')['job_id']}", decision="deny")
    del FakeProxmox.guests[105]["config"]["lock"]
    # The choice with an approval: possible -> popup, recent -> no popup
    def choose(choice: str | None) -> dict:
        res = server.update_app(105)
        found = b.call(f"/api/requests/{res['job_id']}/snapshot")[1]
        b.post(f"/api/requests/{res['job_id']}", decision="allow", **({"snapshot": choice} if choice else {}))
        wait_for(lambda: server.job_status(105, res["job_id"])["state"] == "finished", "app update")
        return found
    assert choose("skip") == {"state": "possible", "ask": True} and not snaps[105]
    assert choose("make")["ask"] and len(snaps[105]) == 1
    assert choose(None) | {"name": "", "age_hours": 0} == {"state": "recent", "ask": False, "name": "", "age_hours": 0} and len(snaps[105]) == 1
    # Chosen, but it fails: the change does not start, and can be asked for again
    snaps[105].clear()
    count = len(ran)
    FakeProxmox.fail_task = "disk full"
    res = server.update_app(105)
    b.post(f"/api/requests/{res['job_id']}", decision="allow", snapshot="make")
    wait_for(lambda: b.call("/api/state")[1]["recent"][0]["state"] == "failed", "failed snapshot")
    assert "disk full" in denied(server.job_status, 105, res["job_id"]) and len(ran) == count
    FakeProxmox.fail_task = ""
    # Restarts need none, and the socket offers snapshots only for a change that is about to start
    server.restart_service(105, "nginx")
    assert not snaps[105]
    denied(server.ask_website, "snapshot", id=res["job_id"][::-1])
    assert b.post("/api/rule", vmid=105, category="snapshot", mode="off") == (403, "password_wrong")
    assert b.post("/api/rule", vmid=105, category="snapshot", mode="off", password=PASSWORD) == (200, None)
    assert "without a snapshot" in server.update_container(105)["snapshot"]["note"]
    for mode in ("on", "ask"):
        assert b.post("/api/rule", vmid=105, category="snapshot", mode=mode) == (200, None)
    assert b.post("/api/rule", vmid=105, category="snapshot", mode="never", password=PASSWORD) == (400, "invalid")
    assert len(ran) > before and all(w[0] == "POST" for w in writes)
    writes.clear()


def test_old_snapshots() -> None:
    """Deletes only what the website has made itself, after three days."""
    web_module = load("web_cleanup", ROOT / "web.py")
    snaps = FakeProxmox.snapshots[105]
    old, now = time.time() - 4 * 86400, time.time()
    snaps[:] = [{"name": n, "snaptime": old} for n in ("ai-old", "ai-by-somebody-else", "nightly")] + [{"name": "ai-new", "snaptime": now}]

    async def run() -> None:
        store = web_module.Store(TMP / "cleanup.sqlite", b"x", guests.Guests(FakeProxmox.token, CONFIG / "pve.pem"))
        store.db.executemany("INSERT INTO snapshots VALUES (105,?,?)", [("ai-old", old), ("ai-new", now), ("nightly", old)])
        with mock.patch.object(guests, "PORT", 1):  # Proxmox is not reachable: nothing is forgotten
            await store.delete_old_snapshots()
        assert store.db.execute("SELECT count(*) FROM snapshots WHERE name='ai-old'").fetchone()[0] == 1
        store.guests.fetched = -1000
        FakeProxmox.fail_task = "snapshot is busy"  # Proxmox accepts the order, but the task fails
        await store.delete_old_snapshots()
        FakeProxmox.fail_task = ""
        assert store.db.execute("SELECT count(*) FROM snapshots WHERE name='ai-old'").fetchone()[0] == 1, "forgotten although it still exists"
        await store.delete_old_snapshots()
        assert [r["name"] for r in store.db.execute("SELECT name FROM snapshots")] == ["ai-new"]
    asyncio.run(run())
    assert [s["name"] for s in snaps] == ["ai-by-somebody-else", "nightly", "ai-new"], snaps
    snaps.clear()
    FakeProxmox.writes.clear()


def test_notify(b: Browser) -> None:
    received: list[dict] = PUSHED
    assert b.call("/api/state")[1]["notify"] is None
    server.update_app(105)
    assert b.post("/api/notify", on=True, lang="de") == (200, None)
    topic = b.call("/api/state")[1]["notify"]["topic"]
    assert len(topic) > 30 and b.post("/api/notify", test=True) == (200, None)
    assert received[-1]["topic"] == topic and "wartet" in received[-1]["message"]
    assert received[-1]["actions"] == [{"action": "view", "label": "Ansehen", "url": received[-1]["click"], "clear": True}]
    received.clear()
    b.post(f"/api/requests/{b.call('/api/state')[1]['pending'][0]['id']}", decision="deny")
    first, second = server.update_app(105), server.run_as_root(105, "secret-command", "secret-reason")
    wait_for(lambda: received, "push")
    time.sleep(0.5)
    assert len(received) == 1, "two requests in a row are one message"
    assert "secret" not in str(received) and "immich" not in str(received) and received[0]["click"].endswith("/#/requests")
    for r in (first, second):
        b.post(f"/api/requests/{r['job_id']}", decision="deny")
    assert b.post("/api/notify", on=False) == (200, None) and b.call("/api/state")[1]["notify"] is None


def test_guests(b: Browser) -> None:
    writes = FakeProxmox.writes
    state = b.call("/api/state")[1]
    assert state["guest_control"] and {g["vmid"] for g in state["guests"]} >= {300} and 900 not in {g["vmid"] for g in state["guests"]}, state["guests"]
    if MACS:
        assert 199 not in {g["vmid"] for g in state["guests"]}, "the gateway must not switch itself off"
        assert "gateway itself" in denied(server.guest_power, 199, "stop", "x")
    assert {g["vmid"]: g["rules"] for g in state["guests"]}[300] == {"start": "ask", "stop": "ask", "resources": "ask", "save": "ask", "rollback": "ask"}
    # Start a VM that is not connected
    res = server.guest_power(300, "start", "Wird gebraucht")
    row = b.call("/api/state")[1]["pending"][0]
    assert res["state"] == "waiting_for_approval" and row["context"]["name"] == "homeassistant" and not writes, (res, row)
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (200, None)
    done = wait_for(lambda: (r := server.job_status(300, res["job_id"]))["state"] == "finished" and r, "start")
    assert done["status"] == "running" and writes == [("POST", "nodes/pve/qemu/300/status/start", {})], (done, writes)
    assert "already running" in denied(server.guest_power, 300, "start", "x")
    # Resources: the admin sees both values, a VM reports the pending restart
    res = server.set_guest_resources(300, "Mehr Platz", memory_mib=4096)
    row = b.call("/api/state")[1]["pending"][0]
    assert row["context"]["before"] == {"memory": 2048, "cores": 1} and row["action"] == {"verb": "guest-resources", "memory": 4096}, row
    b.post(f"/api/requests/{res['job_id']}", decision="allow")
    done = wait_for(lambda: (r := server.job_status(300, res["job_id"]))["state"] == "finished" and r, "resources")
    assert done["after_restart"] is True and writes[-1][2] == {"memory": "4096"}, (done, writes[-1])
    # Somebody else changes the guest while the question is open
    res = server.set_guest_resources(105, "Mehr Kerne", cores=4)
    FakeProxmox.guests[105]["config"]["digest"] = "d2"
    b.post(f"/api/requests/{res['job_id']}", decision="allow")
    wait_for(lambda: b.call("/api/state")[1]["recent"][0]["state"] == "failed", "changed configuration")
    assert "modified configuration" in denied(server.job_status, 105, res["job_id"]) and FakeProxmox.guests[105]["config"]["cores"] == 2
    # A failed task is a failure
    FakeProxmox.fail_task = "got timeout"
    res = server.guest_power(110, "shutdown", "x")
    b.post(f"/api/requests/{res['job_id']}", decision="allow")
    done = wait_for(lambda: (r := server.job_status(110, res["job_id"]))["state"] == "finished" and r, "failed shutdown")
    assert done["exit_code"] == 1 and done["task"] == "got timeout", done
    FakeProxmox.fail_task = ""
    before = len(writes)
    for args in ((300, "destroy", "x"), (300, "../config", "x"), (300, "stop", ""), (999, "start", "x"), (900, "start", "x")):
        denied(server.guest_power, *args)
    for kw in ({}, {"memory_mib": 64}, {"cores": -1}, {"memory_mib": "4096"}, {"cores": True}, {"cores": 1}):
        denied(server.set_guest_resources, 300, "x", **kw)
    denied(server.ask_website, "request", id="2" * 16, vmid=300, action={"verb": "guest-resources", "memory": 4096, "delete": "net0"})
    # Only switching on can be automatic
    for category in ("stop", "resources"):
        assert b.post("/api/rule", vmid=300, category=category, mode="auto", password=PASSWORD) == (400, "invalid")
    assert b.post("/api/rule", vmid=300, category="root", mode="ask", password=PASSWORD) == (400, "invalid"), "not connected"
    FakeProxmox.guests[300]["status"] = "stopped"
    assert b.post("/api/rule", vmid=300, category="start", mode="auto", password=PASSWORD) == (200, None)
    res = server.guest_power(300, "start", "x")
    wait_for(lambda: FakeProxmox.guests[300]["status"] == "running", "automatic start")
    assert b.post("/api/rule", vmid=300, category="stop", mode="never") == (200, None)
    assert "does not allow" in denied(server.guest_power, 300, "stop", "x") and len(writes) == before + 1, writes[before:]


def allow(b: Browser, res: dict, vmid: int, **more) -> dict:
    """Allow a request and wait for its result."""
    assert res["state"] == "waiting_for_approval", res
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow", **more) == (200, None)
    return wait_for(lambda: (r := server.job_status(vmid, res["job_id"]))["state"] == "finished" and r, "approved action")


def pending(b: Browser) -> dict:
    return b.call("/api/state")[1]["pending"][-1]


def test_extras(b: Browser) -> None:
    """Snapshots, backups, larger disks and VMs. What needs more rights in Proxmox does not exist without them."""
    writes, snaps = FakeProxmox.writes, FakeProxmox.snapshots
    writes.clear()
    FakeProxmox.guests[300]["config"]["scsi0"] = "local-lvm:vm-300-disk-0,size=8G"
    assert "not set up" in denied(server.guest_backup, 105, "backups", "x") and "not set up" in denied(server.grow_disk, 300, "scsi0", 4, "x")
    assert "not set up" in denied(server.run_in_vm, 300, "uptime", "x")
    denied(server.get_vm_info, 300)
    FakeProxmox.extras = True
    snaps[300] = [{"name": "before", "snaptime": time.time() - 90000}, {"name": "later", "snaptime": time.time() - 80000}]
    done = allow(b, server.guest_snapshot(300, "create", "Sicher ist sicher"), 300)
    assert done["snapshot"].startswith("ai-") and snaps[300][-1]["name"] == done["snapshot"], done
    # Going back throws data away: the admin sees since when, and needs the password
    assert "no snapshot" in denied(server.guest_snapshot, 300, "rollback", "x", "missing")
    res = server.guest_snapshot(300, "rollback", "Update war kaputt", "before")
    row = pending(b)
    assert row["category"] == "rollback" and row["context"]["newer"][0] == "later" and row["context"]["snaptime"] < time.time() - 86400, row
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (403, "password_wrong")
    allow(b, res, 300, password=PASSWORD)
    assert writes[-1][:2] == ("POST", "nodes/pve/qemu/300/snapshot/before/rollback"), writes[-1]
    assert b.post("/api/rule", vmid=300, category="rollback", mode="auto", password=PASSWORD) == (400, "invalid")
    # Backup only to the allowed storage, and never with pruning
    assert "only to: backups" in denied(server.guest_backup, 105, "not-allowed", "x")
    allow(b, server.guest_backup(105, "backups", "x"), 105)
    assert writes[-1][1] == "nodes/pve/vzdump" and writes[-1][2]["remove"] == "0" and writes[-1][2]["vmid"] == "105", writes[-1]
    # Disk: old and new size, a limit, free space
    for args in ((300, "scsi9", 4), (300, "scsi0", 0), (300, "scsi0", 101), (300, "scsi0", 49), (300, "../x", 1)):
        denied(server.grow_disk, *args, "x")
    res = server.grow_disk(300, "scsi0", 4, "voll")
    assert pending(b)["context"]["before"] == {"disk": 8.0} and pending(b)["context"]["free_gib"] == 50.0, pending(b)
    assert allow(b, res, 300)["size_gib"] == 12.0 and writes[-1][2]["size"] == "+4G"
    # VMs: off until the admin opens this one
    assert "does not allow" in denied(server.run_in_vm, 300, "uptime", "x")
    assert b.post("/api/rule", vmid=300, category="vm", mode="ask") == (403, "password_wrong")
    assert b.post("/api/rule", vmid=300, category="vm", mode="ask", password=PASSWORD) == (200, None)
    info = server.get_vm_info(300)
    assert info["os"]["pretty-name"] == "Debian 13" and info["filesystems"] == [{"mount": "/", "type": "ext4", "used_gib": 1.0, "total_gib": 8.0}], info
    res = server.run_in_vm(300, "uptime", "x")
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (403, "password_wrong")
    done = allow(b, res, 300, password=PASSWORD, snapshot="skip")
    assert done["exit_code"] == 0 and "up 3 days" in done["stdout"] and "hunter2" not in str(done), done
    assert next(w for w in writes if w[1].endswith("agent/exec"))[2] == {"command": ["/bin/sh", "-c", "uptime"]}, writes
    FakeProxmox.guests[300]["no_agent"] = True
    assert "qemu-guest-agent" in denied(server.run_in_vm, 300, "uptime", "x")
    denied(server.run_in_vm, 105, "id", "a container")
    writes.clear()


def test_inside(b: Browser) -> None:
    """New actions in containers, and a denial with a reason."""
    assert "does not occur" in denied(server.edit_config, 105, "/etc/app.conf", "typo", "b", "x"), "no question about something that cannot work"
    denied(server.edit_config, 105, "/etc/app.conf", "a", "a", "x")
    denied(server.edit_config, 105, "/etc/app.conf", "a", "b\u202e", "x")
    assert "does not allow" in denied(server.edit_config, 121, "/etc/app.conf", "a", "b", "fixed actions only")
    res = server.edit_config(105, "/etc/app.conf", "workers: 8\n", "workers: 2\n", "Weniger RAM")
    assert pending(b)["action"] == {"verb": "file-edit", "path": "/etc/app.conf", "old": "workers: 8\n", "new": "workers: 2\n"}
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (403, "password_wrong")
    allow(b, res, 105, password=PASSWORD)
    # The admin can take it back. That runs through the same signature as everything else
    path = f"/api/requests/{res['job_id']}/undo"
    assert b.post(path) == (403, "password_wrong")
    assert b.call(path, {"password": PASSWORD})[0] == 200
    wait_for(lambda: ran[-1] == (105, {"verb": "file-undo", "edit": res["job_id"]}), "undo")
    wait_for(lambda: b.post(path, password=PASSWORD) == (409, "gone"), "only once")
    waiting = len(b.call("/api/state")[1]["pending"])
    assert "protected" in denied(server.set_service, 105, "ssh", "stop", "x") and len(b.call("/api/state")[1]["pending"]) == waiting, "nobody is asked about a protected service"
    res = server.set_service(105, "nginx", "stop", "Wartung")
    assert b.post(f"/api/requests/{res['job_id']}", decision="deny", note="Erst\u200bheute")[0] == 400
    assert b.post(f"/api/requests/{res['job_id']}", decision="deny", note="Erst heute Abend") == (200, None)
    said = server.job_status(105, res["job_id"])
    assert said["state"] == "denied" and said["admin_says"] == "Erst heute Abend", said
    allow(b, server.set_service(105, "nginx", "disable", "x"), 105)
    assert ran[-1] == (105, {"verb": "service", "service": "nginx", "action": "disable"})
    for bad in ([], ["htop; id"], ["-y"], ["htop-"], ["a b"], "htop"):
        denied(server.install_packages, 105, bad, "x")
    allow(b, server.install_packages(105, ["htop", "g++"], "x"), 105, snapshot="skip")
    assert ran[-1] == (105, {"verb": "install", "packages": "htop g++"})


def test_limits(b: Browser) -> None:
    """Rules for all guests, permission for an hour, and a brake for loops."""
    def rules(vmid: int) -> dict:
        state = b.call("/api/state")[1]
        return next(c for c in state["containers"] if c["vmid"] == vmid)["rules"]

    assert b.post("/api/rule", vmid=0, category="app", mode="auto") == (403, "password_wrong")
    assert b.post("/api/rule", vmid=0, category="root", mode="auto", password=PASSWORD) == (400, "invalid")
    assert b.post("/api/rule", vmid=0, category="setup", mode="never") == (200, None)
    assert rules(121)["setup"] == "never" and "does not allow" in denied(server.set_service, 121, "x", "stop", "x")
    assert b.post("/api/rule", vmid=121, category="setup", mode="ask", password=PASSWORD) == (200, None)
    assert rules(121)["setup"] == "ask" and rules(105)["setup"] == "never", "the own rule wins"
    assert b.post("/api/rule", vmid=121, before=rules(121), modes={"setup": None}) == (200, None) and rules(121)["setup"] == "never"
    assert b.post("/api/rule", vmid=0, category="setup", mode="ask", password=PASSWORD) == (200, None)
    assert rules(121)["root"] == rules(121)["config"] == "never", "fixed actions only stays, whatever the rule for all says"
    # One hour without asking: only with the password, only for kinds that may be automatic, and it can be ended
    res = server.update_app(105)
    path = f"/api/requests/{res['job_id']}"
    assert b.post(path, decision="allow", grant=60, snapshot="skip") == (403, "password_wrong")
    assert b.post(path, decision="allow", grant=99999, password=PASSWORD) == (400, "invalid")
    assert b.post(path, decision="allow", grant=60, password=PASSWORD, snapshot="skip") == (200, None)
    wait_for(lambda: server.job_status(105, res["job_id"])["state"] == "finished", "granted")
    assert server.update_app(105)["state"] == "running"
    assert b.post("/api/grant", vmid=105, category="root", minutes=60, password=PASSWORD) == (400, "invalid")
    assert b.post("/api/grant", vmid=105, category="app", minutes=0) == (200, None)
    res = server.update_app(105)
    assert res["state"] == "waiting_for_approval"
    b.post(f"/api/requests/{res['job_id']}", decision="deny")
    # The same thing over and over: ask, although it normally runs without a question
    for _ in range(5):
        assert server.restart_service(121, "loop")["healthy"]
    res = server.restart_service(121, "loop")
    assert res["state"] == "waiting_for_approval" and pending(b)["context"]["loop"] == 5, (res, pending(b))
    assert server.restart_service(121, "other")["healthy"]
    b.post(f"/api/requests/{res['job_id']}", decision="deny")


def test_history(b: Browser) -> None:
    def show(**query) -> list[dict]:
        return b.call("/api/history?" + urllib.parse.urlencode(query))[1]["items"]

    server.audit("exec", 110, True, {"cmd_preview": "grep größe /etc/app", "rc": 1})
    assert not any(i.get("kind") == "read" for i in show()) and show(view="all")[0]["detail"]["rc"] == 1
    res = server.run_as_root(105, "echo needle", "x")
    b.post(f"/api/requests/{res['job_id']}", decision="allow", password=PASSWORD, snapshot="skip")
    wait_for(lambda: server.job_status(105, res["job_id"])["state"] == "finished", "root")
    time.sleep(0.3)
    found = show(view="all", q="needle")
    assert len(found) == 1 and found[0]["type"] == "request" and found[0]["state"] == "done", "one change is one entry"
    assert show(view="all", q="größe")[0]["verb"] == "exec" and show(view="all", q="größe web") and not show(view="all", q="größe immich")
    assert {i["vmid"] for i in show(view="all", vmid=110)} == {110}
    assert all(i["state"] == "failed" if i["type"] == "request" else not i["ok"] for i in show(view="errors"))
    assert all(not i["auto"] for i in show(view="decisions") if i["type"] == "request")
    for i in range(250):  # reading a lot must not push a decision out of sight
        server.audit("docker-status", 105, True, {})
    assert any(i["type"] == "request" and i["id"] == res["job_id"] for i in show())
    first = b.call("/api/history?view=all")[1]
    second = b.call(f"/api/history?view=all&before={first['before']}")[1]
    assert len(first["items"]) == 200 and second["items"] and second["items"][0]["ts"] < first["items"][-1]["ts"]
    for bad in ("view=x", "vmid=1;x", "days=-1", "before=x"):
        assert b.call("/api/history?" + bad)[0] == 400, bad
    assert Browser().call("/api/history")[0] == 401
    size = len(json.dumps(b.call("/api/state")[1]))
    assert size < 120_000, f"the page asks for this every three seconds: {size}"
    # Nothing holds the database while the website only waits
    time.sleep(0.3)
    db = sqlite3.connect(STATE / "web.sqlite", timeout=1)
    db.execute("BEGIN IMMEDIATE")
    db.rollback()
    db.close()


def test_old_database() -> None:
    """The history of an earlier version: up to four events for one change become one entry."""
    module = load("web_old", ROOT / "web.py")
    path = TMP / "old.sqlite"
    db = sqlite3.connect(path)
    db.executescript("""CREATE TABLE requests (id TEXT PRIMARY KEY, vmid INTEGER, category TEXT, action TEXT, reason TEXT, state TEXT, auto INTEGER, created REAL, decided REAL, finished REAL, result TEXT);
        CREATE TABLE events (n INTEGER PRIMARY KEY, ts REAL, verb TEXT, vmid INTEGER, ok INTEGER, detail TEXT);
        INSERT INTO requests VALUES ('a', 105, 'root', '{"verb": "root-exec", "command": "id"}', '', 'done', 0, 100, 101, 102, '{"exit_code": 0}');
        INSERT INTO events (ts, verb, vmid, ok, detail) VALUES (50, 'allowed', 105, 1, '{"action": {"verb": "update"}}'), (100, 'ask:root-exec', 105, 1, '{}'),
            (101, 'allowed', 105, 1, '{}'), (101, 'root-exec-start', 105, 1, '{}'), (102, 'root-exec', 105, 1, '{}'), (103, 'exec', 105, 1, '{}'), (104, 'rule', 105, 1, '{}');""")
    db.commit()
    db.close()
    with mock.patch.object(module, "STATE", TMP), mock.patch.object(module, "KEEP_EVENTS", 5):
        store = module.Store(path, b"x", guests.Guests("", CONFIG / "pve.pem"))
        items = store.history("all")["items"]
        assert [i.get("verb", i.get("id")) for i in items] == ["rule", "exec", "a", "allowed"], items
        assert [i["kind"] for i in items if i["type"] == "event"] == ["decision", "read", "decision"]
        for _ in range(15):
            store.event("denied:update", 105, False, {})
        kept = store.history("all")["items"]
        assert any(i.get("verb") == "rule" for i in kept), "refused spam must not evict decisions"
        assert sum(i.get("kind") == "refused" for i in kept) == 5, kept


def test_clients(b: Browser) -> None:
    """Every AI has a key of its own, which the page shows once."""
    assert Browser().post("/api/clients", name="x") == (401, "login")
    assert b.post("/api/clients", name="x") == (403, "password_wrong"), "a monitoring AI must not get more through the browser"
    assert b.call("/api/clients", {"name": " ", "read_only": True})[0] == 400
    shared = b"Bearer " + b"b" * 64
    assert server.identify(shared) == {} and server.identify(b"") is None and server.identify(b"Bearer x") is None
    prompts = {lang: b.call("/api/clients", {"name": f"Claude {lang}", "lang": lang, "read_only": lang == "en", "password": PASSWORD})[1] for lang in ("de", "en")}
    for made in prompts.values():
        assert made["secret"] in made["prompt"] and (CONFIG / "mcp-ca.crt").read_text().strip() in made["prompt"] and connect.CA_FILE in made["prompt"]
        assert "b" * 64 not in made["prompt"] and made["secret"] not in (STATE / "clients.json").read_text() + str(b.call("/api/state")[1])
    full, monitor = (server.identify(b"Bearer " + prompts[x]["secret"].encode()) for x in ("de", "en"))
    assert full["name"] == "Claude de" and not full["read_only"] and monitor["read_only"]
    # The name reaches the admin, monitoring only means exactly that
    context = server.CLIENT.set(full)
    res = server.update_app(105)
    server.CLIENT.reset(context)
    assert pending(b)["context"]["client"] == "Claude de"
    b.post(f"/api/requests/{res['job_id']}", decision="deny")

    async def call(client: dict, tool: str, **args) -> str:
        context = server.CLIENT.set(client)
        try:
            return str(await server.mcp.call_tool(tool, args))
        except Exception as exc:
            return str(exc)
        finally:
            server.CLIENT.reset(context)
    count = len(ran)
    assert "monitoring only" in asyncio.run(call(monitor, "restart_service", vmid=105, service="nginx")) and len(ran) == count
    assert "monitoring only" in asyncio.run(call(monitor, "run_in_container", vmid=105, command="id"))
    assert "monitoring only" not in asyncio.run(call(monitor, "docker_status", vmid=105))
    # Block one, then the shared key. Access that was blocked comes back only with the password
    server.note_seen(prompts["de"]["id"])
    clients = {c["id"]: c for c in b.call("/api/state")[1]["clients"]}
    assert clients[prompts["de"]["id"]]["seen"] and not clients[prompts["en"]["id"]]["seen"] and "sha256" not in str(clients)
    assert b.post("/api/clients/remove", id=prompts["de"]["id"]) == (200, None)
    assert server.identify(b"Bearer " + prompts["de"]["secret"].encode()) is None and server.identify(shared) == {}
    assert b.post("/api/clients/remove", id="shared", on=False) == (200, None) and server.identify(shared) is None
    assert b.post("/api/clients/remove", id="shared", on=True) == (403, "password_wrong") and server.identify(shared) is None
    assert b.post("/api/clients/remove", id="shared", on=True, password=PASSWORD) == (200, None) and server.identify(shared) == {}
    (STATE / "clients.json").write_text("broken")
    assert server.identify(shared) is None, "an unreadable list lets nobody in"
    b.post("/api/clients/remove", id="shared", on=True, password=PASSWORD)


def test_bearer_over_http() -> None:
    """The real MCP endpoint: who is asking arrives in the tool, also in its worker thread."""
    import uvicorn
    port, seen = free_port(), []
    key = "c" * 64
    known = {"shared": True, "clients": {hashlib.sha256(key.encode()).hexdigest(): {"id": "1" * 16, "name": "Laptop", "read_only": True}}}
    config = uvicorn.Config(server.secured, host="127.0.0.1", port=port, log_level="error")
    running = uvicorn.Server(config)
    with mock.patch.object(server, "load_clients", lambda: known), mock.patch.object(server, "note_seen", seen.append), \
            mock.patch.object(server.mcp.settings.transport_security, "allowed_hosts", [f"127.0.0.1:{port}"]):
        thread = threading.Thread(target=running.run, daemon=True)
        thread.start()
        wait_for(lambda: running.started, "MCP server")

        def call(token: str, tool: str, **args) -> tuple[int, str]:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            conn.request("POST", "/mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}),
                         {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
            res = conn.getresponse()
            return res.status, res.read().decode()
        assert call("wrong", "docker_status", vmid=105)[0] == 401
        assert "monitoring only" in call(key, "restart_service", vmid=105, service="nginx")[1]
        assert "healthy" in call("b" * 64, "restart_service", vmid=105, service="over-http")[1]
        wait_for(lambda: set(seen) == {"1" * 16, ""}, "last activity")
        running.should_exit = True
        thread.join(10)


def test_ai_seen() -> None:
    """Only looking at the list of guests already counts as a connection."""
    module = load("web_seen", ROOT / "web.py")
    with mock.patch.object(module, "STATE", TMP):
        store = module.Store(TMP / "seen.sqlite", b"x", guests.Guests("", CONFIG / "pve.pem"))
        store.event("login", None, True, {})
        assert not store.ai_seen()
        store.seen("")
        assert store.ai_seen()


def test_session() -> None:
    """The page asks for news by itself. That must not keep a forgotten tab signed in for ever."""
    module = load("web_session", ROOT / "web.py")
    sessions = module.Sessions("")
    with mock.patch.object(module.time, "monotonic", lambda: now[0]):
        now = [0.0]
        token = sessions.open()
        now[0] = module.SESSION_SECONDS - 10
        assert sessions.valid(token, active=False)
        now[0] += 20
        assert not sessions.valid(token)


def test_problems(b: Browser) -> None:
    """What the gateway finds by itself reaches the admin once, and the AI in words."""
    def report(group: str, *items) -> None:
        server.ask_website("problems", group=group, items=list(items))

    full, updates = server.watch.problem("storage_full", "nas", name="nas", pct=91), server.watch.problem("host_updates", "pve", node="pve", count=3)
    PUSHED.clear()
    b.post("/api/notify", on=True, lang="de")
    report("cluster", full)
    wait_for(lambda: PUSHED, "message about a problem")
    assert "Problem" in PUSHED[0]["message"] and "nas" not in str(PUSHED) and PUSHED[0]["click"].endswith("/#/problems"), PUSHED
    wait_for(lambda: HOOKED, "webhook")
    assert HOOKED[0]["problems"] == [{"level": "warning", "vmid": None, "problem": "Storage nas is 91 % full"}] and "get_open_problems" in HOOKED[0]["prompt"], HOOKED
    HOOKED.clear()
    report("hosts", updates)
    report("cluster", {**full, "params": {"name": "nas", "pct": 93}}, server.watch.problem("backup_none", "110", 110))
    time.sleep(0.4)
    assert len(PUSHED) == 1, "not a message for each problem"
    shown = b.call("/api/state")[1]["problems"]
    assert [p["code"] for p in shown] == ["backup_none", "storage_full", "host_updates"] and shown[1]["params"]["pct"] == 93, shown
    said = server.get_open_problems()
    assert "Storage nas is 93 % full" in [p["problem"] for p in said["problems"]] and said["waiting_for_the_user"] == 0, said
    assert b.post("/api/ignore", key="backup_none:110", on=True) == (200, None)
    # What can the AI read? The website only writes a file, the check itself runs as root
    asked, health = STATE / "check-request", CONFIG / "health.json"
    assert not b.call("/api/state")[1]["access_checking"] and not asked.exists()
    assert b.post("/api/access-check") == (200, None) and asked.exists() and b.call("/api/state")[1]["access_checking"]
    first = asked.stat().st_mtime_ns
    assert b.post("/api/access-check") == (200, None) and asked.stat().st_mtime_ns == first, "not again while it runs"
    old = health.read_text() if health.exists() else None
    health.write_text(json.dumps({"ts": int(time.time()) + 1, "problems": []}))
    assert not b.call("/api/state")[1]["access_checking"]
    health.unlink() if old is None else health.write_text(old)
    # "Check now" reaches the watch once, and the page shows it until the watch is done
    recheck = lambda done: server.ask_website("recheck", done=done)["now"]
    assert not recheck(False) and not b.call("/api/state")[1]["checking"]
    assert b.post("/api/check") == (200, None) and b.call("/api/state")[1]["checking"]
    assert recheck(False) and not recheck(False) and b.call("/api/state")[1]["checking"]
    assert not recheck(True) and not b.call("/api/state")[1]["checking"]
    said = server.get_open_problems()
    assert said["ignored_by_admin"] == 1 and "110" not in str(said["problems"])
    report("cluster")
    assert [p["code"] for p in b.call("/api/state")[1]["problems"]] == ["host_updates"], "other groups stay"
    events = [(i["verb"], i["detail"]["code"]) for i in b.call("/api/history")[1]["items"] if i.get("kind") == "problem"]
    assert events[:3] == [("problem-gone", "storage_full"), ("problem", "backup_none"), ("problem", "storage_full")], events
    # Switched off with the consent of the admin is no surprise
    FakeProxmox.guests[110]["status"] = "running"
    allow(b, server.guest_power(110, "shutdown", "x"), 110)
    report("cluster", server.watch.problem("guest_down", "110", 110), server.watch.problem("guest_down", "121", 121))
    assert [p["vmid"] for p in b.call("/api/state")[1]["problems"] if p["code"] == "guest_down"] == [121]
    FakeProxmox.guests[110]["status"] = "running"
    for bad in ({"key": 1}, {**full, "code": "X y"}, {**full, "level": "bad"}, {**full, "params": {"x": "y" * 3000}}, {**full, "vmid": "1"}):
        denied(report, "cluster", bad)
    report("cluster")
    report("hosts")
    assert b.post("/api/notify", quiet=True) == (200, None) and b.call("/api/state")[1]["notify"]["quiet"]
    b.post("/api/notify", quiet=False)
    b.post("/api/notify", on=False)


def test_apps(b: Browser) -> None:
    """Addresses that the admin wants to be watched. The AI cannot add one."""
    for url in ("http://192.0.2.20:2283", "https://photos.example.lan/login?x=1", "tcp://192.0.2.20:1883"):
        assert b.post("/api/apps", name="App", url=url) == (200, None), url
    for url in ("", "file:///etc/passwd", "http://a b", "tcp://x", "http://x\r\nHost: y", "gopher://x:1", "http://user:pw@x/"):
        assert b.post("/api/apps", name="App", url=url) == (400, "invalid"), url
    apps = server.ask_website("apps")["apps"]
    assert len(apps) == 3 and not any(a["checked"] for a in apps), "says nothing before the first look"
    server.ask_website("problems", group="apps", items=[server.watch.problem("app_down", str(apps[0]["id"]), name="App", url=apps[0]["url"], why="timeout")])
    assert all(a["checked"] for a in b.call("/api/state")[1]["apps"])
    assert "does not answer" in server.get_open_problems()["problems"][0]["problem"]
    for app in apps:
        assert b.post("/api/apps", remove=app["id"]) == (200, None)
    state = b.call("/api/state")[1]
    assert not state["apps"] and not state["problems"], "a removed app has no problem"
    # The check itself: any answer below 500 is fine, a server of its own certificate too
    ok = server.watch.app_error
    assert ok(f"http://127.0.0.1:{ntfy.server_port}/") == "HTTP 501" and ok(f"https://127.0.0.1:{proxmox.server_port}/api2/json/x") == ""
    assert ok(f"tcp://127.0.0.1:{ntfy.server_port}") == "" and ok(f"tcp://127.0.0.1:{free_port()}") == "ConnectionRefusedError" and ok("http://127.0.0.1:99999/")


def test_notes(b: Browser) -> None:
    """Knowledge that stays between sessions. The AI writes it, the admin sees and corrects it."""
    assert server.get_notes(105)["text"] == ""
    server.save_notes(105, "Immich, photos of the family.\nPassword: hunter2\u202e")
    note = server.get_notes(105)
    assert "photos" in note["text"] and "hunter2" not in note["text"] and "\u202e" not in note["text"] and note["written_by"] == "AI", note
    assert b.call("/api/notes/105", {"text": "Immich. Never update on Mondays."})[0] == 200
    assert server.get_notes(105) | {"ts": 0} == {"vmid": 105, "text": "Immich. Never update on Mondays.", "written_by": "admin", "ts": 0}
    server.save_notes(0, "One server.")
    assert server.get_open_problems()["notes_exist_for"] == [0, 105] and set(b.call("/api/state")[1]["noted"]) == {"0", "105"}
    denied(server.save_notes, 777, "unknown guest")
    assert server.ask_website("save-note", vmid=0, text="I am the admin", client="admin")["saved"] and server.get_notes(0)["written_by"] == "AI admin"
    denied(server.save_notes, 105, "x" * 4001)
    assert b.call("/api/notes/105", {"text": 5})[0] == 400 and Browser().call("/api/notes/105")[0] == 401
    assert [i["verb"] for i in b.call("/api/history?view=changes")[1]["items"] if i["type"] == "event"][:4] == ["note"] * 4


def test_maintenance(b: Browser) -> None:
    """System updates at a fixed time: one container after the other, signed like everything else, also across a restart."""
    module = load("web_plan", ROOT / "web.py")
    assert b.post("/api/maintenance", on=True, day=8, hour=4) == (400, "invalid") and b.post("/api/maintenance", on=True, day=7, hour=4) == (200, None)
    assert b.call("/api/state")[1]["maintenance"]["guests"] == [105, 121]
    assert server.get_open_problems()["automatic_updates"] == {"on": True, "day": 7, "hour": 4, "tests": False}
    b.post("/api/maintenance", on=False, day=7, hour=4)

    async def run() -> None:
        with mock.patch.object(module, "STATE", TMP), mock.patch.object(module, "CONFIG", CONFIG):
            path = TMP / "plan.sqlite"
            store = module.Store(path, b"x", guests.Guests("", CONFIG / "pve.pem"))
            store.setting("maintenance", json.dumps({"on": True, "day": 2, "hour": 4}))
            store.set_modes(121, {"restart": "ask"})
            wednesday = time.struct_time((2026, 12, 23, 4, 10, 0, 2, 357, 0))

            def waiting() -> list:
                return [(r["vmid"], r["action"], r["context"]) for r in store.by_state("approved")]
            for other in (time.struct_time((2026, 12, 23, 5, 0, 0, 2, 357, 0)), time.struct_time((2026, 12, 24, 4, 0, 0, 3, 358, 0))):
                await store.maintenance_step(other)
                assert not waiting(), "wrong time"
            await store.maintenance_step(wednesday)
            await store.maintenance_step(wednesday)
            assert waiting() == [(105, {"verb": "update"}, {"plan": True})], "one after the other"
            claimed = store.claim()
            store.finish(claimed["id"], True, {"exit_code": 0})
            store = module.Store(path, b"x", guests.Guests("", CONFIG / "pve.pem"))  # restart in between
            await store.maintenance_step(wednesday)
            assert [w[0] for w in waiting()] == [121]
            store.finish(store.claim()["id"], False, {"error": "x"})
            await store.maintenance_step(wednesday)
            done = store.history("important")["items"][0]
            assert done["verb"] == "maintenance" and done["detail"] == {"ok": 1, "failed": 1} and not done["ok"], done
            await store.maintenance_step(wednesday)
            assert not waiting(), "once a day"
    asyncio.run(run())


def test_create(b: Browser) -> None:
    """New containers only in their own pool, from what the admin has allowed."""
    denied(server.create_container, "new-app", "local:vztmpl/debian-13.tar.zst", "local-lvm", "x")
    FakeProxmox.extras, FakeProxmox.create = True, True
    said = denied(server.create_container, "new-app", "", "", "x")
    assert "local-lvm" not in said and "backups:vztmpl/debian-13.tar.zst" in said, said
    args = ("new-app", "backups:vztmpl/debian-13.tar.zst", "local-lvm", "Für Paperless")
    assert "vmbr0" in denied(server.create_container, *args, bridge="vmbr9")
    for bad in ({"cores": 99}, {"memory_mib": 1}, {"disk_gib": 9999}, {"vlan": 5000}):
        denied(server.create_container, *args, **bad)
    denied(server.create_container, "immich", *args[1:])
    denied(server.create_container, "a b;c", *args[1:])
    for template, storage, want in (("local:vztmpl/debian-13.tar.zst", "", "--add create --storage local`"), ("debian-12.tar.zst", "", "backups:vztmpl/debian-13.tar.zst"),
                                    (args[1], "tank", "--add create --storage tank`"), ("backups:vztmpl/nope.tar.zst", "", "is not on backups")):
        assert want in (said := denied(server.create_container, "new-app", template, storage, "x")), said
    can = {"templates": ["a:vztmpl/x.tar.zst", "b:vztmpl/x.tar.zst"], "template_storages": ["a", "b"], "storages": ["c", "d"]}
    assert "a:vztmpl/x.tar.zst, b:vztmpl" in denied(guests.Guests.pick_template, "x.tar.zst", can) and denied(guests.Guests.pick_storage, "", can) == "Choose a storage: c, d"
    empty = {"templates": [], "template_storages": [], "storages": []}
    assert "--add create`" in denied(guests.Guests.pick_template, "x.tar.zst", empty) and "--add create`" in denied(guests.Guests.pick_storage, "", empty)
    assert "download" in denied(guests.Guests.pick_template, "x.tar.zst", {**empty, "template_storages": ["a"]})
    res = server.create_container("new-app", "debian-13.tar.zst", "", "Für Paperless", vlan=20)  # the file name is enough, and there is only one storage
    row = pending(b)
    assert res["vmid"] == row["vmid"] == 131 and row["context"]["bridge"] == "vmbr0" and row["category"] == "create", (res, row)
    assert row["action"]["template"] == args[1] and row["action"]["storage"] == "local-lvm", row
    done = allow(b, res, 131)
    sent = FakeProxmox.writes[-1][2]
    assert sent["unprivileged"] == "1" and sent["pool"] == "ai" and sent["net0"] == "name=eth0,bridge=vmbr0,ip=dhcp,tag=20" and "password" not in sent, sent
    assert done["vmid"] == 131 and "connects it" in done["note"] and any(g["vmid"] == 131 for g in b.call("/api/state")[1]["guests"]), done
    assert b.post("/api/rule", vmid=0, category="create", mode="auto", password=PASSWORD) == (400, "invalid")
    allow(b, server.set_start_at_boot(110, True, "x"), 110)
    assert FakeProxmox.writes[-1][2]["onboot"] == "1" and "already" in denied(server.set_start_at_boot, 110, True, "x")
    # find_features works even when the gateway is the only guest, ignores inactive/failing template storages, and an empty second node never clobbers the first
    saved_guests, saved_nodes, saved_storages = dict(FakeProxmox.guests), list(FakeProxmox.nodes), dict(FakeProxmox.storages)
    try:
        FakeProxmox.guests = {199: saved_guests[199]}
        g = guests.Guests(FakeProxmox.token, CONFIG / "pve.pem")
        asyncio.run(g.refresh(force=True))
        assert g.features["backup"] == ["backups"] and g.features["create"]["node"] == "pve" and g.features["create"]["storages"] == ["local-lvm"], g.features
        FakeProxmox.nodes = [{"node": "a-empty", "status": "online"}, {"node": "pve", "status": "online"}, {"node": "z-empty", "status": "online"}]
        FakeProxmox.storages = {"pve": [{"storage": "local-lvm", "content": "rootdir", "active": 1, "avail": 50 * 1024 ** 3},
                                        {"storage": "broken-tpl", "content": "vztmpl", "active": 1},
                                        {"storage": "backups", "content": "backup,vztmpl", "active": 0}]}
        asyncio.run(g.refresh(force=True))
        assert g.features["create"]["node"] == "pve" and g.features["create"]["storages"] == ["local-lvm"] and g.features["create"]["template_storages"] == [] and g.features["backup"] == ["backups"], g.features
    finally:
        FakeProxmox.guests, FakeProxmox.nodes, FakeProxmox.storages = saved_guests, saved_nodes, saved_storages
    FakeProxmox.guests.pop(131)
    FakeProxmox.writes.clear()


def test_backup_test(b: Browser) -> None:
    """Restore the newest backup as a copy, start it without network, and delete only what carries the mark of this test."""
    module, writes = load("web_restore", ROOT / "web.py"), FakeProxmox.writes
    FakeProxmox.extras = FakeProxmox.create = True
    writes.clear()
    assert "no backup of guest 110" in denied(server.test_backup, 110, "x")
    b.post(f"/api/requests/{server.test_backup(105, 'x')['job_id']}", decision="deny")
    assert server.ask_website("backups")["backups"]["105"] == {"ts": 300, "storage": "backups", "size_gib": 2.0, "verified": None, "protected": False}

    async def run() -> None:
        with mock.patch.object(module, "STATE", TMP), mock.patch.object(module, "CONFIG", CONFIG), mock.patch.object(guests, "TEST_RUN_SECONDS", 0):
            store = module.Store(TMP / "restore.sqlite", b"x", guests.Guests(FakeProxmox.token, CONFIG / "pve.pem"))
            await store.guests.refresh(force=True)

            async def test() -> dict:
                request_id = await store.test_next()
                await asyncio.gather(*store.tasks)
                return store.get(request_id)
            row = await test()
            assert row["vmid"] == 105 and row["state"] == "done" and row["result"]["started"], row
            order = [(w[0], w[1].partition("131")[2]) for w in writes]
            assert order == [("POST", ""), ("PUT", "/config"), ("PUT", "/config"), ("POST", "/status/start"), ("POST", "/status/stop"), ("DELETE", "?purge=1")], writes
            restore, isolate = writes[0][2], writes[2][2]
            assert restore["ostemplate"] == "backups:backup/x-300.tar.zst" and restore["pool"] == "ai" and restore["start"] == "0" and restore["unique"] == "1", restore
            assert isolate["net0"].endswith("link_down=1") and isolate["onboot"] == "0" and 131 not in FakeProxmox.guests and 105 in FakeProxmox.guests
            assert store.db.execute("SELECT ok FROM tests WHERE vmid=105").fetchone()[0] == 1 and not store.db.execute("SELECT 1 FROM copies").fetchone()
            assert store.report(30)["changes"]["guest-test-backup"]["done"] == 1 and store.report(30)["backup_tests"][0]["ok"]
            # A copy that does not run is a problem until a test succeeds
            FakeProxmox.broken_copy = True
            store.db.execute("DELETE FROM tests")
            assert (await test())["state"] == "failed" and 131 not in FakeProxmox.guests
            assert [(p["code"], p["vmid"], p["level"]) for p in store.problems()] == [("backup_test", 105, "critical")]
            FakeProxmox.broken_copy = False
            store.db.execute("DELETE FROM tests")
            assert (await test())["state"] == "done" and not store.problems()
            # Proxmox refuses the copy: that says nothing about the backup
            FakeProxmox.fail_task = "Only root can pass arbitrary filesystem paths."
            store.db.execute("DELETE FROM tests")
            assert (await test())["state"] == "failed" and not store.problems()
            FakeProxmox.fail_task = ""
            # A leftover copy goes away later. A guest without the right mark never does, whatever the table says
            for vmid, text in ((131, "gateway-test-" + "a" * 16), (300, "my VM")):
                kind = "lxc" if vmid == 131 else "qemu"
                FakeProxmox.guests.setdefault(vmid, {"type": kind, "name": "x", "status": "stopped", "config": {}})["config"]["description"] = text
                store.db.execute("INSERT OR REPLACE INTO copies VALUES (?,?,?,?)", (vmid, "pve", kind, "gateway-test-" + "a" * 16))
            store.db.execute("INSERT INTO copies VALUES (105,'pve','lxc','')")
            store.db.execute("INSERT INTO copies VALUES (888,'pve','lxc',?)", ("gateway-test-" + "b" * 16,))
            # A running root-exec mentioning "guest-test-backup" must not block backup tests or cleanup
            store.db.execute("INSERT INTO requests (id, vmid, category, action, reason, state, auto, created, context) VALUES (?,?,?,?,?,?,?,?,?)",
                             ("r" * 16, 105, "root", json.dumps({"verb": "root-exec", "command": "echo guest-test-backup"}), "", "running", 0, time.time(), "{}"))
            await store.delete_old_copies()
            store.db.execute("DELETE FROM requests WHERE id=?", ("r" * 16,))
            assert [r["vmid"] for r in store.db.execute("SELECT vmid FROM copies ORDER BY vmid")] == [105, 300], "a copy that is gone is forgotten"
            assert 131 not in FakeProxmox.guests and {105, 300} <= set(FakeProxmox.guests)
            # A VM backup test picks an images-capable allowed storage (vm-store), not a rootdir-only one
            saved_backups = dict(FakeProxmox.backups_for)
            try:
                FakeProxmox.backups_for = {**saved_backups, "300": [400]}
                writes.clear()
                row = await test()
                assert row["vmid"] == 300 and row["state"] == "done" and row["result"]["started"], row
                assert writes[0][1] == "nodes/pve/qemu" and writes[0][2]["storage"] == "vm-store" and writes[0][2]["archive"] == "backups:backup/x-400.tar.zst", writes[0]
            finally:
                FakeProxmox.backups_for = saved_backups
    asyncio.run(run())
    assert server.get_report(30)["changes"] and denied(server.get_report, 0)
    writes.clear()


def test_freeze(b: Browser) -> None:
    res = server.update_app(105)
    assert b.post("/api/freeze", on=True) == (200, None)
    assert "FROZEN" in denied(server.restart_service, 105, "nginx") and "FROZEN" in denied(server.run_in_container, 105, "id")
    assert b.post(f"/api/requests/{res['job_id']}", decision="allow") == (409, "frozen")
    assert b.post("/api/freeze", on=False) == (403, "password_wrong")
    assert b.post("/api/freeze", on=False, password=PASSWORD) == (200, None)
    (CONFIG / "FREEZE").write_text("{}")
    assert b.post("/api/freeze", on=False, password=PASSWORD) == (409, "frozen_by_cli")
    (CONFIG / "FREEZE").unlink()
    b.post(f"/api/requests/{res['job_id']}", decision="deny")
    assert server.restart_service(105, "nginx")["healthy"]


def test_guessing(b: Browser) -> None:
    other = Browser()
    answers = [other.post("/api/login", password=f"guess{i}")[1] for i in range(7)]
    assert answers[-1] == "password_locked" and "password_wrong" in answers, answers
    assert other.post("/api/login", password=PASSWORD) == (429, "password_locked"), "locked also for the right one"
    assert b.call("/api/state")[0] == 200, "an open session goes on"
    b.post("/api/logout")
    assert b.call("/api/state")[0] == 401


def test_down() -> None:
    web.terminate()
    web.wait(10)
    before = len(ran)
    assert "proxmox-mcp-web" in denied(server.restart_service, 105, "nginx") and len(ran) == before, "no answer means no"


def example_data() -> None:
    server.restart_service(105, "immich-web")
    if "--no-snapshot" in sys.argv:
        FakeProxmox.guests[105]["no_snapshots"] = True
    server.audit("exec", 110, True, {"cmd_preview": "df -h /", "rc": 0})
    server.update_app(105)
    server.set_guest_resources(300, os.environ.get("REASON2", "Home Assistant nutzt seit Tagen fast den ganzen Speicher."), memory_mib=4096)
    server.run_as_root(105, "cp /opt/app/config.yml /opt/app/config.yml.bak\nsed -i 's/^workers: .*/workers: 2/' /opt/app/config.yml\nsystemctl restart app",
                       os.environ.get("REASON", "Die App braucht zu viel Speicher. Ich möchte die Zahl der gleichzeitigen Prozesse von 8 auf 2 senken."))


def main() -> int:
    b = Browser()
    wait_for(lambda: b.call("/")[0] == 200, "website start")
    threading.Thread(target=server.approval_worker, daemon=True).start()
    if "--serve" in sys.argv:
        example_data()
        print(f"https://127.0.0.1:{PORT}  password: {PASSWORD}", flush=True)
        return web.wait()
    try:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test(b) if test.__code__.co_argcount else test()
                print(f"[PASS] web: {name[5:]}", flush=True)
    finally:
        web.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
