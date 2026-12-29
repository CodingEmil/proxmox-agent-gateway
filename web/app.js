"use strict";
// Everything from the server is shown as text (never as HTML): commands and reasons come from the AI.

const TEXT = {
  de: {
    overview: "Übersicht", rules: "Regeln", permissions: "Zugriff", settings: "Einstellungen", filters: "Filter",
    openIssues: "Offen", monitoring: "Überwachung", ignored: "Ignoriert", noIgnored: "Keine ignorierten Probleme", aiTasks: "KI-Aufträge",
    upkeep: "Wartung", advanced: "Erweitert", connections: "KI-Verbindungen", guide: "Einrichtung anzeigen", active: "Aktiv", inactive: "Inaktiv",
    noRules: "Für diesen Gast sind keine Regeln verfügbar.", reviewRequest: "Anfrage prüfen", addNote: "Notiz hinzufügen", noInside: "Kein Zugang im Gast", nextSteps: "Weitere Schritte",
    title: "Proxmox Gateway", requests: "Anfragen", guests: "Gäste", containers: "Container", menu: "Menü", close: "Schließen", language: "English", history: "Verlauf", logout: "Abmelden",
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
    requestsLead: "Was die KI tun möchte und worauf sie von dir wartet.", historyLead: "Was die KI getan hat und was du entschieden hast.", deny: "Ablehnen", reason: "Begründung der KI", exact: "Genau dieser Befehl wird ausgeführt",
    inContainer: "in {name}",
    running: "Läuft gerade", recent: "Zuletzt", output: "Ausgabe", cmd: "Befehl", today: "Heute", yesterday: "Gestern",
    st_approved: "Startet", st_running: "Läuft", st_done: "Fertig", st_failed: "Fehlgeschlagen", st_denied: "Abgelehnt", st_expired: "Abgelaufen",
    auto: "ohne Nachfrage", access: "Zugang", noContainersText: "Im Gateway-Container verbinden mit: pve-mcp add",
    a_update: "Systemupdates installieren", a_repair: "Unterbrochenes Update reparieren", "a_app-update": "App aktualisieren",
    a_restart: "Dienst neu starten: {service}", a_cleanup: "Speicher aufräumen: {target}", "a_root-exec": "Befehl als root ausführen",
    a_compose_up: "Docker-App aktualisieren: {project}", a_compose_pull: "Neue Version laden: {project}", a_compose_restart: "Docker-App neu starten: {project}",
    n_app: "Startet den offiziellen Updater der App. Das Update kann die App kurz unterbrechen.",
    n_root: "Root darf in diesem Container alles, auch gesperrte Ordner lesen und löschen. Die Ausgabe sieht die KI. Erlaube nur, was du verstehst.",
    n_system: "Installiert oder räumt Systempakete auf. Dienste können dabei neu starten.", n_restart: "Der Dienst ist kurz nicht erreichbar.",
    c_restart: "Neustarts", c_system: "Systemupdates und Aufräumen", c_app: "App-Updates", c_root: "Root-Befehle",
    d_restart: "Dienste und Docker-Apps", d_system: "Pakete, Reparatur, Speicherplatz", d_app: "Neue Versionen deiner Apps", d_root: "Jeder Befehl einzeln, nie automatisch",
    m_auto: "Ohne Nachfrage", m_ask: "Immer fragen", m_never: "Nie",
    own: "Eigene Befehle", shell: "Ja, ohne root", noShell: "Nein, nur feste Aktionen",
    logs: "Logs", logsYes: "Lesbar", logsNo: "Gesperrt", composeApps: "Docker-Apps", locked: "Gesperrte Ordner", open: "Offene Ordner", nothingLocked: "Keine",
    noHistory: "Noch nichts passiert",
    e_exec: "Befehl ohne root", e_login: "Anmeldung an der Website", e_rule: "Regel geändert", e_freeze: "Not-Aus aktiviert", e_unfreeze: "Not-Aus aufgehoben",
    e_allowed: "Von dir erlaubt", e_denied: "Von dir abgelehnt", e_refused: "Verweigert",
    "e_disk-usage": "Speicherplatz angesehen", "e_docker-status": "Docker-Status angesehen", e_check: "Einstellungen geprüft",
    "e_compose-ps": "Docker-App angesehen", "e_compose-logs": "Logs der Docker-App gelesen",
    "a_guest-power_start": "Starten", "a_guest-power_shutdown": "Herunterfahren", "a_guest-power_reboot": "Neu starten", "a_guest-power_stop": "Sofort ausschalten", "a_guest-resources": "RAM und CPU ändern",
    n_start: "Schaltet den Container oder die VM ein.", n_stop: "Danach ist alles darin nicht erreichbar, bis er wieder läuft.", n_pull: "Wie Stecker ziehen: Ungespeicherte Daten können verloren gehen.", n_resources: "Der Container übernimmt das sofort.", n_resources_vm: "Die VM übernimmt das meist erst nach einem Neustart.",
    c_start: "Einschalten", c_stop: "Ausschalten und neu starten", c_resources: "RAM, CPU und Festplatte", d_start: "Den ganzen Container oder die VM", d_stop: "Den ganzen Container oder die VM", d_resources: "Zuteilung in Proxmox ändern",
    memory: "RAM", cores: "CPU-Kerne", unlimited: "unbegrenzt", afterRestart: "Gilt nach dem nächsten Neustart", guestProblem: "Die Liste der Container und VMs ist nicht aktuell:", others: "Weitere Gäste", power: "Status", on: "Läuft", off: "Aus",
    connectCt: "Container verbinden", noControl: "Start, Stopp, RAM, CPU und Snapshots sind nicht eingerichtet.",
    connect: "KI verbinden", connectLead: "Erstelle einen Zugang und gib den Prompt deinem KI-Agenten. Er richtet die Verbindung selbst ein.",
    hostLogsTitle: "Proxmox-Host-Journal", hostLogsText: "Optional kann die KI auch Protokolle des Hosts lesen, etwa von Diensten, Kernel und Backups.",
    hostGuide: "Leserecht einrichten oder entziehen", grant: "Freigabe vorbereiten", revoke: "Entzug vorbereiten",
    hostHow: "Führe einen dieser Befehle aus. Prüfe danach die ausgegebenen Befehle und führe sie in der Shell des Proxmox-Hosts aus. Erst dort ändern sich die Rechte.",
    prompt: "Prompt kopieren", preview: "Vorschau ohne Passwort", secret: "Die Kopie enthält das Zugangspasswort. Nur an deinen vertrauten Agenten weitergeben.",
    testAi: "Verbindung testen", testHow: "Frage deinen Agenten, welche Container auf Proxmox laufen.", seen: "Eine KI hat sich schon verbunden", unseen: "Noch hat sich keine KI verbunden",
    addHow: "Für Logs und Updates muss die KI in den Container. Füge das in die Shell des Proxmox-Hosts ein, dort wählst du Container und Rechte aus.",
    listTitle: "Container und VMs", search: "Name oder ID suchen", noMatches: "Kein Gast gefunden", guest: "Gast", allGuests: "Alle Gäste",
    listLead: "Wähle einen Gast, um Zugänge und Freigaben zu prüfen.", via: "Nur Proxmox", ops: "Verwaltung", unprivileged: "Diagnose", unknown: "Unbekannt",
    outside: "Über Proxmox", inside: "Im Container", accessHint: "„Nur Proxmox“ bedeutet, dass die KI je nach Regel den Gast von außen steuern kann. Sie hat keinen Zugang im Gast.",
    light: "Helle Ansicht", dark: "Dunkle Ansicht", review: "Befehl prüfen", once: "Einmal erlauben",
    blocked: "Durch die aktuelle Regel gesperrt.", setValue: "Auf {value} ändern", changeMemory: "Arbeitsspeicher ändern", changeCores: "CPU-Kerne ändern",
    profiles: "Berechtigungsprofil", profile_never: "Nur Diagnose", profile_ask: "Mit Freigabe", profile_auto: "Automatisch", apply: "Profil anwenden",
    profileInfo: "Das Profil gilt für alle Aktionsregeln, auch für Proxmox. Shell-Zugang, Logs, Snapshots und laufende Aufgaben bleiben unverändert. Gesperrte Root-Befehle bleiben gesperrt.",
    profileConfirm: "Diese Regeln ändern sich für {name}", err_rules_changed: "Die Regeln haben sich geändert. Bitte erneut prüfen.",
    err_clipboard: "Kopieren fehlgeschlagen. Prüfe die Browser-Berechtigung für die Zwischenablage.",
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
    loop: "Läuft sonst ohne Nachfrage. Die KI hat das aber gerade schon {n}-mal gemacht. Prüfe, ob sie festhängt.",
    v_important: "Wichtig", v_changes: "Änderungen", v_decisions: "Entscheidungen", v_errors: "Fehler", v_all: "Alles", view: "Anzeigen",
    everyGuest: "Alle Gäste", period: "Zeitraum", d_0: "Jederzeit", d_1: "24 Stunden", d_7: "7 Tage", d_30: "30 Tage", searchHistory: "Suchen, z. B. nginx",
    nothingFound: "Nichts gefunden", nothingImportant: "Noch nichts Wichtiges passiert", nothingFoundText: "Unter „Alles“ siehst du auch, was die KI nur angesehen hat.", older: "Ältere laden", showAll: "Alles anzeigen",
    reads: "{n}-mal nachgesehen", exitCode: "Exit-Code {rc}", byYou: "von dir erlaubt", byAdmin: "von dir gestartet", deniedNote: "Deine Begründung: {note}", ipFrom: "von {ip}",
    r_frozen: "Not-Aus war aktiv", r_target: "Container ist nicht dafür freigegeben", r_ssrf: "Adresse ist nicht erlaubt", "r_no-shell": "Hier sind nur feste Aktionen erlaubt", "r_read-only": "Diese KI darf nur überwachen",
    ruleSays: "Deine Regel steht auf „Nie“", ruleDefault: "wieder wie für alle Gäste",
    e_client_add: "Zugang erstellt: {name}", e_client_remove: "Zugang gesperrt: {name}", sharedKey: "Gemeinsamer Schlüssel", e_grant: "Ohne Nachfrage für {time}: {what}", e_grant_end: "Wieder mit Nachfrage: {what}", hours: "{n} Std.",
    "e_snapshot-left": "Alter Snapshot konnte nicht gelöscht werden: {name}", "e_vm-info": "VM angesehen", e_health: "Zustand geprüft",
    denyTitle: "Ablehnen", denyText: "Wenn du willst, sag der KI, warum. Dann versucht sie es passend anders.", denyLabel: "Begründung (freiwillig)", denyHint: "z. B. Bitte erst heute Abend",
    grantButton: "1 Stunde erlauben", grantTitle: "1 Stunde lang nicht mehr fragen?", grantText: "Gilt nur für „{what}“ in {name}. Danach fragt die KI wieder. Du kannst es jederzeit beenden.", grantUntil: "Ohne Nachfrage bis {time}", grantEnd: "Beenden",
    c_setup: "Pakete und Dienste", d_setup: "Pakete installieren, Dienste starten, stoppen und beim Booten", c_config: "Dateien ändern", d_config: "Einzelne Textdateien, mit Rückgängig-Knopf",
    c_save: "Snapshots und Backups erstellen", d_save: "Löscht nie ein altes Backup", c_rollback: "Auf Snapshot zurücksetzen", d_rollback: "Verwirft alles seit dem Snapshot, mit Passwort", c_vm: "Befehle in der VM", d_vm: "Mit vollen Rechten, jeder Befehl einzeln",
    a_service_start: "Dienst starten: {service}", a_service_stop: "Dienst stoppen: {service}", a_service_enable: "Dienst einschalten, auch beim Booten: {service}", a_service_disable: "Dienst dauerhaft ausschalten: {service}",
    a_install: "Pakete installieren: {packages}", "a_file-edit": "Datei ändern: {path}", "a_file-new": "Datei anlegen: {path}", "a_file-undo": "Dateiänderung zurücknehmen",
    "a_guest-snapshot_create": "Snapshot erstellen", "a_guest-snapshot_rollback": "Auf Snapshot zurücksetzen: {name}", "a_guest-backup": "Backup erstellen auf {storage}", "a_guest-disk": "Festplatte {disk} vergrößern", "a_vm-exec": "Befehl in der VM ausführen",
    n_install: "Pakete kommen aus den Quellen, die im Container eingerichtet sind.", n_service: "Ein ausgeschalteter Dienst ist nicht erreichbar, bis ihn jemand wieder startet.", n_service_on: "Der Dienst läuft danach im Hintergrund.", n_config: "Die alte Fassung wird gesichert. Du kannst sie danach im Verlauf mit einem Klick zurückholen.",
    n_save: "Ein Snapshot wird nach 3 Tagen gelöscht. Ein Backup bleibt, bis du es löschst.", n_rollback: "Alles, was seit dem {time} passiert ist, geht verloren, auch Daten der App.", newerSnapshots: "Neuere Snapshots: {names}. Bei ZFS müssen sie vorher gelöscht werden.",
    n_vm: "Der Befehl darf in dieser VM alles. Die Ausgabe sieht die KI. Erlaube nur, was du verstehst.", n_disk: "Das lässt sich nicht rückgängig machen, eine Festplatte kann nur wachsen.", disk: "Größe", freeStorage: "Frei auf {storage}",
    before: "Vorher", after: "Nachher", checkEdit: "Änderung prüfen", check: "Prüfen", undo: "Rückgängig", undoTitle: "Diese Änderung zurücknehmen?", undoText: "{path} bekommt wieder den Inhalt von vorher. Das geht nur, wenn seitdem niemand die Datei geändert hat.", undone: "Zurückgenommen",
    err_gone_undo: "Diese Änderung lässt sich nicht mehr zurücknehmen.", from: "von {name}", askedBy: "angefragt von {name}", showEdit: "Änderung ansehen",
    defaults: "Standardregeln", defaultsLead: "Gelten für jeden Gast, für den du nichts anderes eingestellt hast.", ownRules: "Eigene Regeln: {list}", resetRules: "Auf Standard zurücksetzen", resetText: "Dann gelten hier wieder die Regeln für alle Gäste.",
    more: "Mehr erlauben", moreText: "Diese Rechte hat das Gateway anfangs nicht. Jeder Befehl zeigt dir Zeilen für die Shell des Proxmox-Hosts. Erst dort bekommt es das Recht.", moreBackup: "Backups starten", moreDisk: "Festplatten vergrößern", moreVm: "In VMs arbeiten", moreOn: "Eingerichtet", vmHint: "Danach schaltest du jede VM einzeln frei.",
    name: "Name", clientName: "Wie heißt die KI?", clientHint: "z. B. Claude auf dem Laptop", readOnly: "Darf nur überwachen, nichts ändern", create: "Zugang erstellen", createText: "Jede KI bekommt einen eigenen Schlüssel. Du kannst ihn jederzeit einzeln sperren.",
    keyOnce: "Der Schlüssel im Prompt wird nur jetzt angezeigt. Gib ihn nur an deinen vertrauten Agenten weiter.", createFirst: "Erscheint, sobald der Zugang erstellt ist.", another: "Weiteren Zugang erstellen", waitFor: "Warte auf die erste Verbindung ...", connected: "{name} ist verbunden",
    clients: "Zugänge", lastSeen: "Zuletzt aktiv: {time}", neverSeen: "Noch nie verbunden", onlyRead: "Nur überwachen", block: "Sperren", unblock: "Wieder erlauben", blockTitle: "{name} sperren?", blockText: "Diese KI kommt dann sofort nicht mehr auf das Gateway.",
    sharedText: "Der Schlüssel aus der Zeit vor den einzelnen Zugängen. Sperre ihn, wenn jede KI einen eigenen Zugang hat.", blockedKey: "Gesperrt",
    setupTitle: "Einrichtung", s_ai: "KI verbinden", s_ct: "Ersten Container verbinden", s_control: "Snapshots und Start/Stopp einrichten", s_push: "Benachrichtigung aufs Handy", hide: "Ausblenden",
    health: "Zustand des Gateways", healthUpdate: "Eine neue Version ist da", healthOpen: "Neue Ordner in {name} sind noch nicht gesperrt", healthOffline: "{name} ist nicht erreichbar", healthOld: "Die tägliche Prüfung ist überfällig",
    onHost: "In der Shell des Proxmox-Hosts:", inGateway: "Im Gateway-Container:",
    problems: "Probleme", problemsLead: "Das Gateway schaut selbst nach, auch wenn gerade keine KI verbunden ist.", noProblems: "Keine Probleme gefunden", checkedAt: "Zuletzt geprüft: {time}", notChecked: "Die erste Prüfung läuft gleich.",
    problemCount: "{n} Probleme gefunden", problemOne: "1 Problem gefunden", show: "Ansehen", since: "Gefunden: {time}", ignore: "Ignorieren", unignore: "Wieder beachten", ignoredTitle: "Ignoriert ({n})", ignoreHint: "Ignorierte Probleme melden sich nicht mehr, auch nicht aufs Handy.",
    l_critical: "Dringend", l_warning: "Bald ansehen", l_info: "Gut zu wissen", letAi: "Von der KI lösen lassen", letAiText: "Kopiere den Auftrag und gib ihn deiner KI. Änderungen legt sie dir hier zur Freigabe vor.", copyTask: "Auftrag kopieren",
    task_solve: "Kümmere dich um die offenen Probleme auf meinem Proxmox: Rufe get_open_problems mit refresh=true auf und erkläre mir die Liste kurz, das Dringendste zuerst. Finde dann für jedes Problem die Ursache und mach die kleinste Änderung, die es löst. Prüfe danach, ob es weg ist, und ergänze die Notizen. Was nur ich am Proxmox-Host tun kann, gibst du mir als fertige Befehle mit einer kurzen Erklärung.",
    task_takeover: "Übernimm die Verwaltung meines Proxmox-Servers. Heute ist dein erster Tag, also schau nur und schreibe Notizen, ändere nichts. Rufe get_open_problems mit refresh=true auf und sieh dir zuerst Server, Speicher und Backups an. Arbeite danach in kleinen Schritten: immer nur einen Gast ansehen, seine Notizen sofort mit save_notes speichern, dann den nächsten. Gäste, die schon Notizen haben, überspringst du. Schreib auf, wofür der Gast da ist, wo seine Daten liegen und wovon er abhängt. Kennzeichne Vermutungen und schreib niemals Passwörter auf. Speichere zum Schluss eine Übersicht unter der Nummer 0. Sag mir danach in einfachen Worten, was hier läuft, was gut ist und welche drei bis fünf Dinge am dringendsten sind, mit deinem Vorschlag dazu.",
    takeover: "Verwaltung übergeben", takeoverText: "Die KI lernt deinen Server kennen und legt Notizen an, damit sie beim nächsten Mal Bescheid weiß. Sie ändert dabei nichts.",
    p_node_offline: "Server {node} ist nicht erreichbar", p_storage_full: "Speicher {name} ist zu {pct} % voll", p_guest_disk: "Festplatte ist zu {pct} % voll", p_guest_down: "Soll beim Booten starten, ist aber aus",
    p_host_disk: "Systemplatte von {node} ist zu {pct} % voll", p_host_memory: "RAM von {node} ist zu {pct} % belegt", p_host_service: "Dienst {name} auf {node} läuft nicht", p_host_updates: "{count} Updates für {node}", p_host_reboot: "{node} braucht einen Neustart für den neuen Kernel",
    p_cert: "Zertifikat von {node} läuft in {days} Tagen ab", p_disk_health: "Festplatte {name} in {node} meldet {health}", p_disk_worn: "SSD {name} in {node} ist fast verschlissen, noch {pct} %", p_zfs: "ZFS-Pool {name} auf {node} ist {health}",
    p_backup_no_jobs: "Es gibt keinen einzigen Backup-Auftrag", p_backup_none: "Ist in keinem Backup-Auftrag", p_backup_old: "Letztes Backup ist {days} Tage alt", p_backup_failed: "Das letzte Backup auf {node} hatte Fehler", p_pbs_verify: "Backup {name} auf dem Backup-Server ist beschädigt",
    p_ct_unreachable: "Gateway erreicht den Container nicht", p_ct_units: "Abgestürzte Dienste: {names}", p_ct_docker: "Docker-Probleme: {names}", p_ct_disk: "{path} ist zu {pct} % voll", p_ct_oom: "RAM war {count}-mal voll", p_snapshot_old: "Snapshot {name} ist {days} Tage alt und wird immer größer",
    h_host_updates: "In der Shell des Proxmox-Hosts: apt update && apt dist-upgrade. Danach eventuell neu starten.", h_host_reboot: "Beim Neustart sind kurz alle Gäste aus. Mach das zu einer ruhigen Zeit.", h_snapshot_old: "Lösche ihn in Proxmox, wenn du ihn nicht mehr brauchst.", h_backup_none: "In Proxmox unter Rechenzentrum → Backup aufnehmen, oder ignorieren, wenn das Absicht ist.", h_backup_no_jobs: "In Proxmox unter Rechenzentrum → Backup einen Auftrag anlegen.",
    h_disk_health: "Sichere deine Daten und tausche die Platte.", h_disk_worn: "Plane einen Austausch ein.", h_zfs: "Sichere deine Daten und sieh dir den Pool an: zpool status",
    e_problem: "Problem gefunden", "e_problem-gone": "Problem gelöst", e_maintenance: "Wartung fertig: {ok} erfolgreich, {failed} fehlgeschlagen", e_note: "Notizen geändert", e_plan: "Automatische Wartung geändert", e_preview: "Vorschau",
    notes: "Notizen", serverNotes: "Notizen zum Server", notesHint: "Wofür ist dieser Gast da, was ist besonders? Die KI liest das vor der Arbeit und ergänzt es. Keine Passwörter.", noNotes: "Noch keine Notizen", serverHint: "Was sollte jemand wissen, der deinen Server verwaltet? Die KI liest das zuerst und ergänzt es. Keine Passwörter.",
    apps: "Apps überwachen", appsText: "Das Gateway ruft diese Adressen alle 5 Minuten auf und meldet sich, wenn eine App nicht antwortet.", appName: "Name, z. B. Immich", appUrl: "Adresse, z. B. http://192.168.1.20:2283", add: "Hinzufügen", remove: "Entfernen", works: "Antwortet", notYet: "Noch nicht geprüft", err_invalid: "Bitte prüfe die Eingabe.",
    aiAccess: "KI-Zugriff", aiAccessLead: "Was die KI in deinen Containern lesen kann. Das Gateway prüft das täglich selbst.", accessKinds: "Offen: {list}", accessFixed: "Nur feste Aktionen", accessNever: "Noch nicht geprüft", accessNone: "Noch kein Container verbunden. In andere Gäste kommt die KI nicht hinein.", accessOthers: "In alle anderen Gäste kommt die KI nicht hinein.",
    accessTitle: "Was die KI hier lesen kann", accessText: "Das Gateway prüft das täglich selbst, mit den Rechten der KI. Es schaut nach Art und Anzahl und schickt keine Inhalte an die KI.", accessGood: "Nichts Auffälliges gefunden", accessPartial: "Sehr große Ordner wurden nur teilweise geprüft.", accessNot: "Noch nicht geprüft.", accessOff: "Die KI hat hier keine eigenen Befehle und kann nichts frei lesen.",
    accessLimit: "Grün heißt nicht garantiert sicher: Ein Geheimnis in einer unauffälligen Datei kann übersehen werden, und ein Root-Befehl, den du erlaubst, darf alles lesen.", accessCheckedAt: "Geprüft: {time}", accessOk: "Ist gewollt", accessBack: "Wieder beachten", accessAccepted: "Von dir erlaubt ({n})", accessFound: "Die KI kann in {name} etwas Vertrauliches lesen",
    ac_secret: "Passwörter oder Schlüssel", ac_cmdline: "Passwort in der Befehlszeile", ac_docker: "Voller Zugriff auf Docker", ac_media: "Fotos und Videos", ac_docs: "Dokumente", ac_db: "Datenbank", ac_backup: "Backup", ac_logs: "Logs, obwohl du sie gesperrt hast",
    accessLock: "Zum Sperren im Gateway-Container, danach wird neu geprüft:", accessFix_cmdline: "Lege das Passwort in eine Datei, die nur root lesen darf, statt es beim Start mitzugeben.", accessFix_docker: "Entziehe anderen Benutzern das Schreibrecht auf diese Datei.", accessFix_system: "Entziehe den Dateien das Leserecht für andere: chmod o-r",
    accessAi: "Von der KI gegenprüfen lassen", accessAiText: "Die KI überlegt anhand von Apps, Ordnern und Sperren, ob etwas fehlt. Sie öffnet dabei keine Dateien.",
    task_access: "Prüfe, ob du in Container {vmid} Zugriff auf Vertrauliches hast, das du nicht brauchst. Öffne dafür keine Dateien, liste keine Ordner auf und nutze run_in_container nicht. Nutze nur list_enrolled_containers, get_guest_details, docker_status und get_notes für {vmid}. Überlege: Welche App läuft hier, und wo liegen bei ihr normalerweise Fotos, Dokumente, Datenbank und Passwörter? Sind diese Ordner und alle eingebundenen Speicher gesperrt? Brauchst du Logs und eigene Befehle hier wirklich? Sag mir in einfachen Worten, was gut ist, was fehlt und welche Ordner ich sperren soll. Kennzeichne, was du nur vermutest. Ändere nichts.",
    p_backup_unstable: "{count} Backup-Läufe auf {node} hatten in den letzten 7 Tagen Fehler oder Warnungen, der neueste war in Ordnung", h_backup_unstable: "Sieh in Proxmox unten bei den Aufgaben nach, welcher Gast betroffen war, oder lass die KI die Protokolle lesen.", p_backup_unseen: "Wie alt deine Backups sind, kann das Gateway nicht sehen", h_backup_unseen: "Das heißt nicht, dass welche fehlen. Proxmox zeigt Backups nur, wenn man auch welche anlegen darf. Freischalten unter Einstellungen → Standardregeln → Erweitert → Backups starten.",
    checkNow: "Jetzt prüfen", checkingNow: "Prüfung läuft ...",
    p_backup_test: "Backup hat den Test nicht bestanden: {why}", h_backup_test: "Verlass dich nicht auf dieses Backup. Lass die KI die Ursache suchen.", p_vm_disk: "{path} ist zu {pct} % voll",
    "a_guest-test-backup": "Backup testen", n_test: "Das Gateway stellt das Backup vom {time} als Kopie wieder her, startet sie kurz ohne Netzwerk und löscht sie danach. Das Original bleibt unberührt.", copySize: "Platz für die Kopie", testedAt: "Backup getestet: {time}, in Ordnung", testFailed: "Backup-Test vom {time} fehlgeschlagen",
    planTests: "Danach jedes Mal das Backup eines Gastes testen", planTestsNeed: "Dafür braucht das Gateway unter „Erweitert“ die Rechte für Backups und neue Container.",
    reportTitle: "Monatsbericht", reportText: "Die KI fasst zusammen, was passiert ist, was knapp wird und was du entscheiden solltest.", task_report: "Schreib mir den Monatsbericht über meinen Proxmox-Server, in einfachen Worten und höchstens eine Seite. Nutze get_report mit days=30, get_open_problems mit refresh=true, get_backup_status, list_storage und get_notes. Sag mir: Was wurde gemacht, was ging schief, was wird knapp und wann, sind die Backups aktuell und getestet, und welche ein bis drei Dinge soll ich entscheiden? Ändere nichts.",
    p_app_down: "{name} antwortet nicht ({why})", h_app_down: "Die App ist gerade nicht erreichbar.", keyPassword: "Ein weiterer Zugang, der etwas ändern darf, braucht dein Passwort.", edit: "Bearbeiten", save: "Speichern", editedBy: "Zuletzt geändert {time}, von {name}", you: "dir",
    maintenance: "Automatische Wartung", maintenanceText: "Installiert Systemupdates zu einer festen Zeit, auch wenn keine KI verbunden ist. Vorher macht das Gateway einen Snapshot, wo das geht. Es gilt für verbundene Container, bei denen Systemupdates ohne Nachfrage laufen.", maintenanceFor: "Zurzeit: {names}", maintenanceNone: "Zurzeit trifft das auf keinen Container zu.", maintenanceRuns: "Läuft gerade", byPlan: "geplante Wartung",
    turnOn: "Einschalten", turnOff: "Ausschalten", weekday: "Tag", hour: "Uhrzeit", day_0: "Montag", day_1: "Dienstag", day_2: "Mittwoch", day_3: "Donnerstag", day_4: "Freitag", day_5: "Samstag", day_6: "Sonntag", day_7: "Jeden Tag", oclock: "{h} Uhr",
    c_create: "Neue Container anlegen", d_create: "Nur in einem eigenen Pool", n_create: "Der Container bekommt Internet und eine Adresse per DHCP. Danach verbindest du ihn selbst mit dem Gateway.", "a_guest-create": "Container anlegen: {name}", "a_guest-options_on": "Beim Booten starten", "a_guest-options_off": "Beim Booten nicht mehr starten",
    n_options: "Gilt ab dem nächsten Start des Proxmox-Hosts.", template: "Vorlage", storage: "Speicher", network: "Netzwerk", moreOptions: "Autostart ändern", moreCreate: "Neue Container anlegen", moreIncomplete: "Unvollständig", lackTemplateStorage: "Kein Speicher mit Templates ist freigegeben.", lackTemplate: "Auf {names} liegt kein Template. Lade eins in Proxmox herunter: Speicher, CT-Templates, Templates.", lackStorage: "Kein Speicher für die Festplatten von Containern ist freigegeben.", lackBridge: "Keine Netzwerk-Bridge ist freigegeben.", alsoProblems: "Auch bei Problemen melden",
  },
  en: {
    overview: "Overview", rules: "Rules", permissions: "Access", settings: "Settings", filters: "Filters",
    openIssues: "Open", monitoring: "Monitoring", ignored: "Ignored", noIgnored: "No ignored problems", aiTasks: "AI tasks",
    upkeep: "Maintenance", advanced: "Advanced", connections: "AI connections", guide: "Setup instructions", active: "Active", inactive: "Inactive",
    noRules: "No rules are available for this guest.", reviewRequest: "Review request", addNote: "Add note", noInside: "No access inside this guest", nextSteps: "Next steps",
    title: "Proxmox Gateway", requests: "Requests", guests: "Guests", containers: "Containers", menu: "Menu", close: "Close", language: "Deutsch", history: "History", logout: "Sign out",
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
    requestsLead: "What the AI wants to do and where it waits for you.", historyLead: "What the AI has done and what you have decided.", deny: "Deny", reason: "Reason given by the AI", exact: "Exactly this command will run",
    inContainer: "in {name}",
    running: "Running now", recent: "Recent", output: "Output", cmd: "Command", today: "Today", yesterday: "Yesterday",
    st_approved: "Starting", st_running: "Running", st_done: "Done", st_failed: "Failed", st_denied: "Denied", st_expired: "Expired",
    auto: "without asking", access: "Access", noContainersText: "None connected yet",
    a_update: "Install system updates", a_repair: "Repair an interrupted update", "a_app-update": "Update the app",
    a_restart: "Restart a service: {service}", a_cleanup: "Free disk space: {target}", "a_root-exec": "Run a command as root",
    a_compose_up: "Update a Docker app: {project}", a_compose_pull: "Download a new version: {project}", a_compose_restart: "Restart a Docker app: {project}",
    n_app: "Starts the official updater of the app. The app may be unavailable for a short time.",
    n_root: "Root can do anything in this container, including reading and deleting locked folders. The AI sees the output. Only allow what you understand.",
    n_system: "Installs or cleans up system packages. Services may restart.", n_restart: "The service is unavailable for a moment.",
    c_restart: "Restarts", c_system: "System updates and cleanup", c_app: "App updates", c_root: "Root commands",
    d_restart: "Services and Docker apps", d_system: "Packages, repair, disk space", d_app: "New versions of your apps", d_root: "Every command one by one, never automatic",
    m_auto: "Without asking", m_ask: "Always ask", m_never: "Never",
    own: "Own commands", shell: "Yes, without root", noShell: "No, fixed actions only",
    logs: "Logs", logsYes: "Readable", logsNo: "Locked", composeApps: "Docker apps", locked: "Locked folders", open: "Open folders", nothingLocked: "None",
    noHistory: "Nothing has happened yet",
    e_exec: "Command without root", e_login: "Website sign-in", e_rule: "Rule changed", e_freeze: "Emergency stop activated", e_unfreeze: "Emergency stop lifted",
    e_allowed: "Allowed by you", e_denied: "Denied by you", e_refused: "Refused",
    "e_disk-usage": "Looked at disk space", "e_docker-status": "Looked at Docker status", e_check: "Checked settings",
    "e_compose-ps": "Looked at a Docker app", "e_compose-logs": "Read logs of a Docker app",
    "a_guest-power_start": "Start", "a_guest-power_shutdown": "Shut down", "a_guest-power_reboot": "Restart", "a_guest-power_stop": "Switch off at once", "a_guest-resources": "Change memory and CPU",
    n_start: "Switches the container or VM on.", n_stop: "Everything in it is unavailable until it runs again.", n_pull: "Like pulling the plug: unsaved data can be lost.", n_resources: "The container takes this at once.", n_resources_vm: "The VM usually takes this after a restart.",
    c_start: "Switch on", c_stop: "Switch off and restart", c_resources: "Memory, CPU and disk", d_start: "The whole container or VM", d_stop: "The whole container or VM", d_resources: "Change what Proxmox assigns",
    memory: "Memory", cores: "CPU cores", unlimited: "unlimited", afterRestart: "Applies after the next restart", guestProblem: "The list of containers and VMs is not up to date:", others: "Other guests", power: "Status", on: "Running", off: "Off",
    connectCt: "Connect container", noControl: "Start, stop, memory, CPU and snapshots are not set up.",
    connect: "Connect AI", connectLead: "Create an access and give the prompt to your AI agent. It sets up the connection itself.",
    hostLogsTitle: "Proxmox host journal", hostLogsText: "Optionally let the AI read host logs, including services, the kernel and backups.",
    hostGuide: "Grant or revoke read access", grant: "Prepare to grant access", revoke: "Prepare to revoke access",
    hostHow: "Run one of these commands. Review the commands it prints and run those in the Proxmox host shell. Only that last step changes permissions.",
    prompt: "Copy prompt", preview: "Preview without password", secret: "The copy includes the access password. Share it only with your trusted agent.",
    testAi: "Test the connection", testHow: "Ask your agent which containers are running on Proxmox.", seen: "An AI has already connected", unseen: "No AI has connected yet",
    addHow: "For logs and updates the AI has to get into the container. Paste this into the shell of the Proxmox host and choose the containers and rights there.",
    listTitle: "Containers and VMs", search: "Search by name or ID", noMatches: "No matching guests", guest: "Guest", allGuests: "All guests",
    listLead: "Choose a guest to review access and approvals.", via: "Proxmox only", ops: "Management", unprivileged: "Diagnosis", unknown: "Unknown",
    outside: "Through Proxmox", inside: "Inside the container", accessHint: "With Proxmox only, the AI can manage the guest from outside according to its rules. It has no access inside the guest.",
    light: "Light mode", dark: "Dark mode", review: "Review command", once: "Allow once",
    blocked: "Blocked by the current rule.", setValue: "Change to {value}", changeMemory: "Change memory", changeCores: "Change CPU cores",
    profiles: "Permission profile", profile_never: "Diagnosis only", profile_ask: "Ask first", profile_auto: "Automatic", apply: "Apply profile",
    profileInfo: "Applies to all action rules, including Proxmox. Shell access, logs, snapshots and running tasks stay unchanged. Blocked root commands stay blocked.",
    profileConfirm: "Rule changes for {name}", err_rules_changed: "Rules have changed. Please review them again.",
    err_clipboard: "Copy failed. Check your browser’s clipboard permission.",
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
    loop: "Usually runs without asking. But the AI has just done this {n} times. Check whether it is stuck.",
    v_important: "Important", v_changes: "Changes", v_decisions: "Decisions", v_errors: "Errors", v_all: "Everything", view: "Show",
    everyGuest: "All guests", period: "Period", d_0: "Any time", d_1: "24 hours", d_7: "7 days", d_30: "30 days", searchHistory: "Search, e.g. nginx",
    nothingFound: "Nothing found", nothingImportant: "Nothing important has happened yet", nothingFoundText: "“Everything” also shows what the AI has only looked at.", older: "Load older", showAll: "Show everything",
    reads: "Looked {n} times", exitCode: "Exit code {rc}", byYou: "allowed by you", byAdmin: "started by you", deniedNote: "Your reason: {note}", ipFrom: "from {ip}",
    r_frozen: "Emergency stop was active", r_target: "Container is not open for this", r_ssrf: "Address is not allowed", "r_no-shell": "Only fixed actions are allowed here", "r_read-only": "This AI may only monitor",
    ruleSays: "Your rule says “Never”", ruleDefault: "same as for all guests again",
    e_client_add: "Access created: {name}", e_client_remove: "Access blocked: {name}", sharedKey: "Shared key", e_grant: "Without asking for {time}: {what}", e_grant_end: "Asks again: {what}", hours: "{n} h",
    "e_snapshot-left": "An old snapshot could not be deleted: {name}", "e_vm-info": "Looked at the VM", e_health: "Checked the state",
    denyTitle: "Deny", denyText: "If you like, tell the AI why. Then it can try something that fits.", denyLabel: "Reason (optional)", denyHint: "e.g. Please wait until tonight",
    grantButton: "Allow for 1 hour", grantTitle: "Stop asking for 1 hour?", grantText: "Only for “{what}” in {name}. After that the AI asks again. You can end it at any time.", grantUntil: "Without asking until {time}", grantEnd: "End",
    c_setup: "Packages and services", d_setup: "Install packages, start and stop services, also at boot", c_config: "Change files", d_config: "Single text files, with an undo button",
    c_save: "Make snapshots and backups", d_save: "Never deletes an old backup", c_rollback: "Go back to a snapshot", d_rollback: "Discards everything since the snapshot, with password", c_vm: "Commands in the VM", d_vm: "With full rights, every command one by one",
    a_service_start: "Start a service: {service}", a_service_stop: "Stop a service: {service}", a_service_enable: "Turn a service on, also at boot: {service}", a_service_disable: "Turn a service off for good: {service}",
    a_install: "Install packages: {packages}", "a_file-edit": "Change a file: {path}", "a_file-new": "Create a file: {path}", "a_file-undo": "Take back a file change",
    "a_guest-snapshot_create": "Make a snapshot", "a_guest-snapshot_rollback": "Go back to the snapshot {name}", "a_guest-backup": "Make a backup on {storage}", "a_guest-disk": "Enlarge the disk {disk}", "a_vm-exec": "Run a command in the VM",
    n_install: "Packages come from the sources that are set up in the container.", n_service: "A service that is off is not available until somebody starts it again.", n_service_on: "The service then runs in the background.", n_config: "The old version is kept. You can bring it back later in the history with one click.",
    n_save: "A snapshot is deleted after 3 days. A backup stays until you delete it.", n_rollback: "Everything that has happened since {time} is lost, including the data of the app.", newerSnapshots: "Newer snapshots: {names}. With ZFS they have to be deleted first.",
    n_vm: "The command can do anything in this VM. The AI sees the output. Only allow what you understand.", n_disk: "This cannot be undone, a disk can only grow.", disk: "Size", freeStorage: "Free on {storage}",
    before: "Before", after: "After", checkEdit: "Review change", check: "Review", undo: "Undo", undoTitle: "Take back this change?", undoText: "{path} gets its previous content back. This works only if nobody has changed the file since then.", undone: "Taken back",
    err_gone_undo: "This change can no longer be taken back.", from: "by {name}", askedBy: "requested by {name}", showEdit: "Show change",
    defaults: "Default rules", defaultsLead: "They apply to every guest for which you have not set anything else.", ownRules: "Own rules: {list}", resetRules: "Reset to defaults", resetText: "Then the rules for all guests apply here again.",
    more: "Allow more", moreText: "The gateway does not have these rights at first. Each command shows you lines for the shell of the Proxmox host. Only there it gets the right.", moreBackup: "Start backups", moreDisk: "Enlarge disks", moreVm: "Work in VMs", moreOn: "Set up", vmHint: "After that you open each VM one by one.",
    name: "Name", clientName: "What is the AI called?", clientHint: "e.g. Claude on the laptop", readOnly: "May only monitor, not change anything", create: "Create access", createText: "Every AI gets a key of its own. You can block each one at any time.",
    keyOnce: "The key in the prompt is shown only now. Share it only with your trusted agent.", createFirst: "Appears as soon as the access is created.", another: "Create another access", waitFor: "Waiting for the first connection ...", connected: "{name} is connected",
    clients: "Access keys", lastSeen: "Last active: {time}", neverSeen: "Never connected", onlyRead: "Monitoring only", block: "Block", unblock: "Allow again", blockTitle: "Block {name}?", blockText: "This AI can then no longer reach the gateway, effective at once.",
    sharedText: "The key from before every AI had its own. Block it once every AI has an access of its own.", blockedKey: "Blocked",
    setupTitle: "Setup", s_ai: "Connect an AI", s_ct: "Connect the first container", s_control: "Set up snapshots and start/stop", s_push: "Notifications on your phone", hide: "Hide",
    health: "State of the gateway", healthUpdate: "A new version is available", healthOpen: "New folders in {name} are not locked yet", healthOffline: "{name} is not reachable", healthOld: "The daily check is overdue",
    onHost: "In the shell of the Proxmox host:", inGateway: "In the gateway container:",
    problems: "Problems", problemsLead: "The gateway looks by itself, also when no AI is connected.", noProblems: "No problems found", checkedAt: "Last checked: {time}", notChecked: "The first check starts in a moment.",
    problemCount: "{n} problems found", problemOne: "1 problem found", show: "Show", since: "Found: {time}", ignore: "Ignore", unignore: "Notice again", ignoredTitle: "Ignored ({n})", ignoreHint: "Ignored problems send no more messages, not even to your phone.",
    l_critical: "Urgent", l_warning: "Look at it soon", l_info: "Good to know", letAi: "Let the AI solve them", letAiText: "Copy the task and give it to your AI. It asks you here before it changes something.", copyTask: "Copy task",
    task_solve: "Take care of the open problems of my Proxmox server: Call get_open_problems with refresh=true and explain the list to me briefly, worst first. Then find the cause of each problem and make the smallest change that solves it. Check afterwards that it is gone and add to the notes. For what only I can do on the Proxmox host, give me ready commands with a short explanation.",
    task_takeover: "Take over the administration of my Proxmox server. This is your first day, so only look and write notes, change nothing. Call get_open_problems with refresh=true and look at the servers, storage and backups first. Then work in small steps: look at one guest, save its notes with save_notes right away, then go to the next one. Skip guests that have notes already. Write down what the guest is for, where its data is and what it depends on. Mark what you only suppose, and never write passwords. At the end save an overview under the number 0. Then tell me in plain words what runs here, what works well and which three to five things are most urgent, with your proposal for each.",
    takeover: "Hand over the administration", takeoverText: "The AI gets to know your server and writes notes, so that it knows its way around next time. It changes nothing.",
    p_node_offline: "Server {node} is not reachable", p_storage_full: "Storage {name} is {pct} % full", p_guest_disk: "The disk is {pct} % full", p_guest_down: "Should start at boot, but is off",
    p_host_disk: "System disk of {node} is {pct} % full", p_host_memory: "Memory of {node} is {pct} % used", p_host_service: "Service {name} on {node} is not running", p_host_updates: "{count} updates for {node}", p_host_reboot: "{node} needs a restart for the new kernel",
    p_cert: "Certificate of {node} expires in {days} days", p_disk_health: "Disk {name} in {node} reports {health}", p_disk_worn: "SSD {name} in {node} is almost worn out, {pct} % left", p_zfs: "ZFS pool {name} on {node} is {health}",
    p_backup_no_jobs: "There is no backup job at all", p_backup_none: "Is in no backup job", p_backup_old: "The last backup is {days} days old", p_backup_failed: "The last backup on {node} had errors", p_pbs_verify: "Backup {name} on the Backup Server is damaged",
    p_ct_unreachable: "The gateway does not reach the container", p_ct_units: "Crashed services: {names}", p_ct_docker: "Docker problems: {names}", p_ct_disk: "{path} is {pct} % full", p_ct_oom: "Memory was full {count} times", p_snapshot_old: "Snapshot {name} is {days} days old and keeps growing",
    h_host_updates: "In the shell of the Proxmox host: apt update && apt dist-upgrade. It may need a restart afterwards.", h_host_reboot: "All guests are off during the restart. Choose a quiet time.", h_snapshot_old: "Delete it in Proxmox if you no longer need it.", h_backup_none: "Add it in Proxmox under Datacenter → Backup, or ignore this if it is on purpose.", h_backup_no_jobs: "Create a job in Proxmox under Datacenter → Backup.",
    h_disk_health: "Save your data and replace the disk.", h_disk_worn: "Plan a replacement.", h_zfs: "Save your data and look at the pool: zpool status",
    e_problem: "Problem found", "e_problem-gone": "Problem solved", e_maintenance: "Maintenance done: {ok} successful, {failed} failed", e_note: "Notes changed", e_plan: "Automatic maintenance changed", e_preview: "Preview",
    notes: "Notes", serverNotes: "Notes about the server", notesHint: "What is this guest for, what is special? The AI reads this before it works here and adds to it. No passwords.", noNotes: "No notes yet", serverHint: "What should somebody know who looks after your server? The AI reads this first and adds to it. No passwords.",
    apps: "Watch apps", appsText: "The gateway opens these addresses every 5 minutes and tells you when an app does not answer.", appName: "Name, e.g. Immich", appUrl: "Address, e.g. http://192.168.1.20:2283", add: "Add", remove: "Remove", works: "Answers", notYet: "Not checked yet", err_invalid: "Please check what you have entered.",
    aiAccess: "AI access", aiAccessLead: "What the AI can read in your containers. The gateway checks this every day by itself.", accessKinds: "Open: {list}", accessFixed: "Fixed actions only", accessNever: "Not checked yet", accessNone: "No container is connected yet. The AI cannot get into other guests.", accessOthers: "The AI cannot get into any of the other guests.",
    accessTitle: "What the AI can read here", accessText: "The gateway checks this every day by itself, with the rights of the AI. It looks at kind and number and sends no content to the AI.", accessGood: "Found nothing suspicious", accessPartial: "Very large folders were only checked in part.", accessNot: "Not checked yet.", accessOff: "The AI has no commands of its own here and cannot read freely.",
    accessLimit: "Green does not mean guaranteed safe: a secret in an ordinary file can be missed, and a root command that you allow may read everything.", accessCheckedAt: "Checked: {time}", accessOk: "This is intended", accessBack: "Pay attention again", accessAccepted: "Allowed by you ({n})", accessFound: "The AI can read something private in {name}",
    ac_secret: "Passwords or keys", ac_cmdline: "Password in a command line", ac_docker: "Full access to Docker", ac_media: "Photos and videos", ac_docs: "Documents", ac_db: "Database", ac_backup: "Backup", ac_logs: "Logs, although you have locked them",
    accessLock: "To lock it, in the gateway container. Then it is checked again:", accessFix_cmdline: "Put the password into a file that only root can read, instead of passing it at the start.", accessFix_docker: "Take the right to write to this file away from other users.", accessFix_system: "Take the right to read these files away from others: chmod o-r",
    accessAi: "Let the AI double-check", accessAiText: "The AI thinks about apps, folders and locks and tells you whether something is missing. It opens no files.",
    task_access: "Check whether you have access to private things in container {vmid} that you do not need. Do not open files, do not list folders and do not use run_in_container for this. Use only list_enrolled_containers, get_guest_details, docker_status and get_notes for {vmid}. Think: which app runs here, and where does it usually keep photos, documents, database and passwords? Are these folders and all mounted storages locked? Do you really need logs and commands of your own here? Tell me in plain words what is good, what is missing and which folders I should lock. Mark what you only suppose. Change nothing.",
    p_backup_unstable: "{count} backup runs on {node} had errors or warnings in the last 7 days, the newest one was fine", h_backup_unstable: "Look at the tasks at the bottom of Proxmox to see which guest it was, or let the AI read the logs.", p_backup_unseen: "The gateway cannot see how old your backups are", h_backup_unseen: "This does not mean that any are missing. Proxmox shows backups only to those who may also make them. You can allow it under Settings → Default rules → Advanced → Start backups.",
    checkNow: "Check now", checkingNow: "Checking ...",
    p_backup_test: "The backup did not pass the test: {why}", h_backup_test: "Do not rely on this backup. Let the AI find the cause.", p_vm_disk: "{path} is {pct} % full",
    "a_guest-test-backup": "Test the backup", n_test: "The gateway restores the backup from {time} as a copy, starts it for a moment without network and deletes it again. The original is not touched.", copySize: "Space for the copy", testedAt: "Backup tested: {time}, works", testFailed: "Backup test from {time} failed",
    planTests: "Afterwards test the backup of one guest each time", planTestsNeed: "For this the gateway needs the rights for backups and new containers under “Advanced”.",
    reportTitle: "Monthly report", reportText: "The AI sums up what has happened, what will become scarce and what you should decide.", task_report: "Write me the monthly report about my Proxmox server, in plain words and at most one page. Use get_report with days=30, get_open_problems with refresh=true, get_backup_status, list_storage and get_notes. Tell me: what has been done, what went wrong, what will become scarce and when, whether the backups are current and tested, and the one to three things I should decide. Change nothing.",
    p_app_down: "{name} does not answer ({why})", h_app_down: "The app cannot be reached at the moment.", keyPassword: "Another access that may change things needs your password.", edit: "Edit", save: "Save", editedBy: "Last changed {time}, by {name}", you: "you",
    maintenance: "Automatic maintenance", maintenanceText: "Installs system updates at a fixed time, also when no AI is connected. The gateway makes a snapshot first where that is possible. It covers connected containers whose system updates run without asking.", maintenanceFor: "At the moment: {names}", maintenanceNone: "At the moment this is true for no container.", maintenanceRuns: "Running now", byPlan: "planned maintenance",
    turnOn: "Turn on", turnOff: "Turn off", weekday: "Day", hour: "Time", day_0: "Monday", day_1: "Tuesday", day_2: "Wednesday", day_3: "Thursday", day_4: "Friday", day_5: "Saturday", day_6: "Sunday", day_7: "Every day", oclock: "{h}:00",
    c_create: "Create new containers", d_create: "Only in a pool of their own", n_create: "The container gets internet and an address from DHCP. You connect it to the gateway yourself afterwards.", "a_guest-create": "Create a container: {name}", "a_guest-options_on": "Start at boot", "a_guest-options_off": "No longer start at boot",
    n_options: "Counts from the next start of the Proxmox host.", template: "Template", storage: "Storage", network: "Network", moreOptions: "Change the start at boot", moreCreate: "Create new containers", moreIncomplete: "Incomplete", lackTemplateStorage: "No storage with templates is allowed.", lackTemplate: "There is no template on {names}. Download one in Proxmox: storage, CT Templates, Templates.", lackStorage: "No storage for the disks of containers is allowed.", lackBridge: "No network bridge is allowed.", alsoProblems: "Also send a message about problems",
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
  inbox: [["polyline", {"points": "22 12 16 12 14 15 10 15 8 12 2 12"}], ["path", {"d": "M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"}]],
  history: [["path", {"d": "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"}], ["path", {"d": "M3 3v5h5"}], ["path", {"d": "M12 7v5l4 2"}]],
  box: [["path", {"d": "M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"}], ["path", {"d": "m3.3 7 8.7 5 8.7-5"}], ["path", {"d": "M12 22V12"}]],
  moon: [["path", { d: "M20.8 14.5A9 9 0 0 1 9.5 3a9 9 0 1 0 11.3 11.5Z" }]],
  sun: [["path", { d: "M17 12a5 5 0 1 0-10 0 5 5 0 1 0 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4" }]],
  search: [["path", { d: "M18 10.5a7.5 7.5 0 1 0-15 0 7.5 7.5 0 1 0 15 0M16 16l5 5" }]],
  menu: [["path", { d: "M4 6h16M4 12h16M4 18h16" }]],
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
  file: [["path", {"d": "M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"}], ["path", {"d": "M14 2v4a2 2 0 0 0 2 2h4"}], ["path", {"d": "M10 9H8"}], ["path", {"d": "M16 13H8"}], ["path", {"d": "M16 17H8"}]],
  eye: [["path", {"d": "M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0"}], ["circle", {"cx": "12", "cy": "12", "r": "3"}]],
  sliders: [["path", {"d": "M20 7h-9"}], ["path", {"d": "M14 17H5"}], ["circle", {"cx": "17", "cy": "17", "r": "3"}], ["circle", {"cx": "7", "cy": "7", "r": "3"}]],
  circle: [["circle", {"cx": "12", "cy": "12", "r": "9"}]],
  chevron: [["path", {"d": "m9 18 6-6-6-6"}]],
  alert: [["path", {"d": "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"}], ["path", {"d": "M12 9v4"}], ["path", {"d": "M12 17h.01"}]],
};
const local = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
const systemTheme = matchMedia("(prefers-color-scheme: dark)");
function applyTheme() {
  document.documentElement.dataset.theme = local.get("theme") || (systemTheme.matches ? "dark" : "light");
}
applyTheme();
systemTheme.addEventListener("change", () => { applyTheme(); updateThemeButton(); });
let guestQuery = "";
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
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false && c !== ""));
  return el;
}
const h = (tag, props = {}, ...children) => fill(document.createElement(tag), props, children);
function icon(name) {
  const svg = fill(document.createElementNS("http://www.w3.org/2000/svg", "svg"), { viewBox: "0 0 24 24", "aria-hidden": "true" }, []);
  svg.append(...ICONS[name].map(([tag, attrs]) => fill(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, [])));
  return svg;
}
// Same shape as icon.svg, but the dot follows the text colour of the chosen theme.
function logo() {
  const el = (tag, attrs) => fill(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, []);
  const svg = el("svg", { viewBox: "7 7 53 53", class: "logo", "aria-hidden": "true" });
  svg.append(el("path", { d: "M20 20v-8h16a11 11 0 0 1 0 22H20v10", fill: "none", stroke: "#ff7c37", "stroke-width": "10" }),
    el("circle", { cx: "20", cy: "54", r: "6", fill: "currentColor" }));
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
  const id = before.length ? "dialog-pw" : "pw";
  const help = h("p", { class: "help", id: id + "-help" }, password ? t("confirmPassword") : "");
  const field = h("input", { type: "password", id, name: "password", autocomplete: "off", required: true, "aria-describedby": id + "-help" });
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
  }, before, password ? h("div", { class: "field" }, h("label", { for: id }, t("password")), field, help) : help,
  h("div", { class: "actions" }, button(t("cancel"), cancel), submit));
}
function ask({ title, text, label, danger, password, run, extra }) {
  const dialog = document.getElementById("dialog");
  dialog.replaceChildren(passwordForm({
    label, password, kind: danger ? "destructive" : "primary", cancel: () => dialog.close(),
    before: [h("div", {}, h("h2", { id: "dialog-title" }, title), text && h("p", { class: "muted" }, text)), extra],
    run: async (pw) => { await run(password ? pw : undefined); dialog.close(); await refresh(true); },
  }));
  dialog.setAttribute("aria-labelledby", "dialog-title");
  dialog.showModal();
}

// ---- Words for actions and events ----
const WITH_ACTION = ["compose", "guest-power", "guest-snapshot", "service"];
const actionTitle = (a) => t("a_" + (a.verb === "guest-options" ? `guest-options_${a.onboot ? "on" : "off"}` : WITH_ACTION.includes(a.verb) ? `${a.verb}_${a.action}` : a.verb === "file-edit" && !a.old ? "file-new" : a.verb), a);
const guestOf = (vmid) => data.containers.find((c) => c.vmid === vmid) || data.guests.find((g) => g.vmid === vmid);
const kindOf = (vmid) => (vmid === 0 ? "" : (guestOf(vmid)?.type === "qemu" ? "VM" : "CT") + ` ${vmid}`);
const nameOf = (vmid) => (vmid === 0 ? t("everyGuest") : guestOf(vmid)?.name || kindOf(vmid));
/** "in immich" for something inside the guest, only the name for the guest as a whole. */
const place = (verb, vmid) => (verb.startsWith("guest-") || vmid === 0 ? nameOf(vmid) : t("inContainer", { name: nameOf(vmid) }));
const amount = (key, v) => (v === null || v === undefined ? t("unlimited") : key === "memory" ? `${(v / 1024).toLocaleString(lang, { maximumFractionDigits: 2 })} GB` : String(v));
/** Old and new values of a resource change, as rows of a list. */
const changes = (r) => ["memory", "cores"].filter((k) => k in r.action).map((k) => [t(k), `${amount(k, r.context.before?.[k])} → ${amount(k, r.action[k])}`]);
const clock = (ts) => new Date(ts * 1000).toLocaleTimeString(lang, { timeStyle: "short" });
const moment = (ts) => `${dayOf(ts)}, ${clock(ts)}`;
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
  return disclosure(key, label, h("pre", { tabindex: "0" }, text));
}
function disclosure(key, label, ...children) {
  const el = h("details", { "data-key": key }, h("summary", {}, icon("chevron"), label), children);
  el.open = opened.has(key);
  return el;
}
// These are links so reload, back and deep links work on every tab.
function tabs(base, current, title, pages) {
  const active = pages.find(([id]) => id === current) || pages[0];
  const nav = h("nav", { class: "tabs", "aria-label": title }, pages.map(([id, label, , n]) =>
    h("a", { href: base + (id ? "/" + id : ""), "aria-current": id === active[0] ? "page" : null, "data-key": "tab-" + id },
      t(label), n > 0 && count(n))));
  return [nav, active[2]()];
}
const back = (href, label) => h("a", { class: "shortcut back", href }, icon("chevron"), label);
const empty = (name, title, text, more) => h("div", { class: "group empty" }, icon(name), h("h2", {}, title), text && h("p", {}, text), more);

// ---- Requests ----
function decide(r, decision, password, snapshot, more = {}) {
  return api("/api/requests/" + r.id, { decision, ...(password === undefined ? {} : { password }), ...(snapshot ? { snapshot } : {}), ...more });
}
function deny(r) {
  const field = h("input", { type: "text", id: "deny-note", maxlength: "300", autocomplete: "off", placeholder: t("denyHint") });
  ask({ title: t("denyTitle"), text: `${actionTitle(r.action)} (${nameOf(r.vmid)}). ${t("denyText")}`, label: t("deny"), danger: true,
    extra: h("div", { class: "field" }, h("label", { for: "deny-note" }, t("denyLabel")), field),
    run: () => decide(r, "deny", undefined, undefined, { note: field.value.trim() }) });
}
async function allowForAWhile(r) {
  problem = "";
  try {
    const snapshot = await chooseSnapshot(r);
    if (snapshot === null) return;
    ask({ title: t("grantTitle"), text: t("grantText", { what: t("c_" + r.category), name: nameOf(r.vmid) }), label: t("grantButton"), password: true,
      run: (password) => decide(r, "allow", password, snapshot, { grant: 60 }) });
  } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); refresh(true); }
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
    if (snapshot !== null && data.with_password.includes(r.category)) {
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
const KIND_ICON = { root: "terminal", vm: "terminal", app: "app", system: "system", setup: "system", config: "file", restart: "restart", start: "power", stop: "power", resources: "gauge", save: "shield", rollback: "history", create: "box" };
const gib = (v) => `${v.toLocaleString(lang, { maximumFractionDigits: 1 })} GB`;
/** Old and new text of a file side by side, or one below the other on a phone. */
const comparison = (a) => h("div", { class: "comparison" },
  a.old && h("div", {}, h("p", { class: "muted small" }, t("before")), h("pre", { tabindex: "0", class: "old" }, a.old)),
  h("div", {}, h("p", { class: "muted small" }, t("after")), h("pre", { tabindex: "0", class: "new" }, a.new || " ")));
const ruleOf = (r) => (guestOf(r.vmid)?.rules ?? data.defaults)[r.category];
function approval(r) {
  const a = r.action, secret = data.with_password.includes(r.category), stop = a.action === "stop" && r.category === "stop";
  const guest = guestOf(r.vmid), vm = (r.context.type || guest?.type) === "qemu";
  const keys = a.verb === "guest-resources" ? ["memory", "cores"].filter((key) => key in a) : [];
  const title = keys.length === 1 ? t(keys[0] === "memory" ? "changeMemory" : "changeCores") : actionTitle(a);
  const allowLabel = secret ? t(a.verb === "file-edit" ? "checkEdit" : a.command ? "review" : "check") : keys.length === 1 ? t("setValue", { value: amount(keys[0], a[keys[0]]) }) : t("once");
  const target = [guest?.name && h("bdi", {}, guest.name), guest?.name && ", ", (vm ? "VM " : "CT ") + r.vmid];
  const blocked = data.frozen || ruleOf(r) === "never";
  const risk = r.category === "rollback" ? t("n_rollback", { time: new Date(r.context.snaptime * 1000).toLocaleString(lang, { dateStyle: "medium", timeStyle: "short" }) }) : a.verb === "guest-disk" ? t("n_disk") : r.category === "root" ? t("n_root") : r.category === "vm" ? t("n_vm") : stop ? t("n_pull") : "";
  const warning = (...text) => h("p", { class: "risk" }, icon("alert"), h("span", {}, text));
  const values = keys.map((key) => [t(key), amount(key, r.context.before?.[key]), amount(key, a[key])]);
  if (a.verb === "guest-create") values.push([t("template"), a.template.split("/").pop()], [t("cores"), String(a.cores)], [t("memory"), amount("memory", a.memory)], [t("disk"), gib(a.disk_gib)], [t("storage"), a.storage],
    [t("network"), r.context.bridge + (a.vlan ? `, VLAN ${a.vlan}` : "")]);
  if (a.verb === "guest-test-backup") values.push([t("copySize"), gib(r.context.size_gib)], [t("storage"), r.context.storage]);
  if (a.verb === "guest-disk") values.push([t("disk"), gib(r.context.before.disk), gib(r.context.before.disk + a.add_gib)]);
  return h("article", { class: "approval" + (secret ? " root" : ""), "aria-labelledby": "r" + r.id },
    h("header", {}, icon(KIND_ICON[r.category]), h("div", {},
      h("h2", { id: "r" + r.id }, title),
      guest ? h("a", { class: "target", href: guestLink(guest) }, target) : h("span", { class: "muted" }, target),
      r.context.client && h("span", { class: "muted" }, ", " + t("from", { name: r.context.client }))),
      time(r.created)),
    a.command && h("pre", { tabindex: "0", "aria-label": t("exact") }, a.command),
    a.verb === "file-edit" && comparison(a),
    values.length > 0 && h("dl", { class: "values" }, values.map(([label, from, to]) => [
      h("dt", {}, label), h("dd", {}, to === undefined ? from : [h("span", { class: "muted" }, from, " → "), to])]),
      r.context.free_gib && [h("dt", {}, t("freeStorage", { storage: r.context.storage })), h("dd", {}, gib(r.context.free_gib))]),
    r.reason && h("div", { class: "reason" }, h("p", { class: "muted small" }, t("reason")), h("p", {}, r.reason)),
    r.context.loop && warning(t("loop", { n: r.context.loop })),
    r.context.no_snapshot && warning(t("askedBecause"), " ", t("s_" + r.context.no_snapshot.reason), " ", r.context.no_snapshot.reason === "error" && r.context.no_snapshot.detail),
    risk && warning(risk, r.context.newer?.length > 0 && " " + t("newerSnapshots", { names: r.context.newer.join(", ") })),
    blocked ? h("p", { class: "muted" }, t(data.frozen ? "err_frozen" : "blocked"))
      : !risk && h("p", { class: "muted" }, t(r.category === "setup" ? (a.verb === "install" ? "n_install" : ["stop", "disable"].includes(a.action) ? "n_service" : "n_service_on") : a.verb === "guest-options" ? "n_options" : a.verb === "guest-test-backup" ? "n_test" : "n_" + r.category + (keys.length && vm ? "_vm" : ""), { time: r.context.taken && moment(r.context.taken) })),
    unlocking === r.id && !blocked
      ? passwordForm({ label: t("once"), kind: "primary", password: true, cancel: () => { unlocking = ""; render(true); }, run: async (pw) => { await decide(r, "allow", pw, unlockingSnapshot); unlocking = ""; await refresh(true); } })
      : h("div", { class: "actions" },
        data.grantable.includes(r.category) && button(t("grantButton"), () => allowForAWhile(r), "ghost first", { "data-key": "grant" + r.id, disabled: !!blocked }),
        button(t("deny"), () => deny(r), "", { "data-key": "deny" + r.id }),
        button(secret ? [icon("lock"), allowLabel] : allowLabel, (e) => allow(r, e), stop ? "" : "primary", { "data-key": "allow" + r.id, disabled: !!blocked })));
}

const STATES = { done: ["good", "check"], failed: ["bad", "x"], denied: ["", "x"], expired: ["", "history"], running: ["wait", "restart"], approved: ["wait", "restart"] };
const outputs = new Map(); // long outputs, loaded when somebody opens them
const outputOf = (r) => { const res = r.result || {}; return [res.reason, res.error, res.exit_code ? res.task : "", res.stdout, res.stderr, res.output, res.logs].filter((x) => typeof x === "string" && x.trim()).join("\n"); };
function outputFold(r) {
  const box = h("pre", { tabindex: "0" }, outputs.get(r.id) ?? "...");
  const el = disclosure(r.id + "o", t("output"), box);
  el.addEventListener("toggle", async () => {
    if (!el.open || outputs.has(r.id)) return;
    try {
      outputs.set(r.id, outputOf(await api("/api/requests/" + r.id)));
      box.textContent = outputs.get(r.id);
    } catch (err) { if (err.status === 401) return showLogin(); box.textContent = explain(err); }
  });
  return el;
}
function undo(r) {
  ask({ title: t("undoTitle"), text: t("undoText", { path: r.action.path }), label: t("undo"), password: true,
    run: async (password) => {
      try { await api(`/api/requests/${r.id}/undo`, { password }); } catch (err) { throw err.message === "gone" ? Object.assign(new Error("gone_undo"), { status: err.status }) : err; }
      globalHistory.version = -1;
      if (guestHistory) guestHistory.version = -1;
    } });
}
/** One change in a list: what, where, how it went. here: on the page of its guest. */
function requestEntry(r, here) {
  const [kind, symbol] = STATES[r.state], res = r.result || {}, c = r.context;
  const changed = Object.entries(res.changed || {}).map(([k, [a, b]]) => `${k} ${a || "?"} → ${b}`).join(", ");
  const how = [r.auto ? t("auto") : c.plan ? t("byPlan") : c.by_admin ? t("byAdmin") : ["done", "failed", "running", "approved"].includes(r.state) && t("byYou"), c.client && t("askedBy", { name: c.client })].filter(Boolean).join(", ");
  const failed = r.state === "failed" && (res.reason || res.error || (res.exit_code ? res.task : ""));
  const below = [
    how && h("p", {}, how),
    c.note && h("p", {}, t("deniedNote", { note: c.note })),
    c.path && h("p", {}, h("code", {}, c.path)),
    c.snapshot && h("p", {}, c.snapshot.name ? t(c.snapshot.created ? "snapNew" : "snapOld", { name: c.snapshot.name, hours: c.snapshot.age_hours }) : t("snapNone")),
    changed && h("p", {}, changed), r.action.verb === "guest-resources" && h("p", {}, changes(r).map((x) => x.join(": ")).join(", ")),
    r.action.verb === "guest-disk" && h("p", {}, `${gib(c.before.disk)} → ${gib(c.before.disk + r.action.add_gib)}`),
    res.after_restart && h("p", {}, t("afterRestart")), failed && h("p", { class: "error-text" }, failed.slice(0, 300)),
    r.action.command && fold(r.id + "c", t("cmd"), r.action.command),
    r.action.verb === "file-edit" && disclosure(r.id + "d", t("showEdit"), comparison(r.action)),
    r.has_output && outputFold(r),
    r.action.verb === "file-edit" && r.state === "done" && (c.undone ? h("p", {}, t("undone")) : h("p", {}, button(t("undo"), () => undo(r), "small-button", { "data-key": "undo" + r.id })))].filter(Boolean);
  return h("li", { class: "entry" }, time(r.finished || r.decided || r.created),
    h("div", { class: "what" }, actionTitle(r.action), !here && [" ", h("span", { class: "where" }, place(r.action.verb, r.vmid))]),
    h("span", { class: "state " + kind }, icon(symbol), t("st_" + r.state)), below.length > 0 && h("div", { class: "below" }, below));
}

// ---- What is still to do: setup and state of the gateway ----
function setupList() {
  if (local.get("setup") === "hidden") return null;
  const steps = [["s_ai", data.ai_seen, "#/connect/new"], ["s_ct", data.containers.length > 0, "#/guests/add"], ["s_control", data.guest_control, "#/rules/proxmox"], ["s_push", !!data.notify, "#/notify"]];
  if (steps.every(([, done]) => done)) return null;
  return h("section", { class: "section" },
    h("div", { class: "title-row" }, h("h2", {}, t("setupTitle")), button(t("hide"), () => { local.set("setup", "hidden"); render(true); }, "ghost")),
    h("div", { class: "group" }, steps.map(([key, done, href]) => h("a", { class: "task" + (done ? " done" : ""), href }, icon(done ? "check" : "circle"), h("span", {}, t(key)), !done && icon("chevron")))));
}
/** Rows about the gateway itself: version, folders that are not locked, connections. */
function healthRows() {
  const found = data.health, rows = [];
  if (!found) return rows;
  const row = (text, fix) => rows.push(() => h("div", { class: "row problem" }, icon("alert"), h("p", {}, text), fix?.()));
  if (found.update) row(t("healthUpdate"), () => command(fromHost("pve-mcp upgrade")));
  for (const p of found.problems || []) row(p.detail, p.check !== "container_version" ? null : () => command(fromHost("pve-mcp upgrade")));
  for (const vmid of found.open || []) if (guestOf(vmid)) row(t("healthOpen", { name: nameOf(vmid) }), () => addCommand(vmid));
  for (const vmid of found.offline || []) if (guestOf(vmid) && guestOf(vmid).status !== "stopped") row(t("healthOffline", { name: nameOf(vmid) }), () => command(fromHost(`pve-mcp check ${vmid}`)));
  for (const c of data.containers) if (accessOpen(c.vmid).length) row(t("accessFound", { name: nameOf(c.vmid) }), () => h("a", { class: "shortcut", href: guestLink(c) + "/access" }, t("show"), icon("chevron")));
  if (data.now - found.ts > 3 * 86400) row(t("healthOld"), () => command(fromHost("systemctl status proxmox-mcp-check.timer")));
  return rows;
}
const serious = () => data.problems.filter((p) => !p.ignored && p.level !== "info");
const problemText = (p) => (TEXT[lang]["p_" + p.code] ? t("p_" + p.code, p.params) : p.code);
function problemRow(p, here = false) {
  const guest = p.vmid !== null && guestOf(p.vmid), hint = TEXT[lang]["h_" + p.code];
  return h("div", { class: "row problem " + p.level }, icon(p.level === "info" ? "circle" : "alert"),
    h("div", {}, h("p", {}, here ? null : guest ? [h("a", { class: "target", href: guestLink(guest) }, nameOf(p.vmid)), ": "] : p.vmid !== null && kindOf(p.vmid) + ": ", problemText(p)),
      hint && h("p", { class: "muted small" }, hint), h("p", { class: "muted small" }, t("since", { time: moment(p.since) }))),
    button(t(p.ignored ? "unignore" : "ignore"), (e) => attempt(e, () => api("/api/ignore", { key: p.key, on: !p.ignored })), "small-button", { "data-key": "ignore" + p.key }));
}
const draft = { name: "", url: "" };
function appsBox() {
  const change = async (e, bodyOf) => {
    e.preventDefault();
    problem = "";
    try { await api("/api/apps", bodyOf); if (!("remove" in bodyOf)) Object.assign(draft, { name: "", url: "" }); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
    refresh(true);
  };
  const down = new Map(data.problems.filter((p) => p.code === "app_down").map((p) => [p.key.split(":")[1], p.params.why]));
  const field = (key, label) => h("input", { type: "text", class: "input", required: true, maxlength: key === "name" ? "40" : "400", autocomplete: "off", placeholder: t(label), "aria-label": t(label), value: draft[key], "data-key": "app-" + key, oninput(e) { draft[key] = e.target.value; } });
  return section(t("apps"), h("p", { class: "muted" }, t("appsText")),
    data.apps.length > 0 && h("ul", { class: "group" }, data.apps.map((a) => h("li", { class: "row client" }, h("div", {}, h("h3", {}, a.name), h("p", { class: "muted small" }, a.url)),
      h("div", { class: "app-end" }, h("span", { class: "state " + (down.has(String(a.id)) ? "bad" : a.checked ? "good" : "") }, icon(down.has(String(a.id)) ? "x" : a.checked ? "check" : "history"), down.get(String(a.id)) || t(a.checked ? "works" : "notYet")),
        button(t("remove"), (e) => change(e, { remove: a.id }), "small-button", { "data-key": "app" + a.id }))))),
    h("form", { class: "app-form", onsubmit: (e) => change(e, { ...draft }) }, field("name", "appName"), field("url", "appUrl"), h("button", { type: "submit", class: "button", "data-key": "app-add" }, t("add"))));
}
const task = (key) => copyButton(t(key), "copyTask");
function problemsPage(tab) {
  const open = data.problems.filter((p) => !p.ignored), ignored = data.problems.filter((p) => p.ignored), own = healthRows();
  const job = (title, text, key) => h("div", { class: "row client" },
    h("div", {}, h("h3", {}, t(title)), h("p", { class: "muted small" }, t(text))), task(key));
  const pending = () => [
    ["critical", "warning", "info"].map((level) => {
      const items = open.filter((p) => p.level === level);
      return items.length > 0 && section(t("l_" + level), h("div", { class: "group" }, items.map((p) => problemRow(p))));
    }),
    own.length > 0 && section(t("health"), h("div", { class: "group" }, own.map((row) => row()))),
    !open.length && !own.length && data.watched && empty("shield", t("noProblems")),
    disclosure("jobs", t("aiTasks"), h("div", { class: "group" },
      serious().length > 0 && job("letAi", "letAiText", "task_solve"),
      data.ai_seen && job("takeover", "takeoverText", "task_takeover"),
      job("reportTitle", "reportText", "task_report")))];
  return [h("div", { class: "title-row top" }, heading(t("problems"), t("problemsLead")),
    h("div", { class: "check-now" }, button([icon("restart"), h("span", {}, t(data.checking ? "checkingNow" : "checkNow"))], (e) => attempt(e, () => api("/api/check", {})), "", { "data-key": "check-now", disabled: data.checking }),
      h("p", { class: "muted small" }, data.watched ? t("checkedAt", { time: moment(data.watched) }) : t("notChecked")))),
    ...tabs("#/problems", tab, t("problems"), [
      ["", "openIssues", pending, open.length + own.length],
      ["monitoring", "monitoring", appsBox],
      ["ignored", "ignored", () => ignored.length ? section(t("ignoredTitle", { n: ignored.length }),
        h("p", { class: "muted small" }, t("ignoreHint")), h("div", { class: "group" }, ignored.map((p) => problemRow(p)))) : empty("check", t("noIgnored"))],
    ])];
}
function problemNotice() {
  const n = serious().length + healthRows().length;
  return n > 0 && h("a", { class: "group found", href: "#/problems" }, icon("alert"), h("span", {}, n === 1 ? t("problemOne") : t("problemCount", { n })), h("span", { class: "muted" }, t("show")), icon("chevron"));
}

// ---- Notes ----
const notes = new Map(); // vmid -> {text, written_by, ts}
let editing = null; // {vmid, text} while the admin writes
async function loadNote(vmid) {
  try { notes.set(vmid, await api("/api/notes/" + vmid)); } catch (err) { if (err.status === 401) return showLogin(); notes.set(vmid, { text: "", ts: null }); }
  render(true);
}
function noteBox(vmid) {
  const ts = data.noted[vmid] ?? null, note = notes.get(vmid);
  if (!ts && !note) notes.set(vmid, { text: "", ts: null });
  else if (ts && note?.ts !== ts && editing?.vmid !== vmid && !note?.loading) { notes.set(vmid, { ...note, loading: true }); queueMicrotask(() => loadNote(vmid)); }
  const { text = "", written_by: by } = notes.get(vmid) || {};
  const title = t(vmid === 0 ? "serverNotes" : "notes");
  if (editing?.vmid === vmid) {
    return h("section", { class: "section" }, h(vmid ? "h2" : "h1", {}, title), h("form", { class: "note", async onsubmit(e) {
      e.preventDefault();
      problem = "";
      try { await api("/api/notes/" + vmid, { text: editing.text }); editing = null; notes.delete(vmid); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
      refresh(true);
    } }, h("textarea", { class: "input", rows: "10", maxlength: "4000", "aria-label": title, "data-key": "note", oninput(e) { editing.text = e.target.value; } }, editing.text),
    h("p", { class: "muted small" }, t(vmid === 0 ? "serverHint" : "notesHint")),
    h("div", { class: "actions" }, button(t("cancel"), () => { editing = null; render(true); }), h("button", { type: "submit", class: "button primary" }, t("save")))));
  }
  if (notes.get(vmid)?.loading) return h("p", { class: "muted" }, title, " …");
  const edit = button(t(text ? "edit" : "addNote"), () => {
    editing = { vmid, text }; render(true); document.querySelector("[data-key=note]")?.focus();
  }, "small-button", { "data-key": "edit" + vmid });
  if (!vmid && !text) return [heading(title, t("serverHint")), edit];
  if (!text) return h("div", { class: "title-row note-empty" }, h("h2", {}, title), edit);
  const content = h("div", { class: "section" },
    h("p", { class: "note-text" }, text),
    h("div", { class: "title-row" }, h("p", { class: "muted small" }, t("editedBy", { time: moment(ts), name: by === "admin" ? t("you") : by })), edit));
  return vmid ? disclosure("notes-" + vmid, title, content) : [heading(title), content];
}

function requestsPage() {
  const setup = setupList();
  return [heading(t("requests"), t("requestsLead")), problemNotice(),
    data.pending.length ? h("div", { class: "section" }, data.pending.map((r) => approval(r)))
      : data.ai_seen ? empty("shield", t("none"), t("noneText")) : empty("plug", t("noAi"), t("noAiText"), h("a", { class: "button primary", href: "#/connect/new" }, t("connect"))),
    data.running.length > 0 && section(t("running"), h("ul", { class: "group" }, data.running.map((r) => requestEntry(r)))),
    setup,
    data.recent.length > 0 && section(t("recent"), h("ul", { class: "group" }, data.recent.slice(0, 3).map((r) => requestEntry(r))),
      h("a", { class: "shortcut", href: "#/history" }, t("history"), icon("chevron")))];
}
const heading = (title, lead) => h("div", { class: "head" }, h("h1", {}, title), lead && h("p", { class: "muted" }, lead));

// ---- Connect an AI client ----
const connectState = { name: "", readOnly: false, made: null };
async function createAccess() {
  const name = connectState.name.trim() || "KI", readOnly = connectState.readOnly;
  const create = async (password) => {
    const made = await api("/api/clients", { name, read_only: readOnly, lang, password });
    if (location.hash === "#/connect/new" && data) connectState.made = { ...made, name };
    Object.assign(connectState, { name: "", readOnly: false });
  };
  problem = "";
  if (data.ai_seen && !readOnly) return ask({ title: t("create"), text: `${name}. ${t("keyPassword")}`, label: t("create"), password: true, run: create });
  try { await create(); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
  refresh(true);
}
async function copy(text, event) {
  const target = event.currentTarget, label = target.lastChild.textContent;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = h("textarea", { class: "clipboard" });
    area.value = text;
    document.body.append(area);
    try {
      area.select();
      if (!document.execCommand("copy")) throw new Error();
    } catch {
      problem = t("err_clipboard");
      render(true);
      return;
    } finally { area.remove(); }
  }
  target.disabled = true;
  target.classList.add("copied");
  target.replaceChildren(icon("check"), h("span", {}, t("copied")));
  setTimeout(() => {
    target.classList.remove("copied");
    target.replaceChildren(icon("copy"), h("span", {}, label));
    target.disabled = false;
  }, 2000);
}
const copyButton = (text, prompt) => button([icon("copy"), h("span", {}, t(prompt === true ? "prompt" : prompt || "copy"))],
  (e) => copy(text, e), prompt ? "primary" : "");
/** The same command from the shell of the Proxmox host, where most people are. */
const fromHost = (text) => (data.gateway ? `pct exec ${data.gateway} -- ${text}` : text);
const where = () => t(data.gateway ? "onHost" : "inGateway");
const INSTALLER = "https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh";
const addCommand = (vmid) => command(`bash -c "$(curl -fsSL ${INSTALLER})" bash add${vmid ? " " + vmid : ""}`);
const command = (text) => h("div", { class: "copybox command" }, h("pre", { tabindex: "0" }, text), copyButton(text));

function connectPage(tab) {
  if (tab === "new") return connectionWizard();
  const clients = clientList();
  return [h("div", { class: "title-row" }, heading(t("connections")),
    h("a", { class: "button primary", href: "#/connect/new" }, icon("plug"), t("connect"))),
    clients || empty("plug", t("noAi"), t("noAiText")),
    disclosure("host", t("hostLogsTitle"), h("div", { class: "section" },
      h("p", { class: "muted" }, t("hostLogsText")), h("p", {}, t("hostHow")),
      h("h3", {}, t("grant")), command(fromHost("pve-mcp host-logs")), h("h3", {}, t("revoke")), command(fromHost("pve-mcp host-logs --remove")))),
    connectionLinks()];
}
function connectionLinks() {
  return section(t("nextSteps"),
    h("a", { class: "shortcut", href: "#/guests/add" }, icon("box"), t("connectCt"), icon("chevron")),
    h("a", { class: "shortcut", href: "#/notify" }, icon("bell"), t("notify"), icon("chevron")),
    disclosure("takeover", t("takeover"), h("div", { class: "section" }, h("p", { class: "muted" }, t("takeoverText")), task("task_takeover"))));
}
function connectionWizard() {
  const made = connectState.made, client = made && data.clients.find((c) => c.id === made.id);
  const step = (title, ...content) => h("li", {}, h("h2", {}, title), content);
  const form = h("form", { class: "create", onsubmit(e) { e.preventDefault(); createAccess(); } },
    h("label", { for: "client-name" }, t("clientName")),
    h("input", { type: "text", id: "client-name", class: "input", maxlength: "40", autocomplete: "off", placeholder: t("clientHint"), value: connectState.name, "data-key": "client-name", oninput(e) { connectState.name = e.target.value; } }),
    h("label", { class: "check" }, h("input", { type: "checkbox", checked: connectState.readOnly, "data-key": "client-ro", onchange(e) { connectState.readOnly = e.target.checked; } }), t("readOnly")),
    h("button", { type: "submit", class: "button primary", "data-key": "client-create" }, t("create")));
  return [heading(t("connect"), t("connectLead")),
    h("ol", { class: "steps" },
      step(t("create"), made ? h("p", { class: "state good" }, icon("check"), made.name) : [h("p", { class: "muted" }, t("createText")), form]),
      made && step(t("prompt"), h("p", { class: "risk" }, icon("lock"), t("keyOnce")), copyButton(made.prompt, true),
        fold("prompt", t("preview"), made.prompt.replaceAll(made.secret, "••••••••••••"))),
      made && step(t("testAi"), h("p", {}, t("testHow")), h("p", { class: "state " + (client?.seen ? "good" : "wait") },
        icon(client?.seen ? "check" : "restart"), client?.seen ? t("connected", { name: client.name }) : t("waitFor")))),
    made && connectionLinks()];
}
function clientList() {
  const row = (name, detail, seen, action) => h("li", { class: "row client" }, h("div", {}, h("h3", {}, name),
    h("p", { class: "muted small" }, [detail, seen ? t("lastSeen", { time: moment(seen) }) : t("neverSeen")].filter(Boolean).join(", "))), action);
  const block = (id, name) => button(t("block"), () => ask({ title: t("blockTitle", { name }), text: t("blockText"), label: t("block"), danger: true,
    run: () => api("/api/clients/remove", { id, on: false }) }), "", { "data-key": "block" + id });
  const rows = data.clients.map((c) => row(c.name, c.read_only && t("onlyRead"), c.seen, block(c.id, c.name)));
  if (data.shared.seen || !data.shared.on) {
    rows.push(row(t("sharedKey"), data.shared.on ? t("sharedText") : t("blockedKey"), data.shared.seen, data.shared.on ? block("shared", t("sharedKey"))
      : button(t("unblock"), () => ask({ title: t("sharedKey"), text: t("sharedText"), label: t("unblock"), password: true, run: (password) => api("/api/clients/remove", { id: "shared", on: true, password }) }))));
  }
  return rows.length > 0 && section(t("clients"), h("ul", { class: "group" }, rows));
}

// ---- Notifications ----
function notifyPage() {
  const set = (body) => (e) => attempt(e, async () => {
    await api("/api/notify", { ...body, lang });
    if (body.on) opened.add("notify-guide");
  });
  const notifyHeading = () => heading(t("notify"), t("notifyLead"));
  if (!data.notify) return [notifyHeading(), h("div", { class: "group empty" }, icon("bell"), h("p", {}, t("notifyHow")), button(t("notifyOn"), set({ on: true }), "primary"))];
  const step = (title, text, ...more) => h("li", {}, h("h2", {}, t(title)), h("p", { class: "muted" }, t(text)), more);
  return [notifyHeading(),
    data.notify.problem && h("div", { class: "notice", role: "status" }, icon("alert"), h("p", {}, t("pushProblem"), " ", data.notify.problem)),
    h("div", { class: "title-row" }, h("span", { class: "state good" }, icon("check"), t("active")), button(t("notifyOff"), set({ on: false }))),
    h("label", { class: "check" }, h("input", { type: "checkbox", checked: !data.notify.quiet, "data-key": "push-problems", onchange: (e) => set({ quiet: !e.target.checked })(e) }), t("alsoProblems")),
    disclosure("notify-guide", t("guide"), h("ol", { class: "steps" },
      step("ntfyApp", "ntfyAppText", h("p", {}, h("a", { class: "button", href: "https://ntfy.sh", target: "_blank", rel: "noreferrer" }, icon("external"), "ntfy.sh"))),
      step("ntfyTopic", "ntfyTopicText", h("div", { class: "copybox" }, h("pre", {}, data.notify.topic + (data.notify.server === "https://ntfy.sh" ? "" : `\n${data.notify.server}`)),
        h("button", { type: "button", class: "button", onclick: (e) => copy(data.notify.topic, e) }, icon("copy"), h("span", {}, t("copy"))))),
      step("ntfyTest", "ntfyTestText", h("p", {}, button(t("ntfySend"), async (e) => {
        const target = e.currentTarget;
        await attempt(e, () => api("/api/notify", { test: true }));
        if (!problem) target.textContent = t("sent");
      }, "primary", { "data-key": "push" })))))];
}

// ---- Guest inventory and access ----
const powerLabel = (c) => t(c.status === "running" ? "on" : c.status === "stopped" ? "off" : "unknown");
const accessLabel = (c) => t(c.access || "via");
const noControl = () => h("div", { class: "group row section" }, h("p", {}, t("noControl"), " ", where()), command(fromHost("pve-mcp guest-control")));
const guestLink = (c) => "#/ct/" + c.vmid;
function guestsPage(tab) {
  if (tab === "notes") return [back("#/guests", t("allGuests")), noteBox(0)];
  if (tab === "add") return [back("#/guests", t("allGuests")), heading(t("connectCt"), t("addHow")), addCommand()];
  const guests = [...data.containers, ...data.guests].sort((a, b) => a.vmid - b.vmid);
  const waiting = new Map();
  for (const r of data.pending) waiting.set(r.vmid, (waiting.get(r.vmid) || 0) + 1);
  const rows = guests.map((c) => h("a", { class: "guest", href: guestLink(c), "data-key": "guest" + c.vmid },
    h("span", { class: "identity" }, h("bdi", {}, c.name || kindOf(c.vmid)),
        h("span", { class: "tag" }, c.name && kindOf(c.vmid), h("span", { class: "compact" }, c.name && ", ", powerLabel(c)))),
    h("span", { class: "power " + (c.status === "running" ? "on" : "") }, powerLabel(c)),
    h("span", { class: "access " + (c.access || "") }, accessLabel(c)), requestCount(waiting.get(c.vmid)), icon("chevron")));
  const none = h("p", { class: "row muted", role: "status" }, t("noMatches"));
  function filter() {
    const query = guestQuery.trim().toLowerCase();
    rows.forEach((row, i) => { row.hidden = !(guests[i].name + " " + kindOf(guests[i].vmid)).toLowerCase().includes(query); });
    none.hidden = rows.some((row) => !row.hidden);
  }
  filter();
  return [h("div", { class: "title-row" }, heading(t("listTitle"), t("listLead")),
      h("div", { class: "actions inventory-actions" },
        h("a", { class: "button ghost", href: "#/guests/notes", "aria-label": t("serverNotes") }, icon("file"), t("notes")),
        h("a", { class: "button", href: "#/guests/add" }, icon("plug"), t("connectCt")))),
    guests.length > 0 && h("div", { class: "section" },
      h("label", { class: "search" }, icon("search"), h("input", { type: "search", placeholder: t("search"), "aria-label": t("search"),
        "data-key": "search", value: guestQuery, oninput(e) { guestQuery = e.target.value; filter(); } })),
      h("div", { class: "group inventory" }, h("div", { class: "guest caption" }, h("span", {}, t("guest")), h("span", { class: "power" }, t("power")), h("span", {}, t("access")), h("span", { class: "requests" }, t("requests"))), rows, none),
      data.guests.length > 0 && h("p", { class: "muted small" }, t("accessHint"))),
    !data.guest_control && noControl(),
    h("a", { class: "shortcut", href: "#/rules" }, icon("sliders"), t("defaults"), icon("chevron"))];
}

// ---- One container ----
const STRICT = { auto: 0, ask: 1, never: 2, off: 0, on: 1 };
function rule(c, category) {
  const now = c.rules[category], group = `rule-${c.vmid}-${category}`;
  const choose = async (mode) => {
    const body = { vmid: c.vmid, category, mode };
    if (STRICT[mode] < STRICT[now]) {
      render(true); // shows the new choice only after it is saved
      return ask({ title: `${t("c_" + category)}: ${t("m_" + mode)}`, text: [nameOf(c.vmid), kindOf(c.vmid)].filter(Boolean).join(", "), label: t("confirm"), password: true, run: (password) => api("/api/rule", { ...body, password }) });
    }
    problem = "";
    try { await api("/api/rule", body); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
    refresh(true);
  };
  return h("div", { class: "row setting", role: "radiogroup", "aria-labelledby": group },
    h("div", {}, h("h3", { id: group }, t("c_" + category)), h("p", {}, t("d_" + category)),
      c.grants?.[category] && h("p", { class: "granted" }, t("grantUntil", { time: clock(c.grants[category]) }), " ",
        button(t("grantEnd"), (e) => attempt(e, () => api("/api/grant", { vmid: c.vmid, category, minutes: 0 })), "small-button", { "data-key": "end" + c.vmid + category }))),
    h("div", { class: "segments" }, data.choices[category].map((mode) => h("label", {},
      h("input", { type: "radio", name: group, value: mode, checked: mode === now, "data-key": group + mode, onchange: () => choose(mode) }), h("span", {}, t("m_" + mode))))));
}
function profiles(c) {
  function preset(profile) {
    const modes = {};
    for (const [category, current] of Object.entries(c.rules)) {
      // What can do anything stays off until the admin turns on exactly that
      if (category === "snapshot" || (["root", "config", "vm"].includes(category) && current === "never")) continue;
      const mode = data.choices[category].includes(profile) ? profile : "ask";
      if (mode !== current) modes[category] = mode;
    }
    const changes = Object.entries(modes);
    const apply = () => ask({
      title: t("profile_" + profile), text: t("profileConfirm", { name: [nameOf(c.vmid), kindOf(c.vmid)].filter(Boolean).join(", ") }),
      extra: h("ul", { class: "profile-preview" }, changes.map(([cat, mode]) => h("li", {},
        h("strong", {}, t("c_" + cat)), h("span", {}, t("m_" + c.rules[cat]), " → ", t("m_" + mode))))),
      label: t("apply"), password: changes.some(([cat, mode]) => STRICT[mode] < STRICT[c.rules[cat]]),
      run: (password) => api("/api/rule", { vmid: c.vmid, before: c.rules, modes, password }),
    });
    return button([!changes.length && icon("check"), t("profile_" + profile)], apply, "", { disabled: !changes.length, "aria-pressed": !changes.length });
  }
  return disclosure("profiles" + c.vmid, t("profiles"), h("div", { class: "section" },
    h("div", { class: "profiles" }, ["never", "ask", "auto"].map(preset)), h("p", { class: "muted small" }, t("profileInfo"))));
}

const OUTSIDE = ["vm", "start", "stop", "resources", "save", "rollback", "create"];
function ruleGroup(c, outside) {
  const keys = Object.keys(c.rules).filter((cat) => (c.type === "qemu" || OUTSIDE.includes(cat)) === outside);
  return keys.length > 0 && section(t(outside ? "outside" : "inside"), h("div", { class: "group" }, keys.map((cat) => rule(c, cat))));
}
function maintenanceBox() {
  const m = data.maintenance, set = (change) => async () => {
    problem = "";
    try { await api("/api/maintenance", { on: m.on, day: m.day, hour: m.hour, tests: m.tests, ...change }); } catch (err) { if (err.status === 401) return showLogin(); problem = explain(err); }
    refresh(true);
  };
  const pick = (key, label, options) => h("select", { class: "input", "aria-label": t(label), "data-key": "plan-" + key, onchange: (e) => set({ [key]: Number(e.target.value) })() },
    options.map(([value, text]) => h("option", { value: String(value), selected: m[key] === value }, text)));
  return section(t("maintenance"), h("div", { class: "group row section" }, h("p", { class: "muted" }, t("maintenanceText")),
    m.on && h("div", { class: "plan" }, pick("day", "weekday", [7, 0, 1, 2, 3, 4, 5, 6].map((d) => [d, t("day_" + d)])), pick("hour", "hour", Array.from({ length: 24 }, (_, x) => [x, t("oclock", { h: x })]))),
    h("p", { class: "small" }, m.guests.length ? t("maintenanceFor", { names: m.guests.map(nameOf).join(", ") }) : t("maintenanceNone")),
    m.on && (data.features.backup.length && data.features.create ? h("label", { class: "check" }, h("input", { type: "checkbox", checked: m.tests, "data-key": "plan-tests", onchange: (e) => set({ tests: e.target.checked })() }), t("planTests"))
      : h("p", { class: "muted small" }, t("planTests"), ". ", t("planTestsNeed"))),
    m.running && h("p", { class: "state wait" }, icon("restart"), t("maintenanceRuns")),
    h("div", {}, button(t(m.on ? "turnOff" : "turnOn"), set({ on: !m.on }), m.on ? "" : "primary", { "data-key": "plan-on" }))));
}
function rulesPage(tab) {
  const c = { vmid: 0, rules: data.defaults }, f = data.features;
  const extra = (on, title, name, hint) => h("div", { class: "row section" }, h("div", { class: "title-row" }, h("h3", {}, t(title)), on && h("span", { class: "state good" }, icon("check"), t("moreOn"))),
    hint && h("p", { class: "muted small" }, t(hint)), !on && command(fromHost("pve-mcp guest-control --add " + name)));
  // The right alone is not enough: without a template, a place for the disk or a bridge every request fails
  const lacks = f.create ? [!f.create.template_storages.length ? "lackTemplateStorage" : !f.create.templates.length && "lackTemplate", !f.create.storages.length && "lackStorage", !f.create.bridges.length && "lackBridge"].filter(Boolean) : [];
  const createRow = () => !lacks.length ? extra(!!f.create, "moreCreate", "create") : h("div", { class: "row section" },
    h("div", { class: "title-row" }, h("h3", {}, t("moreCreate")), h("span", { class: "state" }, t("moreIncomplete"))),
    h("ul", { class: "small" }, lacks.map((key) => h("li", {}, t(key, { names: f.create.template_storages.join(", ") })))),
    lacks.some((key) => key !== "lackTemplate") && command(fromHost("pve-mcp guest-control --add create")));
  const advanced = () => data.guest_control ? section(t("more"), h("p", { class: "muted" }, t("moreText")), h("div", { class: "group" },
      extra(f.backup.length > 0, "moreBackup", "backup"), extra(f.disk, "moreDisk", "disk"), extra(f.vm, "moreVm", "vm", "vmHint"), extra(f.options, "moreOptions", "options"), createRow())) : noControl();
  return [heading(t("defaults"), t("defaultsLead")), ...tabs("#/rules", tab, t("defaults"), [
    ["", "containers", () => [profiles(c), ruleGroup(c, false)]],
    ["proxmox", "Proxmox", () => [profiles(c), ruleGroup(c, true), !data.guest_control && noControl()]],
    ["maintenance", "upkeep", maintenanceBox],
    ["advanced", "advanced", advanced],
  ])];
}

// ---- What the AI can really read, found by the gateway with the rights of the AI ----
const SEVERE = ["secret", "cmdline", "docker"];
const accessKey = (vmid, f) => `access:${vmid}:${f.kind}:${f.path}`.slice(0, 200);
const accessOpen = (vmid) => (data.health?.access?.[vmid]?.found || []).filter((f) => !data.accepted.includes(accessKey(vmid, f)));
const accessButton = () => button([icon("restart"), h("span", {}, t(data.access_checking ? "checkingNow" : "checkNow"))], (e) => attempt(e, () => api("/api/access-check", {})), "", { "data-key": "access-check", disabled: data.access_checking });
function accessPage() {
  const checked = Math.min(...data.containers.map((c) => data.health?.access?.[c.vmid]?.ts).filter(Boolean));
  const row = (c) => {
    const open = accessOpen(c.vmid), known = !c.shell || data.health?.access?.[c.vmid];
    const kinds = [...new Set(open.map((f) => t("ac_" + f.kind)))].join(", ");
    return h("a", { class: "row access-row", href: guestLink(c) + "/access" }, h("div", {}, h("h3", {}, nameOf(c.vmid)), h("p", { class: "muted small" }, kindOf(c.vmid))),
      h("span", { class: "state " + (open.length ? "bad" : known ? "good" : "") }, icon(open.length ? "alert" : known ? "check" : "history"),
        open.length ? t("accessKinds", { list: kinds }) : t(!c.shell ? "accessFixed" : known ? "accessGood" : "accessNever")), icon("chevron"));
  };
  const rows = [...data.containers].sort((a, b) => accessOpen(b.vmid).length - accessOpen(a.vmid).length || a.vmid - b.vmid);
  return [h("div", { class: "title-row top" }, heading(t("aiAccess"), t("aiAccessLead")),
    rows.length > 0 && h("div", { class: "check-now" }, accessButton(), Number.isFinite(checked) && h("p", { class: "muted small" }, t("checkedAt", { time: moment(checked) })))),
    rows.length ? h("div", { class: "group" }, rows.map(row)) : empty("shield", t("accessNone")),
    rows.length > 0 && h("p", { class: "muted small section" }, t("accessOthers")), h("p", { class: "muted small" }, t("accessLimit"))];
}
function accessBox(c) {
  const found = data.health?.access?.[c.vmid];
  if (!c.shell) return section(t("accessTitle"), h("p", { class: "state good" }, icon("check"), t("accessOff")));
  if (!found) return section(t("accessTitle"), h("p", { class: "muted" }, t("accessNot")), accessButton());
  const open = accessOpen(c.vmid), accepted = found.found.filter((f) => !open.includes(f));
  const row = (f) => {
    const on = accepted.includes(f), folder = f.path.startsWith("/") && f.kind !== "docker";
    const system = /^\/etc(\/|$)|^\/var\/log$/.test(f.path);
    return h("div", { class: "row problem " + (on ? "info" : SEVERE.includes(f.kind) ? "critical" : "warning") }, icon(on ? "circle" : "alert"),
      h("div", {}, h("p", {}, t("ac_" + f.kind)), h("p", { class: "muted small" }, h("code", {}, f.path), f.count > 1 && ` (${f.count.toLocaleString(lang)})`),
        !on && h("p", { class: "muted small" }, t(!folder ? "accessFix_" + f.kind : system ? "accessFix_system" : "accessLock")),
        !on && folder && !system && command(`pve-mcp add ${c.vmid} --protect ${/^[\w./-]+$/.test(f.path) ? f.path : "'" + f.path.replaceAll("'", "'\\''") + "'"}`)),
      button(t(on ? "accessBack" : "accessOk"), (e) => attempt(e, () => api("/api/ignore", { key: accessKey(c.vmid, f), on: !on })), "small-button", { "data-key": accessKey(c.vmid, f) }));
  };
  return section(t("accessTitle"), h("p", { class: "muted" }, t("accessText")),
    open.length ? h("div", { class: "group" }, open.map(row)) : h("p", { class: "state good" }, icon("check"), t("accessGood")),
    accepted.length > 0 && disclosure("accepted" + c.vmid, t("accessAccepted", { n: accepted.length }), h("div", { class: "group" }, accepted.map(row))),
    h("p", { class: "muted small" }, t("accessCheckedAt", { time: moment(found.ts) }), found.partial && ". " + t("accessPartial")), accessButton(),
    h("p", { class: "muted small" }, t("accessLimit")),
    disclosure("access-ai" + c.vmid, t("accessAi"), h("div", { class: "section" },
      h("p", { class: "muted" }, t("accessAiText")), copyButton(t("task_access", { vmid: c.vmid }), "copyTask"))));
}
function containerPage(c, tab) {
  const waiting = data.pending.filter((r) => r.vmid === c.vmid);
  const findings = "access" in c ? accessOpen(c.vmid).length : 0;
  return [h("header", { class: "guest-head" },
    h("div", { class: "breadcrumb" }, h("a", { href: "#/guests" }, t("allGuests")),
      c.name && h("span", { class: "unit-id" }, kindOf(c.vmid))),
    h("div", { class: "title-row" }, heading(nameOf(c.vmid)),
      h("p", { class: "status" }, accessLabel(c),
        h("span", { class: c.status === "running" ? "running" : "" }, powerLabel(c))))),
    ...tabs(guestLink(c), tab, nameOf(c.vmid), [
      ["", "overview", () => h("div", { class: "overview" }, guestOverview(c, waiting, findings)), waiting.length],
      ["rules", "rules", () => guestRules(c)],
      ["access", "permissions", () => guestAccess(c), findings],
      ["history", "history", () => historyPage(c.vmid)],
    ])];
}
function guestOverview(c, waiting, findings) {
  const issues = data.problems.filter((p) => p.vmid === c.vmid && !p.ignored);
  const recent = data.recent.find((r) => r.vmid === c.vmid);
  const running = data.running.filter((r) => r.vmid === c.vmid);
  const test = data.tests[c.vmid];
  return [
    waiting.length > 0 && section(t("requests"), waiting.map((r) =>
      disclosure("review-" + r.id, [h("span", {}, actionTitle(r.action)), time(r.created), h("span", { class: "review" }, t("reviewRequest")), h("span", { class: "collapse" }, t("close"))], approval(r)))),
    running.length > 0 && section(t("running"), h("ul", { class: "group" }, running.map((r) => requestEntry(r, true)))),
    (issues.length > 0 || findings > 0) && section(t("problems"), h("div", { class: "group" }, issues.map((p) => problemRow(p, true)),
      findings > 0 && h("a", { class: "task warning", href: guestLink(c) + "/access" }, icon("lock"),
        h("span", {}, t("accessFound", { name: nameOf(c.vmid) })), icon("chevron")))),
    test && h("p", { class: "state " + (test.ok ? "good" : "bad") }, icon(test.ok ? "check" : "x"), t(test.ok ? "testedAt" : "testFailed", { time: moment(test.ts) })),
    !waiting.length && !running.length && !issues.length && !findings && h("div", { class: "group" },
      h("div", { class: "task" }, icon("inbox"), h("span", {}, t("none"))),
      h("a", { class: "task", href: guestLink(c) + "/rules" }, icon("sliders"),
        h("span", {}, c.own.length ? t("ownRules", { list: c.own.map((cat) => t("c_" + cat)).join(", ") }) : t("defaults")), icon("chevron")),
      h("a", { class: "task", href: guestLink(c) + "/access" }, icon("lock"),
        h("span", {}, "access" in c ? [t("own"), ", ", t(c.shell ? "shell" : "noShell")] : c.rules.vm && c.rules.vm !== "never" ? t("c_vm") : t("noInside")), icon("chevron"))),
    recent && section(t("recent"), h("ul", { class: "group" }, requestEntry(recent, true))),
    noteBox(c.vmid),
  ];
}
function guestRules(c) {
  const categories = Object.keys(c.rules);
  const own = c.own.filter((cat) => cat in c.rules);
  return [categories.length ? profiles(c) : h("p", { class: "muted" }, t("noRules")),
    ruleGroup(c, false), ruleGroup(c, true),
    categories.length > 0 && h("div", { class: "title-row" }, own.length
      ? [h("p", { class: "muted small" }, t("ownRules", { list: own.map((cat) => t("c_" + cat)).join(", ") })), button(t("resetRules"), () => ask({
        title: t("resetRules"), text: t("resetText"), label: t("resetRules"), password: own.some((cat) => STRICT[data.defaults[cat]] < STRICT[c.rules[cat]] || c.shell === false),
        run: (password) => api("/api/rule", { vmid: c.vmid, before: c.rules, modes: Object.fromEntries(own.map((cat) => [cat, null])), password }) }), "", { "data-key": "reset" + c.vmid })]
      : h("a", { class: "shortcut", href: "#/rules" }, icon("sliders"), t("defaults"), icon("chevron"))),
    !data.guest_control && noControl()];
}
function guestAccessHint(c) {
  return c.rules.vm && c.rules.vm !== "never" ? [t("c_vm"), ": ", t("m_" + c.rules.vm), ". ", t("n_vm")] : t("accessHint");
}
function guestAccess(c) {
  if (!("access" in c)) return section(t("access"), h("p", {}, guestAccessHint(c)),
    c.type !== "qemu" && [h("p", { class: "muted" }, t("onHost")), addCommand(c.vmid)]);
  const folders = (list) => h("ul", { class: "group paths" }, list.map((p) => h("li", {}, icon("lock"), p)));
  return [accessBox(c), section(t("access"), h("dl", { class: "group facts" },
      h("dt", {}, t("own")), h("dd", {}, c.shell ? t("shell") : t("noShell")),
      h("dt", {}, t("logs")), h("dd", {}, c.logs ? t("logsYes") : t("logsNo")),
      c.compose.length > 0 && [h("dt", {}, t("composeApps")), h("dd", {}, c.compose.join(", "))],
      c.open.length > 0 && [h("dt", {}, t("open")), h("dd", {}, c.open.map((p) => h("div", {}, h("code", {}, p))))]),
      h("p", { class: "muted small" }, where()), command(fromHost("pve-mcp add " + c.vmid))),
    section(t("locked"), c.protect.length ? folders(c.protect) : h("p", { class: "muted" }, t("nothingLocked")))];
}

// ---- History ----
// Keep the global filters separate from the history of the selected guest.
const historyState = (vmid = "") => ({ view: vmid ? "all" : "important", vmid, days: "0", q: "", items: null, before: null, version: -1, run: 0 });
let globalHistory = historyState(), guestHistory = null;
/** more: the next page. Otherwise the newest entries, older ones that are already loaded stay. */
async function loadHistory(past, more) {
  const run = ++past.run, version = data.version;
  const query = new URLSearchParams({ view: past.view, vmid: past.vmid, days: past.days, q: past.q, ...(more ? { before: String(past.before) } : {}) });
  try {
    const page = await api("/api/history?" + query);
    if (run !== past.run) return;
    if (more) { past.items = [...past.items, ...page.items]; past.before = page.before; }
    else {
      const last = page.items.at(-1)?.ts ?? 0, kept = page.before && past.items ? past.items.filter((i) => i.ts < last) : [];
      past.items = [...page.items, ...kept];
      if (!kept.length) past.before = page.before;
    }
    past.version = version;
  } catch (err) {
    if (run !== past.run || !data) return;
    if (route().past !== past) { past.run = 0; return; }
    if (err.status === 401) return showLogin();
    problem = explain(err); past.items ??= []; past.version = version;
  }
  if (data && route().past === past) render(true);
}
/** Puts what the AI has only looked at in one guest within half an hour into one entry. */
function timeline(items) {
  const out = [], open = new Map();
  for (const i of items) {
    const group = i.kind === "read" && open.get(i.vmid);
    if (group && group.first - i.ts < 1800 && dayOf(group.ts) === dayOf(i.ts)) {
      group.items.push(i);
      group.first = i.ts;
    } else if (i.kind === "read") {
      const made = { type: "reads", ts: i.ts, first: i.ts, vmid: i.vmid, items: [i] };
      open.set(i.vmid, made);
      out.push(made);
    } else out.push(i);
  }
  return out;
}
function eventTitle(e) {
  const v = e.verb, d = e.detail;
  if (v === "rule") return `${t("c_" + d.category)}: ${d.mode ? t("m_" + d.mode) : t("ruleDefault")}`;
  if (v === "client") return t("e_client_" + d.action, { name: d.name || t("sharedKey") });
  if (v === "grant") return d.minutes ? t("e_grant", { time: t("hours", { n: d.minutes / 60 }), what: t("c_" + d.category) }) : t("e_grant_end", { what: t("c_" + d.category) });
  if (["allowed", "denied"].includes(v)) return `${t("e_" + v)}: ${actionTitle(d.action || {})}`; // from earlier versions
  if (d.action?.verb) return actionTitle(d.action);
  if (v === "problem" || v === "problem-gone") return `${t("e_" + v)}: ${problemText(d)}`;
  if (v === "maintenance") return d.reason ? `${t("maintenance")}: ${d.reason}` : t("e_maintenance", d);
  const plain = (x) => {
    const verb = WITH_ACTION.find((w) => x.startsWith(w + "-")) || (x.startsWith("guest-") && ["start", "stop", "shutdown", "reboot"].includes(x.slice(6)) ? "guest-power" : "");
    const action = verb && x.slice(verb === "guest-power" ? 6 : verb.length + 1), key = verb ? `a_${verb}_${action}` : "a_" + x;
    return TEXT[lang]["e_" + x] ? t("e_" + x, d) : TEXT[lang][key] ? t(key, d).replace(/: $/, "") : x;
  };
  if (v.startsWith("denied:")) return `${t("e_refused")}: ${TEXT[lang]["r_" + v.slice(7)] ? t("r_" + v.slice(7)) : plain(v.slice(7))}`;
  if (v.startsWith("plan-")) return `${t("e_preview")}: ${plain(v.slice(5))}`;
  return plain(v);
}
function eventEntry(e) {
  const d = e.detail;
  const below = [d.client && h("p", {}, t("from", { name: d.client })), d.ip && h("p", {}, t("ipFrom", { ip: d.ip })),
    e.verb.startsWith("denied:") && d.reason === "rule" && h("p", {}, t("ruleSays")), e.verb === "snapshot-left" && h("p", {}, d.reason),
    d.cmd_preview && h("code", {}, d.cmd_preview)].filter(Boolean);
  return h("li", { class: "entry" }, time(e.ts),
    h("div", { class: "what" }, eventTitle(e), e.vmid !== null && [" ", h("span", { class: "where" }, place(e.verb.replace("denied:", ""), e.vmid))]),
    !e.ok && !["refused", "problem"].includes(e.kind) ? h("span", { class: "state bad" }, icon("x"), t("st_failed")) : e.verb === "exec" && d.rc > 0 && h("span", { class: "state" }, t("exitCode", { rc: d.rc })),
    below.length > 0 && h("div", { class: "below" }, below));
}
function readsEntry(g) {
  if (g.items.length === 1) return eventEntry(g.items[0]);
  const counts = new Map();
  for (const e of g.items) if (e.verb !== "exec") counts.set(eventTitle(e), (counts.get(eventTitle(e)) || 0) + 1);
  const commands = g.items.filter((e) => e.verb === "exec");
  const first = clock(g.first), last = clock(g.ts), names = [...new Set(g.items.map((e) => e.detail.client).filter(Boolean))].join(", ");
  const lines = [...[...counts].map(([title, n]) => (n > 1 ? `${n} × ${title}` : title)), commands.length > 0 && `${commands.length} × ${t("e_exec")}`].filter(Boolean);
  return h("li", { class: "entry reads" }, time(g.ts),
    h("div", { class: "what" }, t("reads", { n: g.items.length }), g.vmid !== null && [" ", h("span", { class: "where" }, t("inContainer", { name: nameOf(g.vmid) }))]),
    icon("eye"), h("div", { class: "below" }, h("p", {}, [first !== last && `${first} – ${last}`, names && t("from", { name: names })].filter(Boolean).join(", ")), h("p", {}, lines.join(", ")),
      commands.length > 0 && disclosure("g" + g.items.at(-1).n, t("cmd"), h("ul", { class: "commands" }, commands.map((e) => h("li", {}, time(e.ts), h("code", {}, e.detail.cmd_preview), e.detail.rc > 0 && h("span", {}, t("exitCode", { rc: e.detail.rc }))))))));
}
function historyPage(vmid) {
  const past = vmid ? guestHistory : globalHistory;
  if (past.version !== data.version && (past.items || !past.run)) queueMicrotask(() => loadHistory(past));
  function filterHistory(change) {
    clearTimeout(past.timer);
    past.timer = null;
    Object.assign(past, change, { items: null, before: null });
    loadHistory(past);
    if (route().past === past) {
      render(true);
      scrollTo(0, 0);
    }
  }
  const guests = [...data.containers, ...data.guests].sort((a, b) => a.vmid - b.vmid);
  const choice = (key, label, options) => h("select", { class: "input", "aria-label": label, "data-key": "h-" + key, onchange: (e) => filterHistory({ [key]: e.target.value }) },
    options.map(([value, text]) => h("option", { value, selected: past[key] === value }, text)));
  const views = ["important", "changes", "decisions", "errors", "all"];
  const row = (i) => (i.type === "request" ? requestEntry(i, !!vmid) : i.type === "reads" ? readsEntry(i) : eventEntry(i));
  const untouched = !past.q && (vmid || !past.vmid) && past.days === "0";
  const countFilters = Number(!vmid && !!past.vmid) + Number(past.days !== "0");
  return [!vmid && heading(t("history"), t("historyLead")),
    h("div", { class: "filters" + (past.expanded ? " expanded" : "") },
      h("div", { class: "segments", role: "radiogroup", "aria-label": t("view") }, views.map((view) => h("label", {},
        h("input", { type: "radio", name: "view", value: view, checked: past.view === view, "data-key": "h-" + view, onchange: () => filterHistory({ view }) }), h("span", {}, t("v_" + view))))),
      h("div", { class: "filter-row" },
        h("label", { class: "search" }, icon("search"), h("input", { type: "search", placeholder: t("searchHistory"), "aria-label": t("searchHistory"), value: past.q, "data-key": "h-q",
          oninput(e) { past.q = e.target.value; clearTimeout(past.timer); past.timer = setTimeout(() => filterHistory({}), 300); } })),
        button([icon("sliders"), t("filters"), count(countFilters)], () => { past.expanded = !past.expanded; render(true); },
          "filter-toggle", { "aria-expanded": String(!!past.expanded), "data-key": "filter-toggle" }),
        !vmid && choice("vmid", t("guest"), [["", t("everyGuest")], ...guests.map((g) => [String(g.vmid), `${g.name || kindOf(g.vmid)} (${g.vmid})`])]),
        choice("days", t("period"), ["0", "1", "7", "30"].map((d) => [d, t("d_" + d)])))),
    !past.items ? h("div", { class: "bone" })
      : past.items.length ? h("div", { class: "days" }, byDay(timeline(past.items), (i) => i.ts, row))
      : empty("history", t(!untouched ? "nothingFound" : past.view === "important" ? "nothingImportant" : past.view === "all" ? "noHistory" : "nothingFound"), past.view !== "all" && t("nothingFoundText"),
        past.view !== "all" && button(t("showAll"), () => filterHistory({ view: "all" }))),
    past.before && h("div", { class: "actions center" }, button(t("older"), (e) => { e.currentTarget.disabled = true; loadHistory(past, true); }, "", { "data-key": "h-more" }))];
}

// ---- Shell ----
function settingsPage() {
  const item = (href, symbol, label, active) => h("a", { class: "task", href }, icon(symbol), h("span", {}, t(label)),
    active !== undefined && h("small", { class: "state" + (active ? " good" : "") }, t(active ? "active" : "inactive")), icon("chevron"));
  return [heading(t("settings")), h("div", { class: "group settings" },
    item("#/connect", "plug", "connections"),
    item("#/notify", "bell", "notify", !!data.notify),
    item("#/rules", "sliders", "defaults"),
    item("#/rules/maintenance", "restart", "upkeep", data.maintenance.on))];
}
function route() {
  const [, page, id, tab] = location.hash.split("/");
  const c = page === "ct" && [...data.containers, ...data.guests].find((x) => String(x.vmid) === id);
  if (c) {
    if (tab === "history" && guestHistory?.vmid !== id) {
      clearTimeout(guestHistory?.timer);
      guestHistory = historyState(id);
    }
    return { key: "ct" + id, title: nameOf(c.vmid), page: () => containerPage(c, tab), past: tab === "history" && guestHistory };
  }
  const settings = (label, content) => ({ key: "settings", title: t(label), page: () => [
    page === "connect" && id === "new" ? back("#/connect", t("connections")) : back("#/settings", t("settings")), content(id)] });
  switch (page) {
    case "settings": return { key: page, title: t(page), page: settingsPage };
    case "connect": return settings("connections", connectPage);
    case "notify": return settings("notify", notifyPage);
    case "rules": return settings("defaults", rulesPage);
    case "guests": return { key: page, title: t(page), page: () => guestsPage(id) };
    case "problems": return { key: page, title: t(page), page: () => problemsPage(id) };
    case "access": return { key: page, title: t("aiAccess"), page: accessPage };
    case "history": return { key: page, title: t(page), page: historyPage, past: globalHistory };
    default: return { key: "requests", title: t("requests"), page: requestsPage };
  }
}
const count = (n) => n > 0 && h("span", { class: "count" }, String(n));
function requestCount(n) {
  const label = t("requests") + ": " + n;
  return n > 0 && h("span", { class: "count pending", role: "img", "aria-label": label, title: label }, icon("inbox"), String(n));
}
function updateThemeButton() {
  const toggle = document.getElementById("theme");
  if (!toggle) return;
  const dark = document.documentElement.dataset.theme === "dark";
  toggle.replaceChildren(icon(dark ? "sun" : "moon"));
  toggle.title = t(dark ? "light" : "dark");
  toggle.setAttribute("aria-label", toggle.title);
}
function themeButton() {
  return button("", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    local.set("theme", next);
    document.documentElement.dataset.theme = next;
    updateThemeButton();
    document.getElementById("theme").classList.add("switched");
  }, "square ghost", { id: "theme", "data-key": "theme" });
}
function languageButton() {
  return button([icon("globe"), h("span", {}, t("language"))], switchLanguage, data ? "nav-row" : "ghost", {
    lang: lang === "de" ? "en" : "de", "data-key": "language", "aria-label": t("language"), title: t("language") });
}
function emergencyButton(kind) {
  const stop = () => ask({ title: t("stopTitle"), text: t("stopText"), label: t("stopDo"), danger: true, run: () => api("/api/freeze", { on: true }) });
  return !data.frozen && button([icon("stop"), h("span", {}, t("stop"))], stop, kind + " stop");
}
function sidebar(current) {
  const link = (key, href, symbol, label, extra) => h("a", { class: "nav-row", href, "aria-current": current === key ? "page" : null, "data-key": "nav" + key }, icon(symbol), h("span", {}, label), extra);
  const guest = (c) => h("a", { class: "nav-row nav-guest", href: guestLink(c), "data-key": "navct" + c.vmid,
    "aria-current": current === "ct" + c.vmid ? "page" : null, title: [kindOf(c.vmid), powerLabel(c)].join(", ") },
    h("span", { class: "number" }, kindOf(c.vmid)), h("bdi", {}, c.name),
    requestCount(data.pending.filter((r) => r.vmid === c.vmid).length));
  return h("aside", { class: "sidebar", id: "sidebar" },
    h("div", { class: "brand" }, logo(), t("title"), themeButton()),
    h("nav", { "aria-label": t("menu"), onclick(e) {
      if (e.target.closest("a") && document.querySelector(".shell.open")) menu(false);
    } },
      link("requests", "#/requests", "inbox", t("requests"), count(data.pending.length)),
      link("problems", "#/problems", "alert", t("problems"), count(serious().length + healthRows().length)),
      link("guests", "#/guests", "search", t("allGuests")),
      link("access", "#/access", "lock", t("aiAccess"), count(data.containers.filter((c) => accessOpen(c.vmid).length).length)),
      link("history", "#/history", "history", t("history")),
      link("settings", "#/settings", "sliders", t("settings")),
      h("h2", {}, t("containers")),
      data.containers.length ? data.containers.map(guest) : h("p", { class: "row muted small" }, t("noContainersText")),
      data.guests.length > 0 && [h("h2", {}, t("others")), data.guests.map(guest)]),
    h("footer", {}, emergencyButton("nav-row"),
      languageButton(),
      button([icon("logout"), h("span", {}, t("logout"))], async () => {
        await api("/api/logout", {}).catch(() => {}); showLogin();
      }, "nav-row")));
}
function menu(open) {
  const shell = document.querySelector(".shell");
  if (!shell) return;
  shell.classList.toggle("open", open);
  const toggle = shell.querySelector(".topbar button");
  toggle.setAttribute("aria-expanded", String(open));
  shell.querySelector(".workspace").inert = open;
  (open ? shell.querySelector("nav a[aria-current]") : toggle)?.focus({ preventScroll: true });
}
function switchLanguage() {
  lang = lang === "de" ? "en" : "de";
  local.set("lang", lang);
  data ? render(true) : showLogin();
}
function render(force) {
  const r = route();
  document.documentElement.lang = lang;
  document.title = (data.pending.length ? `(${data.pending.length}) ` : "") + `${r.title}, ${t("title")}`;
  const state = JSON.stringify([{ ...data, now: 0, version: 0 }, r.key, lang, offline, problem, unlocking]);
  // Nothing new, or a password is being typed: leave the page alone
  const typing = document.querySelector("main .field input");
  if (!force && state === shown && !typing && r.past?.items && r.past.version !== data.version) return loadHistory(r.past);
  if (!force && (state === shown || typing)) return;
  shown = state;
  const focused = document.activeElement;
  const focus = focused?.closest("[data-key]")?.dataset.key;
  const cursor = ["search", "h-q", "client-name", "note", "app-name", "app-url"].includes(focus) ? [focused.selectionStart, focused.selectionEnd] : null;
  const oldNav = document.querySelector(".sidebar nav");
  const scroll = oldNav?.scrollTop || 0;
  const wasOpen = !!document.querySelector(".shell.open");
  const moved = document.querySelector(".column")?.dataset.route !== location.hash;
  // A poll can arrive before the browser dispatches the asynchronous toggle event.
  for (const el of document.querySelectorAll("main details[data-key]")) {
    if (el.open) opened.add(el.dataset.key);
    else opened.delete(el.dataset.key);
  }
  if (moved) opened.delete("notify-guide");
  document.getElementById("app").replaceChildren(h("div", { class: "shell" + (wasOpen ? " open" : "") },
    sidebar(r.key), h("button", { type: "button", class: "scrim", "aria-label": t("close"), onclick: () => menu(false) }),
    h("div", { class: "workspace", inert: wasOpen },
      h("div", { class: "topbar" }, button(icon("menu"), () => menu(true), "ghost", {
        "aria-label": t("menu"), "aria-controls": "sidebar", "aria-expanded": String(wasOpen) }),
        h("a", { href: "#/requests" }, logo(), t("title"), requestCount(data.pending.length)), emergencyButton("ghost")),
      h("main", {}, h("div", { class: "column", "data-route": location.hash, "data-page": r.key },
        offline && h("div", { class: "notice", role: "alert" }, icon("alert"), h("p", {}, t("offline"))),
        data.guest_problem && h("div", { class: "notice", role: "status" }, icon("alert"), h("p", {}, t("guestProblem"), " ", data.guest_problem)),
        problem && h("div", { class: "notice", role: "alert" }, icon("alert"), h("p", {}, problem), h("button", { type: "button", class: "button ghost", "aria-label": t("close"), onclick: () => { problem = ""; render(); } }, icon("x"))),
        data.frozen && h("div", { id: "frozen", class: "notice", role: "alert" }, icon("stop"), h("p", {}, t("stopped"), data.frozen === "cli" && [" ", t("err_frozen_by_cli")]),
          data.frozen === "web" && button(t("resume"), () => ask({ title: t("resume"), label: t("resume"), password: true, run: (password) => api("/api/freeze", { on: false, password }) }))),
        r.page())))));
  document.querySelector(".sidebar nav").scrollTop = scroll;
  updateThemeButton();
  if (focus) {
    const el = document.querySelector(`[data-key="${CSS.escape(focus)}"]`);
    el?.focus({ preventScroll: true });
    if (cursor) el?.setSelectionRange(...cursor);
  }
}

async function refresh(force) {
  clearTimeout(timer);
  try {
    data = await api("/api/state");
    offline = false;
    if (unlocking) {
      const row = data.pending.find((r) => r.id === unlocking);
      if (!row || data.frozen || ruleOf(row) === "never") {
        unlocking = "";
        force = true;
      }
    }
  } catch (err) {
    if (err.status === 401) return showLogin();
    offline = true;
  }
  if (data) render(force);
  timer = setTimeout(refresh, document.hidden ? 20000 : 3000);
}
addEventListener("visibilitychange", () => { if (!document.hidden && data) refresh(); });
addEventListener("hashchange", () => {
  if (!data) return;
  unlocking = problem = "";
  document.getElementById("dialog").close();
  document.querySelector(".shell")?.classList.remove("open");
  connectState.made = null; // the key is shown only once
  // Keep the draft when switching between tabs of the same guest.
  if (editing && route().key !== (editing.vmid ? "ct" + editing.vmid : "guests")) editing = null;
  render(true);
  scrollTo(0, 0);
});

addEventListener("keydown", (e) => {
  if (e.key === "Escape" && document.querySelector(".shell.open") && !document.querySelector("dialog[open]")) menu(false);
});
matchMedia("(max-width: 60rem)").addEventListener("change", () => {
  if (document.querySelector(".shell.open")) menu(false);
});
function showLogin() {
  clearTimeout(timer);
  data = null;
  guestQuery = "";
  connectState.made = null;
  clearTimeout(globalHistory.timer);
  clearTimeout(guestHistory?.timer);
  globalHistory = historyState();
  guestHistory = null;
  outputs.clear();
  notes.clear();
  editing = null;
  opened.clear();
  shown = unlocking = problem = "";
  document.documentElement.lang = lang;
  document.title = t("title");
  document.getElementById("dialog").close();
  const help = h("p", { class: "help", id: "pw-help" }, t("loginHelp"));
  const field = h("input", { type: "password", id: "pw", name: "password", autocomplete: "current-password", required: true, "aria-describedby": "pw-help" });
  const submit = h("button", { type: "submit", class: "button primary" }, t("login"));
  document.getElementById("app").replaceChildren(h("main", { class: "login" },
    h("div", { class: "head" }, logo(), h("h1", {}, t("title")), h("p", { class: "muted" }, t("loginIntro"))),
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
    h("div", { class: "login-controls" }, languageButton(), themeButton())));
  updateThemeButton();
  field.focus();
}

document.getElementById("app").replaceChildren(h("main", { "aria-busy": "true" }, h("div", { class: "column" }, h("div", { class: "bone" }), h("div", { class: "bone" }))));
refresh().then(() => { if (!data && offline) showLogin(); });
