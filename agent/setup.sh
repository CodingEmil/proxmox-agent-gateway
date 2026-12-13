#!/usr/bin/env bash
set -euo pipefail
umask 077
export PATH="$HOME/.local/bin:$HOME/.openshell/bin:$PATH"
cd "$HOME/projekte/proxmox-agent"
if [ ! -f agent/local.env ]; then
  echo "agent/local.env fehlt (Vorlage: agent/local.env.example)" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1091
. agent/local.env
set +a
: "${MCP_URL:?MCP_URL fehlt in agent/local.env}"
: "${MODEL_PROVIDER:?MODEL_PROVIDER fehlt in agent/local.env}"
: "${MODEL_HOST:?MODEL_HOST fehlt in agent/local.env}"
: "${MODEL_PORT:?MODEL_PORT fehlt in agent/local.env}"
: "${MODEL_ID:?MODEL_ID fehlt in agent/local.env}"

box=proxmox-agent
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  BL=$'\033[36m' GN=$'\033[32m' RD=$'\033[31m' CL=$'\033[0m'
else
  BL="" GN="" RD="" CL=""
fi
msg_info()  { printf ' %s➜%s %s\n' "$BL" "$CL" "$1"; }
msg_ok()    { printf ' %s✔%s %s\n' "$GN" "$CL" "$1"; }
msg_error() { printf ' %s✖%s %s\n' "$RD" "$CL" "$1" >&2; }
run() { timeout --kill-after=5s 60s openshell sandbox exec "$box" -- "$@" </dev/null; }
model_test() {
  msg_info "Pi-Modelltest mit ${MODEL_ID} (max. 120 Sekunden) ..."
  timeout --kill-after=5s 135s openshell sandbox exec "$box" -- \
    timeout -k 5s 120s pi --no-session -p "$1" </dev/null || {
    rc=$?
    msg_error "Pi-Modelltest fehlgeschlagen (Exit $rc, 124 = Zeitlimit)"
    return "$rc"
  }
  msg_ok "Pi-Modelltest erfolgreich"
}
if [[ ${1:-} == activate ]]; then
  IFS= read -r secret
  secret=${secret%$'\r'}
  [[ $secret =~ ^[0-9a-f]{64}$ && -f .probe-ok ]] || exit 1
  msg_info "Aktiviere MCP-Schlüssel im Provider proxmox-mcp ..."
  PROXMOX_MCP_BEARER="$secret" openshell provider update proxmox-mcp --credential PROXMOX_MCP_BEARER
  unset secret
  msg_info "Warte auf MCP-Verbindung (max. 15 Versuche) ..."
  for i in {1..15}; do
    if run node -e "$(cat agent/check.cjs)"; then break; fi
    [[ $i -lt 15 ]] || { msg_error "MCP-Verbindung nicht erreichbar"; exit 1; }
    sleep 2
  done
  msg_ok "MCP-Verbindung steht"
  model_test 'Rufe list_nodes auf. Nenne nur die Anzahl der Hosts und ihren Status.'
  exit
fi

test -s pi-config/extensions/auth-case.ts
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/agent/extensions"
python3 - "$work/agent" <<'PY'
import json, os, sys
from pathlib import Path
from urllib.parse import urlsplit
dest = Path(sys.argv[1])
provider_name = os.environ["MODEL_PROVIDER"]
expected_host = os.environ["MODEL_HOST"]
expected_port = int(os.environ["MODEL_PORT"])
expected_model = os.environ["MODEL_ID"]
p = json.loads(Path("pi-config/models.json").read_text())["providers"][provider_name]
url = urlsplit(p["baseUrl"])
if (url.hostname != expected_host or url.port != expected_port or
    url.scheme not in ("http", "https") or url.username or url.query or url.fragment or
    p["api"] != "openai-completions" or p["apiKey"] not in
    ["OPENAI_API_KEY", "$OPENAI_API_KEY", "${OPENAI_API_KEY}"]):
    sys.exit("Modell-Konfiguration bitte lokal prüfen")
model = next(m for m in p["models"] if m["id"] == expected_model)
safe = {k: p[k] for k in ("baseUrl", "api", "apiKey")}
safe["models"] = [{k: v for k, v in model.items() if k in
    ("id", "name", "reasoning", "input", "cost", "contextWindow", "maxTokens", "compat")}]
if "compat" in p:
    safe["compat"] = p["compat"]
(dest / "models.json").write_text(json.dumps({"providers": {provider_name: safe}}))
(dest / "settings.json").write_text(json.dumps(dict(defaultProvider=provider_name,
    defaultModel=model["id"], defaultThinkingLevel="medium")))
PY
printf 'MCP_URL=%s\n' "$MCP_URL" > "$work/agent/local.env"
cp pi-config/extensions/auth-case.ts agent/proxmox.ts "$work/agent/extensions/"
cp agent/instructions.md "$work/agent/AGENTS.md"
msg_info "Lade Pi-Konfiguration in die Sandbox $box ..."
run mkdir -p /workspace/.pi
timeout 90s openshell sandbox upload "$box" "$work/agent" /workspace/.pi/ </dev/null
msg_info 'Prüfe Pi-Erweiterung ...'
run test -s /workspace/.pi/agent/extensions/proxmox.ts
msg_ok 'Pi-Erweiterung vorhanden'
model_test 'Antworte ohne Werkzeugaufruf nur mit Modell bereit.'
msg_info 'Prüfe MCP-Provider ...'
if ! test -f .probe-provider; then
  openshell profile import --file agent/profile.yaml
  PROXMOX_MCP_BEARER="$(openssl rand -hex 32)" openshell provider create \
    --name proxmox-mcp --type proxmox-mcp --credential PROXMOX_MCP_BEARER
  touch .probe-provider
fi
if test -f .probe-ok; then
  if run node -e "$(cat agent/check.cjs)"; then
    model_test 'Rufe list_nodes auf. Nenne nur die Anzahl der Hosts und ihren Status.'
    exit 0
  fi
else
  openshell sandbox provider attach "$box" proxmox-mcp --wait
fi
run node -e "$(cat agent/check.cjs)" probe
touch .probe-ok
msg_ok 'TLS-Verbindung zum MCP-Gateway geprüft'
# machine-readable marker for setup-agent.ps1: keep exactly, never colored
echo 'TLS-Probe OK'
