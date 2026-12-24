"use strict";
// Everything from the server is shown as text (never as HTML): commands and reasons come from the AI.

const TEXT = {
  de: {
    title: "Proxmox Gateway", requests: "Anfragen", containers: "Container", menu: "Menü", close: "Schließen", language: "English", history: "Verlauf", logout: "Abmelden",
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
    requestsLead: "Was die KI tun möchte und worauf sie von dir wartet.", historyLead: "Was die KI getan hat und was du entschieden hast.", allow: "Erlauben", deny: "Ablehnen", reason: "Begründung der KI", exact: "Genau dieser Befehl wird ausgeführt",
    inContainer: "in {name}",
    running: "Läuft gerade", recent: "Zuletzt", output: "Ausgabe", cmd: "Befehl", today: "Heute", yesterday: "Gestern",
    st_approved: "Startet", st_running: "Läuft", st_done: "Fertig", st_failed: "Fehlgeschlagen", st_denied: "Abgelehnt", st_expired: "Abgelaufen",
    auto: "ohne Nachfrage", rules: "Was die KI hier darf", access: "Zugang", noContainersText: "Im Gateway-Container verbinden mit: pve-mcp add",
    a_update: "Systemupdates installieren", a_repair: "Unterbrochenes Update reparieren", "a_app-update": "App aktualisieren",
    a_restart: "Dienst neu starten: {service}", a_cleanup: "Speicher aufräumen: {target}", "a_root-exec": "Befehl als root ausführen",
    a_compose_up: "Docker-App aktualisieren: {project}", a_compose_pull: "Neue Version laden: {project}", a_compose_restart: "Docker-App neu starten: {project}",
    n_app: "Startet den offiziellen Updater der App. Das Update kann die App kurz unterbrechen.",
    n_root: "Root darf in diesem Container alles, auch gesperrte Ordner lesen und löschen. Die Ausgabe sieht die KI. Erlaube nur, was du verstehst.",
    n_system: "Installiert oder räumt Systempakete auf. Dienste können dabei neu starten.", n_restart: "Der Dienst ist kurz nicht erreichbar.",
    c_restart: "Neustarts", c_system: "Systemupdates und Aufräumen", c_app: "App-Updates", c_root: "Root-Befehle",
    d_restart: "Dienste und Docker-Apps", d_system: "Pakete, Reparatur, Speicherplatz", d_app: "Neue Versionen deiner Apps", d_root: "Jeder Befehl einzeln, nie automatisch",
    m_auto: "Ohne Nachfrage", m_ask: "Immer fragen", m_never: "Nie",
    readOnly: "Nur Diagnose: Die KI kann hier nichts ändern.", own: "Eigene Befehle", shell: "Ja, ohne root", noShell: "Nein, nur feste Aktionen",
    logs: "Logs", logsYes: "Lesbar", logsNo: "Gesperrt", composeApps: "Docker-Apps", locked: "Gesperrte Ordner", open: "Offene Ordner", nothingLocked: "Keine", change: "Ändern", changeHow: "Im Gateway-Container:",
    noHistory: "Noch nichts passiert",
    e_exec: "Befehl ohne root", e_login: "Anmeldung an der Website", e_rule: "Regel geändert", e_freeze: "Not-Aus aktiviert", e_unfreeze: "Not-Aus aufgehoben",
    e_allowed: "Von dir erlaubt", e_denied: "Von dir abgelehnt", e_ask: "Freigabe angefragt", e_start: "Gestartet", e_refused: "Verweigert",
    e_plan: "Vorschau", "e_disk-usage": "Speicherplatz angesehen", "e_docker-status": "Docker-Status angesehen", e_check: "Einstellungen geprüft",
    "e_compose-ps": "Docker-App angesehen", "e_compose-logs": "Logs der Docker-App gelesen",
    "a_guest-power_start": "Starten", "a_guest-power_shutdown": "Herunterfahren", "a_guest-power_reboot": "Neu starten", "a_guest-power_stop": "Sofort ausschalten", "a_guest-resources": "RAM und CPU ändern",
    n_start: "Schaltet den Container oder die VM ein.", n_stop: "Danach ist alles darin nicht erreichbar, bis er wieder läuft.", n_pull: "Wie Stecker ziehen: Ungespeicherte Daten können verloren gehen.", n_resources: "Der Container übernimmt das sofort.", n_resources_vm: "Die VM übernimmt das meist erst nach einem Neustart.",
    c_start: "Einschalten", c_stop: "Ausschalten und neu starten", c_resources: "RAM und CPU", d_start: "Den ganzen Container oder die VM", d_stop: "Den ganzen Container oder die VM", d_resources: "Zuteilung in Proxmox ändern",
    memory: "RAM", cores: "CPU-Kerne", unlimited: "unbegrenzt", afterRestart: "Gilt nach dem nächsten Neustart", guestProblem: "Die Liste der Container und VMs ist nicht aktuell:", others: "Weitere Gäste", power: "Status", on: "Läuft", off: "Aus",
    onlyOutside: "Nicht verbunden: Die KI kommt nicht hinein. Sie sieht nur Status und Auslastung.", connectCt: "Container verbinden", connectCtHow: "Im Gateway-Container ausführen:", noControl: "Start, Stopp, RAM und CPU sind nicht eingerichtet. Im Gateway-Container:",
    connect: "KI verbinden", connectLead: "Kopiere den Prompt für deinen KI-Agenten oder wähle eine manuelle Anleitung.", program: "Methode", system: "System", promptProgram: "Prompt für KI", otherProgram: "Anderes",
    copy: "Kopieren", copied: "Kopiert", noAi: "Noch keine KI verbunden", noAiText: "Verbinde zuerst dein KI-Programm, zum Beispiel Claude oder Cursor. Das dauert etwa eine Minute.",
    c_snapshot: "Snapshot vor Änderungen", d_snapshot: "Vor Updates und Root-Befehlen, nach 3 Tagen gelöscht", m_on: "Automatisch", m_off: "Nie", snapNew: "Snapshot {name} erstellt", snapOld: "Snapshot {name} von vor {hours} Stunden genutzt", snapNone: "Ohne Snapshot",
    notify: "Benachrichtigung", notifyLead: "Eine Nachricht aufs Handy, wenn die KI auf dich wartet.", notifyOn: "Einschalten", notifyOff: "Ausschalten",
    notifyHow: "Das läuft über die kostenlose App ntfy, ohne Konto. Die Nachricht sagt nur, dass etwas wartet, nie was oder wo.", ntfyApp: "App ntfy installieren", ntfyAppText: "Es gibt sie im App Store, bei Google Play und bei F-Droid.",
    ntfyTopic: "Thema abonnieren", ntfyTopicText: "Tippe in der App auf Plus und gib diesen Namen ein. Behalte ihn für dich: Wer ihn kennt, bekommt die Nachrichten auch.", ntfyTest: "Testen", ntfyTestText: "Schick dir eine Nachricht. Zum Freigeben muss das Handy in deinem Heimnetz sein.", ntfySend: "Nachricht senden", sent: "Gesendet",
    err_push: "Die Nachricht ging nicht raus. Hat das Gateway Internet?", pushProblem: "Die letzte Benachrichtigung ging nicht raus:",
    sTitle: "Vorher einen Snapshot machen?", sText: "Damit kannst du den Container zurücksetzen, falls etwas schiefgeht. Das ist empfohlen und dauert meist nur Sekunden.", sMake: "Mit Snapshot ausführen", sSkip: "Ohne Snapshot",
    sNoTitle: "Achtung, kein Snapshot möglich", sNoText: "Geht etwas schief, kannst du den Container nicht einfach zurücksetzen. Trotzdem ausführen?", sAnyway: "Trotzdem ausführen",
    s_setup: "Snapshots sind nicht eingerichtet. Im Gateway-Container: pve-mcp guest-control", s_storage: "Der Speicher dieses Containers kann keine Snapshots.", s_locked: "Der Container ist gerade gesperrt, zum Beispiel durch ein laufendes Backup. Warte sonst kurz.", s_error: "Proxmox meldet:",
    askedBecause: "Läuft sonst ohne Nachfrage. Diesmal ist aber kein Snapshot möglich.",
  },
  en: {
    title: "Proxmox Gateway", requests: "Requests", containers: "Containers", menu: "Menu", close: "Close", language: "Deutsch", history: "History", logout: "Sign out",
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
    requestsLead: "What the AI wants to do and where it waits for you.", historyLead: "What the AI has done and what you have decided.", allow: "Allow", deny: "Deny", reason: "Reason given by the AI", exact: "Exactly this command will run",
    inContainer: "in {name}",
    running: "Running now", recent: "Recent", output: "Output", cmd: "Command", today: "Today", yesterday: "Yesterday",
    st_approved: "Starting", st_running: "Running", st_done: "Done", st_failed: "Failed", st_denied: "Denied", st_expired: "Expired",
    auto: "without asking", rules: "What the AI may do here", access: "Access", noContainersText: "Connect one in the gateway container with: pve-mcp add",
    a_update: "Install system updates", a_repair: "Repair an interrupted update", "a_app-update": "Update the app",
    a_restart: "Restart a service: {service}", a_cleanup: "Free disk space: {target}", "a_root-exec": "Run a command as root",
    a_compose_up: "Update a Docker app: {project}", a_compose_pull: "Download a new version: {project}", a_compose_restart: "Restart a Docker app: {project}",
    n_app: "Starts the official updater of the app. The app may be unavailable for a short time.",
    n_root: "Root can do anything in this container, including reading and deleting locked folders. The AI sees the output. Only allow what you understand.",
    n_system: "Installs or cleans up system packages. Services may restart.", n_restart: "The service is unavailable for a moment.",
    c_restart: "Restarts", c_system: "System updates and cleanup", c_app: "App updates", c_root: "Root commands",
    d_restart: "Services and Docker apps", d_system: "Packages, repair, disk space", d_app: "New versions of your apps", d_root: "Every command one by one, never automatic",
    m_auto: "Without asking", m_ask: "Always ask", m_never: "Never",
    readOnly: "Diagnosis only: the AI cannot change anything here.", own: "Own commands", shell: "Yes, without root", noShell: "No, fixed actions only",
    logs: "Logs", logsYes: "Readable", logsNo: "Locked", composeApps: "Docker apps", locked: "Locked folders", open: "Open folders", nothingLocked: "None", change: "Change", changeHow: "In the gateway container:",
    noHistory: "Nothing has happened yet",
    e_exec: "Command without root", e_login: "Website sign-in", e_rule: "Rule changed", e_freeze: "Emergency stop activated", e_unfreeze: "Emergency stop lifted",
    e_allowed: "Allowed by you", e_denied: "Denied by you", e_ask: "Approval requested", e_start: "Started", e_refused: "Refused",
    e_plan: "Preview", "e_disk-usage": "Looked at disk space", "e_docker-status": "Looked at Docker status", e_check: "Checked settings",
    "e_compose-ps": "Looked at a Docker app", "e_compose-logs": "Read logs of a Docker app",
    "a_guest-power_start": "Start", "a_guest-power_shutdown": "Shut down", "a_guest-power_reboot": "Restart", "a_guest-power_stop": "Switch off at once", "a_guest-resources": "Change memory and CPU",
    n_start: "Switches the container or VM on.", n_stop: "Everything in it is unavailable until it runs again.", n_pull: "Like pulling the plug: unsaved data can be lost.", n_resources: "The container takes this at once.", n_resources_vm: "The VM usually takes this after a restart.",
    c_start: "Switch on", c_stop: "Switch off and restart", c_resources: "Memory and CPU", d_start: "The whole container or VM", d_stop: "The whole container or VM", d_resources: "Change what Proxmox assigns",
    memory: "Memory", cores: "CPU cores", unlimited: "unlimited", afterRestart: "Applies after the next restart", guestProblem: "The list of containers and VMs is not up to date:", others: "Other guests", power: "Status", on: "Running", off: "Off",
    onlyOutside: "Not connected: the AI cannot get in. It only sees status and load.", connectCt: "Connect container", connectCtHow: "Run in the gateway container:", noControl: "Start, stop, memory and CPU are not set up. In the gateway container:",
    connect: "Connect AI", connectLead: "Copy the prompt for your AI agent or choose a manual guide.", program: "Method", system: "System", promptProgram: "AI prompt", otherProgram: "Other",
    copy: "Copy", copied: "Copied", noAi: "No AI connected yet", noAiText: "First connect your AI program, for example Claude or Cursor. It takes about a minute.",
    c_snapshot: "Snapshot before changes", d_snapshot: "Before updates and root commands, deleted after 3 days", m_on: "Automatic", m_off: "Never", snapNew: "Made snapshot {name}", snapOld: "Used snapshot {name} from {hours} hours ago", snapNone: "Without snapshot",
    notify: "Notifications", notifyLead: "A message to your phone when the AI is waiting for you.", notifyOn: "Turn on", notifyOff: "Turn off",
    notifyHow: "This uses the free app ntfy, without an account. The message only says that something is waiting, never what or where.", ntfyApp: "Install the app ntfy", ntfyAppText: "You find it in the App Store, on Google Play and on F-Droid.",
    ntfyTopic: "Subscribe to the topic", ntfyTopicText: "Tap the plus in the app and enter this name. Keep it to yourself: whoever knows it gets the messages too.", ntfyTest: "Test it", ntfyTestText: "Send yourself a message. To approve something, your phone has to be in your home network.", ntfySend: "Send a message", sent: "Sent",
    err_push: "The message could not be sent. Does the gateway have internet?", pushProblem: "The last notification could not be sent:",
    sTitle: "Make a snapshot first?", sText: "With it you can reset the container if something goes wrong. This is recommended and usually takes only seconds.", sMake: "Run with snapshot", sSkip: "Without snapshot",
    sNoTitle: "Careful, no snapshot possible", sNoText: "If something goes wrong, you cannot simply reset the container. Run it anyway?", sAnyway: "Run anyway",
    s_setup: "Snapshots are not set up. In the gateway container: pve-mcp guest-control", s_storage: "The storage of this container cannot make snapshots.", s_locked: "The container is locked right now, for example by a running backup. Otherwise wait a moment.", s_error: "Proxmox reports:",
    askedBecause: "Usually runs without asking. But this time no snapshot is possible.",
  },
};

// lucide.dev, ISC license
const ICONS = {
  bell: [["path", {"d": "M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"}], ["path", {"d": "M10.3 21a1.94 1.94 0 0 0 3.4 0"}]],
  plug: [["path", {"d": "M12 22v-5"}], ["path", {"d": "M9 8V2"}], ["path", {"d": "M15 8V2"}], ["path", {"d": "M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"}]],
  copy: [["rect", {"width": "14", "height": "14", "x": "8", "y": "8", "rx": "2", "ry": "2"}], ["path", {"d": "M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"}]],
  external: [["path", {"d": "M15 3h6v6"}], ["path", {"d": "M10 14 21 3"}], ["path", {"d": "M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"}]],
  power: [["path", {"d": "M12 2v10"}], ["path", {"d": "M18.4 6.6a9 9 0 1 1-12.77.04"}]],
  gauge: [["path", {"d": "m12 14 4-4"}], ["path", {"d": "M3.34 19a10 10 0 1 1 17.32 0"}]],
  vm: [["rect", {"width": "20", "height": "14", "x": "2", "y": "3", "rx": "2"}], ["line", {"x1": "8", "x2": "16", "y1": "21", "y2": "21"}], ["line", {"x1": "12", "x2": "12", "y1": "17", "y2": "21"}]],
  inbox: [["polyline", {"points": "22 12 16 12 14 15 10 15 8 12 2 12"}], ["path", {"d": "M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"}]],
  history: [["path", {"d": "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"}], ["path", {"d": "M3 3v5h5"}], ["path", {"d": "M12 7v5l4 2"}]],
  box: [["path", {"d": "M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"}], ["path", {"d": "m3.3 7 8.7 5 8.7-5"}], ["path", {"d": "M12 22V12"}]],
  menu: [["line", {"x1": "4", "x2": "20", "y1": "12", "y2": "12"}], ["line", {"x1": "4", "x2": "20", "y1": "6", "y2": "6"}], ["line", {"x1": "4", "x2": "20", "y1": "18", "y2": "18"}]],
  x: [["path", {"d": "M18 6 6 18"}], ["path", {"d": "m6 6 12 12"}]],
  check: [["path", {"d": "M20 6 9 17l-5-5"}]],
  shield: [["path", {"d": "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"}]],
  lock: [["rect", {"width": "18", "height": "11", "x": "3", "y": "11", "rx": "2", "ry": "2"}], ["path", {"d": "M7 11V7a5 5 0 0 1 10 0v4"}]],
  stop: [["path", {"d": "m15 9-6 6"}], ["path", {"d": "M2.586 16.726A2 2 0 0 1 2 15.312V8.688a2 2 0 0 1 .586-1.414l4.688-4.688A2 2 0 0 1 8.688 2h6.624a2 2 0 0 1 1.414.586l4.688 4.688A2 2 0 0 1 22 8.688v6.624a2 2 0 0 1-.586 1.414l-4.688 4.688a2 2 0 0 1-1.414.586H8.688a2 2 0 0 1-1.414-.586z"}], ["path", {"d": "m9 9 6 6"}]],
  logout: [["path", {"d": "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"}], ["polyline", {"points": "16 17 21 12 16 7"}], ["line", {"x1": "21", "x2": "9", "y1": "12", "y2": "12"}]],
  globe: [["path", {"d": "m5 8 6 6"}], ["path", {"d": "m4 14 6-6 2-3"}], ["path", {"d": "M2 5h12"}], ["path", {"d": "M7 2h1"}], ["path", {"d": "m22 22-5-10-5 10"}], ["path", {"d": "M14 18h6"}]],
  terminal: [["polyline", {"points": "4 17 10 11 4 5"}], ["line", {"x1": "12", "x2": "20", "y1": "19", "y2": "19"}]],
  restart: [["path", {"d": "M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"}], ["path", {"d": "M21 3v5h-5"}]],
  system: [["path", {"d": "M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"}], ["path", {"d": "M12 22V12"}], ["path", {"d": "m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7"}], ["path", {"d": "m7.5 4.27 9 5.15"}]],
  app: [["circle", {"cx": "12", "cy": "12", "r": "10"}], ["path", {"d": "m16 12-4-4-4 4"}], ["path", {"d": "M12 16V8"}]],
  folder: [["path", {"d": "m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"}]],
  chevron: [["path", {"d": "m9 18 6-6-6-6"}]],
  alert: [["path", {"d": "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"}], ["path", {"d": "M12 9v4"}], ["path", {"d": "M12 17h.01"}]],
};
const local = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
let lang = local.get("lang") || (navigator.language.toLowerCase().startsWith("de") ? "de" : "en");
let data = null, shown = "", offline = false, timer = 0, problem = "";
let unlocking = "", unlockingSnapshot = ""; // root request whose password field is open, and the choice made before
const opened = new Set();

const t = (key, values = {}) => (TEXT[lang][key] ?? key).replace(/\{(\w+)\}/g, (_, k) => values[k] ?? "");

function fill(el, props, children) {
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== null && v !== undefined && v !== false) el.setAttribute(k, v);
  }
  el.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false && c !== ""));
  return el;
}
const h = (tag, props = {}, ...children) => fill(document.createElement(tag), props, children);
function icon(name) {
  const svg = fill(document.createElementNS("http://www.w3.org/2000/svg", "svg"), { viewBox: "0 0 24 24", "aria-hidden": "true" }, []);
  svg.append(...ICONS[name].map(([tag, attrs]) => fill(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, [])));
  return svg;
}
const button = (label, onclick, kind = "", props = {}) => h("button", { type: "button", class: `button ${kind}`, onclick, ...props }, label);

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(json.error || "other"), { status: res.status });
  return json;
}
const explain = (err) => (TEXT[lang]["err_" + err.message] ? t("err_" + err.message) : t("err_other"));

// ---- Password form, used inside a request and in the dialog ----
function passwordForm({ label, kind, password, cancel, run, before = [] }) {
  const help = h("p", { class: "help", id: "pw-help" }, password ? t("confirmPassword") : "");
  const field = h("input", { type: "password", id: "pw", name: "password", autocomplete: "off", required: true, "aria-describedby": "pw-help" });
  const submit = h("button", { type: "submit", class: `button ${kind}` }, label);
  return h("form", {
    async onsubmit(event) {
      event.preventDefault();
      submit.disabled = true;
      try {
        await run(field.value);
      } catch (err) {
        if (err.status === 401) return showLogin();
        help.textContent = explain(err);
        help.classList.add("bad");
        if (password) { field.setAttribute("aria-invalid", "true"); field.value = ""; field.focus(); }
      } finally { submit.disabled = false; }
    },
  }, before, password ? h("div", { class: "field" }, h("label", { for: "pw" }, t("password")), field, help) : help,
  h("div", { class: "actions" }, button(t("cancel"), cancel), submit));
}
function ask({ title, text, label, danger, password, run }) {
  const dialog = document.getElementById("dialog");
  dialog.replaceChildren(passwordForm({
    label, password, kind: danger ? "destructive" : "primary", cancel: () => dialog.close(),
    before: [h("div", {}, h("h2", { id: "dialog-title" }, title), text && h("p", { class: "muted" }, text))],
    run: async (pw) => { await run(password ? pw : undefined); dialog.close(); await refresh(); },
  }));
  dialog.setAttribute("aria-labelledby", "dialog-title");
  dialog.showModal();
}

// ---- Words for actions and events ----
const actionTitle = (a) => t("a_" + (["compose", "guest-power"].includes(a.verb) ? `${a.verb}_${a.action}` : a.verb), a);
const guestOf = (vmid) => data.containers.find((c) => c.vmid === vmid) || data.guests.find((g) => g.vmid === vmid);
const kindOf = (vmid) => (guestOf(vmid)?.type === "qemu" ? "VM" : "CT") + ` ${vmid}`;
const nameOf = (vmid) => guestOf(vmid)?.name || kindOf(vmid);
/** "in immich" for something inside the guest, only the name for the guest as a whole. */
const place = (verb, vmid) => (verb.startsWith("guest-") ? nameOf(vmid) : t("inContainer", { name: nameOf(vmid) }));
const amount = (key, v) => (v === null || v === undefined ? t("unlimited") : key === "memory" ? `${(v / 1024).toLocaleString(lang, { maximumFractionDigits: 2 })} GB` : String(v));
/** Old and new values of a resource change, as rows of a list. */
const changes = (r) => ["memory", "cores"].filter((k) => k in r.action).map((k) => [t(k), `${amount(k, r.context.before?.[k])} → ${amount(k, r.action[k])}`]);
const time = (ts) => h("time", { datetime: new Date(ts * 1000).toISOString() }, new Date(ts * 1000).toLocaleTimeString(lang, { timeStyle: "short" }));
function dayOf(ts) {
  const day = new Date(ts * 1000).toDateString();
  if (day === new Date().toDateString()) return t("today");
  if (day === new Date(Date.now() - 864e5).toDateString()) return t("yesterday");
  return new Date(ts * 1000).toLocaleDateString(lang, { dateStyle: "long" });
}
function byDay(items, stamp, row) {
  const days = Map.groupBy ? Map.groupBy(items, (i) => dayOf(stamp(i))) : items.reduce((m, i) => m.set(dayOf(stamp(i)), [...(m.get(dayOf(stamp(i))) || []), i]), new Map());
  return [...days].map(([day, list]) => section(day, h("ul", { class: "group" }, list.map(row))));
}
const section = (title, ...content) => h("section", { class: "section" }, h("h2", {}, title), content);
function fold(key, label, text) {
  const el = h("details", { "data-key": key }, h("summary", {}, icon("chevron"), label), h("pre", { tabindex: "0" }, text));
  el.open = opened.has(key);
  el.addEventListener("toggle", () => { el.open ? opened.add(key) : opened.delete(key); });
  return el;
}
const empty = (name, title, text, more) => h("div", { class: "group empty" }, icon(name), h("h2", {}, title), text && h("p", {}, text), more);

// ---- Requests ----
const KIND_ICON = { root: "terminal", app: "app", system: "system", restart: "restart", start: "power", stop: "power", resources: "gauge" };
function decide(r, decision, password, snapshot) {
  return api("/api/requests/" + r.id, { decision, ...(password === undefined ? {} : { password }), ...(snapshot ? { snapshot } : {}) });
}
/** Resolves with "make", "skip", "" (nothing to choose) or null (cancelled). */
async function chooseSnapshot(r) {
  const found = await api(`/api/requests/${r.id}/snapshot`);
  if (!found.ask) return "";
  const can = found.state === "possible", dialog = document.getElementById("dialog");
  return new Promise((resolve) => {
    let answer = null;
    const pick = (value) => () => { answer = value; dialog.close(); };
    dialog.replaceChildren(h("div", { class: "popup" },
      h("div", { class: "popup-text" }, h("h2", { id: "dialog-title" }, t(can ? "sTitle" : "sNoTitle")),
        !can && h("p", {}, t("s_" + found.reason), found.reason === "error" && ` ${found.detail}`), h("p", { class: "muted" }, t(can ? "sText" : "sNoText"))),
      h("div", { class: "actions" }, button(t("cancel"), pick(null)), can ? [button(t("sSkip"), pick("skip")), button(t("sMake"), pick("make"), "primary")] : button(t("sAnyway"), pick("skip"), "primary"))));
    dialog.setAttribute("aria-labelledby", "dialog-title");
    dialog.addEventListener("close", () => resolve(answer), { once: true });
    dialog.showModal();
  });
}
async function allow(r, event) {
  const target = event.currentTarget;
  target.disabled = true;
  problem = "";
  try {
    const snapshot = await chooseSnapshot(r);
    if (snapshot !== null && r.category === "root") {
      unlocking = r.id;
      unlockingSnapshot = snapshot;
      render(true);
      document.getElementById("pw")?.focus();
      return;
    }
    if (snapshot !== null) await decide(r, "allow", undefined, snapshot);
  } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
  target.disabled = false;
  refresh();
}
async function attempt(event, work) {
  event.currentTarget.disabled = true;
  problem = "";
  try { await work(); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
  refresh();
}
function approval(r, here) {
  const root = r.category === "root";
  return h("article", { class: "approval" + (root ? " root" : ""), "aria-labelledby": "r" + r.id },
    h("header", {}, icon(KIND_ICON[r.category]),
      h("div", {}, h("h2", { id: "r" + r.id }, actionTitle(r.action)), !here && h("p", { class: "muted" }, place(r.action.verb, r.vmid))), time(r.created)),
    root && h("pre", { tabindex: "0", "aria-label": t("exact") }, r.action.command),
    r.reason && h("div", { class: "reason" }, h("p", { class: "muted small" }, t("reason")), h("p", {}, r.reason)),
    r.context.no_snapshot && h("p", { class: "risk" }, icon("alert"), h("span", {}, t("askedBecause"), " ", t("s_" + r.context.no_snapshot.reason), " ", r.context.no_snapshot.reason === "error" && r.context.no_snapshot.detail)),
    r.category === "resources" && h("dl", { class: "values" }, changes(r).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    root || r.action.action === "stop" ? h("p", { class: "risk" }, icon("alert"), h("span", {}, t(root ? "n_root" : "n_pull"))) : h("p", { class: "muted" }, t("n_" + r.category + (r.category === "resources" && r.context.type === "qemu" ? "_vm" : ""))),
    unlocking === r.id
      ? passwordForm({ label: t("allow"), kind: "primary", password: true, cancel: () => { unlocking = ""; render(true); }, run: async (pw) => { await decide(r, "allow", pw, unlockingSnapshot); unlocking = ""; await refresh(true); } })
      : h("div", { class: "actions" },
        button(t("deny"), (e) => attempt(e, () => decide(r, "deny")), "", { "data-key": "deny" + r.id }),
        button(t("allow"), (e) => allow(r, e), "primary", { "data-key": "allow" + r.id })));
}

const STATES = { done: ["good", "check"], failed: ["bad", "x"], denied: ["", "x"], expired: ["", "history"], running: ["wait", "restart"], approved: ["wait", "restart"] };
function requestEntry(r, here) {
  const [kind, symbol] = STATES[r.state], res = r.result || {};
  const changed = Object.entries(res.changed || {}).map(([k, [a, b]]) => `${k} ${a || "?"} → ${b}`).join(", ");
  const out = [res.reason, res.error, res.exit_code ? res.task : "", res.stdout, res.stderr].filter((x) => typeof x === "string" && x.trim()).join("\n");
  const snap = r.context.snapshot;
  const below = [snap && h("p", {}, snap.name ? t(snap.created ? "snapNew" : "snapOld", { name: snap.name, hours: snap.age_hours }) : t("snapNone")), changed && h("p", {}, changed), r.category === "resources" && h("p", {}, changes(r).map((x) => x.join(": ")).join(", ")), res.after_restart && h("p", {}, t("afterRestart")), r.auto && h("p", {}, t("auto")), r.action.command && fold(r.id + "c", t("cmd"), r.action.command), out && fold(r.id + "o", t("output"), out)].filter(Boolean);
  return h("li", { class: "entry" }, time(r.finished || r.created),
    h("div", { class: "what" }, actionTitle(r.action), !here && [" ", h("span", { class: "where" }, place(r.action.verb, r.vmid))]),
    h("span", { class: "state " + kind }, icon(symbol), t("st_" + r.state)), below.length > 0 && h("div", { class: "below" }, below));
}
function requestsPage() {
  return [heading(t("requests"), t("requestsLead")),
    data.pending.length ? h("div", { class: "section" }, data.pending.map((r) => approval(r)))
      : data.ai_seen ? empty("shield", t("none"), t("noneText")) : empty("plug", t("noAi"), t("noAiText"), h("a", { class: "button primary", href: "#/connect" }, t("connect"))),
    data.running.length > 0 && section(t("running"), h("ul", { class: "group" }, data.running.map((r) => requestEntry(r)))),
    data.recent.length > 0 && section(t("recent"), h("ul", { class: "group" }, data.recent.slice(0, 12).map((r) => requestEntry(r))))];
}
const heading = (title, lead) => h("div", { class: "head" }, h("h1", {}, title), h("p", { class: "muted" }, lead));

// ---- Connect an AI client ----
const guess = /mac/i.test(navigator.platform) ? "mac" : /linux/i.test(navigator.platform) && !/android/i.test(navigator.userAgent) ? "linux" : "windows";
const chosen = { client: local.get("client") || "prompt", system: guess, guide: null };
async function loadGuide() {
  const query = new URLSearchParams({ client: chosen.client, system: chosen.system, lang });
  const key = query.toString();
  chosen.key = key;
  try {
    const guide = await api("/api/connect?" + query);
    if (chosen.key !== key) return; // another choice in the meantime
    chosen.guide = { ...guide, key };
  } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
  render(true);
}
function choice(name, label, options) {
  return h("div", { class: "choice", role: "radiogroup", "aria-label": label }, Object.entries(options).map(([value, text]) => h("label", {},
    h("input", { type: "radio", name, value, checked: chosen[name] === value, "data-key": name + value, onchange() { chosen[name] = value; if (name === "client") local.set("client", value); render(true); } }),
    h("span", {}, text || t(value === "prompt" ? "promptProgram" : "otherProgram")))));
}
async function copy(text, event) {
  const target = event.currentTarget;
  try { await navigator.clipboard.writeText(text); } catch { // older browsers
    const area = h("textarea", {}); area.value = text; document.body.append(area); area.select(); document.execCommand("copy"); area.remove();
  }
  target.lastChild.textContent = t("copied");
  setTimeout(() => { target.lastChild.textContent = t("copy"); }, 2000);
}
function connectPage() {
  const key = new URLSearchParams({ client: chosen.client, system: chosen.system, lang }).toString();
  if (chosen.guide?.key !== key && chosen.key !== key) loadGuide();
  const guide = chosen.guide?.key === key ? chosen.guide : null;
  const covered = (code) => (guide.secret ? code.replaceAll(guide.secret, "\u2022".repeat(12)) : code);
  return [heading(t("connect"), t("connectLead")),
    section(t("program"), choice("client", t("program"), data.clients)),
    !["prompt", "other"].includes(chosen.client) && section(t("system"), choice("system", t("system"), data.systems)),
    guide ? h("ol", { class: "steps" }, guide.steps.map((s) => h("li", {}, h("h2", {}, s.title), s.text && h("p", { class: "muted" }, s.text),
      s.code && h("div", { class: "copybox" }, h("pre", { tabindex: "0" }, covered(s.code)), h("button", { type: "button", class: "button primary", onclick: (e) => copy(s.code, e) }, icon("copy"), h("span", {}, t("copy")))),
      s.link && h("p", {}, h("a", { class: "button", href: s.link, target: s.link.startsWith("https:") ? "_blank" : null, rel: "noreferrer" }, icon("external"), s.label)))))
      : h("div", { class: "bone" })];
}

// ---- Notifications ----
function notifyPage() {
  const set = (body) => (e) => attempt(e, () => api("/api/notify", { ...body, lang }));
  if (!data.notify) return [heading(t("notify"), t("notifyLead")), h("div", { class: "group empty" }, icon("bell"), h("p", {}, t("notifyHow")), button(t("notifyOn"), set({ on: true }), "primary"))];
  const step = (title, text, ...more) => h("li", {}, h("h2", {}, t(title)), h("p", { class: "muted" }, t(text)), more);
  return [heading(t("notify"), t("notifyLead")),
    data.notify.problem && h("div", { class: "notice", role: "status" }, icon("alert"), h("p", {}, t("pushProblem"), " ", data.notify.problem)),
    h("ol", { class: "steps" },
      step("ntfyApp", "ntfyAppText", h("p", {}, h("a", { class: "button", href: "https://ntfy.sh", target: "_blank", rel: "noreferrer" }, icon("external"), "ntfy.sh"))),
      step("ntfyTopic", "ntfyTopicText", h("div", { class: "copybox" }, h("pre", {}, data.notify.topic + (data.notify.server === "https://ntfy.sh" ? "" : `\n${data.notify.server}`)),
        h("button", { type: "button", class: "button", onclick: (e) => copy(data.notify.topic, e) }, icon("copy"), h("span", {}, t("copy"))))),
      step("ntfyTest", "ntfyTestText", h("p", {}, button(t("ntfySend"), async (e) => {
        const target = e.currentTarget;
        await attempt(e, () => api("/api/notify", { test: true }));
        if (!problem) target.textContent = t("sent");
      }, "primary", { "data-key": "push" })))),
    h("p", {}, button(t("notifyOff"), set({ on: false })))];
}

// ---- One container ----
const STRICT = { auto: 0, ask: 1, never: 2, off: 0, on: 1 };
function rule(c, category) {
  const now = c.rules[category], group = `rule-${c.vmid}-${category}`;
  const choose = async (mode) => {
    const body = { vmid: c.vmid, category, mode };
    if (STRICT[mode] < STRICT[now]) {
      render(true); // shows the new choice only after it is saved
      return ask({ title: `${t("c_" + category)}: ${t("m_" + mode)}`, text: t("inContainer", { name: nameOf(c.vmid) }), label: t("confirm"), password: true, run: (password) => api("/api/rule", { ...body, password }) });
    }
    problem = "";
    try { await api("/api/rule", body); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
    refresh(true);
  };
  return h("div", { class: "row setting", role: "radiogroup", "aria-labelledby": group },
    h("div", {}, h("h3", { id: group }, t("c_" + category)), h("p", {}, t("d_" + category))),
    h("div", { class: "segments" }, data.choices[category].map((mode) => h("label", {},
      h("input", { type: "radio", name: group, value: mode, checked: mode === now, "data-key": group + mode, onchange: () => choose(mode) }), h("span", {}, t("m_" + mode))))));
}
function containerPage(c) {
  const waiting = data.pending.filter((r) => r.vmid === c.vmid);
  const mine = [...data.running, ...data.recent].filter((r) => r.vmid === c.vmid).slice(0, 8);
  const folders = (list) => h("ul", { class: "group paths" }, list.map((p) => h("li", {}, icon("lock"), p)));
  const connected = "access" in c;
  const setup = !data.guest_control && h("p", { class: "muted small" }, t("noControl"), " ", h("code", {}, "pve-mcp guest-control"));
  const power = c.status && [h("dt", {}, t("power")), h("dd", {}, c.status === "running" ? t("on") : t("off"))];
  return [heading(nameOf(c.vmid), kindOf(c.vmid)),
    waiting.length > 0 && h("div", { class: "section" }, waiting.map((r) => approval(r, true))),
    section(t("rules"), connected && c.access !== "ops" && h("p", { class: "group row" }, t("readOnly")),
      Object.keys(c.rules).length > 0 && h("div", { class: "group" }, Object.keys(c.rules).map((cat) => rule(c, cat))), setup),
    !connected && section(t("access"), h("dl", { class: "group facts" }, power, h("dt", {}, t("own")), h("dd", {}, t("onlyOutside"))),
      c.type !== "qemu" && h("div", { class: "copybox" }, h("pre", { tabindex: "0" }, `pve-mcp add ${c.vmid}`),
        h("button", { type: "button", class: "button", onclick: (e) => copy(`pve-mcp add ${c.vmid}`, e) }, icon("copy"), h("span", {}, t("copy")))),
      c.type !== "qemu" && h("p", { class: "muted small" }, t("connectCtHow"))),
    connected && section(t("access"), h("dl", { class: "group facts" }, power,
      h("dt", {}, t("own")), h("dd", {}, c.shell ? t("shell") : t("noShell")),
      h("dt", {}, t("logs")), h("dd", {}, c.logs ? t("logsYes") : t("logsNo")),
      c.compose.length > 0 && [h("dt", {}, t("composeApps")), h("dd", {}, c.compose.join(", "))],
      c.open.length > 0 && [h("dt", {}, t("open")), h("dd", {}, c.open.map((p) => h("div", {}, h("code", {}, p))))],
      h("dt", {}, t("change")), h("dd", {}, t("changeHow"), " ", h("code", {}, `pve-mcp add ${c.vmid}`)))),
    connected && section(t("locked"), c.protect.length ? folders(c.protect) : h("p", { class: "muted" }, t("nothingLocked"))),
    mine.length > 0 && section(t("recent"), h("ul", { class: "group" }, mine.map((r) => requestEntry(r, true))))];
}

// ---- History ----
function eventTitle(e) {
  const v = e.verb, d = e.detail;
  if (v.startsWith("guest-") && d.action) return actionTitle(d.action);
  if (["allowed", "denied"].includes(v)) return `${t("e_" + v)}: ${actionTitle(d.action || {})}`;
  if (v === "rule") return `${t("c_" + d.category)}: ${t("m_" + d.mode)}`;
  const plain = (x) => { const [verb, action] = x.startsWith("compose-") ? ["compose", x.slice(8)] : x.startsWith("guest-") && x !== "guest-resources" ? ["guest-power", x.slice(6)] : [x]; return TEXT[lang]["e_" + x] || (TEXT[lang]["a_" + verb + (action ? "_" + action : "")] ? actionTitle({ verb, action, ...d }).replace(/: $/, "") : x); };
  if (v.startsWith("denied:")) return `${t("e_refused")}: ${plain(v.slice(7))}`;
  if (v.startsWith("ask:")) return `${t("e_ask")}: ${plain(v.slice(4))}`;
  if (v.startsWith("plan-")) return `${t("e_plan")}: ${plain(v.slice(5))}`;
  if (v.endsWith("-start")) return `${t("e_start")}: ${plain(v.slice(0, -6))}`;
  return plain(v);
}
function eventEntry(e) {
  return h("li", { class: "entry" }, time(e.ts),
    h("div", { class: "what" }, eventTitle(e), e.vmid && [" ", h("span", { class: "where" }, place((e.detail.action?.verb || e.verb).replace("ask:", "").replace("denied:", ""), e.vmid))]),
    !e.ok && h("span", { class: "state bad" }, icon("x"), t("st_failed")),
    e.detail.cmd_preview && h("div", { class: "below" }, h("code", {}, e.detail.cmd_preview)));
}
const historyPage = () => [heading(t("history"), t("historyLead")), data.events.length ? byDay(data.events, (e) => e.ts, eventEntry) : empty("history", t("noHistory"))];

// ---- Shell ----
function route() {
  const [, page, id] = location.hash.split("/");
  const c = page === "ct" && [...data.containers, ...data.guests].find((x) => String(x.vmid) === id);
  return c ? { key: "ct" + c.vmid, title: nameOf(c.vmid), page: () => containerPage(c) }
    : page === "connect" ? { key: "connect", title: t("connect"), page: connectPage }
    : page === "notify" ? { key: "notify", title: t("notify"), page: notifyPage }
    : page === "history" ? { key: "history", title: t("history"), page: historyPage } : { key: "requests", title: t("requests"), page: requestsPage };
}
const count = (n) => n > 0 && h("span", { class: "count" }, String(n));
function sidebar(current) {
  const link = (key, href, symbol, label, extra) => h("a", { class: "nav-row", href, "aria-current": current === key ? "page" : null, "data-key": "nav" + key }, icon(symbol), h("span", {}, label), extra);
  const waiting = (vmid) => data.pending.filter((r) => r.vmid === vmid).length;
  const guest = (c) => link("ct" + c.vmid, `#/ct/${c.vmid}`, c.type === "qemu" ? "vm" : "box", nameOf(c.vmid), count(waiting(c.vmid)) || h("span", { class: "number" }, String(c.vmid)));
  return h("aside", { class: "sidebar" },
    h("div", { class: "brand" }, h("img", { src: "/icon.svg", alt: "", width: "20", height: "20" }), t("title")),
    h("nav", { "aria-label": t("menu") }, link("requests", "#/requests", "inbox", t("requests"), count(data.pending.length)), link("history", "#/history", "history", t("history")), link("connect", "#/connect", "plug", t("connect")), link("notify", "#/notify", "bell", t("notify")),
      h("h2", {}, t("containers")),
      data.containers.length ? data.containers.map(guest) : h("p", { class: "row muted small" }, t("noContainersText")),
      data.guests.length > 0 && [h("h2", {}, t("others")), data.guests.map(guest)]),
    h("footer", {},
      !data.frozen && h("button", { type: "button", class: "nav-row stop", onclick: () => ask({ title: t("stopTitle"), text: t("stopText"), label: t("stopDo"), danger: true, run: () => api("/api/freeze", { on: true }) }) }, icon("stop"), h("span", {}, t("stop"))),
      h("button", { type: "button", class: "nav-row", lang: lang === "de" ? "en" : "de", onclick: switchLanguage }, icon("globe"), h("span", {}, t("language"))),
      h("button", { type: "button", class: "nav-row", async onclick() { await api("/api/logout", {}).catch(() => {}); showLogin(); } }, icon("logout"), h("span", {}, t("logout")))));
}
function switchLanguage() {
  lang = lang === "de" ? "en" : "de";
  local.set("lang", lang);
  data ? render(true) : showLogin();
}
function menu(open) { document.querySelector(".shell")?.classList.toggle("open", open); }

function render(force) {
  const r = route();
  document.documentElement.lang = lang;
  document.title = (data.pending.length ? `(${data.pending.length}) ` : "") + `${r.title}, ${t("title")}`;
  const state = JSON.stringify([{ ...data, now: 0 }, r.key, lang, offline, problem, unlocking]);
  // Nothing new, or a password is being typed: leave the page alone
  if (!force && (state === shown || document.querySelector("main .field input"))) return;
  shown = state;
  const focus = document.activeElement?.closest("[data-key]")?.dataset.key;
  const wasOpen = document.querySelector(".shell.open");
  document.getElementById("app").replaceChildren(h("div", { class: "shell" + (wasOpen ? " open" : "") }, sidebar(r.key), h("button", { type: "button", class: "scrim", "aria-label": t("close"), onclick: () => menu(false) }),
    h("div", {}, h("div", { class: "topbar" }, h("button", { type: "button", class: "button ghost", "aria-label": t("menu"), onclick: () => menu(true) }, icon("menu")), h("span", {}, r.title), r.key !== "requests" && count(data.pending.length)),
      h("main", {}, h("div", { class: "column" },
        offline && h("div", { class: "notice", role: "alert" }, icon("alert"), h("p", {}, t("offline"))),
        data.guest_problem && h("div", { class: "notice", role: "status" }, icon("alert"), h("p", {}, t("guestProblem"), " ", data.guest_problem)),
        problem && h("div", { class: "notice", role: "alert" }, icon("alert"), h("p", {}, problem), h("button", { type: "button", class: "button ghost", "aria-label": t("close"), onclick: () => { problem = ""; render(); } }, icon("x"))),
        data.frozen && h("div", { class: "notice", role: "alert" }, icon("stop"), h("p", {}, t("stopped"), data.frozen === "cli" && [" ", t("err_frozen_by_cli")]),
          data.frozen === "web" && button(t("resume"), () => ask({ title: t("resume"), label: t("resume"), password: true, run: (password) => api("/api/freeze", { on: false, password }) }))),
        r.page())))));
  if (focus) document.querySelector(`[data-key="${CSS.escape(focus)}"]`)?.focus({ preventScroll: true });
}

async function refresh(force) {
  clearTimeout(timer);
  try {
    data = await api("/api/state");
    offline = false;
    if (unlocking && !data.pending.some((r) => r.id === unlocking)) { unlocking = ""; force = true; }
  } catch (err) {
    if (err.status === 401) return showLogin();
    offline = true;
  }
  if (data) render(force);
  timer = setTimeout(refresh, document.hidden ? 20000 : 3000);
}
addEventListener("visibilitychange", () => { if (!document.hidden && data) refresh(); });
addEventListener("hashchange", () => { if (!data) return; unlocking = ""; problem = ""; menu(false); render(true); scrollTo(0, 0); });
addEventListener("keydown", (e) => { if (e.key === "Escape") menu(false); });

function showLogin() {
  clearTimeout(timer);
  data = null;
  shown = unlocking = problem = "";
  document.documentElement.lang = lang;
  document.title = t("title");
  document.getElementById("dialog").close();
  const help = h("p", { class: "help", id: "pw-help" }, t("loginHelp"));
  const field = h("input", { type: "password", id: "pw", name: "password", autocomplete: "current-password", required: true, "aria-describedby": "pw-help" });
  const submit = h("button", { type: "submit", class: "button primary" }, t("login"));
  document.getElementById("app").replaceChildren(h("main", { class: "login" },
    h("div", { class: "head" }, h("img", { src: "/icon.svg", alt: "", width: "36", height: "36" }), h("h1", {}, t("title")), h("p", { class: "muted" }, t("loginIntro"))),
    h("form", {
      async onsubmit(event) {
        event.preventDefault();
        submit.disabled = true;
        try { await api("/api/login", { password: field.value }); await refresh(true); } catch (err) {
          help.textContent = explain(err);
          help.classList.add("bad");
          field.setAttribute("aria-invalid", "true");
          field.select();
        } finally { submit.disabled = false; }
      },
    }, h("div", { class: "field" }, h("label", { for: "pw" }, t("password")), field, help), submit),
    button(t("language"), switchLanguage, "ghost")));
  field.focus();
}

document.getElementById("app").replaceChildren(h("main", { "aria-busy": "true" }, h("div", { class: "column" }, h("div", { class: "bone" }), h("div", { class: "bone" }))));
refresh().then(() => { if (!data && offline) showLogin(); });
