import { readFileSync } from "node:fs";
import { request } from "node:https";

function resolveMcpUrl() {
  if (process.env.PROXMOX_MCP_URL) return process.env.PROXMOX_MCP_URL.trim();
  try {
    const raw = readFileSync(new URL("../local.env", import.meta.url), "utf8");
    for (const line of raw.split(/\r?\n/)) {
      const m = line.match(/^\s*MCP_URL\s*=\s*(.+?)\s*$/);
      if (m) return m[1].replace(/^['"]|['"]$/g, "");
    }
  } catch {}
  throw new Error("MCP_URL fehlt (weder PROXMOX_MCP_URL noch ../local.env gesetzt)");
}
const MCP_URL = resolveMcpUrl();

const noArgs = { type: "object", properties: {}, additionalProperties: false };
const vmidArgs = {
  type: "object",
  properties: {
    vmid: {
      type: "integer",
      minimum: 100,
      maximum: 999999,
      description: "Numerische Proxmox-ID der VM oder des LXC (z. B. 110)",
    },
  },
  required: ["vmid"],
  additionalProperties: false,
};
const metricsArgs = {
  type: "object",
  properties: {
    vmid: { type: "integer", minimum: 100, maximum: 999999, description: "Numerische VM-/LXC-ID" },
    timeframe: { type: "string", enum: ["hour", "day", "week"], description: "Zeitraum (hour, day oder week; Standard: day)" },
  },
  required: ["vmid"],
  additionalProperties: false,
};
const taskLogArgs = {
  type: "object",
  properties: {
    node: { type: "string", minLength: 1, maxLength: 64, description: "Proxmox-Node-Name (z. B. proxmox)" },
    upid: { type: "string", minLength: 10, maxLength: 300, description: "UPID eines fehlgeschlagenen Tasks aus recent_tasks oder get_backup_status" },
    max_lines: { type: "integer", minimum: 1, maximum: 200, description: "Max. Anzahl Logzeilen am Ende (Standard: 100)" },
  },
  required: ["node", "upid"],
  additionalProperties: false,
};
const execArgs = {
  type: "object",
  properties: {
    vmid: { type: "integer", minimum: 100, maximum: 999999, description: "Numerische LXC-ID" },
    command: { type: "string", minLength: 1, maxLength: 2000, description: "Shell-Befehl (läuft per SSH als unprivilegierter ai-ops, 60s Timeout)" },
  },
  required: ["vmid", "command"],
  additionalProperties: false,
};
const restartArgs = {
  type: "object",
  properties: {
    vmid: { type: "integer", minimum: 100, maximum: 999999, description: "Numerische LXC-ID" },
    service: { type: "string", minLength: 1, maxLength: 128, description: "Systemd .service-Name (ohne ssh/networking)" },
  },
  required: ["vmid", "service"],
  additionalProperties: false,
};
const updateArgs = {
  type: "object",
  properties: {
    vmid: { type: "integer", minimum: 100, maximum: 999999, description: "Numerische LXC-ID" },
    dry_run: { type: "boolean", description: "Nur Paket-Vorschau (apt-get -s upgrade) ohne Änderung am Container" },
  },
  required: ["vmid"],
  additionalProperties: false,
};
const composeArgs = {
  type: "object",
  properties: {
    vmid: { type: "integer", minimum: 100, maximum: 999999, description: "Numerische LXC-ID" },
    project: { type: "string", minLength: 1, maxLength: 64, description: "Registrierter Compose-Projektname" },
    action: { type: "string", enum: ["ps", "logs", "pull", "up", "restart"], description: "Erlaubtes Compose-Verb" },
    service: { type: "string", maxLength: 64, description: "Optionaler einzelner Service-Name" },
    dry_run: { type: "boolean", description: "Nur Image- & Service-Vorschau ohne Änderung am Stack" },
  },
  required: ["vmid", "project", "action"],
  additionalProperties: false,
};

const tools = {
  list_nodes: { description: "Proxmox-Hosts, Status, CPU-Anteil und Speicher in Bytes", parameters: noArgs },
  list_guests: { description: "Alle VMs und LXCs mit VMID, Name, Status, CPU-Anteil, RAM und Laufzeit in Sekunden", parameters: noArgs },
  list_storage: { description: "Speicher je Host mit Belegung und Kapazität in Bytes", parameters: noArgs },
  recent_tasks: { description: "Bis zu 30 letzte sichtbare Aufgaben (mit UPID bei fehlgeschlagenen Tasks)", parameters: noArgs },
  get_node_health: { description: "Proxmox-VE-Version, Release, Kernel, Load Average, CPU-Modell, RAM, Swap, RootFS und ausstehende Host-Updates (falls erlaubt)", parameters: noArgs },
  get_host_services: { description: "Status aller Proxmox-Host-Dienste (z. B. pveproxy, pvedaemon, sshd, postfix)", parameters: noArgs },
  get_disk_health: { description: "SMART-Status/Wearout der physischen Festplatten sowie ZFS-Pool-Zustand und Belegung", parameters: noArgs },
  get_backup_status: { description: "Geplante Backup-Jobs, nicht gesicherte Gäste, letzte vzdump-Läufe sowie Alter & PBS-Verifikation des letzten Backups je Gast", parameters: noArgs },
  get_network_status: { description: "Netzwerk-Interfaces und Bridges des Proxmox-Hosts", parameters: noArgs },
  get_guest_details: { description: "Gefilterte Konfiguration, Live-Metriken (inkl. Swap/I/O) und Snapshots einer einzelnen VM oder eines LXC", parameters: vmidArgs },
  get_failed_task_log: { description: "Begrenztes, bereinigtes Tail-Log eines fehlgeschlagenen Proxmox-Tasks (status=stopped, exitstatus!=OK)", parameters: taskLogArgs },
  get_guest_metrics: { description: "Serverseitig verdichtete RRD-Verlaufsmetriken (min/avg/max/last) für CPU, RAM, Disk und Netz über hour/day/week", parameters: metricsArgs },
  list_enrolled_containers: { description: "Freigegebene LXCs aus targets.json mit Zugangsstufe, geschützten Pfaden, Compose-Projekten, letztem pve-mcp-Check und letztem Audit-Ereignis", parameters: noArgs },
  run_in_container: { description: "Führt einen Shell-Befehl per direktem SSH als unprivilegierter ai-ops in einem freigegebenen LXC aus (geschützte Ordner per ACL gesperrt)", parameters: execArgs },
  restart_service: { description: "Startet einen nicht-kritischen .service-Dienst in einem 'ops'-LXC über ct-ops-broker neu", parameters: restartArgs },
  update_container: { description: "Führt apt-get update & upgrade mit Vorher/Nachher-Dienstvergleich in einem 'ops'-LXC aus (dry_run=true für reine Vorschau)", parameters: updateArgs },
  compose_action: { description: "Führt ps/logs/pull/up/restart (mit Dienstvergleich) für ein Compose-Projekt in einem 'ops'-LXC aus (dry_run=true für Vorschau)", parameters: composeArgs },
  check_container_policy: { description: "Prüft ACLs, Elternordner, ai-ops-Gruppen und Compose-Rechte in einem 'ops'-LXC", parameters: vmidArgs },
};

const vmidTools = new Set([
  "get_guest_details", "get_guest_metrics", "run_in_container", "restart_service",
  "update_container", "compose_action", "check_container_policy",
]);

function rpc(method, params, signal, timeoutMs = 90000) {
  const token = process.env.PROXMOX_MCP_BEARER;
  if (!token) throw new Error("OpenShell-Provider proxmox-mcp fehlt");
  return new Promise((resolve, reject) => {
    const req = request(MCP_URL, {
      method: "POST", signal, headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
      },
    }, res => {
      if (res.statusCode !== 200) {
        res.resume();
        return reject(new Error("MCP HTTP " + res.statusCode));
      }
      let raw = "";
      res.setEncoding("utf8");
      res.on("error", reject);
      res.on("data", chunk => {
        raw += chunk;
        if (raw.length > 1000000) res.destroy(new Error("MCP-Antwort zu groß"));
      });
      res.on("end", () => {
        try {
          const msg = JSON.parse(raw);
          if (msg.id !== 1 || msg.error || !msg.result || msg.result.isError)
            throw new Error();
          resolve(msg.result);
        } catch { reject(new Error("MCP-Abfrage fehlgeschlagen")); }
      });
    });
    req.on("error", reject);
    req.setTimeout(timeoutMs, () => req.destroy(new Error("MCP Zeitlimit")));
    req.end(JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }));
  });
}

export default function proxmox(pi) {
  const names = Object.keys(tools);
  pi.on("session_start", () => pi.setActiveTools(names));
  pi.on("tool_call", event => {
    if (!names.includes(event.toolName)) return { block: true, reason: "Nur Proxmox-MCP-Werkzeuge erlaubt" };
  });
  for (const [name, spec] of Object.entries(tools)) {
    pi.registerTool({
      name, label: name, description: spec.description,
      parameters: spec.parameters,
      async execute(_id, params, signal) {
        const args = {};
        if (vmidTools.has(name)) {
          const vmid = Number(params?.vmid);
          if (!Number.isInteger(vmid) || vmid < 100 || vmid > 999999) {
            throw new Error("Ungültige vmid");
          }
          args.vmid = vmid;
        }
        if (name === "get_guest_metrics") {
          if (typeof params?.timeframe === "string" && params.timeframe.trim()) {
            args.timeframe = params.timeframe.trim();
          }
        } else if (name === "get_failed_task_log") {
          if (typeof params?.node !== "string" || !params.node.trim()) throw new Error("Node fehlt");
          if (typeof params?.upid !== "string" || !params.upid.trim()) throw new Error("UPID fehlt");
          args.node = params.node.trim();
          args.upid = params.upid.trim();
          if (params?.max_lines !== undefined) {
            const ml = Number(params.max_lines);
            if (!Number.isInteger(ml) || ml < 1 || ml > 200) throw new Error("Ungültige max_lines");
            args.max_lines = ml;
          }
        } else if (name === "run_in_container") {
          if (typeof params?.command !== "string" || !params.command.trim()) throw new Error("Befehl fehlt");
          args.command = params.command;
        } else if (name === "restart_service") {
          if (typeof params?.service !== "string" || !params.service.trim()) throw new Error("Dienstname fehlt");
          args.service = params.service;
        } else if (name === "update_container") {
          if (typeof params?.dry_run === "boolean") args.dry_run = params.dry_run;
        } else if (name === "compose_action") {
          if (typeof params?.project !== "string" || typeof params?.action !== "string") throw new Error("Projekt/Aktion fehlt");
          args.project = params.project;
          args.action = params.action;
          if (typeof params?.service === "string" && params.service.trim()) args.service = params.service.trim();
          if (typeof params?.dry_run === "boolean") args.dry_run = params.dry_run;
        }
        const timeoutMs = (name === "update_container" || name === "compose_action") ? 360000 : 90000;
        const result = await rpc("tools/call", { name, arguments: args }, signal, timeoutMs);
        let payload;
        if (result.structuredContent && typeof result.structuredContent === "object") {
          const keys = Object.keys(result.structuredContent);
          payload = keys.length === 1 && keys[0] === "result"
            ? result.structuredContent.result
            : result.structuredContent;
        } else if (Array.isArray(result.content) && typeof result.content[0]?.text === "string") {
          payload = JSON.parse(result.content[0].text);
        } else {
          throw new Error("Unerwartete MCP-Antwort");
        }
        const count = Array.isArray(payload) ? payload.length : Object.keys(payload).length;
        return { content: [{ type: "text", text: JSON.stringify(payload) }], details: { count } };
      },
    });
  }
}
