"""Website of the gateway: the admin sees what the AI wants to do and allows or denies it.

Runs as its own user, separate from the MCP server that the AI talks to:
- The MCP server hands in requests over a Unix socket and gets back a decision. It cannot decide anything itself.
- Only this process can read the approval key. For app updates and root commands it signs the exact action, and the
  broker inside the container checks that signature (see check_approval in ct-ops-broker).
"""
import asyncio
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import sqlite3
import time
import unicodedata
import urllib.request
from pathlib import Path

import connect
import guests as pve
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

CONFIG = Path(os.environ.get("PVE_AGENT_CONFIG_DIR", "/etc/proxmox-mcp"))
CREDS = Path(os.environ["CREDENTIALS_DIRECTORY"])
STATE = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/proxmox-mcp-web"))
SOCKET = Path(os.environ.get("MCP_WEB_SOCKET", "/run/proxmox-mcp-web/requests.sock"))
STATIC = Path(__file__).resolve().parent / "web"

BIND_HOST = os.environ.get("MCP_BIND_HOST", "0.0.0.0")
PORT = int(os.environ.get("MCP_WEB_PORT") or "8444")
HOST_IP = os.environ.get("MCP_HOST_IP", "127.0.0.1").strip()
# More names for this website, e.g. behind a reverse proxy: "gateway.lan:8444"
HOSTS = {f"{HOST_IP}:{PORT}", f"127.0.0.1:{PORT}", f"localhost:{PORT}",
         *(h.strip().lower() for h in os.environ.get("MCP_WEB_HOSTS", "").split(",") if h.strip())}
LAN = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
_clients = os.environ.get("MCP_WEB_CLIENTS", "lan").strip() or "lan"
CLIENTS = None if _clients == "*" else [ipaddress.ip_network(c) for c in (
    "127.0.0.0/8", *(LAN if _clients == "lan" else (c.strip() for c in _clients.split(",") if c.strip())))]

PENDING_SECONDS = 24 * 3600   # how long a question stays open
APPROVED_SECONDS = 600        # how long an answer is valid
SESSION_SECONDS = 12 * 3600   # without activity
MAX_PENDING = 30
KEEP_REQUESTS = 500
KEEP_EVENTS = 2000
MAX_LINE = 1_000_000
MAX_BODY = 16_384

# Category -> (default, allowed answers of the admin). Root commands are never automatic.
CATEGORIES = {
    "restart": ("auto", ("auto", "ask", "never")),
    "system": ("auto", ("auto", "ask", "never")),
    "app": ("ask", ("auto", "ask", "never")),
    "root": ("ask", ("ask", "never")),
    # Containers and VMs from the outside, also those that are not connected
    "start": ("ask", ("auto", "ask", "never")),
    "stop": ("ask", ("ask", "never")),
    "resources": ("ask", ("ask", "never")),
}
GUEST_CATEGORIES = ("start", "stop", "resources")
STRICTNESS = {"auto": 0, "ask": 1, "never": 2, "off": 0, "on": 1}
# Snapshot before larger changes. on: make one without a question, ask: the admin chooses with every approval, off: never.
# A change that runs without a question gets one whenever that is possible, unless it is off.
SNAPSHOT_MODES = ("on", "ask", "off")
SNAPSHOT_SECONDS = 3 * 86400  # then a snapshot made by this website is deleted, it would grow with every change
NTFY_SERVER = (os.environ.get("MCP_NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
NOTIFY_TEXT = {"de": ("Deine KI wartet auf eine Freigabe.", "Ansehen"), "en": ("Your AI is waiting for an approval.", "Take a look")}
NOTIFY_PAUSE = 30
ID_RE = re.compile(r"[a-f0-9]{16}")
OPEN_STATES = ("pending", "approved", "running")


def category_of(action: dict) -> str:
    """The category follows from the action itself, never from what the MCP server claims."""
    verb = action.get("verb")
    if verb == "root-exec":
        return "root"
    if verb == "app-update" or verb == "compose" and action.get("action") == "up":
        return "app"
    if verb == "restart" or verb == "compose" and action.get("action") == "restart":
        return "restart"
    if verb in ("update", "repair", "cleanup") or verb == "compose" and action.get("action") == "pull":
        return "system"
    if verb == "guest-power":
        return "start" if action.get("action") == "start" else "stop"
    if verb == "guest-resources":
        return "resources"
    raise ValueError("Unknown action")


FIELDS = {"update": set(), "repair": set(), "app-update": set(), "restart": {"service"}, "cleanup": {"target", "dry_run"},
          "compose": {"project", "action", "service"}, "root-exec": {"command"},
          "guest-power": {"action"}, "guest-resources": {"memory", "cores"}}


def wants_snapshot(action: dict) -> bool:
    verb = action["verb"]
    return verb in ("update", "repair", "app-update", "root-exec") or verb == "compose" and action.get("action") == "up"


def has_hidden_text(text: str) -> bool:
    """Characters that make a command look different from what it does: control, direction and invisible ones."""
    return any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Zl", "Zp") and c not in "\n\t"
               or c in "\u115f\u1160\u3164\uffa0" for c in text)


def validate_action(action) -> dict:
    if not isinstance(action, dict) or action.get("verb") not in FIELDS or set(action) - {"verb"} - FIELDS[action["verb"]]:
        raise ValueError("Unknown action")
    if action["verb"].startswith("guest-"):
        pve.validate(action)
        return action
    for key, value in action.items():
        if not isinstance(value, bool if key == "dry_run" else str) or isinstance(value, str) and len(value) > 4000:
            raise ValueError(f"Invalid {key}")
        if isinstance(value, str) and (has_hidden_text(value) or key != "command" and "\n" in value):
            raise ValueError(f"{key} contains hidden or control characters, they are not allowed")
    if action["verb"] == "root-exec" and not action.get("command", "").strip():
        raise ValueError("Empty command")
    category_of(action)
    return action


def container_key(master: bytes, vmid: int) -> str:
    """Own key per container: root in one container cannot sign for another. Same in pve-mcp."""
    return hmac.new(master, f"ct:{vmid}".encode(), hashlib.sha256).hexdigest()


def sign(key: str, request_id: str, action: dict, expires: int) -> str:
    """Same in ct-ops-broker."""
    text = json.dumps({"id": request_id, "job": action, "expires": expires}, sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()


def check_password(password: str, stored: str) -> bool:
    """stored: scrypt$<salt>$<hash>, written by `pve-mcp web-password`."""
    try:
        kind, salt, want = stored.strip().split("$")
        have = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=2 ** 14, r=8, p=1)
        return kind == "scrypt" and hmac.compare_digest(have, base64.b64decode(want))
    except (ValueError, TypeError):
        return False


class Store:
    """Requests, rules and history. Only used from the event loop, so there is no locking."""

    def __init__(self, path: Path, master: bytes, guests: pve.Guests):
        self.master = master
        self.guests = guests
        self.tasks: set[asyncio.Task] = set()
        self.pushed = -1000.0
        self.push_problem = ""
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        os.chmod(path, 0o600)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, vmid INTEGER, category TEXT, action TEXT, reason TEXT,
                state TEXT, auto INTEGER, created REAL, decided REAL, finished REAL, result TEXT);
            CREATE INDEX IF NOT EXISTS by_state ON requests (state);
            CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY, ts REAL, verb TEXT, vmid INTEGER, ok INTEGER, detail TEXT);
            CREATE TABLE IF NOT EXISTS snapshots (vmid INTEGER, name TEXT, created REAL, PRIMARY KEY (vmid, name));
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS rules (vmid INTEGER, category TEXT, mode TEXT, PRIMARY KEY (vmid, category));
        """)
        if "context" not in [r["name"] for r in self.db.execute("PRAGMA table_info(requests)")]:
            self.db.execute("ALTER TABLE requests ADD COLUMN context TEXT")
        # Guest actions run in this process, so a restart has cut them off
        marks = ",".join("?" * len(GUEST_CATEGORIES))
        self.db.execute(f"UPDATE requests SET state='failed', finished=?, result=? WHERE state='running' AND category IN ({marks})",
                        (time.time(), json.dumps({"error": "The website was restarted during this action, look at the guest in Proxmox"}), *GUEST_CATEGORIES))
        self.db.commit()
        self.changed = asyncio.Event()

    def notify(self) -> None:
        self.db.commit()
        self.changed.set()
        self.changed = asyncio.Event()

    async def wait_change(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self.changed.wait(), max(0.0, seconds))
        except TimeoutError:
            pass

    def containers(self) -> dict[int, dict]:
        try:
            data = json.loads((CONFIG / "targets.json").read_text(encoding="utf-8")).get("containers", {})
        except (OSError, ValueError, AttributeError):
            return {}
        return {int(k): v for k, v in data.items() if str(k).isdigit() and isinstance(v, dict)
                and v.get("access") in ("unprivileged", "ops")}

    def mode(self, vmid: int, category: str) -> str:
        entry = self.containers().get(vmid)
        if category in GUEST_CATEGORIES:
            if vmid not in self.guests.known:
                return "never"
        elif not entry or entry.get("access") != "ops":
            return "never"
        row = self.db.execute("SELECT mode FROM rules WHERE vmid=? AND category=?", (vmid, category)).fetchone()
        if row and row["mode"] in CATEGORIES[category][1]:
            return row["mode"]
        if category == "root" and entry and entry.get("shell") is False:  # "fixed actions only" was the choice
            return "never"
        return CATEGORIES[category][0]

    def rules(self, vmid: int) -> dict[str, str]:
        """The rules that make sense for this guest."""
        entry = self.containers().get(vmid)
        ops = bool(entry and entry["access"] == "ops")
        rules = {c: self.mode(vmid, c) for c in CATEGORIES if (vmid in self.guests.known if c in GUEST_CATEGORIES else ops)}
        return rules | ({"snapshot": self.snapshot_mode(vmid)} if ops else {})

    def snapshot_mode(self, vmid: int) -> str:
        row = self.db.execute("SELECT mode FROM rules WHERE vmid=? AND category='snapshot'", (vmid,)).fetchone()
        return row["mode"] if row else "ask"

    async def snapshot(self, request_id: str) -> dict:
        """Asked by the MCP server right before it starts an allowed change."""
        row = self.get(request_id)
        if not row or row["state"] != "running" or row["category"] in GUEST_CATEGORIES:
            raise ValueError("Snapshots belong to an allowed change that is about to start")
        snap = await self.snapshot_for(row)
        if snap.get("created"):
            self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)", (row["vmid"], snap["name"], time.time()))
        self.db.execute("UPDATE requests SET context=? WHERE id=?", (json.dumps({**row["context"], "snapshot": snap}), request_id))
        self.notify()
        return {"snapshot": snap}

    async def snapshot_for(self, row: dict) -> dict:
        """The admin decides: a snapshot is recommended, never forced."""
        if not wants_snapshot(row["action"]):
            return {"name": None, "note": "Not needed for this action"}
        choice = row["context"].get("snapshot_choice")
        if choice == "skip" or not choice and self.snapshot_mode(row["vmid"]) == "off":
            return {"name": None, "note": "The admin has chosen to run this without a snapshot"}
        found = await self.guests.snapshot_state(row["vmid"])
        if found["state"] == "recent":
            return {"name": found["name"], "created": False, "age_hours": found["age_hours"]}
        if found["state"] == "possible":
            return {"name": await self.guests.make_snapshot(row["vmid"], row["action"]["verb"]), "created": True, "age_hours": 0.0}
        if found["reason"] in ("setup", "storage") and not choice:
            return {"name": None, "note": "Snapshots are not set up" if found["reason"] == "setup" else "The storage cannot make snapshots"}
        raise RuntimeError(f"The snapshot before the change was not possible: {found.get('detail') or found['reason']}")

    async def delete_old_snapshots(self) -> None:
        for row in self.db.execute("SELECT * FROM snapshots WHERE created<?", (time.time() - SNAPSHOT_SECONDS,)).fetchall():
            try:
                await self.guests.delete_snapshot(row["vmid"], row["name"])
            except RuntimeError as exc:
                if time.time() - row["created"] < 10 * SNAPSHOT_SECONDS and "not exist" not in str(exc):
                    continue  # locked or offline: next time
            self.db.execute("DELETE FROM snapshots WHERE vmid=? AND name=?", (row["vmid"], row["name"]))
            self.db.commit()

    def setting(self, key: str, value: str | None = None) -> str:
        if value is not None:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))
            self.db.commit()
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else ""

    async def push(self) -> None:
        """Message to the phone through ntfy. Says only that something waits, never what or where."""
        (message, label), url = NOTIFY_TEXT[self.setting("lang") or "en"], f"https://{HOST_IP}:{PORT}/#/requests"
        data = {"topic": self.setting("topic"), "title": "Proxmox Gateway", "message": message, "tags": ["shield"],
                "click": url, "actions": [{"action": "view", "label": label, "url": url, "clear": True}]}

        def send() -> None:
            req = urllib.request.Request(NTFY_SERVER, json.dumps(data).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as res:
                res.read(10_000)
        await asyncio.to_thread(send)

    def push_soon(self) -> None:
        if not self.setting("topic") or time.monotonic() - self.pushed < NOTIFY_PAUSE:
            return
        self.pushed = time.monotonic()

        async def run() -> None:
            try:
                await self.push()
                self.push_problem = ""
            except (OSError, ValueError) as exc:
                self.push_problem = pve.plain(exc)
        self.in_background(run())

    def in_background(self, work) -> None:
        task = asyncio.get_running_loop().create_task(work)
        self.tasks.add(task)  # the event loop keeps only a weak reference
        task.add_done_callback(self.tasks.discard)

    def set_modes(self, vmid: int, changes: dict[str, str]) -> None:
        # A profile and its audit entries must take effect together.
        with self.db:
            for category, mode in changes.items():
                self.db.execute("INSERT OR REPLACE INTO rules VALUES (?,?,?)", (vmid, category, mode))
                self._record("rule", vmid, True, {"category": category, "mode": mode})
        self.notify()

    def event(self, verb: str, vmid: int | None, ok: bool, detail: dict) -> None:
        self._record(verb, vmid, ok, detail)
        self.notify()

    def _record(self, verb: str, vmid: int | None, ok: bool, detail: dict) -> None:
        self.db.execute("INSERT INTO events (ts, verb, vmid, ok, detail) VALUES (?,?,?,?,?)",
                        (time.time(), verb[:60], vmid, int(ok), json.dumps(detail)[:2000]))
        self.db.execute("DELETE FROM events WHERE n <= (SELECT max(n) FROM events) - ?", (KEEP_EVENTS,))

    def expire(self) -> None:
        now = time.time()
        n = self.db.execute("UPDATE requests SET state='expired', finished=? WHERE state='pending' AND created<? "
                            "OR state='approved' AND decided<?", (now, now - PENDING_SECONDS, now - APPROVED_SECONDS)).rowcount
        if n:
            self.notify()

    def get(self, request_id: str) -> dict | None:
        self.expire()
        row = self.db.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
        return self.as_dict(row) if row else None

    @staticmethod
    def as_dict(row: sqlite3.Row) -> dict:
        d = dict(row)
        d["action"] = json.loads(d["action"])
        d["result"] = json.loads(d["result"]) if d["result"] else None
        d["context"] = json.loads(d["context"]) if d["context"] else {}
        d["auto"] = bool(d["auto"])
        return d

    def by_state(self, *states: str, limit: int = 100) -> list[dict]:
        self.expire()
        marks = ",".join("?" * len(states))
        return [self.as_dict(r) for r in self.db.execute(
            f"SELECT * FROM requests WHERE state IN ({marks}) ORDER BY created DESC LIMIT ?", (*states, limit))]

    def request(self, request_id: str, vmid: int, action: dict, reason: str, context: dict | None = None,
                ask: bool = False) -> dict:
        if not ID_RE.fullmatch(request_id) or type(vmid) is not int:
            raise ValueError("Invalid request")
        action = validate_action(action)
        category = category_of(action)
        text = json.dumps(action, sort_keys=True)
        mode = self.mode(vmid, category)
        if mode == "never":
            return {"id": request_id, "state": "denied", "detail": "The admin does not allow this action in this container"}
        if ask:  # normally without a question, but this time something speaks against it
            mode = "ask"
        self.expire()
        if mode == "ask":
            same = self.db.execute("SELECT id, state FROM requests WHERE vmid=? AND action=? AND state='pending'", (vmid, text)).fetchone()
            if same:  # asking twice does not make two questions
                return {"id": same["id"], "state": same["state"]}
            if self.db.execute("SELECT count(*) FROM requests WHERE state='pending'").fetchone()[0] >= MAX_PENDING:
                raise ValueError("Too many open requests, the admin has to answer them first")
        now = time.time()
        reason = "".join(" " if has_hidden_text(c) or c in "\n\t" else c for c in str(reason))[:500].strip()
        auto = mode == "auto"
        self.db.execute("INSERT INTO requests (id, vmid, category, action, reason, state, auto, created, decided, context) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (request_id, vmid, category, text, reason, "running" if auto else "pending", int(auto), now, now if auto else None,
                         json.dumps(context or {})))
        self.db.execute("DELETE FROM requests WHERE state NOT IN ('pending','approved','running') AND id NOT IN "
                        "(SELECT id FROM requests ORDER BY created DESC LIMIT ?)", (KEEP_REQUESTS,))
        self.notify()
        if not auto:
            self.push_soon()
        if auto and category in GUEST_CATEGORIES:
            self.start_guest_action(request_id)
            return {"id": request_id, "state": "running"}
        return {"id": request_id, "state": "approved", "approval": self.approval(request_id, vmid, action)} if auto \
            else {"id": request_id, "state": "pending"}

    def approval(self, request_id: str, vmid: int, action: dict) -> dict:
        expires = int(time.time()) + APPROVED_SECONDS
        return {"expires": expires, "mac": sign(container_key(self.master, vmid), request_id, action, expires)}

    def decide(self, request_id: str, allow: bool, snapshot: str | None = None) -> bool:
        self.expire()
        row = self.db.execute("SELECT * FROM requests WHERE id=? AND state='pending'", (request_id,)).fetchone()
        if not row or allow and self.mode(row["vmid"], row["category"]) == "never":
            return False
        now = time.time()
        here = row["category"] in GUEST_CATEGORIES
        if allow and snapshot:
            self.db.execute("UPDATE requests SET context=? WHERE id=?",
                            (json.dumps({**json.loads(row["context"] or "{}"), "snapshot_choice": snapshot}), request_id))
        self.db.execute("UPDATE requests SET state=?, decided=?, finished=? WHERE id=?",
                        (("running" if here else "approved") if allow else "denied", now, None if allow else now, request_id))
        self.event("allowed" if allow else "denied", row["vmid"], True, {"action": json.loads(row["action"])})
        if allow and here:
            self.start_guest_action(request_id)
        return True

    def start_guest_action(self, request_id: str) -> None:
        async def run() -> None:
            row = self.get(request_id)
            try:
                if frozen_by_web() or frozen_by_cli():
                    raise RuntimeError("The emergency stop is active")
                result = await self.guests.run(row["vmid"], row["action"], row["context"])
            except Exception as exc:  # whatever happens, the request must not stay open
                result = {"error": pve.plain(exc)}
            good = result.get("exit_code") == 0
            self.finish(request_id, good, result)
            self.event(row["action"]["verb"], row["vmid"], good, {"action": row["action"], "name": row["context"].get("name")})
        self.in_background(run())

    def claim(self) -> dict | None:
        """Next approved request. It can be claimed once: approved -> running."""
        if frozen_by_web() or frozen_by_cli():
            return None
        self.expire()
        row = self.db.execute("SELECT * FROM requests WHERE state='approved' ORDER BY decided LIMIT 1").fetchone()
        if not row:
            return None
        self.db.execute("UPDATE requests SET state='running' WHERE id=?", (row["id"],))
        self.notify()
        action = json.loads(row["action"])
        return {"id": row["id"], "vmid": row["vmid"], "action": action, "approval": self.approval(row["id"], row["vmid"], action)}

    def finish(self, request_id: str, ok: bool, result: dict) -> None:
        text = json.dumps(result)
        if len(text) > 100_000:
            text = json.dumps({"exit_code": result.get("exit_code"), "stdout": str(result.get("stdout", ""))[-20_000:],
                               "error": str(result.get("error", ""))[:2000] or None})
        self.db.execute("UPDATE requests SET state=?, finished=?, result=? WHERE id=? AND state='running'",
                        ("done" if ok else "failed", time.time(), text, request_id))
        self.notify()


# ==================== Emergency stop ====================

def freeze_file() -> Path:
    return STATE / "FREEZE"


def frozen_by_web() -> bool:
    return freeze_file().exists()


def frozen_by_cli() -> bool:
    try:
        os.stat(CONFIG / "FREEZE")
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return True


# ==================== Unix socket for the MCP server ====================

async def socket_reply(store: Store, req: dict) -> dict:
    op = req.get("op")
    if op == "request":
        action, context = validate_action(req.get("action")), None
        if category_of(action) in GUEST_CATEGORIES:
            context = await store.guests.prepare(req.get("vmid"), action)
        # Without a question there is nobody who could choose. So ask after all if the usual snapshot does not work.
        vmid, ask = req.get("vmid"), False
        if type(vmid) is int and wants_snapshot(action) and store.mode(vmid, category_of(action)) == "auto" and store.snapshot_mode(vmid) != "off":
            found = await store.guests.snapshot_state(vmid)
            ask = found["state"] == "impossible" and found["reason"] != "setup"
            context = {"no_snapshot": found} if ask else None
        return store.request(req.get("id", ""), vmid, action, req.get("reason", ""), context, ask)
    if op == "event":
        store.event(str(req.get("verb")), req.get("vmid") if type(req.get("vmid")) is int else None, bool(req.get("ok")),
                    req.get("detail") if isinstance(req.get("detail"), dict) else {})
        return {}
    if op == "finish":
        store.finish(str(req.get("id")), bool(req.get("ok")), req.get("result") if isinstance(req.get("result"), dict) else {})
        return {}
    if op == "snapshot":
        return await store.snapshot(str(req.get("id")))
    if op == "running":
        return {"requests": [{k: r[k] for k in ("id", "vmid", "action")} for r in store.by_state("running")
                             if r["category"] not in GUEST_CATEGORIES]}
    if op in ("wait", "claim"):
        deadline = time.monotonic() + min(60.0, max(0.0, float(req.get("wait", 0))))
        while True:
            if op == "claim":
                found = store.claim()
                if found:
                    return found
            else:
                row = store.get(str(req.get("id")))
                if row is None:
                    return {"state": "unknown"}
                if row["state"] not in OPEN_STATES:
                    return {k: row[k] for k in ("id", "vmid", "action", "state", "result")}
            left = deadline - time.monotonic()
            if left <= 0:
                return {} if op == "claim" else {k: row[k] for k in ("id", "vmid", "action", "state")}
            await store.wait_change(min(left, 10))
    raise ValueError("Unknown operation")


async def serve_socket(store: Store) -> asyncio.Server:
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = await asyncio.wait_for(reader.readline(), 10)
            try:
                res = await socket_reply(store, json.loads(line))
            except (ValueError, TypeError, AttributeError, RuntimeError, sqlite3.Error) as exc:
                res = {"error": str(exc)[:300]}
            writer.write(json.dumps(res).encode() + b"\n")
            await writer.drain()
        except (OSError, TimeoutError, ValueError):
            pass
        finally:
            writer.close()

    SOCKET.unlink(missing_ok=True)
    server = await asyncio.start_unix_server(handle, SOCKET, limit=MAX_LINE)
    # Everyone on the gateway may ask. Only this website answers.
    os.chmod(SOCKET, 0o666)
    return server


# ==================== HTTP ====================

class Sessions:
    def __init__(self, stored_password: str):
        self.stored = stored_password
        self.active: dict[str, float] = {}
        self.failures: dict[str, list[float]] = {}
        self.busy = asyncio.Semaphore(2)  # scrypt needs 16 MB each

    async def password_ok(self, ip: str, password) -> str | None:
        """None if correct, otherwise the reason. Slows down guessing per address and in total."""
        now = time.monotonic()
        self.failures = {k: r for k, v in self.failures.items() if (r := [t for t in v if now - t < 900])}
        if len(self.failures.get(ip, [])) >= 5 or sum(map(len, self.failures.values())) >= 50:
            return "locked"
        # Counted before the check, so that parallel guesses do not slip through
        self.failures.setdefault(ip, []).append(now)
        async with self.busy:
            good = isinstance(password, str) and len(password) <= 200 and await asyncio.to_thread(check_password, password, self.stored)
        if good:
            self.failures.pop(ip, None)
            return None
        return "wrong"

    def open(self) -> str:
        token = secrets.token_urlsafe(32)
        self.active[hashlib.sha256(token.encode()).hexdigest()] = time.monotonic()
        return token

    def valid(self, token: str | None) -> bool:
        now = time.monotonic()
        self.active = {k: t for k, t in self.active.items() if now - t < SESSION_SECONDS}
        key = hashlib.sha256((token or "").encode()).hexdigest()
        if key not in self.active:
            return False
        self.active[key] = now
        return True

    def close(self, token: str | None) -> None:
        self.active.pop(hashlib.sha256((token or "").encode()).hexdigest(), None)


COOKIE = "__Host-gateway"
FILES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/icon.svg": "icon.svg", "/inter.woff2": "inter.woff2"}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
}


def create_app(store: Store, sessions: Sessions) -> Starlette:
    def error(code: str, status: int) -> JSONResponse:
        return JSONResponse({"error": code}, status_code=status)

    async def invalid(_request: Request, _exc: Exception) -> JSONResponse:
        return error("invalid", 400)

    async def body(request: Request) -> dict:
        data = b""
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_BODY:
                raise ValueError("too large")
        parsed = json.loads(data)
        if not isinstance(parsed, dict):
            raise ValueError("not an object")
        return parsed

    async def confirm(request: Request, data: dict) -> JSONResponse | None:
        """Second password check for what an agent in control of the browser must not click by itself."""
        why = await sessions.password_ok(request.client.host, data.get("password"))
        return error("password_" + why, 429 if why == "locked" else 403) if why else None

    async def static(request: Request) -> Response:
        return FileResponse(STATIC / FILES[request.url.path])

    async def login(request: Request) -> Response:
        if fail := await confirm(request, await body(request)):
            store.event("login", None, False, {"ip": request.client.host})
            return fail
        store.event("login", None, True, {"ip": request.client.host})
        res = JSONResponse({"ok": True})
        res.set_cookie(COOKIE, sessions.open(), secure=True, httponly=True, samesite="strict", path="/")
        return res

    async def logout(request: Request) -> Response:
        sessions.close(request.cookies.get(COOKIE))
        return JSONResponse({"ok": True})

    async def state(_request: Request) -> Response:
        await store.guests.refresh()
        connected, containers = store.containers(), []
        for vmid, e in sorted(connected.items()):
            containers.append({
                "vmid": vmid, "name": str(e.get("name") or ""), "access": e["access"], "shell": e.get("shell") is not False,
                "app_update": e.get("app_update") is True, "logs": not e.get("deny_logs"), "journal": e.get("journal") is True,
                "protect": [str(p) for p in e.get("protect_paths") or []], "open": [str(p) for p in e.get("open_paths") or []],
                "compose": sorted(map(str, e.get("compose") or {})),
                "rules": store.rules(vmid), "type": "lxc", "status": store.guests.known.get(vmid, {}).get("status"),
            })
        others = [{"vmid": vmid, **{k: g[k] for k in ("name", "type", "status")}, "rules": store.rules(vmid)}
                  for vmid, g in sorted(store.guests.known.items()) if vmid not in connected]
        events = [{**dict(r), "detail": json.loads(r["detail"]) if r["detail"][-1:] == "}" else {}} for r in
                  store.db.execute("SELECT * FROM events ORDER BY n DESC LIMIT 200")]
        return JSONResponse({
            "now": time.time(), "frozen": "cli" if frozen_by_cli() else "web" if frozen_by_web() else None,
            # Oldest first: a new request must not move the buttons under the finger
            "pending": store.by_state("pending")[::-1], "running": store.by_state("approved", "running"),
            "recent": store.by_state("done", "failed", "denied", "expired", limit=50),
            "containers": containers, "guests": others, "guest_control": store.guests.configured, "guest_problem": store.guests.problem,
            "events": events,
            "ai_seen": any(e["verb"] not in ("login", "rule", "freeze", "unfreeze", "allowed", "denied") for e in events),
            "choices": {**{c: list(v[1]) for c, v in CATEGORIES.items()}, "snapshot": SNAPSHOT_MODES},
            "notify": {"topic": store.setting("topic"), "server": NTFY_SERVER, "problem": store.push_problem} if store.setting("topic") else None,
        })

    async def connect_guide(request: Request) -> Response:
        """The bearer is the password of the AI for the MCP server. The page shows it covered, but copies it."""
        q = request.query_params
        bearer = (CREDS / "bearer").read_text().strip()
        url = f"https://{HOST_IP}:{os.environ.get('MCP_PORT') or '8443'}/mcp"
        ca = (CONFIG / "mcp-ca.crt").read_text()
        return JSONResponse({**connect.guide(q.get("lang", "en"), url, ca, bearer), "secret": bearer})

    async def decide(request: Request) -> Response:
        data = await body(request)
        row = store.get(request.path_params["id"])
        if not row or data.get("decision") not in ("allow", "deny"):
            return error("gone", 409)
        allow = data["decision"] == "allow"
        if allow and (frozen_by_web() or frozen_by_cli()):
            return error("frozen", 409)
        if allow and row["category"] == "root" and (fail := await confirm(request, data)):
            return fail
        choice = data.get("snapshot")
        if choice not in (None, "make", "skip"):
            return error("invalid", 400)
        return JSONResponse({"ok": True}) if store.decide(row["id"], allow, choice) else error("gone", 409)

    async def way_back(request: Request) -> Response:
        """Before the admin allows something: is there a snapshot, or can there be one?"""
        row = store.get(request.path_params["id"])
        if not row or row["state"] != "pending":
            return error("gone", 409)
        mode = store.snapshot_mode(row["vmid"])
        if not wants_snapshot(row["action"]) or mode == "off":
            return JSONResponse({"ask": False})
        found = await store.guests.snapshot_state(row["vmid"])
        return JSONResponse({**found, "ask": found["state"] == "impossible" or found["state"] == "possible" and mode == "ask"})

    async def rule(request: Request) -> Response:
        data = await body(request)
        vmid = data.get("vmid")
        if type(vmid) is not int:
            return error("invalid", 400)
        current = store.rules(vmid)
        if "modes" in data:
            changes = data["modes"]
            if not isinstance(changes, dict) or not changes or "category" in data or "mode" in data:
                return error("invalid", 400)
            if data.get("before") != current:
                return error("rules_changed", 409)
        elif isinstance(data.get("category"), str):
            changes = {data["category"]: data.get("mode")}
        else:
            return error("invalid", 400)
        for category, mode in changes.items():
            if category not in current or mode not in (SNAPSHOT_MODES if category == "snapshot" else CATEGORIES[category][1]):
                return error("invalid", 400)
        if any(STRICTNESS[m] < STRICTNESS[current[c]] for c, m in changes.items()) and (fail := await confirm(request, data)):
            return fail
        if store.rules(vmid) != current:  # password verification can yield to another admin
            return error("rules_changed", 409)
        store.set_modes(vmid, changes)
        return JSONResponse({"ok": True})

    async def notify(request: Request) -> Response:
        data = await body(request)
        if data.get("test") is True and store.setting("topic"):
            try:
                await store.push()
            except (OSError, ValueError) as exc:
                store.push_problem = pve.plain(exc)
                return error("push", 502)
            store.push_problem = ""
        elif data.get("on") is True:
            # Whoever knows the topic can read the messages, so it is long and random
            store.setting("topic", store.setting("topic") or "proxmox-gateway-" + secrets.token_hex(10))
            store.setting("lang", "de" if data.get("lang") == "de" else "en")
        elif data.get("on") is False:
            store.setting("topic", "")
        else:
            return error("invalid", 400)
        return JSONResponse({"ok": True})

    async def freeze(request: Request) -> Response:
        data = await body(request)
        if data.get("on") is True:
            freeze_file().write_text(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "reason": "Website"}))
        else:
            if frozen_by_cli():
                return error("frozen_by_cli", 409)
            if fail := await confirm(request, data):
                return fail
            freeze_file().unlink(missing_ok=True)
        store.event("freeze" if data.get("on") is True else "unfreeze", None, True, {})
        return JSONResponse({"ok": True})

    app = Starlette(routes=[
        *(Route(path, static) for path in FILES),
        Route("/api/login", login, methods=["POST"]), Route("/api/logout", logout, methods=["POST"]),
        Route("/api/state", state), Route("/api/connect", connect_guide), Route("/api/requests/{id}", decide, methods=["POST"]), Route("/api/requests/{id}/snapshot", way_back),
        Route("/api/rule", rule, methods=["POST"]), Route("/api/freeze", freeze, methods=["POST"]),
        Route("/api/notify", notify, methods=["POST"]),
    ], exception_handlers={ValueError: invalid})

    async def guarded(scope, receive, send):
        if scope["type"] == "lifespan":
            return await app(scope, receive, send)
        if scope["type"] != "http":
            return None

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*(h for h in message["headers"] if h[0].lower() != b"cache-control"),
                                      *((k.lower().encode(), v.encode()) for k, v in HEADERS.items())]
            await send(message)

        request = Request(scope, receive)
        host, path = request.headers.get("host", "").lower(), request.url.path
        fail = None
        if CLIENTS is not None and not any(ipaddress.ip_address(request.client.host) in net for net in CLIENTS):
            fail = error("address", 403)
        elif host not in HOSTS:  # DNS rebinding
            fail = error("host", 421)
        elif request.method == "POST" and (request.headers.get("origin", "").lower() != f"https://{host}"
                                           or request.headers.get("content-type") != "application/json"):
            fail = error("origin", 403)
        elif path.startswith("/api/") and path != "/api/login" and not sessions.valid(request.cookies.get(COOKIE)):
            fail = error("login", 401)
        await (fail or app)(scope, receive, send_with_headers)

    return guarded


async def housekeeping(store: Store) -> None:
    while True:
        await asyncio.sleep(1800)
        await store.delete_old_snapshots()


async def main() -> None:
    guests = pve.Guests((CREDS / "guest_token").read_text(), CONFIG / "pve.pem")
    store = Store(STATE / "web.sqlite", (CREDS / "approval_key").read_bytes().strip(), guests)
    await guests.refresh()
    sessions = Sessions((CREDS / "web_password").read_text())
    socket_server = await serve_socket(store)
    server = uvicorn.Server(uvicorn.Config(
        create_app(store, sessions), host=BIND_HOST, port=PORT, proxy_headers=False, access_log=False, server_header=False,
        ssl_keyfile=str(CREDS / "key"), ssl_certfile=str(CONFIG / "server.crt")))
    store.in_background(housekeeping(store))
    async with socket_server:
        await server.serve()


if __name__ == "__main__":
    asyncio.run(main())
