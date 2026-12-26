#!/usr/bin/env bash
# install.sh: Erstellt den Gateway-Container und richtet ihn komplett ein. Als root auf dem Proxmox-Host starten:
#
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)"
#
# Dahinter passt noch:   bash add [NUMMER]   verbindet weitere Container,   bash uninstall   entfernt alles wieder.
#
# Auf dem Host entstehen nur der Container, sein Debian-Template und ein lesender API-Token.
# Aus einem Checkout gestartet (bash install.sh) werden dessen Dateien statt der von GitHub verwendet.
set -euo pipefail
# Every text for people stands here in both languages
[[ "${LC_ALL:-${LANG:-}}" == de* ]] && UI=de || UI=en
L() { if [[ "$UI" == de ]]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
export LC_ALL=C.UTF-8

REPO=CodingEmil/proxmox-agent-gateway
REF="${PVE_MCP_REF:-master}"   # set by newest_release
TARBALL="https://codeload.github.com/$REPO/tar.gz/$REF"
FILES=(server.py watch.py enroll-ct.sh ct-ops-broker pve-mcp proxmox-mcp-filter proxmox-mcp.service proxmox-mcp-check.service proxmox-mcp-check.timer proxmox-mcp-check.path
  web.py guests.py connect.py web/index.html web/app.js web/style.css web/icon.svg web/inter.woff2 proxmox-mcp-web.service)
API_USER=ai-agent@pve
CONTROL_USER=ai-control@pve
CONTROL_ROLE=AIGuestControl
LOGS_ROLE=AIHostLogs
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
die()      { printf ' %s✗ %s:%s %s\n' "$RD$BD" "$(L FEHLER ERROR)" "$CL" "$1" >&2; exit 1; }

# run TEXT CMD...: shows one line per step and the command output only if it fails
run() {
  local text="$1" log; shift
  printf ' %s→%s %s ...\n' "$BL" "$CL" "$text"
  log="$("$@" 2>&1 </dev/null)" || { printf '%s\n' "$log" >&2; die "$(L "$text ist fehlgeschlagen." "$text failed.")"; }
}

TITLE="Proxmox MCP"
has_tui() { command -v whiptail >/dev/null 2>&1 && [[ -t 1 ]]; }

# ask TEXT DEFAULT REGEX: repeats until the answer matches, result in $REPLY
ask() {
  local text="$1" def="${2:-}" re="$3" err=""
  if has_tui; then
    while :; do
      REPLY="$(whiptail --title "$TITLE" --backtitle "$TITLE" \
        --inputbox "${err:+$err\n\n}$text" 12 68 "$def" 3>&1 1>&2 2>&3)" \
        || die "$(L "Abgebrochen." "Cancelled.")"
      REPLY="${REPLY#"${REPLY%%[![:space:]]*}"}"
      REPLY="${REPLY%"${REPLY##*[![:space:]]}"}"
      REPLY="${REPLY:-$def}"
      [[ "$REPLY" =~ ^($re)$ ]] && return
      def="$REPLY"
      err="$(L "Ungültige Eingabe. Bitte prüfen." "Invalid input. Please check.")"
    done
  fi
  while :; do
    read -rp " ${YW}?${CL} $text${def:+ [$def]}: " || die "$(L "Abgebrochen." "Cancelled.")"
    REPLY="${REPLY:-$def}"
    [[ "$REPLY" =~ ^($re)$ ]] && return
    msg_warn "$(L "Ungültige Eingabe." "Invalid input.")"
  done
}

# menu TEXT TAG LABEL [TAG LABEL ...]: whiptail menu with terminal fallback, result in $REPLY
menu() {
  local text="$1" items=() keys=() k v h; shift
  while [[ $# -ge 2 ]]; do
    k="$1"; v="$2"; shift 2
    items+=("$k" "$v")
    keys+=("$k")
  done
  REPLY="${keys[0]:-}"
  [[ ${#keys[@]} -gt 1 ]] || return 0
  if has_tui; then
    h=$(( ${#keys[@]} + 8 + ${#text} / 60 ))   # long texts need more lines
    (( h > 20 )) && h=20
    REPLY="$(whiptail --title "$TITLE" --backtitle "$TITLE" \
      --menu "$text" "$h" 68 "${#keys[@]}" "${items[@]}" 3>&1 1>&2 2>&3)" \
      || die "$(L "Abgebrochen." "Cancelled.")"
    return 0
  fi
  choose "$text" "${keys[@]}"
}

# choose TEXT OPTION...: asks only if there is more than one option, result in $REPLY
choose() {
  local text="$1" opts items=() o h; shift
  REPLY="${1:-}"
  [[ $# -gt 1 ]] || return 0
  if has_tui; then
    for o in "$@"; do items+=("$o" ""); done
    h=$(( $# + 8 ))
    (( h > 20 )) && h=20
    REPLY="$(whiptail --title "$TITLE" --backtitle "$TITLE" --noitem \
      --menu "$text" "$h" 68 "$#" "${items[@]}" 3>&1 1>&2 2>&3)" \
      || die "$(L "Abgebrochen." "Cancelled.")"
    return 0
  fi
  opts="$*"
  while :; do
    ask "$text (${opts// /, })" "$1" '[^ ]+'
    [[ " $opts " != *" $REPLY "* ]] || return 0
    msg_warn "$(L "Bitte einen der Namen eingeben." "Please enter one of the names.")"
  done
}

yes() {
  if has_tui; then
    whiptail --title "$TITLE" --backtitle "$TITLE" \
      --yes-button "$(L "Ja" "Yes")" --no-button "$(L "Nein" "No")" \
      --yesno "$1" 14 70 3>&1 1>&2 2>&3
    return $?
  fi
  read -rp " ${YW}?${CL} $1 [$(L J Y)/n] " && [[ "$REPLY" =~ ^([jJyY].*)?$ ]]
}

# ask_password TEXT: optional root password (empty = skip), confirmed once, result in $REPLY
ask_password() {
  local text="$1" pw1 pw2 err=""
  while :; do
    if has_tui; then
      pw1="$(whiptail --title "$TITLE" --backtitle "$TITLE" \
        --passwordbox "${err:+$err\n\n}$text" 12 68 3>&1 1>&2 2>&3)" \
        || die "$(L "Abgebrochen." "Cancelled.")"
    else
      read -rsp " ${YW}?${CL} $text: " pw1 || die "$(L "Abgebrochen." "Cancelled.")"
      printf '\n'
    fi
    if [[ -z "$pw1" ]]; then REPLY=""; return 0; fi
    if has_tui; then
      pw2="$(whiptail --title "$TITLE" --backtitle "$TITLE" \
        --passwordbox "$(L "Passwort noch einmal eingeben:" "Enter the password again:")" 11 68 3>&1 1>&2 2>&3)" \
        || die "$(L "Abgebrochen." "Cancelled.")"
    else
      read -rsp " ${YW}?${CL} $(L "Passwort noch einmal eingeben" "Enter the password again"): " pw2 || die "$(L "Abgebrochen." "Cancelled.")"
      printf '\n'
    fi
    if [[ "$pw1" == "$pw2" ]]; then REPLY="$pw1"; return 0; fi
    err="$(L "Die Passwörter stimmen nicht überein." "Passwords do not match.")"
    has_tui || msg_warn "$err"
  done
}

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
install -m 0644 server.py watch.py web.py guests.py connect.py /opt/proxmox-mcp/
install -m 0644 web/index.html web/app.js web/style.css web/icon.svg web/inter.woff2 /opt/proxmox-mcp/web/
install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/
install -m 0755 pve-mcp proxmox-mcp-filter /usr/local/sbin/
ln -sf /usr/local/sbin/pve-mcp /usr/bin/pve-mcp   # `pct enter` has no /usr/local/sbin in PATH
install -m 0644 proxmox-mcp.service proxmox-mcp-web.service proxmox-mcp-check.service proxmox-mcp-check.timer proxmox-mcp-check.path /etc/systemd/system/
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
  printf ' %s→%s %s ...\n' "$BL" "$CL" "$(L "Schlüssel in Container $1 eintragen" "Add a key to container $1")"
  out="$(pct exec "$1" -- sh -c "$TARGET_SH" sh \
    "from=\"$2\",no-pty,no-agent-forwarding,no-port-forwarding,no-X11-forwarding $pub" "$(($(date +%s) + 900))" </dev/null)" || return 1
  fp="$(grep -oE 'SHA256:[A-Za-z0-9+/]{43}' <<<"$out" | head -n1)" || return 1
  ct pve-mcp add "$1" --host-fingerprint "$fp"
}

# link_all GATEWAY_IP: pick containers, then connect them one after another
link_all() {
  local rows picked id good="" bad=""
  rows="$(linkable)"
  [[ -n "$rows" ]] || { msg_warn "$(L "Kein passender laufender Container auf diesem Host gefunden." "Found no suitable running container on this host.")"; return 0; }
  # shellcheck disable=SC2086  # three words per row
  picked="$(whiptail --title "$(L "Container verbinden" "Connect containers")" --separate-output --checklist \
    "$(L "Welche Container soll die KI betreten dürfen?\nLeertaste wählt aus, Enter bestätigt. Die Rechte legst du danach einzeln fest.\n\nFehlt ein SSH-Server, wird er installiert. Nur laufende, unprivilegierte Debian- und Ubuntu-Container." "Which containers may the AI enter?\nSpace selects, Enter confirms. You set the rights for each one afterwards.\n\nA missing SSH server is installed. Only running, unprivileged Debian and Ubuntu containers.")" \
    24 76 12 $rows 3>&1 1>&2 2>&3)" || return 0
  for id in $picked; do
    printf '\n%s── Container %s %s%s\n' "$BL$BD" "$id" "${RULE:0:40}" "$CL"
    if link "$id" "$1"; then good+=" $id"; else bad+=" $id"; msg_warn "$(L "Container $id wurde nicht verbunden." "Container $id was not connected.")"; fi
    drop_key
  done
  printf '\n'
  [[ -z "$good" ]] || msg_ok "$(L "Verbunden:$good" "Connected:$good")"
  [[ -z "$bad" ]] || msg_warn "$(L "Nicht verbunden:$bad. Später erneut versuchen: pct exec $CTID -- pve-mcp add" "Not connected:$bad. Try again later: pct exec $CTID -- pve-mcp add")"
}

# guest_control: token that can only start, stop and resize guests. Only the website of the gateway can read it.
# Called in a condition, where set -e is off, so every step checks itself.
guest_control() {
  local secret
  pveum role add "$CONTROL_ROLE" --privs "VM.Audit VM.PowerMgmt VM.Config.Memory VM.Config.CPU VM.Snapshot" >/dev/null 2>&1 \
    || pveum role modify "$CONTROL_ROLE" --privs "VM.Audit VM.PowerMgmt VM.Config.Memory VM.Config.CPU VM.Snapshot" || return 1
  pveum user add "$CONTROL_USER" --comment "Website des MCP-Gateways" >/dev/null 2>&1 || true   # may exist already
  pveum user token remove "$CONTROL_USER" "gw$CTID" >/dev/null 2>&1 || true
  secret="$(pveum user token add "$CONTROL_USER" "gw$CTID" --privsep 1 --output-format json)" || return 1
  secret="$(grep -oE '[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}' <<<"$secret")" || return 1
  pveum acl modify /vms --users "$CONTROL_USER" --tokens "$CONTROL_USER!gw$CTID" --roles "$CONTROL_ROLE" || return 1
  put 077 /etc/proxmox-mcp/guest_token <<<"$CONTROL_USER!gw$CTID=$secret" || return 1
  msg_ok "$(L "Start, Stopp, RAM, CPU und Snapshots eingerichtet" "Start, stop, memory, CPU and snapshots are set up")"
}

# In Proxmox a role on /nodes replaces the read rights from /, so it has to bring Sys.Audit along
host_logs() {
  pveum role add "$LOGS_ROLE" --privs "Sys.Audit Sys.Syslog" >/dev/null 2>&1 \
    || pveum role modify "$LOGS_ROLE" --privs "Sys.Audit Sys.Syslog" || return 1
  pveum acl modify /nodes --users "$API_USER" --tokens "$API_USER!$TOKEN" --roles "$LOGS_ROLE" || return 1
  msg_ok "$(L "Leserecht für das Host-Journal eingerichtet" "Read access to the host journal is set up")"
}

CTID="" TOKEN="" CREATED=0 DONE=0
cleanup() {
  drop_key
  [[ "$DONE" -eq 0 ]] || return 0
  [[ -z "$TOKEN" ]] || pveum user token remove "$API_USER" "$TOKEN" >/dev/null 2>&1 || true
  [[ -z "$TOKEN" ]] || pveum user token remove "$CONTROL_USER" "$TOKEN" >/dev/null 2>&1 || true
  [[ "$CREATED" -eq 1 ]] || return 0
  if yes "$(L "Den unfertigen Container $CTID wieder löschen?" "Delete the unfinished container $CTID again?")"; then
    pct stop "$CTID" >/dev/null 2>&1 || true
    pct destroy "$CTID"
  fi
}

# newest_release ARGS...: goes on with the installer of the newest release. As long as there is none, with this one.
newest_release() {
  local tag script
  [[ -z "${PVE_MCP_REF:-}" && ! -f "${BASH_SOURCE[0]:-}" ]] || return 0
  tag="$(curl -fsSL -m 15 "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null | grep -oE '"tag_name": *"[^"]+"' | cut -d'"' -f4)" || return 0
  [[ "$tag" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$ ]] || return 0
  script="$(curl -fsSL -m 30 "https://raw.githubusercontent.com/$REPO/$tag/install.sh")" || return 0
  PVE_MCP_REF="$tag" exec bash -c "$script" bash "$@"
}

# find_gateway: asks for the gateway container of this host and checks that it really is one, result in $CTID
find_gateway() {
  local id="$1" found
  found="$(grep -lsE '^#.*proxmox-agent-gateway' "/etc/pve/nodes/$(hostname)"/lxc/*.conf | grep -oE '[0-9]+\.conf$' | cut -d. -f1)" || true
  if [[ -z "$id" && "$found" =~ ^[0-9]+$ ]]; then
    CTID="$found"
  else
    ask "$(L "Nummer des Gateway-Containers" "Number of the gateway container")" "${id:-${found%%$'\n'*}}" '[1-9][0-9]{2,8}'
    CTID="$REPLY"
  fi
  # Never touch some other container because of a typing error
  pct config "$CTID" 2>/dev/null | grep -E '^description:.*proxmox-agent-gateway' >/dev/null \
    || die "$(L "Container $CTID ist kein Gateway aus diesem Installer." "Container $CTID is not a gateway from this installer.")"
}

# add [NUMBER...]: connects containers to an existing gateway, without pasting keys
add() {
  local ip id bad=0
  trap drop_key EXIT
  DONE=1
  find_gateway ""
  [[ "$(pct status "$CTID")" == *running* ]] || die "$(L "Das Gateway $CTID läuft nicht. Starten mit: pct start $CTID" "The gateway $CTID is not running. Start it with: pct start $CTID")"
  ip="$(ct sed -n 's/^MCP_HOST_IP=//p' /etc/proxmox-mcp/env </dev/null)"
  [[ "$ip" =~ ^$IPV4$ ]] || die "$(L "Die IP des Gateways ist nicht lesbar." "Cannot read the IP of the gateway.")"
  if [[ $# -eq 0 ]]; then link_all "$ip"; return; fi
  for id in "$@"; do
    [[ "$id" =~ ^[1-9][0-9]{2,8}$ && "$id" != "$CTID" ]] || die "$(L "Ungültige Nummer: $id" "Invalid number: $id")"
    pct status "$id" >/dev/null 2>&1 || die "$(L "Container $id gibt es auf diesem Host nicht." "There is no container $id on this host.")"
    grep -q '^unprivileged: 1' <<<"$(pct config "$id")" || die "$(L "Container $id ist privilegiert. Die KI bekommt nur in unprivilegierte Container Zugang." "Container $id is privileged. The AI only gets access to unprivileged containers.")"
    [[ "$(pct status "$id")" == *running* ]] || die "$(L "Container $id läuft nicht. Starten mit: pct start $id" "Container $id is not running. Start it with: pct start $id")"
    link "$id" "$ip" || { bad=1; msg_warn "$(L "Container $id wurde nicht verbunden." "Container $id was not connected.")"; }
    drop_key
  done
  return "$bad"
}

# free_ip NETWORK ROUTER: an address at the end of the network that does not answer. Only a proposal.
free_ip() {
  local base="${1%.*}" i
  for i in 250 249 248 247 246 245 244 243 242 241 240; do
    [[ "$base.$i" != "$2" ]] || continue
    ping -c1 -W1 "$base.$i" >/dev/null 2>&1 || { printf '%s' "$base.$i"; return 0; }
  done
}

# uninstall [NUMBER]: disconnects all containers and removes the gateway, its users and its role from this host
uninstall() {
  local user left role
  find_gateway "${1:-}"
  yes "$(L "Gateway $CTID wirklich löschen? Die KI verliert jeden Zugang." "Really delete gateway $CTID? The AI loses all access.")" \
    || die "$(L "Abgebrochen. Es wurde nichts verändert." "Cancelled. Nothing was changed.")"
  if [[ "$(pct status "$CTID")" == *running* ]]; then
    ct pve-mcp remove --all --yes </dev/null || {
      msg_warn "$(L "In den oben genannten Containern bleiben die Benutzer ai-ops und ai-broker zurück. Ohne das Gateway kann sie niemand mehr benutzen." "The users ai-ops and ai-broker stay in the containers named above. Without the gateway nobody can use them.")"
      yes "$(L "Trotzdem weitermachen?" "Continue anyway?")" || die "$(L "Abgebrochen. Das Gateway läuft noch." "Cancelled. The gateway is still running.")"
    }
    run "$(L "Gateway anhalten" "Stop the gateway")" pct stop "$CTID"
  fi
  run "$(L "Gateway löschen" "Delete the gateway")" pct destroy "$CTID" --purge
  for user in "$API_USER" "$CONTROL_USER"; do
    pveum user token remove "$user" "gw$CTID" >/dev/null 2>&1 || continue
    left="$(pveum user token list "$user" --output-format json)" || continue
    # Another gateway may use the same user
    if [[ "$left" == "[]" ]]; then
      pveum user delete "$user"
      if [[ "$user" == "$CONTROL_USER" ]]; then
        pveum role delete "$CONTROL_ROLE"
        for role in AIGuestBackup AIGuestDisk AIGuestAgent AIGuestOptions AIGuestCreate; do pveum role delete "$role" >/dev/null 2>&1 || true; done
      fi
      [[ "$user" != "$API_USER" ]] || pveum role delete "$LOGS_ROLE" >/dev/null 2>&1 || true
    fi
  done
  msg_ok "$(L "Das Gateway ist weg. Auf deinem PC bleibt nur der Eintrag proxmox in deinem KI-Programm." "The gateway is gone. On your computer only the entry proxmox in your AI program is left.")"
}

# Wrapped in main() so that an incomplete download never runs half a script
main() {
  local doctor_ok=1 host_ip cert sni mode storage tmpl_storage arch template bridge vlan="" ip="dhcp" gw="" root_pw="" net secret i web summary

  printf '\n%s╭%s╮%s\n   %sProxmox MCP%s  •  %s\n%s╰%s╯%s\n\n' \
    "$BL" "$RULE" "$CL" "$BD" "$CL" "$(L "Gateway einrichten" "Set up the gateway")" "$BL" "$RULE" "$CL"
  [[ "$(id -u)" -eq 0 ]] || die "$(L "Bitte als root starten." "Please run this as root.")"
  command -v pct >/dev/null && command -v pveum >/dev/null || die "$(L "Dieses Skript gehört auf den Proxmox-Host." "This script belongs on the Proxmox host.")"
  [[ -t 0 ]] || die "$(L "Das Skript stellt Fragen. Bitte genau mit dem Befehl aus der README starten, nicht mit curl | bash." "This script asks questions. Please start it exactly with the command from the README, not with curl | bash.")"
  if [[ "$UI" == de ]]; then
    menu "Sprache / Language" "de" "Deutsch" "en" "English"
  else
    menu "Sprache / Language" "en" "English" "de" "Deutsch"
  fi
  UI="$REPLY"
  if [[ "${1:-}" == uninstall ]]; then uninstall "${2:-}"; return; fi
  if [[ "${1:-}" == add ]]; then shift; add "$@"; return; fi

  host_ip="$(ip -4 route get 1.1.1.1 2>/dev/null | grep -oE 'src [0-9.]+' | cut -d' ' -f2)" || true
  [[ -n "$host_ip" ]] || host_ip="$(getent ahostsv4 "$(hostname)" | awk '$1 !~ /^127\./ {print $1; exit}')" \
    || die "$(L "Die IP des Proxmox-Hosts ist nicht lesbar." "Cannot find the IP of the Proxmox host.")"
  # pveproxy serves the custom certificate if there is one
  cert=/etc/pve/local/pveproxy-ssl.pem
  [[ -f "$cert" ]] || cert=/etc/pve/local/pve-ssl.pem
  sni="$(openssl x509 -in "$cert" -noout -ext subjectAltName | grep -oE 'DNS:[^, ]+' | cut -d: -f2 | grep -vx localhost | head -n1)" \
    || die "$(L "Kein Hostname im Zertifikat $cert gefunden." "Found no host name in the certificate $cert.")"
  sni="${sni/#\*/pve}"   # any name matches a wildcard certificate

  menu "$(L "Wie möchtest du das Gateway einrichten?" "How would you like to set up the gateway?")" \
    "default" "$(L "Standard (fragt nur nach Speicher und IP)" "Default (asks only for storage and IP)")" \
    "advanced" "$(L "Erweitert (auch Container-ID, Bridge und VLAN)" "Advanced (also container ID, bridge and VLAN)")"
  mode="$REPLY"

  CTID="$(pvesh get /cluster/nextid | tr -d '"')"
  if [[ "$mode" == advanced ]]; then
    ask "$(L "Nummer des neuen Containers" "Number of the new container")" "$CTID" '[1-9][0-9]{2,5}'
    CTID="$REPLY"
    pvesh get /cluster/nextid --vmid "$CTID" >/dev/null 2>&1 || die "$(L "Die Nummer $CTID ist schon vergeben." "The number $CTID is already taken.")"
  fi

  # shellcheck disable=SC2046  # storage and bridge names contain no spaces
  choose "$(L "Speicher für den Container" "Storage for the container")" $(storages rootdir)
  storage="${REPLY:?$(L "Kein Speicher für Container gefunden" "Found no storage for containers")}"
  # shellcheck disable=SC2046
  choose "$(L "Speicher für das Debian-Template" "Storage for the Debian template")" $(storages vztmpl)
  tmpl_storage="${REPLY:?$(L "Kein Speicher für Templates gefunden" "Found no storage for templates")}"
  if [[ "$mode" == advanced ]]; then
    # shellcheck disable=SC2046
    choose "$(L "Netzwerk-Bridge" "Network bridge")" $(pvesh get "/nodes/$(hostname)/network" --type any_bridge --output-format json \
      | grep -oE '"iface" ?: ?"[^"]+"' | cut -d'"' -f4 | sort)
    bridge="${REPLY:?$(L "Keine Netzwerk-Bridge gefunden" "Found no network bridge")}"
    ask "$(L "VLAN-Tag (leer lassen für keins)" "VLAN tag (leave empty for none)")" "" '([1-9][0-9]{0,3})?'
    vlan="$REPLY"
  else
    # The bridge that the host itself uses for the way out, otherwise the first one
    bridge="$(pvesh get "/nodes/$(hostname)/network" --type any_bridge --output-format json \
      | grep -oE '"iface" ?: ?"[^"]+"' | cut -d'"' -f4 | sort)"
    net="$(ip -4 route show default | awk 'NR == 1 {for (i = 1; i < NF; i++) if ($i == "dev") print $(i + 1)}')"
    if grep -qxF -- "${net:-none}" <<<"$bridge"; then bridge="$net"; else bridge="${bridge%%$'\n'*}"; fi
    [[ -n "$bridge" ]] || die "$(L "Keine Netzwerk-Bridge gefunden" "Found no network bridge")"
  fi
  menu "$(L "IP-Adresse des Gateways. Zertifikat und Schlüssel hängen an ihr, sie sollte sich nie ändern." "IP address of the gateway. Its certificate and keys depend on it, so it should never change.")" \
    "static" "$(L "Feste IP-Adresse (empfohlen)" "Static IP address (recommended)")" \
    "dhcp" "$(L "Per DHCP, ich reserviere sie im Router" "Via DHCP, I reserve it in my router")"
  if [[ "$REPLY" == static ]]; then
    # Only without a VLAN the network of the host says something about the one of the gateway
    [[ -n "$vlan" ]] || gw="$(ip -4 route show default dev "$bridge" 2>/dev/null | awk 'NR == 1 {print $3}')"
    ask "$(L "Freie IP-Adresse außerhalb des DHCP-Bereichs deines Routers (z. B. 192.168.1.50 oder 192.168.1.50/24)" "Free IP address outside the DHCP range of your router (e.g. 192.168.1.50 or 192.168.1.50/24)")" "${gw:+$(free_ip "$gw" "$gw")}" "$IPV4(/([89]|[12][0-9]|3[0-2]))?"
    ip="$REPLY"
    [[ "$ip" == */* ]] || ip="$ip/24"
    ! ping -c1 -W1 "${ip%/*}" >/dev/null 2>&1 || die "$(L "Die Adresse ${ip%/*} wird schon benutzt." "The address ${ip%/*} is already in use.")"
    [[ -n "$gw" ]] || gw="${ip%.*}.1"
    ask "$(L "Router (Standard-Gateway)" "Router (default gateway)")" "$gw" "$IPV4"
    gw="$REPLY"
  else
    msg_warn "$(L "Reserviere die IP danach im Router. Zertifikat und Schlüssel gelten nur für diese Adresse." "Reserve this IP in your router afterwards. Certificate and keys are only valid for this address.")"
  fi
  ask_password "$(L "Root-Passwort für die Container-Konsole (optional, leer = keins)" "Root password for the container console (optional, empty = none)")"
  root_pw="$REPLY"
  # shellcheck disable=SC2059  # both formats take the same values
  summary="$(printf "$(L 'Container %s auf %s\nNetz: %s%s, IP: %s%s\nProxmox-Host: %s (lesender API-Token für %s)\nZugriff: nur aus deinem Heimnetz\n\nJetzt einrichten?' \
    'Container %s on %s\nNetwork: %s%s, IP: %s%s\nProxmox host: %s (read-only API token for %s)\nAccess: home network only\n\nSet it up now?')" \
    "$CTID" "$storage" "$bridge" "${vlan:+ (VLAN $vlan)}" "$ip" "${gw:+, GW $gw}" "$host_ip" "$API_USER")"
  yes "$summary" || die "$(L "Abgebrochen. Es wurde nichts verändert." "Cancelled. Nothing was changed.")"
  trap cleanup EXIT

  run "$(L "Template-Liste aktualisieren" "Update the template list")" pveam update
  arch="$(dpkg --print-architecture)"
  template="$(pveam available --section system | awk -v a="_${arch}[.]" '$2 ~ /^debian-13-standard/ && $2 ~ a {print $2}' | sort -V | tail -n1)"
  [[ -n "$template" ]] || die "$(L "Kein Debian-13-Template ($arch) gefunden." "Found no Debian 13 template ($arch).")"
  run "$(L "$template laden" "Download $template")" pveam download "$tmpl_storage" "$template"

  net="name=eth0,bridge=$bridge,ip=$ip${gw:+,gw=$gw}${vlan:+,tag=$vlan}"
  # nesting: systemd needs it for LoadCredential in an unprivileged container
  run "$(L "Container $CTID erstellen" "Create container $CTID")" pct create "$CTID" "$tmpl_storage:vztmpl/$template" --hostname proxmox-mcp \
    --unprivileged 1 --features nesting=1 --cores 1 --memory 512 --swap 512 --rootfs "$storage:4" \
    --net0 "$net" --onboot 1 --timezone host --description "proxmox-agent-gateway: MCP-Gateway"
  CREATED=1
  run "$(L "Container starten" "Start the container")" pct start "$CTID"
  for i in {1..30}; do
    ct getent hosts deb.debian.org </dev/null >/dev/null 2>&1 && break
    [[ "$i" -lt 30 ]] || die "$(L "Der Container hat kein Internet. Bitte IP, Router, VLAN und DNS prüfen." "The container has no internet. Please check IP, router, VLAN and DNS.")"
    sleep 2
  done
  ip="$(ct ip -4 -o addr show dev eth0 scope global </dev/null | awk 'NR == 1 {sub("/.*", "", $4); print $4}')"
  [[ "$ip" =~ ^$IPV4$ ]] || die "$(L "Die IP des Containers ist nicht lesbar." "Cannot read the IP of the container.")"
  msg_ok "$(L "Container läuft mit IP $ip" "The container runs with IP $ip")"

  ct mkdir -p /root/proxmox-mcp-src </dev/null
  if [[ -n "$root_pw" ]]; then
    ct chpasswd <<<"root:$root_pw" || die "$(L "Das Root-Passwort konnte nicht gesetzt werden." "Could not set the root password.")"
    root_pw=""
  fi
  sources | ct tar -xz --strip-components=1 --no-same-owner -C /root/proxmox-mcp-src \
    || die "$(L "Die Programmdateien konnten nicht geladen werden." "Cannot download the program files.")"
  run "$(L "Gateway installieren (dauert 1 bis 2 Minuten)" "Install the gateway (takes 1 to 2 minutes)")" ct bash -c "$SETUP_SH" bash "$ip"

  pveum user list --output-format json | grep -qE "\"userid\" ?: ?\"$API_USER\"" \
    || run "$(L "API-Benutzer $API_USER anlegen" "Create API user $API_USER")" pveum user add "$API_USER" --comment "MCP read-only"
  # The number was free, so a token of this name can only be left over from a deleted gateway
  pveum user token remove "$API_USER" "gw$CTID" >/dev/null 2>&1 || true
  secret="$(pveum user token add "$API_USER" "gw$CTID" --privsep 1 --output-format json)" \
    || die "$(L "Der API-Token konnte nicht erstellt werden." "Cannot create the API token.")"
  TOKEN="gw$CTID"
  secret="$(grep -oE '[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}' <<<"$secret")" || die "$(L "Der API-Token ist nicht lesbar." "Cannot read the API token.")"
  run "$(L "Leserechte vergeben" "Give read rights")" pveum acl modify / --users "$API_USER" --tokens "$API_USER!$TOKEN" --roles PVEAuditor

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
MCP_GATEWAY_VMID=$CTID
MCP_PORT=$PORT
MCP_ALLOWED_HOSTS=$ip:$PORT,127.0.0.1:$PORT,localhost:$PORT
MCP_ALLOWED_CLIENTS=lan
MCP_WEB_PORT=8444
MCP_WEB_CLIENTS=lan
MCP_LANG=$UI
EOF
  if yes "$(L 'Soll die KI anfragen dürfen, Container und VMs zu starten, zu stoppen und RAM oder CPU zu ändern?

Du bestätigst jede Aktion auf der Website. Vor Updates macht sie damit auch Snapshots.
Der Schlüssel dafür darf nur das und liegt nicht bei der KI.

Einrichten?' \
'May the AI ask to start and stop containers and VMs and to change memory or CPU?

You confirm every action on the website. It also uses this to make snapshots before updates.
The key for this can do nothing else, and the AI does not have it.

Set it up?')"; then guest_control || msg_warn "$(L "Nicht eingerichtet. Später im Gateway: pve-mcp guest-control" "Not set up. Later in the gateway: pve-mcp guest-control")"; fi
  if yes "$(L 'Soll die KI auch das Host-Journal von Proxmox lesen dürfen?

Nur lesend (z. B. für Proxmox-Dienste, Kernel, ZFS und Backups). Geheimnisse werden automatisch geschwärzt.

Aktivieren?' \
'May the AI also read the Proxmox host journal?

Read-only (e.g. for Proxmox services, kernel, ZFS and backups). Secrets are redacted automatically.

Enable?')"; then host_logs || msg_warn "$(L "Nicht eingerichtet. Später im Gateway: pve-mcp host-logs" "Not set up. Later in the gateway: pve-mcp host-logs")"; fi
  web="$(ct pve-mcp web-password </dev/null)" || die "$(L "Die Website konnte nicht eingerichtet werden: $web" "Cannot set up the website: $web")"
  run "$(L "Dienst starten" "Start the service")" ct systemctl enable --now proxmox-mcp.service proxmox-mcp-check.timer proxmox-mcp-check.path
  DONE=1

  printf ' %s→%s %s ...' "$BL" "$CL" "$(L "Warte auf Dienste" "Waiting for services")"
  for i in {1..10}; do
    ct systemctl is-active --quiet proxmox-mcp.service proxmox-mcp-web.service </dev/null \
      && ct ss -tln </dev/null 2>/dev/null | grep -q ":$PORT " && break
    printf '.'
    sleep 1
  done
  printf '\n\n'
  ct pve-mcp doctor </dev/null || doctor_ok=0
  ct pve-mcp upgrade --check </dev/null >/dev/null 2>&1 || true   # remembers which version this is

  if [[ "$doctor_ok" -eq 0 ]]; then
    # Never stop here without the password: it is shown only this once
    printf '\n%s\n' "$web"
    die "$(L "Der Container $CTID steht, aber die Prüfung oben meldet Fehler. Die Adresse und das Passwort der Website gelten trotzdem.
   Nach der Korrektur prüfen:   pct exec $CTID -- pve-mcp doctor
   Danach Container verbinden:  denselben Befehl wie eben starten, mit   bash add   am Ende" "Container $CTID is there, but the check above reports errors. The address and password of the website are valid all the same.
   Check after fixing them:  pct exec $CTID -- pve-mcp doctor
   Then connect containers:  start the same command as before, with   bash add   at the end")"
  fi

  if yes "$(L "Jetzt Container verbinden? Du kannst mehrere auswählen." "Connect containers now? You can select several.")"; then link_all "$ip"; fi

  printf '\n%s\n' "$web"
  cat <<EOF

 ${GN}✓${CL} ${BD}$(L "Fertig." "Done.")${CL} $(L "Das Gateway läuft auf" "The gateway runs at") ${BL}https://$ip:$PORT/mcp${CL}

   ${BD}$(L "Nächster Schritt: Öffne die Website oben und klick auf: KI verbinden" "Next step: open the website above and click: Connect AI")${CL}

   $(L "Diese Befehle führst du hier auf dem Host aus:" "Run these commands here on the host:")
   bash -c "\$(curl -fsSL https://raw.githubusercontent.com/$REPO/master/install.sh)" bash add
                                                   $(L "Weitere Container verbinden" "Connect more containers")
   pct exec $CTID -- pve-mcp host-logs              $(L "Proxmox-Host-Journal ein-/ausschalten" "Turn Proxmox host journal on or off")
   pct exec $CTID -- pve-mcp web-password           $(L "Neues Passwort für die Website" "New password for the website")

EOF
}

newest_release "$@"
main "$@"
