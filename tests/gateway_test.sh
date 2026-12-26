#!/usr/bin/env bash
# Runs the setup part of install.sh on this machine and checks both services under systemd.
# Only for throwaway machines such as a CI runner: it installs to /opt/proxmox-mcp and /etc/proxmox-mcp.
set -euo pipefail
[[ "${CI:-}" == true && $EUID -eq 0 ]] || { echo "Only as root on a CI runner" >&2; exit 1; }
cd "$(dirname "$0")/.."

eval "$(sed -n '/^FILES=(/,/)$/p' install.sh)"
SETUP_SH="$(sed -n "/^SETUP_SH='/,/^'\$/p" install.sh | sed "1d;\$d")"
mkdir -p /root/proxmox-mcp-src
tar -cz "${FILES[@]/#/./}" | tar -xz -C /root/proxmox-mcp-src
bash -c "$SETUP_SH" bash 127.0.0.1
cp /etc/proxmox-mcp/mcp-ca.crt /etc/proxmox-mcp/pve.pem
(umask 077; echo 00000000-0000-0000-0000-000000000000 > /etc/proxmox-mcp/token)
sed 's/^MCP_HOST_IP=.*/MCP_HOST_IP=127.0.0.1/; s/^PVE_HOST=.*/PVE_HOST=192.0.2.10/' env.example > /etc/proxmox-mcp/env
out="$(pve-mcp web-password)"
password="$(grep -oE '([a-z2-9]{4}-){3}[a-z2-9]{4}' <<<"$out")"
systemctl enable --now proxmox-mcp.service
trap 'journalctl -u proxmox-mcp -u proxmox-mcp-web --no-pager -n 40' ERR

ca=(--silent --cacert /etc/proxmox-mcp/mcp-ca.crt --retry 20 --retry-delay 1 --retry-connrefused -o /dev/null -w '%{http_code}')
web=https://127.0.0.1:8444
check() { [[ "$2" == "$3" ]] || { echo "[FAIL] gateway: $1: got '$2', want '$3'" >&2; false; }; echo "[PASS] gateway: $1"; }
post() { curl "${ca[@]}" -b /tmp/cookies -c /tmp/cookies -H 'Content-Type: application/json' -H "Origin: $web" -d "$2" "$web$1"; }
# Same restrictions as the MCP server
as_mcp() { systemd-run --quiet --wait --pipe -p DynamicUser=yes -p ProtectSystem=strict -p PrivateTmp=yes -p "RestrictAddressFamilies=AF_UNIX AF_INET" "$@"; }

check "MCP needs the bearer" "$(curl "${ca[@]}" -X POST https://127.0.0.1:8443/mcp)" 401
check "website is up" "$(curl "${ca[@]}" "$web/")" 200
check "website needs a login" "$(curl "${ca[@]}" "$web/api/state")" 401
check "generated password works" "$(post /api/login "{\"password\":\"$password\"}")" 200
check "session works" "$(curl "${ca[@]}" -b /tmp/cookies "$web/api/state")" 200
key="$(curl --silent --cacert /etc/proxmox-mcp/mcp-ca.crt -b /tmp/cookies -H 'Content-Type: application/json' -H "Origin: $web" \
  -d '{"name":"Test","read_only":true}' "$web/api/clients" | grep -oE '"secret": ?"[0-9a-f]{64}"' | grep -oE '[0-9a-f]{64}')"
mcp() { curl "${ca[@]}" -H "Authorization: Bearer $1" -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' https://127.0.0.1:8443/mcp; }
check "every AI has a key of its own" "$(mcp "$key") $(mcp "$(cat /etc/proxmox-mcp/bearer)") $(mcp wrong)" "200 200 401"
check "website user cannot read the shared key" "$(runuser -u proxmox-mcp-web -- cat /etc/proxmox-mcp/bearer 2>/dev/null | wc -c)" 0
MCP_UPDATE_CHECK=off pve-mcp check --all --health >/dev/null
check "website learns the state of the gateway" "$(curl --silent --cacert /etc/proxmox-mcp/mcp-ca.crt -b /tmp/cookies "$web/api/state" | grep -c '"problems"')" 1
check "MCP user reaches the approval service" "$(as_mcp /usr/bin/python3 -c "
import json, socket
s = socket.socket(socket.AF_UNIX); s.connect('/run/proxmox-mcp-web/requests.sock'); s.sendall(b'{\"op\":\"running\"}\n')
print(json.loads(s.makefile().readline()))")" "{'requests': []}"
check "emergency stop on the website" "$(post /api/freeze '{"on":true}')" 200
check "MCP user sees the emergency stop" "$(as_mcp /usr/bin/stat -c %F /var/lib/proxmox-mcp-web/FREEZE)" "regular file"
check "MCP user cannot read the database" "$(as_mcp /usr/bin/cat /var/lib/proxmox-mcp-web/web.sqlite 2>/dev/null | wc -c)" 0
pve-mcp unfreeze >/dev/null
check "pve-mcp unfreeze lifts it" "$(test -e /var/lib/proxmox-mcp-web/FREEZE && echo there || echo gone)" gone
check "website user cannot read the SSH keys" "$(runuser -u proxmox-mcp-web -- cat /etc/proxmox-mcp/broker_key 2>/dev/null | wc -c)" 0
nft list table inet proxmox_mcp | grep -q 'dport 8444 ip saddr !=' && echo "[PASS] gateway: firewall covers the website"

# The website has no root and no keys, but a file that it writes starts the check
rm -f /etc/proxmox-mcp/health.json; systemctl start proxmox-mcp-check.path
runuser -u proxmox-mcp-web -- sh -c 'date > /var/lib/proxmox-mcp-web/check-request'
for _ in {1..90}; do [[ ! -s /etc/proxmox-mcp/health.json ]] || break; sleep 1; done
check "website can start the check" "$(test -s /etc/proxmox-mcp/health.json && echo yes || echo no)" yes

# pve-mcp upgrade: a good version is installed, a broken one is rolled back
new=/tmp/new-version; rm -rf $new; mkdir $new; tar -cz "${FILES[@]/#/./}" | tar -xz -C $new
echo "# new version" >> $new/server.py
pve-mcp upgrade --from $new
check "upgrade installs the new version" "$(tail -n 1 /opt/proxmox-mcp/server.py)" "# new version"
check "services run after the upgrade" "$(curl "${ca[@]}" -X POST https://127.0.0.1:8443/mcp) $(curl "${ca[@]}" "$web/")" "401 200"
sed -i '1i raise SystemExit("broken")' $new/server.py
trap - ERR
broken=0; pve-mcp upgrade --from $new || broken=$?
check "broken upgrade reports an error" "$broken" 1
check "broken upgrade is rolled back" "$(head -n 1 /opt/proxmox-mcp/server.py)" "$(head -n 1 server.py)"
check "services run after the rollback" "$(curl "${ca[@]}" -X POST https://127.0.0.1:8443/mcp) $(curl "${ca[@]}" "$web/")" "401 200"
pve-mcp language de >/dev/null
check "language can be changed" "$(pve-mcp language en | grep -c English) $(grep -c "^MCP_LANG=en" /etc/proxmox-mcp/env)" "1 1"
# The real download, without installing it
check "upgrade --check reads GitHub" "$(pve-mcp upgrade --check | grep -c 'New version [0-9a-f]')" 1
