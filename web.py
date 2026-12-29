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
import watch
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
GATEWAY_VMID = int(os.environ.get("MCP_GATEWAY_VMID") or 0)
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
KEEP_REQUESTS = 3000
KEEP_OUTPUT = 100             # newest requests that keep their full output
SHORT_OUTPUT = 2000
KEEP_EVENTS = 3000            # of each kind, so that reads and refusals never push out a decision
PAGE = 200
LOOP_SECONDS, LOOP_SAME = 600, 5      # the same automatic action again and again: ask
BUSY_SECONDS, BUSY_ACTIONS = 3600, 40  # many automatic actions in one guest: ask
GRANT_MINUTES = (60, 480)
MAX_CLIENTS = 20
MAX_LINE = 1_000_000
MAX_BODY = 16_384

# Category -> (default, allowed answers of the admin). Root commands are never automatic.
CATEGORIES = {
    "restart": ("auto", ("auto", "ask", "never")),
    "system": ("auto", ("auto", "ask", "never")),
    "app": ("ask", ("auto", "ask", "never")),
    "setup": ("ask", ("ask", "never")),
    "config": ("ask", ("ask", "never")),
    "root": ("ask", ("ask", "never")),
    # Containers and VMs from the outside, also those that are not connected
    "start": ("ask", ("auto", "ask", "never")),
    "stop": ("ask", ("ask", "never")),
    "resources": ("ask", ("ask", "never")),
    "save": ("ask", ("auto", "ask", "never")),
    "rollback": ("ask", ("ask", "never")),
    # Commands in a VM run as its administrator. Off until the admin turns it on for this VM
    "vm": ("never", ("ask", "never")),
    "create": ("ask", ("ask", "never")),
}
GUEST_CATEGORIES = ("start", "stop", "resources", "save", "rollback", "vm", "create")
AS_ROOT = ("root", "config")  # can change anything in the container: off with "fixed actions only"
WITH_PASSWORD = ("root", "config", "rollback", "vm")
DEFAULTS = 0                  # rules of this number apply to every guest without a rule of its own
STRICTNESS = {"auto": 0, "ask": 1, "never": 2, "off": 0, "on": 1}
# Snapshot before larger changes. on: make one without a question, ask: the admin chooses with every approval, off: never.
# A change that runs without a question gets one whenever that is possible, unless it is off.
SNAPSHOT_MODES = ("on", "ask", "off")
SNAPSHOT_SECONDS = 3 * 86400  # then a snapshot made by this website is deleted, it would grow with every change
# Called with every new problem, for example to start an AI agent. Only root on the gateway can set it
PROBLEM_HOOK = os.environ.get("MCP_PROBLEM_HOOK", "").strip()
NTFY_SERVER = (os.environ.get("MCP_NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
NOTIFY_TEXT = {"de": ("Deine KI wartet auf eine Freigabe.", "Ansehen"), "en": ("Your AI is waiting for an approval.", "Take a look")}
NOTIFY_PROBLEM = {"de": ("Dein Gateway hat ein Problem gefunden.", "Ansehen"), "en": ("Your gateway has found a problem.", "Take a look")}
NOTIFY_DONE = {"de": ("Die Wartung ist fertig: {ok} erfolgreich, {failed} fehlgeschlagen.", "Ansehen"), "en": ("Maintenance is done: {ok} successful, {failed} failed.", "Take a look")}
NOTIFY_PAUSE = 30
PROBLEM_PAUSE = 3600
CODE_RE = re.compile(r"[a-z_]{1,40}")
LEVELS = ("critical", "warning", "info")
MAX_NOTE = 4000
KEEP_NOTES = 20
MAX_APPS = 40
APP_RE = re.compile(r"(?:https?://[A-Za-z0-9.-]{1,200}(?::[0-9]{1,5})?(?:/[!-~]{0,300})?|tcp://[A-Za-z0-9.-]{1,200}:[0-9]{1,5})")
BACKUP_TEST_SECONDS = 8 * 3600  # more than an update
MAINTENANCE_SECONDS = 4 * 3600  # for one container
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
    if verb in ("service", "install"):
        return "setup"
    if verb in ("file-edit", "file-undo"):
        return "config"
    if verb == "guest-power":
        return "start" if action.get("action") == "start" else "stop"
    if verb in ("guest-resources", "guest-disk"):
        return "resources"
    if verb in ("guest-backup", "guest-test-backup") or verb == "guest-snapshot" and action.get("action") == "create":
        return "save"
    if verb == "guest-snapshot":
        return "rollback"
    if verb == "vm-exec":
        return "vm"
    if verb == "guest-create":
        return "create"
    if verb == "guest-options":
        return "start"
    raise ValueError("Unknown action")


FIELDS = {"update": set(), "repair": set(), "app-update": set(), "restart": {"service"}, "cleanup": {"target", "dry_run"},
          "compose": {"project", "action", "service"}, "root-exec": {"command"},
          "service": {"service", "action"}, "install": {"packages"}, "file-edit": {"path", "old", "new"}, "file-undo": {"edit"},
          "guest-power": {"action"}, "guest-resources": {"memory", "cores"}, "guest-disk": {"disk", "add_gib"},
          "guest-snapshot": {"action", "name"}, "guest-backup": {"storage"}, "vm-exec": {"command"},
          "guest-test-backup": set(), "guest-options": {"onboot"}, "guest-create": {"name", "template", "storage", "cores", "memory", "disk_gib", "bridge", "vlan"}}
LINES = ("command", "old", "new")  # fields that may have several lines


def wants_snapshot(action: dict) -> bool:
    verb = action["verb"]
    return verb in ("update", "repair", "app-update", "root-exec", "install", "vm-exec") or verb == "compose" and action.get("action") == "up"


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
        if isinstance(value, str) and (has_hidden_text(value) or key not in LINES and "\n" in value):
            raise ValueError(f"{key} contains hidden or control characters, they are not allowed")
    if action["verb"] in ("root-exec", "vm-exec") and not action.get("command", "").strip():
        raise ValueError("Empty command")
    category_of(action)
    return action


def event_kind(verb: str) -> str:
    """What an entry of the history is about, so that the page can filter it."""
    if verb == "login":
        return "login"
    if verb in ("rule", "grant", "client", "plan", "freeze", "unfreeze", "allowed", "denied"):
        return "decision"
    if verb.startswith("denied:") or verb == "snapshot-left":
        return "refused"
    if verb in ("problem", "problem-gone", "maintenance"):
        return "problem"
    if verb == "note":
        return "note"
    return "read"


# View of the history -> (condition for requests, condition for events)
VIEWS = {
    "important": ("1", "kind IN ('decision', 'refused', 'problem') OR kind='login' AND ok=0"),
    "changes": ("state IN ('done', 'failed', 'running', 'approved')", "kind='note'"),
    "decisions": ("auto=0", "kind='decision'"),
    "errors": ("state='failed'", "ok=0"),
    "all": ("1", "1"),
}
OUTPUT_KEYS = ("stdout", "stderr", "output", "logs")


def brief(row: dict) -> dict:
    """A request without its long output. The page loads that when somebody opens it."""
    result = row["result"]
    if isinstance(result, dict):
        long = {k for k in OUTPUT_KEYS if isinstance(result.get(k), str) and result[k].strip()}
        row = {**row, "result": {k: v for k, v in result.items() if k not in OUTPUT_KEYS}, "has_output": bool(long)}
    return row


def client_name(text) -> str:
    name = "".join(c for c in str(text) if c.isprintable() and not has_hidden_text(c)).strip()[:40]
    if not name:
        raise ValueError("Empty name")
    return name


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
        self.pushed: dict[str, float] = {}  # page that the message leads to -> time
        self.push_problem = ""
        self.targets: tuple = (None, {})
        self.saved: dict | None = None  # rules, read once after every change
        self.access_asked = 0  # when the admin has asked for a new check of what the AI can read
        self.recheck = ("", 0.0)  # "asked" or "running", since when: the admin wants to know now
        self.version = 0  # tells the page that the history has something new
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
            CREATE TABLE IF NOT EXISTS grants (vmid INTEGER, category TEXT, until REAL, PRIMARY KEY (vmid, category));
            CREATE TABLE IF NOT EXISTS problems (key TEXT PRIMARY KEY, grp TEXT, code TEXT, level TEXT, vmid INTEGER, params TEXT, first REAL);
            CREATE TABLE IF NOT EXISTS ignored (key TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS apps (id INTEGER PRIMARY KEY, name TEXT, url TEXT, added REAL);
            CREATE TABLE IF NOT EXISTS tests (vmid INTEGER PRIMARY KEY, ts REAL, ok INTEGER, taken REAL, detail TEXT);
            CREATE TABLE IF NOT EXISTS copies (vmid INTEGER PRIMARY KEY, node TEXT, type TEXT, mark TEXT);
            CREATE TABLE IF NOT EXISTS notes (n INTEGER PRIMARY KEY, vmid INTEGER, text TEXT, author TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS clients (id TEXT PRIMARY KEY, name TEXT, sha256 TEXT, read_only INTEGER, created REAL, seen REAL);
        """)
        if "context" not in self.columns("requests"):
            self.db.execute("ALTER TABLE requests ADD COLUMN context TEXT")
        if "kind" not in self.columns("events"):
            self.db.execute("ALTER TABLE events ADD COLUMN kind TEXT")
            self.adopt_old_events()
        self.db.execute("CREATE INDEX IF NOT EXISTS by_kind ON events (kind, n)")
        # Guest actions run in this process, so a restart has cut them off
        marks = ",".join("?" * len(GUEST_CATEGORIES))
        self.db.execute(f"UPDATE requests SET state='failed', finished=?, result=? WHERE state='running' AND category IN ({marks})",
                        (time.time(), json.dumps({"error": "The website was restarted during this action, look at the guest in Proxmox"}), *GUEST_CATEGORIES))
        self.db.commit()
        self.changed = asyncio.Event()
        self.write_clients()

    def columns(self, table: str) -> list[str]:
        return [r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")]

    def adopt_old_events(self) -> None:
        """Earlier versions wrote up to four events for a change that also has a request. One entry is enough."""
        first = self.db.execute("SELECT min(created) FROM requests").fetchone()[0] or time.time()
        for row in self.db.execute("SELECT n, ts, verb FROM events").fetchall():
            verb = row["verb"]
            double = (verb in ("allowed", "denied", "restart", "update", "repair", "app-update", "cleanup", "root-exec", "guest-power",
                               "guest-resources", "compose-up", "compose-pull", "compose-restart"))
            if verb.startswith("ask:") or verb.endswith("-start") or double and row["ts"] >= first:
                self.db.execute("DELETE FROM events WHERE n=?", (row["n"],))
            else:
                self.db.execute("UPDATE events SET kind=? WHERE n=?", ("decision" if verb in ("allowed", "denied") else event_kind(verb), row["n"]))

    def notify(self) -> None:
        self.db.commit()
        self.version += 1
        self.changed.set()
        self.changed = asyncio.Event()

    async def wait_change(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self.changed.wait(), max(0.0, seconds))
        except TimeoutError:
            pass

    def containers(self) -> dict[int, dict]:
        path = CONFIG / "targets.json"
        try:
            st = os.stat(path)
            stamp = (st.st_mtime_ns, st.st_ino, st.st_size)
            if self.targets[0] == stamp:  # asked several times for every guest
                return self.targets[1]
            data = json.loads(path.read_text(encoding="utf-8")).get("containers", {})
        except (OSError, ValueError, AttributeError):
            return {}
        self.targets = stamp, {int(k): v for k, v in data.items() if str(k).isdigit() and isinstance(v, dict)
                and v.get("access") in ("unprivileged", "ops")}
        return self.targets[1]

    def available(self, vmid: int, category: str) -> bool:
        """Does this kind of action exist for this guest at all?"""
        if category == "create":  # belongs to no guest: only the rule for all counts
            return bool(self.guests.features["create"]) and vmid not in self.guests.known
        if vmid == DEFAULTS:
            return category != "vm" or self.guests.features["vm"]
        if category in GUEST_CATEGORIES:
            guest = self.guests.known.get(vmid)
            return bool(guest) and (category != "vm" or guest["type"] == "qemu" and self.guests.features["vm"])
        entry = self.containers().get(vmid)
        return bool(entry and entry["access"] == "ops")

    def own_rule(self, vmid: int, category: str) -> str | None:
        if self.saved is None:
            self.saved = {(r["vmid"], r["category"]): r["mode"] for r in self.db.execute("SELECT * FROM rules")}
        mode = self.saved.get((vmid, category))
        return mode if mode in (SNAPSHOT_MODES if category == "snapshot" else CATEGORIES[category][1]) else None

    def mode(self, vmid: int, category: str) -> str:
        """The rule for this guest, else the one for all guests, else the built-in one."""
        if not self.available(vmid, category):
            return "never"
        if own := self.own_rule(vmid, category):
            return own
        entry = self.containers().get(vmid)
        if category in AS_ROOT and entry and entry.get("shell") is False:  # "fixed actions only" was the choice
            return "never"
        return self.own_rule(DEFAULTS, category) or CATEGORIES[category][0]

    def granted(self, vmid: int, category: str) -> float | None:
        """End of a permission for a limited time."""
        row = self.db.execute("SELECT until FROM grants WHERE vmid=? AND category=? AND until>?", (vmid, category, time.time())).fetchone()
        return row["until"] if row else None

    def mode_now(self, vmid: int, category: str) -> str:
        mode = self.mode(vmid, category)
        return "auto" if mode == "ask" and "auto" in CATEGORIES[category][1] and self.granted(vmid, category) else mode

    def grant(self, vmid: int, category: str, minutes: int) -> None:
        """Without asking until then. 0 ends it at once."""
        if minutes:
            self.db.execute("INSERT OR REPLACE INTO grants VALUES (?,?,?)", (vmid, category, time.time() + minutes * 60))
        else:
            self.db.execute("DELETE FROM grants WHERE vmid=? AND category=?", (vmid, category))
        self.event("grant", vmid, True, {"category": category, "minutes": minutes})

    def grants(self, vmid: int) -> dict[str, float]:
        return {r["category"]: r["until"] for r in self.db.execute("SELECT * FROM grants WHERE vmid=? AND until>?", (vmid, time.time()))
                if self.mode(vmid, r["category"]) == "ask"}

    def rules(self, vmid: int) -> dict[str, str]:
        """The rules that make sense for this guest."""
        rules = {c: self.mode(vmid, c) for c in CATEGORIES if self.available(vmid, c)}
        guest = self.guests.known.get(vmid, {})
        snapshots = vmid == DEFAULTS or "restart" in rules or "vm" in rules and guest.get("type") == "qemu"
        return rules | ({"snapshot": self.snapshot_mode(vmid)} if snapshots else {})

    def own_rules(self, vmid: int) -> list[str]:
        return [r["category"] for r in self.db.execute("SELECT category FROM rules WHERE vmid=?", (vmid,))]

    def snapshot_mode(self, vmid: int) -> str:
        return self.own_rule(vmid, "snapshot") or self.own_rule(DEFAULTS, "snapshot") or "ask"

    async def snapshot(self, request_id: str) -> dict:
        """Asked by the MCP server right before it starts an allowed change."""
        row = self.get(request_id)
        if not row or row["state"] != "running" or row["category"] in GUEST_CATEGORIES:
            raise ValueError("Snapshots belong to an allowed change that is about to start")
        return {"snapshot": await self.snapshot_before(row)}

    async def snapshot_before(self, row: dict) -> dict:
        snap = await self.snapshot_for(row)
        self.db.execute("UPDATE requests SET context=? WHERE id=?", (json.dumps({**row["context"], "snapshot": snap}), row["id"]))
        self.notify()
        return snap

    async def make_snapshot(self, vmid: int, name: str, description: str) -> None:
        # Written down first: also one that is finished only after the time limit has to be deleted some day
        self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)", (vmid, name, time.time()))
        self.db.commit()
        await self.guests.take_snapshot(vmid, name, description)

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
            name = pve.snapshot_name(row["action"]["verb"])
            await self.make_snapshot(row["vmid"], name, "Before a change by the AI")
            return {"name": name, "created": True, "age_hours": 0.0}
        if found["reason"] in ("setup", "storage") and not choice:
            return {"name": None, "note": "Snapshots are not set up" if found["reason"] == "setup" else "The storage cannot make snapshots"}
        raise RuntimeError(f"The snapshot before the change was not possible: {found.get('detail') or found['reason']}")

    async def delete_old_snapshots(self) -> None:
        for row in self.db.execute("SELECT * FROM snapshots WHERE created<?", (time.time() - SNAPSHOT_SECONDS,)).fetchall():
            try:
                await self.guests.delete_snapshot(row["vmid"], row["name"])
            except RuntimeError as exc:
                if time.time() - row["created"] < 10 * SNAPSHOT_SECONDS:
                    continue  # locked, offline or refused: next time
                self.event("snapshot-left", row["vmid"], False, {"name": row["name"], "reason": pve.plain(exc)})
            self.db.execute("DELETE FROM snapshots WHERE vmid=? AND name=?", (row["vmid"], row["name"]))
            self.db.commit()

    def setting(self, key: str, value: str | None = None) -> str:
        if value is not None:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))
            self.db.commit()
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else ""

    async def push(self, texts: dict = NOTIFY_TEXT, page: str = "requests", **values) -> None:
        """Message to the phone through ntfy. Says only that something waits, never what or where."""
        (message, label), url = texts[self.setting("lang") or "en"], f"https://{HOST_IP}:{PORT}/#/{page}"
        message = message.format(**values)
        data = {"topic": self.setting("topic"), "title": "Proxmox Gateway", "message": message, "tags": ["shield"],
                "click": url, "actions": [{"action": "view", "label": label, "url": url, "clear": True}]}

        def send() -> None:
            req = urllib.request.Request(NTFY_SERVER, json.dumps(data).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as res:
                res.read(10_000)
        await asyncio.to_thread(send)

    def push_soon(self, texts: dict = NOTIFY_TEXT, page: str = "requests", pause: float = NOTIFY_PAUSE, **values) -> None:
        if not self.setting("topic") or time.monotonic() - self.pushed.get(page, -pause) < pause:
            return
        self.pushed[page] = time.monotonic()

        async def run() -> None:
            try:
                await self.push(texts, page, **values)
                self.push_problem = ""
            except (OSError, ValueError) as exc:
                self.push_problem = pve.plain(exc)
        self.in_background(run())

    def in_background(self, work) -> None:
        task = asyncio.get_running_loop().create_task(work)
        self.tasks.add(task)  # the event loop keeps only a weak reference
        task.add_done_callback(self.tasks.discard)

    def set_modes(self, vmid: int, changes: dict[str, str | None]) -> None:
        """None: back to the rule for all guests."""
        # A profile and its audit entries must take effect together.
        with self.db:
            for category, mode in changes.items():
                if mode is None:
                    self.db.execute("DELETE FROM rules WHERE vmid=? AND category=?", (vmid, category))
                else:
                    self.db.execute("INSERT OR REPLACE INTO rules VALUES (?,?,?)", (vmid, category, mode))
                self._record("rule", vmid, True, {"category": category, "mode": mode})
        self.saved = None
        self.notify()

    def event(self, verb: str, vmid: int | None, ok: bool, detail: dict) -> None:
        self._record(verb, vmid, ok, detail)
        self.notify()

    def _record(self, verb: str, vmid: int | None, ok: bool, detail: dict) -> None:
        kind = event_kind(verb)
        text = json.dumps(detail)
        self.db.execute("INSERT INTO events (ts, verb, vmid, ok, detail, kind) VALUES (?,?,?,?,?,?)",
                        (time.time(), verb[:60], vmid, int(ok), text if len(text) <= 4000 else "{}", kind))
        self.db.execute("DELETE FROM events WHERE kind=? AND n <= (SELECT n FROM events WHERE kind=? ORDER BY n DESC LIMIT 1 OFFSET ?)", (kind, kind, KEEP_EVENTS))

    def history(self, view: str, vmid: int | None = None, days: int = 0, text: str = "", before: float = 0) -> dict:
        """One page, newest first. Requests and events in one list, a change is one entry."""
        for_requests, for_events = VIEWS[view]
        words = [w.lower() for w in text.split()[:5]]
        pages = []
        for table, stamp, condition, fields in (
                ("requests", "coalesce(finished, decided, created)", f"state<>'pending' AND ({for_requests})", ("action", "reason", "context")),
                ("events", "ts", f"({for_events})", ("verb", "detail"))):
            where, values = [condition], []
            if vmid is not None:
                where.append("vmid=?")
                values.append(vmid)
            if days:
                where.append(f"{stamp}>?")
                values.append(time.time() - days * 86400)
            if before:
                where.append(f"{stamp}<?")
                values.append(before)
            for word in words:
                named = [v for v, g in self.names().items() if word in g.lower()] or [-1]
                # JSON writes umlauts as \\u00fc
                where.append("(" + " OR ".join([*(f"instr(lower({f}), ?)" for f in fields), f"vmid IN ({','.join(map(str, named))})"]) + ")")
                values += [json.dumps(word)[1:-1] if f != "reason" else word for f in fields]
            pages.append([(r["stamp"], table, r) for r in self.db.execute(
                f"SELECT *, {stamp} AS stamp FROM {table} WHERE {' AND '.join(where)} ORDER BY stamp DESC LIMIT ?", (*values, PAGE + 1))])
        rows = sorted(pages[0] + pages[1], key=lambda r: r[0], reverse=True)
        items = []
        for stamp, table, r in rows[:PAGE]:
            if table == "requests":
                items.append({"type": "request", "ts": stamp, **brief(self.as_dict(r))})
            else:
                items.append({"type": "event", "ts": stamp, "n": r["n"], "verb": r["verb"], "vmid": r["vmid"], "ok": bool(r["ok"]),
                              "kind": r["kind"], "detail": json.loads(r["detail"]) if r["detail"][-1:] == "}" else {}})
        return {"items": items, "before": rows[PAGE - 1][0] if len(rows) > PAGE else None}

    def names(self) -> dict[int, str]:
        return {**{v: g["name"] for v, g in self.guests.known.items()}, **{v: str(e.get("name") or "") for v, e in self.containers().items()}}

    # ---- What the gateway has found by itself, see watch.py ----

    def checking(self) -> bool:
        return bool(self.recheck[0]) and time.monotonic() - self.recheck[1] < 300

    def report_problems(self, group: str, items: list) -> None:
        """All problems of one group of checks. What is no longer in the list is solved."""
        if not CODE_RE.fullmatch(group) or not isinstance(items, list) or len(items) > 300:
            raise ValueError("Invalid report")
        now, before, new = time.time(), {r["key"] for r in self.db.execute("SELECT key FROM problems WHERE grp=?", (group,))}, False
        ignored = self.ignored()
        for item in items:
            key, code, level, vmid, params = (item.get(k) for k in ("key", "code", "level", "vmid", "params"))
            text = json.dumps(params)
            if not isinstance(key, str) or not CODE_RE.fullmatch(str(code)) or level not in LEVELS or not isinstance(params, dict) or len(text) > 2000 \
                    or vmid is not None and type(vmid) is not int:
                raise ValueError("Invalid problem")
            if key in before:
                before.discard(key)
                self.db.execute("UPDATE problems SET level=?, params=? WHERE key=?", (level, text, key))
                continue
            if code == "guest_down" and self.stopped_on_purpose(vmid):
                continue
            self.db.execute("INSERT OR REPLACE INTO problems VALUES (?,?,?,?,?,?,?)", (key[:200], group, code, level, vmid, text, now))
            if key not in ignored and level != "info":
                self._record("problem", vmid, False, {"code": code, "params": params})
                new = True
        for key in before:
            row = self.db.execute("SELECT * FROM problems WHERE key=?", (key,)).fetchone()
            self.db.execute("DELETE FROM problems WHERE key=?", (key,))
            if key not in ignored and row["level"] != "info":
                self._record("problem-gone", row["vmid"], True, {"code": row["code"], "params": json.loads(row["params"])})
        fresh = [item for item in items if item["level"] != "info" and item["key"] not in ignored and
                 self.db.execute("SELECT 1 FROM problems WHERE key=? AND first=?", (item["key"][:200], now)).fetchone()]
        if fresh and PROBLEM_HOOK:
            self.in_background(self.call_hook(fresh))
        self.setting("watched", str(int(now)))
        if group == "apps":
            self.setting("apps_checked", str(now))
        self.notify()
        if new and self.setting("problems_quiet") != "1":
            self.push_soon(NOTIFY_PROBLEM, "problems", PROBLEM_PAUSE)

    async def call_hook(self, items: list[dict]) -> None:
        data = {"event": "problem", "problems": [{"level": i["level"], "vmid": i["vmid"], "problem": watch.text_of(i)} for i in items],
                "prompt": "The Proxmox gateway has found new problems. Call get_open_problems, find the cause and propose the smallest change that solves it."}

        def send() -> None:
            req = urllib.request.Request(PROBLEM_HOOK, json.dumps(data).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as res:
                res.read(10_000)
        try:
            await asyncio.to_thread(send)
        except (OSError, ValueError) as exc:
            self.push_problem = f"MCP_PROBLEM_HOOK: {pve.plain(exc)}"

    # ---- Tests of backups ----

    async def run_test(self, row: dict) -> dict:
        if self.db.execute("SELECT count(*) FROM requests WHERE state='running' AND json_extract(action, '$.verb')='guest-test-backup'").fetchone()[0] > 1:
            raise RuntimeError("Another backup is being tested, please wait")
        copy, mark = await self.guests.next_id(), f"gateway-test-{row['id']}"
        # Written down first: a copy that survives a restart is deleted later
        self.db.execute("INSERT OR REPLACE INTO copies VALUES (?,?,?,?)", (copy, row["context"]["node"], row["context"]["type"], mark))
        self.db.commit()
        try:
            result = await self.guests.test_backup(copy, row["context"], mark)
        except RuntimeError as exc:
            self.tested(row["vmid"], None, None, str(exc))
            raise
        if "note" not in result:
            self.db.execute("DELETE FROM copies WHERE vmid=?", (copy,))
        self.tested(row["vmid"], None if result.get("testable") is False else result["exit_code"] == 0, row["context"]["taken"], result.get("error", ""))
        return result

    def tested(self, vmid: int, ok: bool | None, taken: float | None, detail: str) -> None:
        """ok None: there was nothing to test. Failed tests are problems until one succeeds."""
        self.db.execute("INSERT OR REPLACE INTO tests VALUES (?,?,?,?,?)", (vmid, time.time(), ok, taken, detail[:300]))
        self.report_problems("tests", [watch.problem("backup_test", str(r["vmid"]), r["vmid"], why=r["detail"]) for r in self.db.execute("SELECT * FROM tests WHERE ok=0")])

    async def delete_old_copies(self) -> None:
        rows = self.db.execute("SELECT * FROM copies").fetchall()
        if not rows or self.db.execute("SELECT 1 FROM requests WHERE state='running' AND json_extract(action, '$.verb')='guest-test-backup'").fetchone():
            return
        await self.guests.refresh(force=True)
        for row in rows:
            gone = not self.guests.problem and row["vmid"] not in self.guests.known  # somebody else has deleted it
            if gone or await self.guests.delete_copy(dict(row), row["vmid"], row["mark"]):
                self.db.execute("DELETE FROM copies WHERE vmid=?", (row["vmid"],))
                self.db.commit()

    async def test_next(self) -> str:
        """The guest whose backup has not been tested for the longest time. Returns the id of the request, empty if nothing can be tested."""
        done = {r["vmid"]: r["ts"] for r in self.db.execute("SELECT * FROM tests")}
        for vmid in sorted(self.guests.known, key=lambda v: done.get(v, 0)):
            if self.mode(vmid, "save") == "never":
                continue
            try:
                context = await self.guests.prepare(vmid, {"verb": "guest-test-backup"})
            except (ValueError, RuntimeError) as exc:
                if "not set up" in str(exc):
                    return ""
                self.tested(vmid, None, None, str(exc))
                continue
            request_id = self.enqueue(vmid, {"verb": "guest-test-backup"}, "save", {**context, "plan": True}, "running")
            self.start_guest_action(request_id)
            return request_id
        return ""

    def report(self, days: int) -> dict:
        """What has happened lately, for the monthly report."""
        since = time.time() - days * 86400
        changes: dict[str, dict] = {}
        for r in self.db.execute("SELECT action, state, auto, count(*) AS n FROM requests WHERE created>? AND state NOT IN ('pending','approved','running') GROUP BY action, state, auto", (since,)):
            entry = changes.setdefault(json.loads(r["action"])["verb"], {"done": 0, "failed": 0, "denied": 0, "expired": 0, "without_asking": 0})
            entry[r["state"]] += r["n"]
            entry["without_asking"] += r["n"] if r["auto"] else 0
        failed = [{"vmid": r["vmid"], "action": json.loads(r["action"])["verb"], "ts": int(r["finished"] or r["created"]), "error": str((json.loads(r["result"] or "null") or {}).get("error") or "")[:200]}
                  for r in self.db.execute("SELECT * FROM requests WHERE state='failed' AND created>? ORDER BY created DESC LIMIT 20", (since,))]
        found = [{"ts": int(r["ts"]), "vmid": r["vmid"], "problem": watch.text_of({**json.loads(r["detail"]), "vmid": r["vmid"]}), "solved": r["verb"] == "problem-gone"}
                 for r in self.db.execute("SELECT * FROM events WHERE kind='problem' AND verb<>'maintenance' AND ts>? ORDER BY n DESC LIMIT 100", (since,))]
        return {"days": days, "changes": changes, "failed_changes": failed, "problems": found, "open_problems": sum(not p["ignored"] for p in self.problems()),
                "backup_tests": [{"vmid": r["vmid"], "ts": int(r["ts"]), "ok": bool(r["ok"]), "backup_from": int(r["taken"] or 0) or None} for r in self.db.execute("SELECT * FROM tests WHERE ok IS NOT NULL AND ts>?", (since,))]}

    def stopped_on_purpose(self, vmid: int) -> bool:
        """The admin has allowed to switch this guest off, so it is no surprise."""
        row = self.db.execute("SELECT action FROM requests WHERE vmid=? AND state='done' AND category IN ('start','stop') AND action LIKE '%guest-power%' "
                              "ORDER BY finished DESC LIMIT 1", (vmid,)).fetchone()
        return bool(row) and json.loads(row["action"])["action"] in ("shutdown", "stop")

    def ignored(self) -> set[str]:
        return {r["key"] for r in self.db.execute("SELECT key FROM ignored")}

    def ignore(self, key: str, on: bool) -> None:
        self.db.execute("INSERT OR IGNORE INTO ignored VALUES (?)" if on else "DELETE FROM ignored WHERE key=?", (key[:200],))
        self.notify()

    def problems(self) -> list[dict]:
        ignored, order = self.ignored(), {level: i for i, level in enumerate(LEVELS)}
        rows = [{**{k: r[k] for k in ("key", "code", "level", "vmid")}, "since": r["first"], "params": json.loads(r["params"]), "ignored": r["key"] in ignored}
                for r in self.db.execute("SELECT * FROM problems ORDER BY first DESC")]
        return sorted(rows, key=lambda p: order[p["level"]])

    def apps(self) -> list[dict]:
        checked = float(self.setting("apps_checked") or 0)
        return [{**{k: r[k] for k in ("id", "name", "url")}, "checked": checked > r["added"]} for r in self.db.execute("SELECT * FROM apps ORDER BY name")]

    def add_app(self, name: str, url: str) -> None:
        if not APP_RE.fullmatch(url):
            raise ValueError("Invalid address")
        if len(self.apps()) >= MAX_APPS:
            raise ValueError("Too many apps")
        self.db.execute("INSERT INTO apps (name, url, added) VALUES (?,?,?)", (name, url, time.time()))
        self.notify()

    def remove_app(self, app_id: int) -> None:
        self.db.execute("DELETE FROM apps WHERE id=?", (app_id,))
        self.db.execute("DELETE FROM problems WHERE key=?", (f"app_down:{app_id}",))
        self.notify()

    # ---- Notes: what the next session, or another person, has to know ----

    def note(self, vmid: int) -> dict:
        row = self.db.execute("SELECT * FROM notes WHERE vmid=? ORDER BY n DESC LIMIT 1", (vmid,)).fetchone()
        return {"vmid": vmid, "text": row["text"], "written_by": row["author"], "ts": row["ts"]} if row else {"vmid": vmid, "text": "", "written_by": None, "ts": None}

    def save_note(self, vmid: int, text: str, author: str) -> None:
        text = "".join(c for c in text if c in "\n\t" or not has_hidden_text(c)).strip()
        if len(text) > MAX_NOTE:
            raise ValueError(f"A note has at most {MAX_NOTE} characters")
        if vmid != DEFAULTS and vmid not in self.names():
            raise ValueError(f"There is no guest {vmid}")
        if text == self.note(vmid)["text"]:
            return
        self.db.execute("INSERT INTO notes (vmid, text, author, ts) VALUES (?,?,?,?)", (vmid, text, author, time.time()))
        self.db.execute("DELETE FROM notes WHERE vmid=? AND n NOT IN (SELECT n FROM notes WHERE vmid=? ORDER BY n DESC LIMIT ?)", (vmid, vmid, KEEP_NOTES))
        self.event("note", vmid, True, {"client": author} if author != "admin" else {"by": "admin"})

    def noted(self) -> dict[int, float]:
        return {r["vmid"]: r["ts"] for r in self.db.execute("SELECT vmid, max(ts) AS ts FROM notes GROUP BY vmid") if self.note(r["vmid"])["text"]}

    # ---- Maintenance: system updates at a fixed time, also when no AI is there ----

    def maintenance(self) -> dict:
        try:
            plan = json.loads(self.setting("maintenance"))
        except ValueError:
            plan = {}
        return {"on": plan.get("on") is True, "day": plan.get("day", 6), "hour": plan.get("hour", 4), "tests": plan.get("tests") is True}  # day 0 is Monday, 7 every day

    def maintained(self) -> list[int]:
        """Connected containers whose system updates run without asking."""
        return [v for v in sorted(self.containers()) if self.mode(v, "system") == "auto" and self.guests.known.get(v, {}).get("status", "running") == "running"]

    async def maintenance_loop(self, pause: float = 30) -> None:
        while True:
            await asyncio.sleep(pause)
            try:
                await self.maintenance_step(time.localtime())
            except (RuntimeError, ValueError, sqlite3.Error) as exc:
                self.event("maintenance", None, False, {"reason": pve.plain(exc)})

    async def maintenance_step(self, now: time.struct_time) -> None:
        """Starts the work at its time and goes on with it, one container after the other. The list survives a restart."""
        plan, today = self.maintenance(), time.strftime("%Y-%m-%d", now)
        if plan["on"] and now.tm_hour == plan["hour"] and plan["day"] in (7, now.tm_wday) and self.setting("maintained") != today:
            self.setting("maintained", today)
            await self.guests.refresh(force=True)
            self.setting("maintenance_run", json.dumps({"left": self.maintained(), "ok": 0, "failed": 0, "id": "", "since": 0}))
        run = json.loads(self.setting("maintenance_run") or "null")
        if not run:
            return
        if run["id"]:
            row = self.get(run["id"])
            if row and row["state"] in OPEN_STATES and time.time() - run["since"] < MAINTENANCE_SECONDS:
                return
            run["ok" if row and row["state"] == "done" else "failed"] += 1
            run["id"] = ""
        while run["left"] and not run["id"]:
            if frozen_by_web() or frozen_by_cli() or not plan["on"]:
                run["left"] = []
                break
            vmid = run["left"].pop(0)
            if self.mode(vmid, "system") == "auto":  # the rule may have changed in the meantime
                run |= {"id": self.enqueue(vmid, {"verb": "update"}, "system", {"plan": True}), "since": time.time()}
        if not run["id"] and plan["on"] and plan["tests"] and not run.get("tested") and not frozen_by_web() and not frozen_by_cli():
            run["tested"] = True
            self.setting("maintenance_run", json.dumps(run))  # a test that brings the website down must not start again and again
            run |= {"id": await self.test_next(), "since": time.time() + BACKUP_TEST_SECONDS}
        if run["id"]:
            self.setting("maintenance_run", json.dumps(run))
            return
        self.setting("maintenance_run", "null")
        if run["ok"] or run["failed"]:
            self.event("maintenance", None, not run["failed"], {"ok": run["ok"], "failed": run["failed"]})
            self.push_soon(NOTIFY_DONE, "history", 0, ok=run["ok"], failed=run["failed"])

    def enqueue(self, vmid: int, action: dict, category: str, context: dict, state: str = "approved") -> str:
        """A change that comes from the admin or from the plan. The MCP server picks it up like an approved request."""
        request_id, now = secrets.token_hex(8), time.time()
        self.db.execute("INSERT INTO requests (id, vmid, category, action, reason, state, auto, created, decided, context) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (request_id, vmid, category, json.dumps(action, sort_keys=True), "", state, 0, now, now, json.dumps(context)))
        self.notify()
        return request_id

    # ---- AI programs with a key of their own ----

    def clients(self) -> list[dict]:
        return [{**dict(r), "read_only": bool(r["read_only"])} for r in
                self.db.execute("SELECT id, name, read_only, created, seen FROM clients ORDER BY created")]

    def add_client(self, name: str, read_only: bool) -> tuple[str, str]:
        if self.db.execute("SELECT count(*) FROM clients").fetchone()[0] >= MAX_CLIENTS:
            raise ValueError("Too many clients")
        client_id, key = secrets.token_hex(8), secrets.token_hex(32)
        self.db.execute("INSERT INTO clients VALUES (?,?,?,?,?,NULL)",
                        (client_id, name, hashlib.sha256(key.encode()).hexdigest(), int(read_only), time.time()))
        self.write_clients()
        self.event("client", None, True, {"name": name, "action": "add", "read_only": read_only})
        return client_id, key

    def remove_client(self, client_id: str) -> bool:
        row = self.db.execute("SELECT name FROM clients WHERE id=?", (client_id,)).fetchone()
        if row:
            self.db.execute("DELETE FROM clients WHERE id=?", (client_id,))
            self.write_clients()
            self.event("client", None, True, {"name": row["name"], "action": "remove"})
        return bool(row)

    def set_shared(self, on: bool) -> None:
        self.setting("shared_off", "" if on else "1")
        self.write_clients()
        self.event("client", None, True, {"name": "", "action": "add" if on else "remove"})

    def write_clients(self) -> None:
        """For the MCP server, which has no access to the database. Holds only hashes of random keys."""
        data = {"shared": not self.setting("shared_off"),
                "clients": {r["sha256"]: {"id": r["id"], "name": r["name"], "read_only": bool(r["read_only"])} for r in self.db.execute("SELECT * FROM clients")}}
        tmp = STATE / ".clients.json"
        tmp.write_text(json.dumps(data))
        tmp.chmod(0o644)
        os.replace(tmp, STATE / "clients.json")

    def seen(self, client_id: str) -> None:
        now = time.time()
        self.setting("ai_seen", str(int(now)))
        if client_id:
            self.db.execute("UPDATE clients SET seen=? WHERE id=?", (now, client_id))
        else:
            self.setting("shared_seen", str(int(now)))
        self.notify()

    def ai_seen(self) -> bool:
        return bool(self.setting("ai_seen") or self.db.execute("SELECT 1 FROM requests LIMIT 1").fetchone()
                    or self.db.execute("SELECT 1 FROM events WHERE kind IN ('read', 'refused') LIMIT 1").fetchone())

    def expire(self) -> None:
        now = time.time()
        n = self.db.execute("UPDATE requests SET state='expired', finished=? WHERE state='pending' AND created<? "
                            "OR state='approved' AND decided<?", (now, now - PENDING_SECONDS, now - APPROVED_SECONDS)).rowcount
        if n:
            self.notify()
        else:
            self.db.commit()  # the UPDATE has opened a transaction, it would lock the database until the next change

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
        mode, context = self.mode_now(vmid, category), dict(context or {})
        if mode == "never":
            return {"id": request_id, "state": "denied", "detail": "The admin does not allow this action in this container"}
        if mode == "auto" and (loop := self.too_often(vmid, text)):
            context["loop"] = loop
            ask = True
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
                         json.dumps(context)))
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

    def too_often(self, vmid: int, action: str) -> int:
        """How often this has run without a question lately, 0 if that is fine."""
        now = time.time()
        same = self.db.execute("SELECT count(*) FROM requests WHERE auto=1 AND vmid=? AND action=? AND created>?", (vmid, action, now - LOOP_SECONDS)).fetchone()[0]
        total = self.db.execute("SELECT count(*) FROM requests WHERE auto=1 AND vmid=? AND created>?", (vmid, now - BUSY_SECONDS)).fetchone()[0]
        return same if same >= LOOP_SAME else total if total >= BUSY_ACTIONS else 0

    def undo(self, row: dict) -> str:
        """The admin takes back a change of a file. Runs like an approved request, the MCP server picks it up."""
        return self.enqueue(row["vmid"], {"verb": "file-undo", "edit": row["id"]}, "config", {"by_admin": True, "path": row["action"]["path"]})

    def approval(self, request_id: str, vmid: int, action: dict) -> dict:
        expires = int(time.time()) + APPROVED_SECONDS
        return {"expires": expires, "mac": sign(container_key(self.master, vmid), request_id, action, expires)}

    def decide(self, request_id: str, allow: bool, snapshot: str | None = None, note: str = "") -> bool:
        self.expire()
        row = self.db.execute("SELECT * FROM requests WHERE id=? AND state='pending'", (request_id,)).fetchone()
        if not row or allow and self.mode(row["vmid"], row["category"]) == "never":
            return False
        now = time.time()
        here = row["category"] in GUEST_CATEGORIES
        extra = {"snapshot_choice": snapshot} if allow and snapshot else {"note": note} if note and not allow else {}
        if extra:
            self.db.execute("UPDATE requests SET context=? WHERE id=?", (json.dumps({**json.loads(row["context"] or "{}"), **extra}), request_id))
        self.db.execute("UPDATE requests SET state=?, decided=?, finished=? WHERE id=?",
                        (("running" if here else "approved") if allow else "denied", now, None if allow else now, request_id))
        self.notify()
        if allow and here:
            self.start_guest_action(request_id)
        return True

    def start_guest_action(self, request_id: str) -> None:
        async def run() -> None:
            row = self.get(request_id)
            try:
                if frozen_by_web() or frozen_by_cli():
                    raise RuntimeError("The emergency stop is active")
                action = row["action"]
                if wants_snapshot(action):
                    await self.guests.refresh(force=True)
                    await self.snapshot_before(row)
                if action["verb"] == "guest-snapshot" and action["action"] == "create":  # so that it is deleted after a while
                    self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)", (row["vmid"], action["name"], time.time()))
                result = await (self.run_test(row) if action["verb"] == "guest-test-backup" else self.guests.run(row["vmid"], action, row["context"]))
            except Exception as exc:  # whatever happens, the request must not stay open
                result = {"error": pve.plain(exc)}
            good = result.get("exit_code") == 0
            self.finish(request_id, good, result)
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
        row = self.db.execute("SELECT action FROM requests WHERE id=?", (request_id,)).fetchone()
        action = json.loads(row["action"]) if row else {}
        if ok and action.get("verb") == "file-undo" and (edited := self.db.execute("SELECT context FROM requests WHERE id=?", (action["edit"],)).fetchone()):
            self.db.execute("UPDATE requests SET context=? WHERE id=?", (json.dumps({**json.loads(edited["context"] or "{}"), "undone": True}), action["edit"]))
        for row in self.db.execute("SELECT id, result FROM requests WHERE length(result)>? AND id NOT IN "
                                   "(SELECT id FROM requests ORDER BY created DESC LIMIT ?)", (4 * SHORT_OUTPUT, KEEP_OUTPUT)).fetchall():
            short = {k: v[-SHORT_OUTPUT:] if isinstance(v, str) else v for k, v in json.loads(row["result"]).items()}
            self.db.execute("UPDATE requests SET result=? WHERE id=?", (json.dumps(short), row["id"]))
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


def read_health() -> dict | None:
    """Written by `pve-mcp`, which runs as root and can check what this process cannot."""
    try:
        data = json.loads((CONFIG / "health.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


# ==================== Unix socket for the MCP server ====================

async def socket_reply(store: Store, req: dict) -> dict:
    op = req.get("op")
    if op == "request":
        action, context = validate_action(req.get("action")), None
        if action["verb"] == "guest-create":
            req = {**req, "vmid": await store.guests.next_id()}
        if category_of(action) in GUEST_CATEGORIES:
            context = await store.guests.prepare(req.get("vmid"), action)
        # Without a question there is nobody who could choose. So ask after all if the usual snapshot does not work.
        vmid, ask = req.get("vmid"), False
        if type(vmid) is int and wants_snapshot(action) and store.mode_now(vmid, category_of(action)) == "auto" and store.snapshot_mode(vmid) != "off":
            found = await store.guests.snapshot_state(vmid)
            ask = found["state"] == "impossible" and found["reason"] != "setup"
            context = {**(context or {}), **({"no_snapshot": found} if ask else {})}
        if isinstance(req.get("client"), str) and req["client"]:
            context = {**(context or {}), "client": client_name(req["client"])}
        return {**store.request(req.get("id", ""), vmid, action, req.get("reason", ""), context, ask), "vmid": vmid}
    if op == "seen":
        store.seen(str(req.get("client") or ""))
        return {}
    if op == "problems":
        store.report_problems(str(req.get("group")), req.get("items"))
        return {}
    if op == "backups":
        return {"backups": await store.guests.newest_backups()}
    if op == "recheck":  # the watch asks every few seconds whether it should look now, and tells when it is done
        now = not req.get("done") and store.recheck[0] == "asked"
        if now or req.get("done"):
            store.recheck = ("running" if now else "", time.monotonic())
            store.notify()
        return {"now": now}
    if op == "apps":
        return {"apps": store.apps()}
    if op == "situation":
        found = store.problems()
        plan = store.maintenance()
        return {"problems": [p for p in found if not p["ignored"]], "ignored_by_admin": sum(p["ignored"] for p in found), "last_check": int(store.setting("watched") or 0) or None,
                "waiting_for_the_user": len(store.by_state("pending")), "notes_exist_for": sorted(store.noted()), "automatic_updates": plan if plan["on"] else None}
    if op == "note":
        return store.note(req["vmid"]) if type(req.get("vmid")) is int else {"error": "Invalid vmid"}
    if op == "save-note":
        if type(req.get("vmid")) is not int or not isinstance(req.get("text"), str):
            raise ValueError("Invalid note")
        author = client_name(req.get("client") or "AI")
        store.save_note(req["vmid"], req["text"], "AI admin" if author == "admin" else author)  # only the website writes as the admin
        return {"saved": True, "vmid": req["vmid"]}
    if op == "vms":  # opened by the admin and running, for the watch
        return {"vms": [v for v, g in store.guests.known.items() if g["type"] == "qemu" and g["status"] == "running" and store.mode(v, "vm") != "never"]}
    if op == "report":
        days = req.get("days")
        if type(days) is not int or not 1 <= days <= 366:
            raise ValueError("days must be a number from 1 to 366")
        return store.report(days)
    if op == "vm-info":
        vmid = req.get("vmid")
        if type(vmid) is not int or store.mode(vmid, "vm") == "never":
            raise ValueError("The admin has not allowed access to this VM")
        return {"info": await store.guests.vm_info(vmid)}
    if op == "event":
        verb = str(req.get("verb"))
        if event_kind(verb) not in ("read", "refused") or verb == "snapshot-left":
            raise ValueError("Unknown event")
        # The request already is the entry for this change
        if isinstance(req.get("request_id"), str) and store.db.execute("SELECT 1 FROM requests WHERE id=?", (req["request_id"],)).fetchone() \
                or verb.startswith("ask:"):
            return {}
        store.event(verb, req.get("vmid") if type(req.get("vmid")) is int else None, bool(req.get("ok")),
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
                    return {**{k: row[k] for k in ("id", "vmid", "action", "state", "result")}, "note": row["context"].get("note")}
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

    def valid(self, token: str | None, active: bool = True) -> bool:
        """active=False: the page asks by itself every few seconds, that must not keep the session alive."""
        now = time.monotonic()
        self.active = {k: t for k, t in self.active.items() if now - t < SESSION_SECONDS}
        key = hashlib.sha256((token or "").encode()).hexdigest()
        if key not in self.active:
            return False
        if active:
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
                "rules": store.rules(vmid), "own": store.own_rules(vmid), "grants": store.grants(vmid), "type": "lxc", "status": store.guests.known.get(vmid, {}).get("status"),
            })
        others = [{"vmid": vmid, **{k: g[k] for k in ("name", "type", "status")}, "rules": store.rules(vmid), "own": store.own_rules(vmid), "grants": store.grants(vmid)}
                  for vmid, g in sorted(store.guests.known.items()) if vmid not in connected]
        return JSONResponse({
            "now": time.time(), "version": store.version, "checking": store.checking(), "problems": store.problems(), "apps": store.apps(), "watched": int(store.setting("watched") or 0) or None,
            "noted": store.noted(), "tests": {r["vmid"]: {"ts": r["ts"], "ok": bool(r["ok"]), "taken": r["taken"]} for r in store.db.execute("SELECT * FROM tests WHERE ok IS NOT NULL")}, "maintenance": {**store.maintenance(), "guests": store.maintained(), "running": store.setting("maintenance_run") not in ("", "null")}, "frozen": "cli" if frozen_by_cli() else "web" if frozen_by_web() else None,
            # Oldest first: a new request must not move the buttons under the finger
            "pending": store.by_state("pending")[::-1], "running": store.by_state("approved", "running"),
            "recent": [brief(r) for r in store.by_state("done", "failed", "denied", "expired", limit=50)],
            "containers": containers, "guests": others, "guest_control": store.guests.configured, "guest_problem": store.guests.problem,
            "ai_seen": store.ai_seen(), "clients": store.clients(), "defaults": store.rules(DEFAULTS), "features": store.guests.features,
            "shared": {"on": not store.setting("shared_off"), "seen": int(store.setting("shared_seen") or 0) or None},
            "gateway": store.guests.gateway or GATEWAY_VMID or None, "health": (health := read_health()), "access_checking": access_checking(health), "accepted": sorted(k for k in store.ignored() if k.startswith("access:")), "grantable": [c for c, v in CATEGORIES.items() if "auto" in v[1]],
            "with_password": WITH_PASSWORD,
            "choices": {**{c: list(v[1]) for c, v in CATEGORIES.items()}, "snapshot": SNAPSHOT_MODES},
            "notify": {"topic": store.setting("topic"), "server": NTFY_SERVER, "problem": store.push_problem, "quiet": store.setting("problems_quiet") == "1"} if store.setting("topic") else None,
        })

    async def history(request: Request) -> Response:
        q = request.query_params
        vmid, days = q.get("vmid", ""), q.get("days", "0")
        if q.get("view", "important") not in VIEWS or not re.fullmatch(r"[0-9]{0,9}", vmid) or not re.fullmatch(r"[0-9]{1,4}", days):
            return error("invalid", 400)
        return JSONResponse(store.history(q.get("view", "important"), int(vmid) if vmid else None, int(days), q.get("q", "")[:100], float(q.get("before") or 0)))

    async def note(request: Request) -> Response:
        if request.method == "GET":
            return JSONResponse(store.note(int(request.path_params["vmid"])))
        data = await body(request)
        if not isinstance(data.get("text"), str):
            return error("invalid", 400)
        store.save_note(int(request.path_params["vmid"]), data["text"], "admin")
        return JSONResponse({"ok": True})

    async def ignore(request: Request) -> Response:
        data = await body(request)
        if not isinstance(data.get("key"), str) or type(data.get("on")) is not bool:
            return error("invalid", 400)
        store.ignore(data["key"], data["on"])
        return JSONResponse({"ok": True})

    def access_checking(health: dict | None) -> bool:
        done = (health or {}).get("ts")
        return time.time() - store.access_asked < 600 and not (isinstance(done, (int, float)) and done >= store.access_asked)

    async def check(request: Request) -> Response:
        await body(request)
        if not store.checking():
            store.recheck = ("asked", time.monotonic())
            store.notify()
        return JSONResponse({"ok": True})

    async def access_check(request: Request) -> Response:
        """This process has no key for the containers. A changed file starts the daily check, which runs as root."""
        await body(request)
        if not access_checking(read_health()):
            store.access_asked = int(time.time())
            (STATE / "check-request").write_text(f"{store.access_asked}\n")
            store.notify()
        return JSONResponse({"ok": True})

    async def apps(request: Request) -> Response:
        data = await body(request)
        if type(data.get("remove")) is int:
            store.remove_app(data["remove"])
        else:
            store.add_app(client_name(data.get("name", "")), str(data.get("url", "")).strip())
        return JSONResponse({"ok": True})

    async def maintenance(request: Request) -> Response:
        data = await body(request)
        on, day, hour = data.get("on"), data.get("day"), data.get("hour")
        if type(on) is not bool or type(day) is not int or not 0 <= day <= 7 or type(hour) is not int or not 0 <= hour <= 23:
            return error("invalid", 400)
        store.setting("maintenance", json.dumps({"on": on, "day": day, "hour": hour, "tests": data.get("tests") is True}))
        store.event("plan", None, True, {"on": on, "day": day, "hour": hour})
        return JSONResponse({"ok": True})

    async def details(request: Request) -> Response:
        row = store.get(request.path_params["id"])
        return JSONResponse(row) if row else error("gone", 404)

    async def add_client(request: Request) -> Response:
        """The key is shown once, inside the prompt for the agent. The website keeps only its hash."""
        data = await body(request)
        # The first AI is part of the setup. Later a full key needs the password: an AI that may only look must not get one through the browser
        if data.get("read_only") is not True and store.ai_seen() and (fail := await confirm(request, data)):
            return fail
        client_id, key = store.add_client(client_name(data.get("name", "")), data.get("read_only") is True)
        url = f"https://{HOST_IP}:{os.environ.get('MCP_PORT') or '8443'}/mcp"
        prompt = connect.prompt("de" if data.get("lang") == "de" else "en", url, (CONFIG / "mcp-ca.crt").read_text(), key)
        return JSONResponse({"id": client_id, "prompt": prompt, "secret": key})

    async def remove_client(request: Request) -> Response:
        data = await body(request)
        if data.get("id") != "shared":
            return JSONResponse({"ok": True}) if store.remove_client(str(data.get("id"))) else error("gone", 409)
        if data.get("on") is True and (fail := await confirm(request, data)):
            return fail
        store.set_shared(data.get("on") is True)
        return JSONResponse({"ok": True})

    async def undo(request: Request) -> Response:
        data = await body(request)
        row = store.get(request.path_params["id"])
        if not row or row["action"]["verb"] != "file-edit" or row["state"] != "done" or row["context"].get("undone") or not store.available(row["vmid"], "config"):
            return error("gone", 409)
        if frozen_by_web() or frozen_by_cli():
            return error("frozen", 409)
        if fail := await confirm(request, data):
            return fail
        return JSONResponse({"id": store.undo(row)})

    async def grant(request: Request) -> Response:
        data = await body(request)
        vmid, category, minutes = data.get("vmid"), data.get("category"), data.get("minutes")
        if type(vmid) is not int or vmid == DEFAULTS or category not in store.rules(vmid) or category == "snapshot" \
                or "auto" not in CATEGORIES[category][1] or minutes not in (0, *GRANT_MINUTES) or type(minutes) is not int:
            return error("invalid", 400)
        if minutes and (fail := await confirm(request, data)):
            return fail
        store.grant(vmid, category, minutes)
        return JSONResponse({"ok": True})

    async def decide(request: Request) -> Response:
        data = await body(request)
        row = store.get(request.path_params["id"])
        if not row or data.get("decision") not in ("allow", "deny"):
            return error("gone", 409)
        allow = data["decision"] == "allow"
        if allow and (frozen_by_web() or frozen_by_cli()):
            return error("frozen", 409)
        minutes = data.get("grant")
        if minutes is not None and (minutes not in GRANT_MINUTES or type(minutes) is not int or not allow or "auto" not in CATEGORIES[row["category"]][1]):
            return error("invalid", 400)
        if allow and (row["category"] in WITH_PASSWORD or minutes) and (fail := await confirm(request, data)):
            return fail
        choice = data.get("snapshot")
        if choice not in (None, "make", "skip"):
            return error("invalid", 400)
        note = data.get("note") or ""
        if not isinstance(note, str) or len(note) > 300 or has_hidden_text(note):
            return error("invalid", 400)
        if not store.decide(row["id"], allow, choice, note.strip()):
            return error("gone", 409)
        if minutes:
            store.grant(row["vmid"], row["category"], minutes)
        return JSONResponse({"ok": True})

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
            if category not in current or not (mode is None and vmid != DEFAULTS) and mode not in (SNAPSHOT_MODES if category == "snapshot" else CATEGORIES[category][1]):
                return error("invalid", 400)
        # None: back to the rule for all guests. A new rule for all can loosen many guests at once.
        after = {c: m or store.rules(DEFAULTS).get(c, "never") for c, m in changes.items()}
        if any(STRICTNESS[m] < STRICTNESS[current[c]] for c, m in after.items()) and (fail := await confirm(request, data)):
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
        elif type(data.get("quiet")) is bool:
            store.setting("problems_quiet", "1" if data["quiet"] else "")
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
        Route("/api/state", state), Route("/api/history", history), Route("/api/clients", add_client, methods=["POST"]),
        Route("/api/clients/remove", remove_client, methods=["POST"]), Route("/api/grant", grant, methods=["POST"]),
        Route("/api/notes/{vmid:int}", note, methods=["GET", "POST"]), Route("/api/ignore", ignore, methods=["POST"]), Route("/api/apps", apps, methods=["POST"]), Route("/api/check", check, methods=["POST"]), Route("/api/access-check", access_check, methods=["POST"]), Route("/api/maintenance", maintenance, methods=["POST"]),
        Route("/api/requests/{id}", details), Route("/api/requests/{id}", decide, methods=["POST"]),
        Route("/api/requests/{id}/snapshot", way_back), Route("/api/requests/{id}/undo", undo, methods=["POST"]),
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
        elif path.startswith("/api/") and path != "/api/login" and not sessions.valid(request.cookies.get(COOKIE), request.method == "POST"):
            fail = error("login", 401)
        await (fail or app)(scope, receive, send_with_headers)

    return guarded


async def housekeeping(store: Store) -> None:
    while True:
        await asyncio.sleep(1800)
        await store.delete_old_snapshots()
        await store.delete_old_copies()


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
    store.in_background(store.maintenance_loop())
    async with socket_server:
        await server.serve()


if __name__ == "__main__":
    asyncio.run(main())
