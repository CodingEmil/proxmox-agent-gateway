#!/usr/bin/env bash
# install.sh: Erstellt den Gateway-Container und richtet ihn komplett ein. Als root auf dem Proxmox-Host starten:
#
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)"
#
# Auf dem Host entstehen nur der Container, sein Debian-Template und ein lesender API-Token.
# Aus einem Checkout gestartet (bash install.sh) werden dessen Dateien statt der von GitHub verwendet.
set -euo pipefail
export LC_ALL=C.UTF-8

TARBALL=https://github.com/CodingEmil/proxmox-agent-gateway/archive/refs/heads/master.tar.gz
FILES=(server.py enroll-ct.sh ct-ops-broker pve-mcp proxmox-mcp-filter proxmox-mcp.service proxmox-mcp-check.service proxmox-mcp-check.timer
  web.py guests.py web/index.html web/app.js web/style.css web/icon.svg web/inter.woff2 proxmox-mcp-web.service)
API_USER=ai-agent@pve
CONTROL_USER=ai-control@pve
CONTROL_ROLE=AIGuestControl
PORT=8443
OCTET='(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])'
IPV4="$OCTET(\.$OCTET){3}"

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  BL=$'\033[36m' GN=$'\033[32m' RD=$'\033[31m' YW=$'\033[33m' BD=$'\033[1m' CL=$'\033[0m'
else
  BL="" GN="" RD="" YW="" BD="" CL=""
fi
RULE="──────────────────────────────────────────────────────────"
msg_ok()   { printf ' %s✓%s %s\n' "$GN" "$CL" "$1"; }
msg_warn() { printf ' %s! %s%s\n' "$YW" "$1" "$CL"; }
die()      { printf ' %s✗ FEHLER:%s %s\n' "$RD$BD" "$CL" "$1" >&2; exit 1; }

# run TEXT CMD...: shows one line per step and the command output only if it fails
run() {
  local text="$1" log; shift
  printf ' %s→%s %s ...\n' "$BL" "$CL" "$text"
  log="$("$@" 2>&1 </dev/null)" || { printf '%s\n' "$log" >&2; die "$text ist fehlgeschlagen."; }
}

# ask TEXT DEFAULT REGEX: repeats until the answer matches, result in $REPLY
ask() {
  while :; do
    read -rp " ${YW}?${CL} $1${2:+ [$2]}: " || die "Abgebrochen."
    REPLY="${REPLY:-$2}"
    [[ "$REPLY" =~ ^($3)$ ]] && return
    msg_warn "Ungültige Eingabe."
  done
}

# choose TEXT OPTION...: asks only if there is more than one option, result in $REPLY
choose() {
  local text="$1" opts; shift
  REPLY="${1:-}"
  [[ $# -gt 1 ]] || return 0
  opts="$*"
  while :; do
    ask "$text (${opts// /, })" "$1" '[^ ]+'
    [[ " $opts " != *" $REPLY "* ]] || return 0
    msg_warn "Bitte einen der Namen eingeben."
  done
}

yes() { read -rp " ${YW}?${CL} $1 [J/n] " && [[ "$REPLY" =~ ^([jJyY].*)?$ ]]; }

storages() { pvesm status --content "$1" | awk 'NR > 1 && $3 == "active" {print $1}'; }

ct() { pct exec "$CTID" -- "$@"; }

# put UMASK FILE: writes stdin into the container, so secrets never show up in a process list
put() { ct sh -c 'umask "$1"; cat > "$2"' sh "$1" "$2"; }

sources() {
  if [[ -f "${BASH_SOURCE[0]:-}" ]]; then
    tar -C "$(dirname "${BASH_SOURCE[0]}")" -cz "${FILES[@]/#/./}"
  else
    curl -fsSL "$TARBALL"
  fi
}

# Runs as root inside the new container with $1 = its IP
SETUP_SH='
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3-venv openssh-client nftables openssl
install -d -m 0755 /etc/proxmox-mcp /opt/proxmox-mcp
python3 -m venv /opt/proxmox-mcp
/opt/proxmox-mcp/bin/pip install -q "mcp>=1,<2" uvicorn
cd /root/proxmox-mcp-src
install -d -m 0755 /opt/proxmox-mcp/web
install -m 0644 server.py web.py guests.py /opt/proxmox-mcp/
install -m 0644 web/index.html web/app.js web/style.css web/icon.svg web/inter.woff2 /opt/proxmox-mcp/web/
install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/
install -m 0755 pve-mcp proxmox-mcp-filter /usr/local/sbin/
ln -sf /usr/local/sbin/pve-mcp /usr/bin/pve-mcp   # `pct enter` has no /usr/local/sbin in PATH
install -m 0644 proxmox-mcp.service proxmox-mcp-web.service proxmox-mcp-check.service proxmox-mcp-check.timer /etc/systemd/system/
echo "[[ \$- == *i* ]] && timeout --foreground 10 pve-mcp status" >> /root/.bashrc
rm -rf /root/proxmox-mcp-src

cd /etc/proxmox-mcp
umask 077
openssl rand -hex 32 > bearer
ssh-keygen -q -t ed25519 -N "" -f ai_ops_key
ssh-keygen -q -t ed25519 -N "" -f broker_key
EC="-newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -noenc -days 3650"
openssl req -x509 $EC -subj "/CN=proxmox-mcp CA" -addext keyUsage=critical,keyCertSign,cRLSign \
  -keyout ca.key -out mcp-ca.crt
openssl req -x509 $EC -CA mcp-ca.crt -CAkey ca.key -subj "/CN=$1" -addext basicConstraints=critical,CA:FALSE \
  -addext "subjectAltName=IP:$1,IP:127.0.0.1,DNS:localhost" -addext extendedKeyUsage=serverAuth \
  -keyout server.key -out server.crt
rm ca.key   # clients trust this CA, so nobody may sign further certificates with it
chmod 0644 mcp-ca.crt server.crt
'

# Runs as root inside a container to connect, $1 = authorized_keys entry without expiry, $2 = expiry epoch
TARGET_SH='
set -e
if [ ! -x /usr/sbin/sshd ]; then
  log=$(apt-get update -q 2>&1 && DEBIAN_FRONTEND=noninteractive apt-get install -y -q openssh-server 2>&1) \
    || { echo "$log" >&2; exit 1; }
fi
systemctl enable --now ssh >/dev/null 2>&1 || true
umask 077
mkdir -p /root/.ssh
printf "\n%s\n" "expiry-time=\"$(date -d "@$2" +%Y%m%d%H%M)\",$1" >> /root/.ssh/authorized_keys
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
'

# Running, unprivileged Debian and Ubuntu containers of this host as whiptail checklist rows
linkable() {
  local id name cfg
  pct list | awk 'NR > 1 && $2 == "running" {print $1, $NF}' | while read -r id name; do
    [[ "$id" != "$CTID" ]] || continue
    cfg="$(pct config "$id" </dev/null)" || continue
    grep -q '^unprivileged: 1' <<<"$cfg" && grep -qE '^ostype: (debian|ubuntu)' <<<"$cfg" || continue
    printf '%s %s OFF ' "$id" "$name"
  done
}

LINK=""
drop_key() {
  [[ -n "$LINK" ]] || return 0
  pct exec "$LINK" -- sed -i '/pve-mcp-enroll/d' /root/.ssh/authorized_keys </dev/null >/dev/null 2>&1 || true
  ct rm -rf "/run/pve-mcp/enroll-$LINK" </dev/null >/dev/null 2>&1 || true
  LINK=""
}

# link VMID GATEWAY_IP: installs a 15-minute key through the host, then runs the wizard of the gateway.
# Called in a condition, where set -e is off, so every step checks itself.
link() {
  local dir="/run/pve-mcp/enroll-$1" pub out fp
  pub="$(ct sh -c 'umask 077; rm -rf "$1"; mkdir -p "$1" && ssh-keygen -q -t ed25519 -N "" -C pve-mcp-enroll -f "$1/enroll_key" \
    && cat "$1/enroll_key.pub"' sh "$dir" </dev/null)" || return 1
  [[ "$pub" =~ ^ssh-ed25519\ [A-Za-z0-9+/]{68}\ pve-mcp-enroll$ ]] || return 1
  LINK="$1"
  printf ' %s→%s Schlüssel in Container %s eintragen ...\n' "$BL" "$CL" "$1"
  out="$(pct exec "$1" -- sh -c "$TARGET_SH" sh \
    "from=\"$2\",no-pty,no-agent-forwarding,no-port-forwarding,no-X11-forwarding $pub" "$(($(date +%s) + 900))" </dev/null)" || return 1
  fp="$(grep -oE 'SHA256:[A-Za-z0-9+/]{43}' <<<"$out" | head -n1)" || return 1
  ct pve-mcp add "$1" --host-fingerprint "$fp"
}

# link_all GATEWAY_IP: pick containers, then connect them one after another
link_all() {
  local rows picked id good="" bad=""
  rows="$(linkable)"
  [[ -n "$rows" ]] || { msg_warn "Kein passender laufender Container auf diesem Host gefunden."; return 0; }
  # shellcheck disable=SC2086  # three words per row
  picked="$(whiptail --title "Container verbinden" --separate-output --checklist \
    "Welche Container soll die KI betreten dürfen?\nLeertaste wählt aus, Enter bestätigt. Die Rechte legst du danach einzeln fest.\n\nFehlt ein SSH-Server, wird er installiert. Nur laufende, unprivilegierte Debian- und Ubuntu-Container." \
    24 76 12 $rows 3>&1 1>&2 2>&3)" || return 0
  for id in $picked; do
    printf '\n%s── Container %s %s%s\n' "$BL$BD" "$id" "${RULE:0:40}" "$CL"
    if link "$id" "$1"; then good+=" $id"; else bad+=" $id"; msg_warn "Container $id wurde nicht verbunden."; fi
    drop_key
  done
  printf '\n'
  [[ -z "$good" ]] || msg_ok "Verbunden:$good"
  [[ -z "$bad" ]] || msg_warn "Nicht verbunden:$bad. Später erneut versuchen: pct exec $CTID -- pve-mcp add"
}

# guest_control: token that can only start, stop and resize guests. Only the website of the gateway can read it.
# Called in a condition, where set -e is off, so every step checks itself.
guest_control() {
  local secret
  pveum role add "$CONTROL_ROLE" --privs "VM.Audit VM.PowerMgmt VM.Config.Memory VM.Config.CPU" >/dev/null 2>&1 \
    || pveum role modify "$CONTROL_ROLE" --privs "VM.Audit VM.PowerMgmt VM.Config.Memory VM.Config.CPU" || return 1
  pveum user add "$CONTROL_USER" --comment "Website des MCP-Gateways" >/dev/null 2>&1 || true   # may exist already
  pveum user token remove "$CONTROL_USER" "gw$CTID" >/dev/null 2>&1 || true
  secret="$(pveum user token add "$CONTROL_USER" "gw$CTID" --privsep 1 --output-format json)" || return 1
  secret="$(grep -oE '[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}' <<<"$secret")" || return 1
  pveum acl modify /vms --users "$CONTROL_USER" --tokens "$CONTROL_USER!gw$CTID" --roles "$CONTROL_ROLE" || return 1
  put 077 /etc/proxmox-mcp/guest_token <<<"$CONTROL_USER!gw$CTID=$secret" || return 1
  msg_ok "Start, Stopp, RAM und CPU eingerichtet"
}

CTID="" TOKEN="" CREATED=0 DONE=0
cleanup() {
  drop_key
  [[ "$DONE" -eq 0 ]] || return 0
  [[ -z "$TOKEN" ]] || pveum user token remove "$API_USER" "$TOKEN" >/dev/null 2>&1 || true
  [[ -z "$TOKEN" ]] || pveum user token remove "$CONTROL_USER" "$TOKEN" >/dev/null 2>&1 || true
  [[ "$CREATED" -eq 1 ]] || return 0
  if yes "Den unfertigen Container $CTID wieder löschen?"; then
    pct stop "$CTID" >/dev/null 2>&1 || true
    pct destroy "$CTID"
  fi
}

# Wrapped in main() so that an incomplete download never runs half a script
main() {
  local host_ip cert sni storage tmpl_storage template bridge vlan ip gw="" net clients secret i client="${SSH_CLIENT:-}" web

  printf '\n%s╭%s╮%s\n   %sProxmox MCP%s  •  Gateway einrichten\n%s╰%s╯%s\n\n' \
    "$BL" "$RULE" "$CL" "$BD" "$CL" "$BL" "$RULE" "$CL"
  [[ "$(id -u)" -eq 0 ]] || die "Bitte als root starten."
  command -v pct >/dev/null && command -v pveum >/dev/null || die "Dieses Skript gehört auf den Proxmox-Host."
  [[ -t 0 ]] || die "Das Skript stellt Fragen. Bitte genau mit dem Befehl aus der README starten, nicht mit curl | bash."

  host_ip="$(getent ahostsv4 "$(hostname)" | awk 'NR == 1 {print $1}')"
  # pveproxy serves the custom certificate if there is one
  cert=/etc/pve/local/pveproxy-ssl.pem
  [[ -f "$cert" ]] || cert=/etc/pve/local/pve-ssl.pem
  sni="$(openssl x509 -in "$cert" -noout -ext subjectAltName | grep -oE 'DNS:[^, ]+' | cut -d: -f2 | grep -vx localhost | head -n1)" \
    || die "Kein Hostname im Zertifikat $cert gefunden."
  sni="${sni/#\*/pve}"   # any name matches a wildcard certificate

  ask "Nummer des neuen Containers" "$(pvesh get /cluster/nextid | tr -d '"')" '[1-9][0-9]{2,5}'
  CTID="$REPLY"
  pvesh get /cluster/nextid --vmid "$CTID" >/dev/null 2>&1 || die "Die Nummer $CTID ist schon vergeben."

  # shellcheck disable=SC2046  # storage and bridge names contain no spaces
  choose "Speicher für den Container" $(storages rootdir)
  storage="${REPLY:?Kein Speicher für Container gefunden}"
  # shellcheck disable=SC2046
  choose "Speicher für das Debian-Template" $(storages vztmpl)
  tmpl_storage="${REPLY:?Kein Speicher für Templates gefunden}"
  # shellcheck disable=SC2046
  choose "Netzwerk-Bridge" $(pvesh get "/nodes/$(hostname)/network" --type any_bridge --output-format json \
    | grep -oE '"iface" ?: ?"[^"]+"' | cut -d'"' -f4 | sort)
  bridge="${REPLY:?Keine Netzwerk-Bridge gefunden}"
  ask "VLAN-Tag (leer = keins)" "" '([1-9][0-9]{0,3})?'
  vlan="$REPLY"
  ask "IP-Adresse mit Präfix, z. B. 192.168.1.50/24, oder dhcp" "dhcp" "dhcp|$IPV4/([89]|[12][0-9]|3[0-2])"
  ip="$REPLY"
  if [[ "$ip" == dhcp ]]; then
    msg_warn "Reserviere die IP danach im Router. Zertifikat und Schlüssel gelten nur für diese Adresse."
  else
    ! ping -c1 -W1 "${ip%/*}" >/dev/null 2>&1 || die "Die Adresse ${ip%/*} wird schon benutzt."
    [[ -n "$vlan" ]] || gw="$(ip -4 route show default | awk 'NR == 1 {print $3}')"
    ask "Router (Standard-Gateway)" "$gw" "$IPV4"
    gw="$REPLY"
  fi
  printf '\n   Auf welchem PC läuft dein KI-Client (Claude Code, Cursor ...)? Nur dessen IP kommt dann ans Gateway.\n   Mehrere IPs mit Komma trennen. "alle" erlaubt jede IP, dann schützt nur noch das Passwort.\n'
  ask "IP-Adresse des PCs oder alle" "${client%% *}" "alle|$IPV4(, ?$IPV4)*"
  clients="127.0.0.1,${REPLY// /}"
  [[ "$REPLY" != alle ]] || clients="*"

  printf '\n   Container %s auf %s, Netz %s%s, IP %s\n   Zugriff von %s\n   Proxmox: lesender API-Token für %s\n\n' \
    "$CTID" "$storage" "$bridge" "${vlan:+ (VLAN $vlan)}" "$ip" "$REPLY" "$API_USER"
  yes "Jetzt einrichten?" || die "Abgebrochen. Es wurde nichts verändert."
  trap cleanup EXIT

  run "Template-Liste aktualisieren" pveam update
  template="$(pveam available --section system | awk '$2 ~ /^debian-13-standard/ {print $2}' | sort -V | tail -n1)"
  [[ -n "$template" ]] || die "Kein Debian-13-Template gefunden."
  run "$template laden" pveam download "$tmpl_storage" "$template"

  net="name=eth0,bridge=$bridge,ip=$ip${gw:+,gw=$gw}${vlan:+,tag=$vlan}"
  # nesting: systemd needs it for LoadCredential in an unprivileged container
  run "Container $CTID erstellen" pct create "$CTID" "$tmpl_storage:vztmpl/$template" --hostname proxmox-mcp \
    --unprivileged 1 --features nesting=1 --cores 1 --memory 512 --swap 512 --rootfs "$storage:4" \
    --net0 "$net" --onboot 1 --timezone host --description "proxmox-agent-gateway: MCP-Gateway"
  CREATED=1
  run "Container starten" pct start "$CTID"
  for i in {1..30}; do
    ct getent hosts deb.debian.org </dev/null >/dev/null 2>&1 && break
    [[ "$i" -lt 30 ]] || die "Der Container hat kein Internet. Bitte IP, Router, VLAN und DNS prüfen."
    sleep 2
  done
  ip="$(ct ip -4 -o addr show dev eth0 scope global </dev/null | awk 'NR == 1 {sub("/.*", "", $4); print $4}')"
  [[ "$ip" =~ ^$IPV4$ ]] || die "Die IP des Containers ist nicht lesbar."
  msg_ok "Container läuft mit IP $ip"

  ct mkdir -p /root/proxmox-mcp-src </dev/null
  sources | ct tar -xz --strip-components=1 --no-same-owner -C /root/proxmox-mcp-src \
    || die "Die Programmdateien konnten nicht geladen werden."
  run "Gateway installieren (dauert 1 bis 2 Minuten)" ct bash -c "$SETUP_SH" bash "$ip"

  pveum user list --output-format json | grep -qE "\"userid\" ?: ?\"$API_USER\"" \
    || run "API-Benutzer $API_USER anlegen" pveum user add "$API_USER" --comment "MCP read-only"
  # The number was free, so a token of this name can only be left over from a deleted gateway
  pveum user token remove "$API_USER" "gw$CTID" >/dev/null 2>&1 || true
  secret="$(pveum user token add "$API_USER" "gw$CTID" --privsep 1 --output-format json)" \
    || die "Der API-Token konnte nicht erstellt werden."
  TOKEN="gw$CTID"
  secret="$(grep -oE '[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}' <<<"$secret")" || die "Der API-Token ist nicht lesbar."
  run "Leserechte vergeben" pveum acl modify / --users "$API_USER" --tokens "$API_USER!$TOKEN" --roles PVEAuditor

  put 077 /etc/proxmox-mcp/token <<<"$secret"
  # Custom certificates renew often (ACME), so trust their public CA as well as the current chain
  if [[ "$cert" == */pveproxy-ssl.pem ]]; then
    cat "$cert" /etc/ssl/certs/ca-certificates.crt
  else
    cat /etc/pve/pve-root-ca.pem
  fi | put 022 /etc/proxmox-mcp/pve.pem
  put 027 /etc/proxmox-mcp/env <<EOF
PVE_HOST=$host_ip
PVE_PORT=8006
PVE_SERVER_HOSTNAME=$sni
PVE_TOKEN_ID=$API_USER!$TOKEN
MCP_HOST_IP=$ip
MCP_PORT=$PORT
MCP_ALLOWED_HOSTS=$ip:$PORT,127.0.0.1:$PORT,localhost:$PORT
MCP_ALLOWED_CLIENTS=$clients
MCP_WEB_PORT=8444
MCP_WEB_CLIENTS=lan
EOF
  printf '\n   Soll die KI anfragen dürfen, Container und VMs zu starten, zu stoppen und RAM oder CPU zu ändern?\n   Du bestätigst jede Aktion auf der Website. Der Schlüssel dafür darf nur das und liegt nicht bei der KI.\n'
  if yes "Einrichten?"; then guest_control || msg_warn "Nicht eingerichtet. Später im Gateway: pve-mcp guest-control"; fi
  web="$(ct pve-mcp web-password </dev/null)" || die "Die Website konnte nicht eingerichtet werden: $web"
  run "Dienst starten" ct systemctl enable --now proxmox-mcp.service proxmox-mcp-check.timer
  DONE=1

  for i in {1..10}; do
    ct pve-mcp doctor --json </dev/null >/dev/null 2>&1 && break
    sleep 2
  done
  printf '\n'
  ct pve-mcp doctor </dev/null || die "Der Container $CTID steht, aber die Prüfung oben meldet Fehler. Nach der Korrektur: pct exec $CTID -- pve-mcp doctor"

  if yes "Jetzt Container verbinden? Du kannst mehrere auswählen."; then link_all "$ip"; fi
  if yes "Jetzt KI-Client einrichten (Claude Code, Codex, Pi, Mistral Vibe ...)?"; then
    ct pve-mcp client-config || msg_warn "Übersprungen. Später: pct exec $CTID -- pve-mcp client-config"
  fi

  printf '\n%s\n' "$web"
  cat <<EOF

 ${GN}✓${CL} ${BD}Fertig.${CL} Das Gateway läuft auf ${BL}https://$ip:$PORT/mcp${CL}

   Diese Befehle führst du hier auf dem Host aus:
   pct exec $CTID -- cat /etc/proxmox-mcp/bearer    Passwort für den KI-Client anzeigen, geheim halten
   pct exec $CTID -- pve-mcp client-config          Weiteren KI-Client verbinden
   pct exec $CTID -- pve-mcp add                    Weiteren Container verbinden
   pct exec $CTID -- pve-mcp web-password           Neues Passwort für die Website

EOF
}

main "$@"
