const fs = require("node:fs");
const https = require("node:https");
const probe = process.argv[1] === "probe";
const token = process.env.PROXMOX_MCP_BEARER;
let mcpUrl = process.env.PROXMOX_MCP_URL || "";
if (!mcpUrl) {
  try {
    const raw = fs.readFileSync("/workspace/.pi/agent/local.env", "utf8");
    const m = raw.match(/^\s*MCP_URL\s*=\s*(.+?)\s*$/m);
    if (m) mcpUrl = m[1].replace(/^['"]|['"]$/g, "");
  } catch {}
}
if (!token || !mcpUrl || process.env.NODE_TLS_REJECT_UNAUTHORIZED === "0") process.exit(1);
const req = https.request(mcpUrl, {
  method: "POST",
  headers: { Authorization: "Bearer " + token, "Content-Type": "application/json",
    Accept: "application/json, text/event-stream" }
}, res => {
  console.log("MCP HTTP", res.statusCode);
  if (probe && res.statusCode === 401) return res.resume();
  if (res.statusCode !== 200 || probe) process.exit(1);
  let data = "";
  res.on("data", chunk => data += chunk);
  res.on("end", () => {
    let rows;
    try { rows = JSON.parse(data).result.structuredContent.result; }
    catch { process.exit(1); }
    if (!Array.isArray(rows)) process.exit(1);
    console.log("Hosts", rows.length);
  });
});
req.on("error", err => {console.error("MCP", err.code); process.exit(1);});
req.setTimeout(15000, () => req.destroy());
req.end(JSON.stringify({jsonrpc:"2.0",id:1,method:"tools/call",
  params:{name:"list_nodes",arguments:{}}}));
