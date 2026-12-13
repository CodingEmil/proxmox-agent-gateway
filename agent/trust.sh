#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.openshell/bin:$PATH"
cd "$HOME/projekte/proxmox-agent"
if [ ! -f agent/local.env ]; then
  echo "agent/local.env fehlt (Vorlage: agent/local.env.example)" >&2
  exit 1
fi
# shellcheck disable=SC1091
. agent/local.env
: "${SUPERVISOR_BASE_IMAGE:?SUPERVISOR_BASE_IMAGE fehlt in agent/local.env}"
: "${SUPERVISOR_TARGET_IMAGE:?SUPERVISOR_TARGET_IMAGE fehlt in agent/local.env}"
: "${MCP_CA_DER_SHA256:?MCP_CA_DER_SHA256 fehlt in agent/local.env}"
: "${MCP_PINNED_PUBKEY:?MCP_PINNED_PUBKEY fehlt in agent/local.env}"
: "${MCP_URL:?MCP_URL fehlt in agent/local.env}"

base="$SUPERVISOR_BASE_IMAGE"
image="$SUPERVISOR_TARGET_IMAGE"
ca=agent/mcp-ca.crt
drop="$HOME/.config/systemd/user/openshell-gateway.service.d/30-proxmox-mcp-ca.conf"
hash="$MCP_CA_DER_SHA256"
[[ $(openssl x509 -in "$ca" -outform DER | sha256sum | cut -d' ' -f1) == "$hash" ]]
verify() {
  local status
  status=$(curl --noproxy '*' --max-time 8 --cacert "$1" --pinnedpubkey "$MCP_PINNED_PUBKEY" -sS -o /dev/null -w '%{http_code}' "$MCP_URL")
  echo "TLS verifiziert, HTTP $status"
  [[ $status == 401 ]]
}
verify "$ca"
work=$(mktemp -d)
cid=
cleanup() {
  if [[ -n $cid ]]; then docker rm "$cid" >/dev/null; fi
  rm -rf -- "$work"
}
trap cleanup EXIT
bundle=/etc/ssl/certs/ca-certificates.crt
extract() {
  cid=$(docker create "$1")
  docker cp -L "$cid:$bundle" "$work/bundle.pem"
  docker rm "$cid" >/dev/null
  cid=
}
extract "$base"
grep -q 'BEGIN CERTIFICATE' "$work/bundle.pem"
printf '\n' >> "$work/bundle.pem"
cat "$ca" >> "$work/bundle.pem"
chmod 644 "$work/bundle.pem"
verify "$work/bundle.pem"
printf 'FROM %s\nCOPY bundle.pem %s\n' "$base" "$bundle" > "$work/Dockerfile"
docker build --network=none --pull=false -t "$image" "$work"
mv "$work/bundle.pem" "$work/expected"
extract "$image"
cmp "$work/expected" "$work/bundle.pem"
verify "$work/bundle.pem"
echo "Image geprueft: $image"
[[ ${1:-} == activate ]] || exit 0
test ! -e "$drop" || { echo "Drop-in existiert bereits"; exit 1; }
systemctl --user is-active --quiet openshell-gateway.service
wait_ready() {
  for i in {1..30}; do
    if timeout 5s openshell sandbox list 2>/dev/null | grep -Eq '^proxmox-agent[[:space:]].*Ready'; then return 0; fi
    sleep 2
  done
  return 1
}
openshell sandbox list
wait_ready || { echo 'Sandbox vor dem Wechsel nicht bereit'; exit 1; }
rollback() {
  trap - ERR
  set +e
  echo 'Aktivierung fehlgeschlagen. Stelle bisherige Gateway-Konfiguration wieder her.' >&2
  rm -- "$drop"
  systemctl --user daemon-reload
  systemctl --user restart openshell-gateway.service
  for i in {1..30}; do
    if timeout 5s openshell sandbox list 2>/dev/null | grep -q '^proxmox-agent '; then
      if [[ $cycled == yes ]]; then
        openshell sandbox stop proxmox-agent
        openshell sandbox start proxmox-agent
      fi
      break
    fi
    sleep 2
  done
  wait_ready || echo 'Wiederherstellung manuell pruefen' >&2
  openshell sandbox list
  exit 1
}
cycled=no
(set -C; printf '[Service]\nEnvironment=OPENSHELL_SUPERVISOR_IMAGE=%s\n' "$image" > "$drop")
trap rollback ERR
systemctl --user daemon-reload
systemctl --user restart openshell-gateway.service
wait_ready
cycled=yes
openshell sandbox stop proxmox-agent
openshell sandbox start proxmox-agent
wait_ready
openshell sandbox list
docker ps --filter name=proxmox-agent --format '{{.Names}} {{.Image}}'
timeout 30s openshell sandbox exec proxmox-agent -- node -e "$(cat agent/check.cjs)" probe </dev/null
trap - ERR
echo 'Supervisor-TLS-Test erfolgreich'
