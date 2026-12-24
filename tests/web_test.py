#!/usr/bin/env python3
"""Website and approvals end to end: the real web.py over HTTPS, the real server.py tools and the real signature check
of ct-ops-broker. Only SSH into a container is replaced, and Proxmox by a small HTTPS server with the same paths.

    pip install 'mcp>=1,<2' uvicorn && python3 tests/web_test.py
    python3 tests/web_test.py --serve    # keep the website running with example data, password: test-password
"""
import asyncio
import base64
import http.client
import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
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
    writes: list[tuple] = []
    snapshots: dict[int, list] = {105: [], 121: []}
    fail_task = ""

    def answer(self, data, status: int = 200, reason: str = "") -> None:
        raw = json.dumps(data).encode()
        self.send_response(status, reason or None)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self) -> None:
        body = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
        params, path = {k: v[0] for k, v in body.items()}, urllib.parse.unquote(self.path.removeprefix("/api2/json/"))
        if self.headers["Authorization"] != f"PVEAPIToken={self.token}":
            return self.answer({"data": None}, 401)
        if "/offline/" in path:
            return self.answer({"data": None}, 595, "No route to host")
        if path == "cluster/resources?type=vm":
            return self.answer({"data": [{"vmid": v, "node": g.get("node", "pve"), **{k: x for k, x in g.items() if k not in ("config", "node", "no_snapshots")}} for v, g in self.guests.items()]})
        parts = path.split("/")
        if parts[2] == "tasks":
            return self.answer({"data": {"status": "stopped", "exitstatus": self.fail_task or "OK"}})
        guest = self.guests[int(parts[3])]
        assert parts[2] == guest["type"], path
        if self.command == "GET" and parts[4].startswith("feature"):
            return self.answer({"data": {"hasFeature": 0 if guest.get("no_snapshots") else 1}})
        if parts[4] == "snapshot":
            snaps = self.snapshots.setdefault(int(parts[3]), [])
            if self.command == "GET":
                return self.answer({"data": [*snaps, {"name": "current"}]})
            FakeProxmox.writes.append((self.command, path, params))
            if self.command == "DELETE":
                snaps[:] = [s for s in snaps if s["name"] != parts[5]]
            elif not self.fail_task:
                snaps.append({"name": params["snapname"], "snaptime": time.time()})
            return self.answer({"data": "UPID:pve:0:0:0:x:1:ai-control@pve!gw:"})
        if self.command == "GET":
            return self.answer({"data": guest["config"] if parts[4] == "config" else [{"key": "memory", "value": 2048, "pending": 4096}]})
        FakeProxmox.writes.append((self.command, path, params))
        if parts[4] == "config":
            if params.pop("digest") != guest["config"]["digest"]:
                return self.answer({"data": None}, 500, "detected modified configuration - file changed by other user? Try again.")
            guest["config"].update(params)
            return self.answer({"data": None})
        if not self.fail_task:
            guest["status"] = "running" if parts[5] in ("start", "reboot") else "stopped"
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
        PUSHED.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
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
ENV = {**os.environ, "MCP_NTFY_SERVER": f"http://127.0.0.1:{ntfy.server_port}", "PVE_HOST": "127.0.0.1", "PVE_PORT": str(proxmox.server_port), "PVE_SERVER_HOSTNAME": "127.0.0.1", "PVE_AGENT_CONFIG_DIR": str(CONFIG), "CREDENTIALS_DIRECTORY": str(CREDS), "STATE_DIRECTORY": str(STATE),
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
    assert {g["vmid"]: g["rules"] for g in state["guests"]}[300] == {"start": "ask", "stop": "ask", "resources": "ask"}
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


def test_connect(b: Browser) -> None:
    """The blocks for macOS and Linux run for real, in an empty home with stand-ins for the programs."""
    assert Browser().call("/api/connect?client=codex&system=linux")[0] == 401, "contains the password of the AI"
    assert b.call("/api/connect?client=x&system=linux")[0] == 400
    ca, bearer = (CONFIG / "mcp-ca.crt").read_text().strip(), "b" * 64
    for client in connect.CLIENTS:
        for system in connect.SYSTEMS:
            for lang in ("de", "en"):
                status, guide, _ = b.call(f"/api/connect?client={client}&system={system}&lang={lang}")
                assert status == 200 and guide["secret"] == bearer and all(s["title"] for s in guide["steps"]), guide
                links = "".join(base64.b64decode(q["config"][0]).decode() if "config" in (q := urllib.parse.parse_qs(urllib.parse.urlsplit(s.get("link", "")).query)) else "" for s in guide["steps"])
                assert bearer in str(guide["steps"]) + links and any(ca in s.get("code", "") for s in guide["steps"]), (client, system)
            if system == "windows" or client == "other" or client == "desktop" and not shutil.which("node"):
                continue
            home = Path(tempfile.mkdtemp(dir=TMP))
            (home / "bin").mkdir()
            for name in ("claude", "codex", "pi", "vibe", "launchctl", "security"):
                (home / "bin" / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "$HOME/calls"\n')
                (home / "bin" / name).chmod(0o755)
            (home / ".bashrc").write_text("alias keep=this\n")
            (settings := home / ".config/Claude/claude_desktop_config.json").parent.mkdir(parents=True)
            settings.write_text('{"theme": "dark", "mcpServers": {"other": {"command": "x"}}}')
            code = next(s["code"] for s in guide["steps"] if "code" in s)
            for _ in range(2):  # pasting twice must not leave anything twice
                p = subprocess.run(["bash", "-c", code], capture_output=True, text=True,
                                   env={"HOME": str(home), "PATH": f"{home}/bin:{os.environ['PATH']}", "SHELL": "/bin/bash"})
                assert p.returncode == 0, (client, system, p)
            assert (home / connect.CA_FILE).read_text().strip() == ca
            rc = (home / ".bashrc").read_text()
            assert rc.startswith("alias keep=this\n") and rc.count("NODE_EXTRA_CA_CERTS") == (client in ("claude-code", "pi")), rc
            if client in ("codex", "vibe"):
                env = (home / f".{client}/.env").read_text().splitlines()
                assert env == [f"SSL_CERT_FILE='{home}/{connect.CA_FILE}'", f"PROXMOX_MCP_BEARER={bearer}"], env
            if client == "desktop":
                config = json.loads(settings.read_text())
                assert config["theme"] == "dark" and set(config["mcpServers"]) == {"other", "proxmox"}, config
                assert config["mcpServers"]["proxmox"]["env"]["AUTH"] == f"Bearer {bearer}"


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
