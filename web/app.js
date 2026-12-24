"use strict";
// Everything from the server is shown as text (never as HTML): commands and reasons come from the AI.

const TEXT = {
  de: {
    title: "Proxmox Gateway", requests: "Anfragen", containers: "Container", history: "Verlauf", logout: "Abmelden",
    password: "Passwort", login: "Anmelden", loginIntro: "Hier entscheidest du, was die KI auf deinem Proxmox darf.",
    loginHelp: "Passwort vergessen? Im Gateway-Container: pve-mcp web-password",
    err_password_wrong: "Das Passwort stimmt nicht.", err_password_locked: "Zu viele Versuche. Bitte 15 Minuten warten.",
    err_gone: "Diese Anfrage ist schon erledigt oder abgelaufen.", err_frozen: "Der Not-Aus ist aktiv. Hebe ihn zuerst auf.",
    err_frozen_by_cli: "Der Not-Aus wurde im Gateway gesetzt. Dort aufheben mit: pve-mcp unfreeze",
    err_other: "Das hat nicht geklappt. Bitte noch einmal versuchen.", offline: "Keine Verbindung zum Gateway",
    stop: "Not-Aus", stopTitle: "KI sofort aussperren?", stopText: "Die KI kommt dann in keinen Container mehr. Was gerade läuft, läuft zu Ende. Die Überwachung bleibt an.",
    stopDo: "Jetzt aussperren", stopped: "Not-Aus ist aktiv: Die KI kommt in keinen Container.", resume: "Not-Aus aufheben",
    cancel: "Abbrechen", confirm: "Bestätigen", confirmPassword: "Bitte bestätige mit deinem Passwort.",
    none: "Keine offenen Anfragen", noneText: "Wenn die KI etwas Wichtiges tun will, erscheint es hier.",
    wants: "Die KI möchte", allow: "Erlauben", deny: "Ablehnen", reason: "Begründung der KI", exact: "Genau dieser Befehl wird ausgeführt",
    allowed: "Erlaubt. Es startet gleich.", denied: "Abgelehnt", saved: "Gespeichert",
    running: "Läuft gerade", recent: "Zuletzt", output: "Ausgabe", cmd: "Befehl", versions: "Versionen",
    st_approved: "Startet", st_running: "Läuft", st_done: "Fertig", st_failed: "Fehlgeschlagen", st_denied: "Abgelehnt", st_expired: "Abgelaufen",
    auto: "automatisch", noContainers: "Noch kein Container verbunden", noContainersText: "Im Gateway-Container verbinden mit: pve-mcp add",
    a_update: "Systemupdates installieren", a_repair: "Unterbrochenes Update reparieren", "a_app-update": "App aktualisieren",
    a_restart: "Dienst neu starten: {service}", a_cleanup: "Speicher aufräumen: {target}", "a_root-exec": "Befehl als root ausführen",
    a_compose_up: "Docker-App aktualisieren: {project}", a_compose_pull: "Neue Version laden: {project}", a_compose_restart: "Docker-App neu starten: {project}",
    n_app: "Startet den offiziellen Updater der App. Das Update kann die App kurz unterbrechen.",
    n_root: "Root darf in diesem Container alles, auch gesperrte Ordner lesen und löschen. Die Ausgabe sieht die KI. Erlaube nur, was du verstehst.",
    n_system: "Installiert oder räumt Systempakete auf. Dienste können dabei neu starten.", n_restart: "Der Dienst ist kurz nicht erreichbar.",
    c_restart: "Neustarts", c_system: "Systemupdates und Aufräumen", c_app: "App-Updates", c_root: "Root-Befehle",
    d_restart: "Dienste und Docker-Apps", d_system: "Pakete, Reparatur, Speicherplatz", d_app: "Neue Versionen deiner Apps", d_root: "Jeder Befehl einzeln, nie automatisch",
    m_auto: "Ohne Nachfrage", m_ask: "Immer fragen", m_never: "Nie",
    readOnly: "Nur Diagnose: Die KI kann hier nichts ändern.", shell: "Eigene Befehle ohne root", noShell: "Keine eigenen Befehle",
    logsYes: "darf Logs lesen", logsNo: "darf keine Logs lesen", locked: "Gesperrte Ordner ({n})", open: "Offene Ordner ({n})", change: "Rechte ändern: pve-mcp add {vmid}",
    noHistory: "Noch nichts passiert", failed: "fehlgeschlagen",
    e_exec: "Befehl ohne root", e_login: "Anmeldung an der Website", e_rule: "Regel geändert", e_freeze: "Not-Aus aktiviert", e_unfreeze: "Not-Aus aufgehoben",
    e_allowed: "Von dir erlaubt", e_denied: "Von dir abgelehnt", e_ask: "Freigabe angefragt", e_start: "Gestartet", e_refused: "Verweigert",
    e_plan: "Vorschau", "e_disk-usage": "Speicherplatz angesehen", "e_docker-status": "Docker-Status angesehen", e_check: "Einstellungen geprüft",
    "e_compose-ps": "Docker-App angesehen", "e_compose-logs": "Logs der Docker-App gelesen",
  },
  en: {
    title: "Proxmox Gateway", requests: "Requests", containers: "Containers", history: "History", logout: "Sign out",
    password: "Password", login: "Sign in", loginIntro: "Decide here what the AI may do on your Proxmox.",
    loginHelp: "Forgot the password? In the gateway container: pve-mcp web-password",
    err_password_wrong: "That password is not correct.", err_password_locked: "Too many attempts. Please wait 15 minutes.",
    err_gone: "This request has already been answered or has expired.", err_frozen: "The emergency stop is active. Lift it first.",
    err_frozen_by_cli: "The emergency stop was set in the gateway. Lift it there with: pve-mcp unfreeze",
    err_other: "That did not work. Please try again.", offline: "No connection to the gateway",
    stop: "Emergency stop", stopTitle: "Lock the AI out now?", stopText: "The AI can no longer enter any container. Whatever is running will finish. Monitoring stays on.",
    stopDo: "Lock out now", stopped: "Emergency stop is active: the AI cannot enter any container.", resume: "Lift emergency stop",
    cancel: "Cancel", confirm: "Confirm", confirmPassword: "Please confirm with your password.",
    none: "No open requests", noneText: "When the AI wants to do something important, it shows up here.",
    wants: "The AI wants to", allow: "Allow", deny: "Deny", reason: "Reason given by the AI", exact: "Exactly this command will run",
    allowed: "Allowed. It starts in a moment.", denied: "Denied", saved: "Saved",
    running: "Running now", recent: "Recent", output: "Output", cmd: "Command", versions: "Versions",
    st_approved: "Starting", st_running: "Running", st_done: "Done", st_failed: "Failed", st_denied: "Denied", st_expired: "Expired",
    auto: "automatic", noContainers: "No container connected yet", noContainersText: "Connect one in the gateway container with: pve-mcp add",
    a_update: "Install system updates", a_repair: "Repair an interrupted update", "a_app-update": "Update the app",
    a_restart: "Restart a service: {service}", a_cleanup: "Free disk space: {target}", "a_root-exec": "Run a command as root",
    a_compose_up: "Update a Docker app: {project}", a_compose_pull: "Download a new version: {project}", a_compose_restart: "Restart a Docker app: {project}",
    n_app: "Starts the official updater of the app. The app may be unavailable for a short time.",
    n_root: "Root can do anything in this container, including reading and deleting locked folders. The AI sees the output. Only allow what you understand.",
    n_system: "Installs or cleans up system packages. Services may restart.", n_restart: "The service is unavailable for a moment.",
    c_restart: "Restarts", c_system: "System updates and cleanup", c_app: "App updates", c_root: "Root commands",
    d_restart: "Services and Docker apps", d_system: "Packages, repair, disk space", d_app: "New versions of your apps", d_root: "Every command one by one, never automatic",
    m_auto: "Without asking", m_ask: "Always ask", m_never: "Never",
    readOnly: "Diagnosis only: the AI cannot change anything here.", shell: "Own commands without root", noShell: "No commands of its own",
    logsYes: "may read logs", logsNo: "may not read logs", locked: "Locked folders ({n})", open: "Open folders ({n})", change: "Change permissions: pve-mcp add {vmid}",
    noHistory: "Nothing has happened yet", failed: "failed",
    e_exec: "Command without root", e_login: "Website sign-in", e_rule: "Rule changed", e_freeze: "Emergency stop activated", e_unfreeze: "Emergency stop lifted",
    e_allowed: "Allowed by you", e_denied: "Denied by you", e_ask: "Approval requested", e_start: "Started", e_refused: "Refused",
    e_plan: "Preview", "e_disk-usage": "Looked at disk space", "e_docker-status": "Looked at Docker status", e_check: "Checked settings",
    "e_compose-ps": "Looked at a Docker app", "e_compose-logs": "Read logs of a Docker app",
  },
};

const local = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
let lang = local.get("lang") || (navigator.language.toLowerCase().startsWith("de") ? "de" : "en");
let view = "requests", data = null, shown = "", offline = false, timer = 0;
const opened = new Set();

const t = (key, values = {}) => (TEXT[lang][key] ?? key).replace(/\{(\w+)\}/g, (_, k) => values[k] ?? "");

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "list") el[k] = v;
    else if (v !== null && v !== undefined && v !== false) el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(json.error || "other"), { status: res.status });
  return json;
}
const explain = (err) => (TEXT[lang]["err_" + err.message] ? t("err_" + err.message) : t("err_other"));

function toast(text) {
  const el = document.getElementById("toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 4000);
}

// ---- Dialog: resolves when run() has succeeded, stays open with a message on errors ----
function ask({ title, text, pre, button, danger, password, run }) {
  const dialog = document.getElementById("dialog");
  const field = h("input", { type: "password", autocomplete: "off", required: true, "aria-label": t("password"), placeholder: t("password") });
  const error = h("p", { className: "error", role: "alert", hidden: true });
  const submit = h("button", { className: danger ? "danger solid" : "primary", type: "submit" }, button);
  const form = h("form", {
    async onsubmit(event) {
      event.preventDefault();
      submit.disabled = true;
      try {
        await run(password ? field.value : undefined);
        dialog.close();
        await refresh();
      } catch (err) {
        if (err.status === 401) { dialog.close(); return showLogin(); }
        error.textContent = explain(err);
        error.hidden = false;
        field.value = "";
      } finally { submit.disabled = false; }
    },
  }, h("h2", {}, title), text && h("p", {}, text), pre && h("pre", {}, pre), password && h("p", { className: "muted small" }, t("confirmPassword")), password && field, error,
  h("div", { className: "actions" }, h("button", { type: "button", onclick: () => dialog.close() }, t("cancel")), submit));
  dialog.replaceChildren(form);
  dialog.showModal();
}

// ---- Words for actions and events ----
const actionTitle = (a) => t("a_" + (a.verb === "compose" ? "compose_" + a.action : a.verb), a);
const place = (vmid) => {
  const c = data.containers.find((x) => x.vmid === vmid);
  return c && c.name ? `${c.name} (CT ${vmid})` : `CT ${vmid}`;
};
function when(ts) {
  const d = new Date(ts * 1000), today = new Date().toDateString() === d.toDateString();
  return h("time", { dateTime: d.toISOString() }, d.toLocaleString(lang, today ? { timeStyle: "short" } : { dateStyle: "short", timeStyle: "short" }));
}
function fold(key, label, ...content) {
  return h("details", { open: opened.has(key), ontoggle() { this.open ? opened.add(key) : opened.delete(key); } }, h("summary", {}, label), ...content);
}

// ---- Requests ----
function requestCard(r) {
  const root = r.category === "root";
  const decide = (decision, password) => api("/api/requests/" + r.id, { decision, ...(password === undefined ? {} : { password }) });
  return h("article", { className: "card ask" + (root ? " root" : "") },
    h("div", { className: "where small muted" }, h("span", {}, `${t("wants")} · ${place(r.vmid)}`), when(r.created)),
    h("h2", {}, actionTitle(r.action)),
    root && h("div", {}, h("p", { className: "small muted" }, t("exact")), h("pre", { tabIndex: 0 }, r.action.command)),
    r.reason && h("div", { className: "reason" }, h("p", { className: "small muted" }, t("reason")), h("p", {}, r.reason)),
    h("p", { className: "note" + (root ? " warn" : "") }, t("n_" + r.category)),
    h("div", { className: "actions" },
      h("button", { onclick: async (e) => { e.target.disabled = true; try { await decide("deny"); toast(t("denied")); } catch (err) { fail(err); } refresh(); } }, t("deny")),
      h("button", {
        className: "primary",
        onclick: async (e) => {
          if (root) {
            return ask({ title: actionTitle(r.action), text: place(r.vmid), pre: r.action.command, button: t("allow"), password: true,
              run: async (pw) => { await decide("allow", pw); toast(t("allowed")); } });
          }
          e.target.disabled = true;
          try { await decide("allow"); toast(t("allowed")); } catch (err) { fail(err); }
          refresh();
        },
      }, t("allow"))));
}

function requestRow(r) {
  const kind = { done: "good", failed: "bad", running: "wait", approved: "wait" }[r.state] || "";
  const res = r.result || {}, changed = Object.entries(res.changed || {});
  const out = [res.reason, res.error, res.stdout, res.stderr].filter((x) => typeof x === "string" && x.trim()).join("\n");
  return h("div", { className: "row" },
    h("div", { className: "line" }, h("span", {}, `${place(r.vmid)}: ${actionTitle(r.action)}`), when(r.finished || r.created)),
    h("div", { className: "small" }, h("span", { className: "state " + kind }, t("st_" + r.state)), r.auto && h("span", { className: "muted" }, ` · ${t("auto")}`)),
    changed.length > 0 && h("p", { className: "small" }, `${t("versions")}: ` + changed.map(([k, [a, b]]) => `${k} ${a || "–"} → ${b}`).join(", ")),
    r.action.command && fold(r.id + "c", t("cmd"), h("pre", {}, r.action.command)),
    out && fold(r.id + "o", t("output"), h("pre", {}, out)));
}

function requestsView() {
  return [
    data.pending.length ? h("div", { className: "stack" }, data.pending.map(requestCard))
      : h("div", { className: "card empty" }, h("h2", {}, t("none")), h("p", { className: "muted" }, t("noneText"))),
    data.running.length > 0 && [h("h3", { className: "section" }, t("running")), h("div", { className: "rows" }, data.running.map(requestRow))],
    data.recent.length > 0 && [h("h3", { className: "section" }, t("recent")), h("div", { className: "rows" }, data.recent.map(requestRow))],
  ];
}

// ---- Containers ----
const STRICT = { auto: 0, ask: 1, never: 2 };
function rule(c, category) {
  const now = c.rules[category];
  const select = h("select", {
    "aria-label": `${t("c_" + category)}, ${place(c.vmid)}`,
    async onchange() {
      const mode = select.value, body = { vmid: c.vmid, category, mode };
      select.value = now; // shows the new value only after it is saved
      if (STRICT[mode] < STRICT[now]) {
        return ask({ title: `${t("c_" + category)}: ${t("m_" + mode)}`, text: place(c.vmid), button: t("confirm"), password: true,
          run: async (password) => { await api("/api/rule", { ...body, password }); toast(t("saved")); } });
      }
      try { await api("/api/rule", body); toast(t("saved")); } catch (err) { fail(err); }
      refresh();
    },
  }, data.choices[category].map((m) => h("option", { value: m }, t("m_" + m))));
  select.value = now;
  return h("div", { className: "rule" }, h("div", {}, h("div", {}, t("c_" + category)), h("div", { className: "small muted" }, t("d_" + category))), select);
}
function containersView() {
  if (!data.containers.length) return h("div", { className: "card empty" }, h("h2", {}, t("noContainers")), h("p", { className: "muted" }, t("noContainersText")));
  return h("div", { className: "stack" }, data.containers.map((c) => h("article", { className: "card" },
    h("h2", {}, c.name || `CT ${c.vmid}`),
    h("p", { className: "facts small muted" }, [`CT ${c.vmid}`, c.shell ? t("shell") : t("noShell"), c.logs ? t("logsYes") : t("logsNo")].join(" · ")),
    c.access === "ops" ? Object.keys(data.choices).map((cat) => rule(c, cat)) : h("p", { className: "note" }, t("readOnly")),
    c.protect.length > 0 && fold(c.vmid + "p", t("locked", { n: c.protect.length }), h("ul", {}, c.protect.map((p) => h("li", {}, p)))),
    c.open.length > 0 && fold(c.vmid + "u", t("open", { n: c.open.length }), h("ul", {}, c.open.map((p) => h("li", {}, p)))),
    h("p", { className: "small muted" }, t("change", { vmid: c.vmid })))));
}

// ---- History ----
function eventTitle(e) {
  const v = e.verb, d = e.detail;
  if (["allowed", "denied"].includes(v)) return `${t("e_" + v)}: ${actionTitle(d.action || {})}`;
  if (v === "rule") return `${t("e_rule")}: ${t("c_" + d.category)} → ${t("m_" + d.mode)}`;
  const plain = (x) => { const [verb, action] = x.startsWith("compose-") ? ["compose", x.slice(8)] : [x]; return TEXT[lang]["e_" + x] || (TEXT[lang]["a_" + verb + (action ? "_" + action : "")] ? actionTitle({ verb, action, ...d }).replace(/: $/, "") : x); };
  if (v.startsWith("denied:")) return `${t("e_refused")}: ${plain(v.slice(7))}`;
  if (v.startsWith("ask:")) return `${t("e_ask")}: ${plain(v.slice(4))}`;
  if (v.startsWith("plan-")) return `${t("e_plan")}: ${plain(v.slice(5))}`;
  if (v.endsWith("-start")) return `${t("e_start")}: ${plain(v.slice(0, -6))}`;
  return plain(v);
}
function historyView() {
  if (!data.events.length) return h("div", { className: "card empty" }, h("h2", {}, t("noHistory")));
  return h("div", { className: "rows" }, data.events.map((e) => h("div", { className: "row" },
    h("div", { className: "line" }, h("span", {}, (e.vmid ? place(e.vmid) + ": " : "") + eventTitle(e), !e.ok && h("span", { className: "state bad" }, ` ${t("failed")}`)), when(e.ts)),
    e.detail.cmd_preview && h("pre", {}, e.detail.cmd_preview))));
}

// ---- Frame ----
function langButton() {
  const other = lang === "de" ? "en" : "de";
  return h("button", { className: "link small", lang: other, onclick() { lang = other; local.set("lang", lang); shown = ""; data ? render() : showLogin(); } }, other === "de" ? "Deutsch" : "English");
}
const views = { requests: requestsView, containers: containersView, history: historyView };

function render() {
  document.documentElement.lang = lang;
  document.title = (data.pending.length ? `(${data.pending.length}) ` : "") + t("title");
  const state = JSON.stringify([{ ...data, now: 0 }, view, lang, offline]);
  if (state === shown) return; // nothing new: keep focus, scroll position and open selects
  if (shown && document.activeElement?.tagName === "SELECT") return;
  shown = state;
  document.getElementById("app").replaceChildren(h("div", { className: "page" },
    h("header", {}, h("img", { src: "/icon.svg", alt: "" }), h("h1", {}, t("title")), langButton(),
      h("button", { className: "link small", async onclick() { await api("/api/logout", {}).catch(() => {}); showLogin(); } }, t("logout"))),
    h("nav", {}, Object.keys(views).map((v) => h("button", { "aria-current": v === view ? "page" : null, onclick() { view = v; render(); scrollTo(0, 0); } }, t(v),
      v === "requests" && data.pending.length > 0 && h("span", { className: "count" }, String(data.pending.length))))),
    offline && h("div", { className: "banner", role: "alert" }, h("p", {}, t("offline"))),
    data.frozen && h("div", { className: "banner", role: "alert" }, h("p", {}, t("stopped")),
      h("button", { onclick: () => (data.frozen === "cli" ? toast(t("err_frozen_by_cli")) : ask({ title: t("resume"), button: t("resume"), password: true, run: (password) => api("/api/freeze", { on: false, password }) })) }, t("resume"))),
    h("main", {}, [views[view]()].flat(3).filter(Boolean)),
    !data.frozen && h("p", { className: "section" }, h("button", { className: "danger", onclick: () => ask({ title: t("stopTitle"), text: t("stopText"), button: t("stopDo"), danger: true, run: () => api("/api/freeze", { on: true }) }) }, t("stop")))));
}

function fail(err) { err.status === 401 ? showLogin() : toast(explain(err)); }

async function refresh() {
  clearTimeout(timer);
  try {
    data = await api("/api/state");
    offline = false;
  } catch (err) {
    if (err.status === 401) return showLogin();
    offline = true;
  }
  if (data) render();
  timer = setTimeout(refresh, document.hidden ? 20000 : 3000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && data) refresh(); });

function showLogin() {
  clearTimeout(timer);
  data = null;
  shown = "";
  document.documentElement.lang = lang;
  document.title = t("title");
  document.getElementById("dialog").close();
  const field = h("input", { type: "password", id: "pw", autocomplete: "current-password", required: true });
  const error = h("p", { className: "error", role: "alert", hidden: true });
  const button = h("button", { className: "primary", type: "submit" }, t("login"));
  document.getElementById("app").replaceChildren(h("main", { className: "login" }, h("img", { src: "/icon.svg", alt: "" }), h("h2", {}, t("title")), h("p", { className: "muted" }, t("loginIntro")),
    h("form", {
      async onsubmit(event) {
        event.preventDefault();
        button.disabled = true;
        try { await api("/api/login", { password: field.value }); await refresh(); } catch (err) { error.textContent = explain(err); error.hidden = false; field.select(); } finally { button.disabled = false; }
      },
    }, h("label", { htmlFor: "pw" }, t("password")), field, error, button, h("p", { className: "small muted" }, t("loginHelp"))), langButton()));
  field.focus();
}

refresh().then(() => { if (!data && offline) showLogin(); });
