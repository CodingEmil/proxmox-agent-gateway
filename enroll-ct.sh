#!/usr/bin/env bash
set -euo pipefail

# enroll-ct.sh: Run ONCE as root INSIDE a target Debian/Ubuntu LXC to enroll it
# for safe AI access from the MCP gateway (0 files needed on the Proxmox host!).
#
# Examples:
#   ./enroll-ct.sh --mcp-ip 192.0.2.157 --pubkey "ssh-ed25519 AAAA..." --protect /opt/protected-data
#   ./enroll-ct.sh --mcp-ip 192.0.2.157 --pubkey "ssh-ed25519 AAAA..." --protect /mnt/photos --ops --broker-pubkey "ssh-ed25519 BBBB..." --compose app=/opt/app
#   ./enroll-ct.sh --uninstall [--remove-enroll-key]
# Normally driven by `pve-mcp add|remove` on the MCP gateway (pushed via a 15-min throwaway root key).

# Every text for people stands here in both languages, --lang picks one
UI=en
L() { if [[ "$UI" == de ]]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

MCP_IP=""
AI_PUBKEY=""
BROKER_PUBKEY=""
ENABLE_OPS=0
DENY_LOGS=0
ALLOW_JOURNAL=0
NO_SHELL=0
APP_UPDATE=0
SKIP_MISSING=0
UNINSTALL=0
REMOVE_ENROLL_KEY=0
PROTECT_PATHS=()
UNPROTECT_PATHS=()
COMPOSE_ENTRIES=()
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---- UI helpers (Proxmox-Community-Scripts style); ANSI only on a TTY without NO_COLOR ----
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  BL=$'\033[36m' GN=$'\033[32m' RD=$'\033[31m' YW=$'\033[33m' BD=$'\033[1m' DM=$'\033[2m' CL=$'\033[0m'
else
  BL="" GN="" RD="" YW="" BD="" DM="" CL=""
fi
RULE="──────────────────────────────────────────────────────────"
banner() { printf '\n%s╭%s╮%s\n   %sProxmox MCP%s  •  %s\n%s╰%s╯%s\n\n' \
  "$BL" "$RULE" "$CL" "$BD" "$CL" "$1" "$BL" "$RULE" "$CL"; }
msg_info()  { printf ' %s→%s %s\n' "$BL" "$CL" "$1"; }
msg_ok()    { printf ' %s✓%s %s\n' "$GN" "$CL" "$1"; }
msg_warn()  { printf ' %s! %s%s\n' "$YW" "$1" "$CL"; }
msg_error() { printf ' %s✗ %s:%s %s\n' "$RD$BD" "$(L FEHLER ERROR)" "$CL" "$1" >&2; }
die() { msg_error "$1"; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --mcp-ip) MCP_IP="$2"; shift 2 ;;
    --pubkey) AI_PUBKEY="$2"; shift 2 ;;
    --broker-pubkey) BROKER_PUBKEY="$2"; shift 2 ;;
    --protect) PROTECT_PATHS+=("$2"); shift 2 ;;
    --unprotect) UNPROTECT_PATHS+=("$2"); shift 2 ;;
    --compose) COMPOSE_ENTRIES+=("$2"); shift 2 ;;
    --ops) ENABLE_OPS=1; shift ;;
    --deny-logs) DENY_LOGS=1; shift ;;
    --allow-journal) ALLOW_JOURNAL=1; shift ;;
    --lang) UI="$2"; shift 2 ;;
    --no-shell) NO_SHELL=1; shift ;;
    --app-update) APP_UPDATE=1; shift ;;
    --skip-missing) SKIP_MISSING=1; shift ;;  # upgrade: a folder that is gone must not stop it
    --uninstall) UNINSTALL=1; shift ;;
    --remove-enroll-key) REMOVE_ENROLL_KEY=1; shift ;;
    *) die "$(L "Unbekanntes Argument: $1" "Unknown argument: $1")" ;;
  esac
done

[[ "$DENY_LOGS" -eq 1 ]] && ALLOW_JOURNAL=0
if [[ "$NO_SHELL" -eq 1 && "$ENABLE_OPS" -eq 0 ]]; then
  die "$(L "--no-shell ohne --ops ergibt einen Zugang ohne jede Funktion." "--no-shell without --ops would be an access that can do nothing.")"
fi

if [[ $EUID -ne 0 ]]; then
  die "$(L "enroll-ct.sh muss als root im Ziel-LXC laufen." "enroll-ct.sh must run as root in the target LXC.")"
fi
remove_enroll_key() {
  # Drop only the throwaway pve-mcp bootstrap key; all other root keys stay untouched.
  if [[ -f /root/.ssh/authorized_keys ]] && grep -q 'pve-mcp-enroll' /root/.ssh/authorized_keys; then
    sed -i '/pve-mcp-enroll/d' /root/.ssh/authorized_keys
    msg_ok "$(L "Einmal-Bootstrap-Key (pve-mcp-enroll) aus /root/.ssh/authorized_keys entfernt" "Removed the one-time key (pve-mcp-enroll) from /root/.ssh/authorized_keys")"
  fi
}
# EXIT trap: the bootstrap key is removed even if enrollment fails halfway.
[[ "$REMOVE_ENROLL_KEY" -eq 1 ]] && trap remove_enroll_key EXIT

# Repeat: a process can fork while pkill walks the list. pgrep exit 1 means none left, anything else is an error.
kill_user() {
  local rc=0
  for _ in {1..20}; do
    pkill -KILL -u "$1" 2>/dev/null || break
    sleep 0.1
  done
  pgrep -u "$1" >/dev/null 2>&1 || rc=$?
  [[ "$rc" -eq 1 ]] || die "$(L "Laufende Prozesse von $1 lassen sich nicht beenden" "Cannot stop the running processes of $1")"
}
remove_user() {
  if id "$1" >/dev/null 2>&1; then
    [[ "$(id -u "$1")" == "0" ]] && die "$(L "$1 hat UID 0 – Löschen verweigert!" "$1 has UID 0, refusing to delete it!")"
    rm -rf "/home/${1:?}/.ssh"  # first, or a new login could start while the old ones are being stopped
    kill_user "$1"
    # Not userdel -r: it fails on the root-owned home, but only after it has deleted the user
    userdel "$1"
    rm -rf "/home/${1:?}" "/var/mail/${1:?}"
    msg_ok "$(L "Benutzer $1 entfernt" "Removed user $1")"
  fi
}
remove_broker() {
  remove_user ai-broker
  rm -rf /usr/local/sbin/ct-ops-broker /etc/ct-ops-broker /etc/sudoers.d/ai-broker /var/lib/ct-ops-broker
}

remove_firewall() {
  systemctl disable --now ai-ops-firewall.service >/dev/null 2>&1 || true
  rm -f /etc/systemd/system/ai-ops-firewall.service /usr/local/sbin/ai-ops-firewall
  if command -v nft >/dev/null 2>&1; then nft delete table inet ai_ops_guard 2>/dev/null || true; fi
}

if [[ "$UNINSTALL" -eq 1 ]]; then
  for ppath in "${UNPROTECT_PATHS[@]}" /var/log/*/; do
    if [[ -d "$ppath" && ! -L "${ppath%/}" ]]; then setfacl -x u:ai-ops "$ppath" 2>/dev/null || true; fi
  done
  banner "$(L "Container-Deinstallation" "Uninstall in the container")"
  msg_info "$(L "Entferne Zugänge ai-ops / ai-broker ..." "Removing the users ai-ops / ai-broker ...")"
  remove_user ai-ops
  remove_broker
  remove_firewall
  rm -rf /usr/local/sbin/ai-ops-exec /etc/security/limits.d/ai-ops.conf /etc/systemd/logind.conf.d/ai-ops.conf
  systemctl kill -s HUP systemd-logind.service 2>/dev/null || true
  for unit_dir in /etc/systemd/system/user@*.service.d; do
    [[ ! -f "$unit_dir/ai-ops.conf" ]] || { rm -f "$unit_dir/ai-ops.conf"; rmdir --ignore-fail-on-non-empty "$unit_dir"; }
  done
  msg_ok "$(L "Wrapper, Broker, sudoers, Limits und logind-Konfiguration entfernt" "Removed wrapper, broker, sudoers, limits and logind configuration")"
  for deny_file in /etc/cron.deny /etc/at.deny; do
    if [[ -f "$deny_file" ]]; then sed -i '/^ai-ops$/d' "$deny_file"; fi
  done
  msg_ok "$(L "cron/at-Sperreinträge bereinigt" "Cleaned up the cron/at entries")"
  msg_info "$(L "${DM}Hinweis: verbliebene ACL-Einträge für die gelöschte UID 49150 sind wirkungslos.${CL}" "${DM}Note: ACL entries that are left for the deleted UID 49150 have no effect.${CL}")"
  printf '\n %s✓ %s%s\n' "$GN$BD" "$(L "Deinstallation abgeschlossen." "Uninstall finished.")" "$CL"
  exit 0
fi

for p in "${PROTECT_PATHS[@]}" "${UNPROTECT_PATHS[@]}" "${COMPOSE_ENTRIES[@]}"; do
  if [[ "$p" == *[[:cntrl:]]* || "$p" == *'"'* || "$p" == *'\'* ]]; then
    die "$(L "Ungültige Zeichen in Pfad-Argument" "Invalid characters in a path argument")"
  fi
done

if [[ -z "$MCP_IP" || -z "$AI_PUBKEY" ]]; then
  msg_error "Usage: $0 --mcp-ip <MCP_CT_IP> --pubkey '<AI_OPS_ED25519_PUBKEY>' [--protect /path ...] [--ops --broker-pubkey '<BROKER_PUBKEY>' [--compose name=/dir ...]]" >&2
  exit 1
fi

banner "$(L "Container-Einrichtung" "Set up the container")"
msg_info "$(L "Prüfe Pakete (openssh-server, acl, procps, python3) ..." "Checking packages (openssh-server, acl, procps, python3) ...")"
MISSING=()
command -v sshd >/dev/null 2>&1 || MISSING+=(openssh-server)
command -v setfacl >/dev/null 2>&1 || MISSING+=(acl)
command -v pkill >/dev/null 2>&1 || MISSING+=(procps)
command -v python3 >/dev/null 2>&1 || MISSING+=(python3)
if [[ "$NO_SHELL" -eq 0 ]]; then command -v nft >/dev/null 2>&1 || MISSING+=(nftables); fi
if [[ "$ENABLE_OPS" -eq 1 ]]; then
  command -v sudo >/dev/null 2>&1 || MISSING+=(sudo)
fi
if [[ ${#MISSING[@]} -gt 0 ]]; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${MISSING[@]}"
  msg_ok "$(L "Installiert: ${MISSING[*]}" "Installed: ${MISSING[*]}")"
else
  msg_ok "$(L "Alle Pakete vorhanden" "All packages are there")"
fi
systemctl enable --now ssh >/dev/null 2>&1 || systemctl enable --now sshd >/dev/null 2>&1 || true
msg_ok "$(L "SSH-Dienst aktiv" "SSH service is active")"

msg_info "$(L "Lege Benutzer ai-ops an (UID 49150, kein sudo, keine Gruppen, kein cron/at) ..." "Creating user ai-ops (UID 49150, no sudo, no groups, no cron/at) ...")"
if id ai-ops >/dev/null 2>&1; then
  if [[ "$(id -u ai-ops)" == "0" ]]; then
    die "$(L "ai-ops hat UID 0!" "ai-ops has UID 0!")"
  fi
else
  # High dedicated UID avoids cross-LXC RLIMIT_NPROC collisions on UID 1000 in unprivileged Proxmox CTs
  useradd -u 49150 -m -s /bin/sh ai-ops
fi
passwd -l ai-ops >/dev/null 2>&1 || true
usermod -G "" ai-ops
if [[ "$ALLOW_JOURNAL" -eq 1 ]]; then
  # Read access to this container's journal only, no write access and no files in /var/log (that would be adm)
  if usermod -aG systemd-journal ai-ops 2>/dev/null; then
    msg_ok "$(L "ai-ops darf das System-Journal dieses Containers lesen" "ai-ops may read the system journal of this container")"
  else
    msg_warn "$(L "Gruppe systemd-journal fehlt: ai-ops sieht das System-Journal nicht" "Group systemd-journal is missing: ai-ops cannot see the system journal")"
  fi
fi
# Every command ends with killing what ai-ops has left behind, its session manager as well. That is no crash.
SESSION_UNIT="user@$(id -u ai-ops).service"
install -d -m 0755 "/etc/systemd/system/$SESSION_UNIT.d"
printf '[Service]\nSuccessExitStatus=SIGKILL\n' > "/etc/systemd/system/$SESSION_UNIT.d/ai-ops.conf"
systemctl daemon-reload
# Running processes keep their old groups (and an open journal) until they end.
kill_user ai-ops
systemctl reset-failed "$SESSION_UNIT" >/dev/null 2>&1 || true   # from the time before this setting
loginctl disable-linger ai-ops >/dev/null 2>&1 || true

for deny_file in /etc/cron.deny /etc/at.deny; do
  touch "$deny_file"
  grep -qxF ai-ops "$deny_file" || echo ai-ops >> "$deny_file"
done
msg_ok "$(L "Benutzer ai-ops bereit (gesperrtes Passwort, cron/at verboten)" "User ai-ops is ready (password locked, no cron/at)")"

msg_info "$(L "Setze Limits (Dateigröße) und logind-Aufräumen für ai-ops ..." "Setting limits (file size) and logind cleanup for ai-ops ...")"
install -d -m 0755 /etc/security/limits.d /etc/systemd/logind.conf.d
cat <<'EOF' > /etc/security/limits.d/ai-ops.conf
ai-ops hard fsize 102400
EOF
chmod 0644 /etc/security/limits.d/ai-ops.conf

cat <<'EOF' > /etc/systemd/logind.conf.d/ai-ops.conf
[Login]
KillUserProcesses=yes
KillOnlyUsers=ai-ops
EOF
chmod 0644 /etc/systemd/logind.conf.d/ai-ops.conf
systemctl kill -s HUP systemd-logind.service 2>/dev/null || true  # reads the new file, also on Debian 12 (no reload there)
msg_ok "$(L "Limits und logind-Konfiguration gesetzt" "Limits and logind configuration are set")"

msg_info "$(L "Installiere Forced-Command-Wrapper /usr/local/sbin/ai-ops-exec ..." "Installing the forced-command wrapper /usr/local/sbin/ai-ops-exec ...")"
cat <<'EOF' > /usr/local/sbin/ai-ops-exec
#!/bin/bash
# Forced-command wrapper for ai-ops: per-UID nproc limit (post-setuid!), 60s timeout + stray child cleanup
if [ -z "${SSH_ORIGINAL_COMMAND:-}" ]; then
  echo "Direct interactive shell disabled; pass a command." >&2
  exit 1
fi
ulimit -u 64 2>/dev/null || true
timeout -k 5 60 /bin/bash -c "$SSH_ORIGINAL_COMMAND"
rc=$?
# Reads name, parent and UID of a process. No subshells: the nproc limit above also applies here.
proc_info() {
  local key val _; name="" ppid="" uid=""
  while read -r key val _; do
    case "$key" in Name:) name="$val" ;; PPid:) ppid="$val" ;; Uid:) uid="$val" ;; esac
  done 2>/dev/null < "/proc/$1/status"
}
# True if the process hangs below a root-owned sshd, so it belongs to an open SSH connection (also another one).
# Anything that outlives its connection or leaves it (double fork) hangs below PID 1. Only root can name
# a root process, so a process of ai-ops cannot pass this check by renaming itself to sshd.
in_connection() {
  proc_info "$1"
  while [ "${ppid:-0}" -gt 1 ]; do
    proc_info "$ppid"
    [ "$uid" = 0 ] && case "$name" in sshd|sshd-session) return 0 ;; esac
  done
  return 1
}
# Walk /proc without forking (pgrep would fail if the command hit ulimit -u 64); repeat against active forkers.
for _ in {1..20}; do
  left=0
  for d in /proc/[0-9]*; do
    p="${d#/proc/}"
    proc_info "$p"
    [ "$uid" = "$UID" ] || continue
    in_connection "$p" || { kill -KILL "$p" 2>/dev/null && left=1; }
  done
  [ "$left" = 0 ] && break
done
exit $rc
EOF
chown root:root /usr/local/sbin/ai-ops-exec
chmod 0755 /usr/local/sbin/ai-ops-exec

# install_authorized_key USER LINE: root-owned home, .ssh and authorized_keys. As owner of its home the
# user could rename a root-owned .ssh and put in a key without from=/restrict/command=.
install_authorized_key() {
  local home="/home/$1"
  install -d -m 0755 -o root -g root "$home"
  # Left by the user before this fix (symlink or its own directory): never follow it as root
  if [[ -L "$home/.ssh" ]] || { [[ -e "$home/.ssh" ]] && { [[ ! -d "$home/.ssh" ]] || [[ "$(stat -c %u "$home/.ssh")" != 0 ]]; }; }; then
    rm -rf -- "$home/.ssh"
  fi
  install -d -m 0755 -o root -g root "$home/.ssh"
  rm -f -- "$home/.ssh/authorized_keys"
  printf '%s\n' "$2" > "$home/.ssh/authorized_keys"
  chown root:root "$home/.ssh/authorized_keys"
  chmod 0644 "$home/.ssh/authorized_keys"
}
if [[ "$NO_SHELL" -eq 1 ]]; then
  # The user stays: the broker uses it to check what an unprivileged user could reach
  rm -rf -- /home/ai-ops/.ssh
  remove_firewall
  msg_ok "$(L "Kein Shell-Zugang: nur feste Wartungsaktionen" "No shell access: fixed maintenance actions only")"
else
  # A folder lock does not help if ai-ops can simply ask the database behind it. Loopback stays open for health checks.
  # nft sees the UID as this container does. After=docker: only the order, the rules match names and need no interface.
  cat <<EOF > /usr/local/sbin/ai-ops-firewall
#!/usr/sbin/nft -f
table inet ai_ops_guard
delete table inet ai_ops_guard
table inet ai_ops_guard {
  chain output {
    type filter hook output priority 0; policy accept;
    meta skuid != $(id -u ai-ops) return
    oifname "docker*" counter reject
    oifname "br-*" counter reject
    oifname "podman*" counter reject
    oifname "cni*" counter reject
    tcp dport { 1433, 2019, 2375, 2376, 3306, 3307, 5432, 5433, 5984, 6333, 6334, 6379, 6380, 7700, 8086, 9200, 11211, 27017, 27018 } counter reject
  }
}
EOF
  chmod 0755 /usr/local/sbin/ai-ops-firewall
  cat <<'EOF' > /etc/systemd/system/ai-ops-firewall.service
[Unit]
Description=Keep ai-ops away from Docker networks and databases
After=nftables.service
PartOf=nftables.service
# Loads a rule once. Several runs of the wizard in a row must not hit the limit for crash loops.
StartLimitIntervalSec=0

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/ai-ops-firewall

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable ai-ops-firewall.service >/dev/null 2>&1 || true
  systemctl restart ai-ops-firewall.service \
    || die "$(L "Die Netzwerk-Sperre für ai-ops lässt sich nicht einrichten. Wähle im Assistenten den Zugang ohne Shell (Nur feste Aktionen)." "Cannot set up the network guard for ai-ops. Choose access without a shell in the wizard (Fixed actions only).")"
  msg_ok "$(L "Netzwerk-Sperre: ai-ops erreicht keine Docker-Netze und Datenbanken" "Network guard: ai-ops cannot reach Docker networks and databases")"

  install_authorized_key ai-ops "$(printf 'from="%s",restrict,command="/usr/local/sbin/ai-ops-exec" %s' "$MCP_IP" "$AI_PUBKEY")"
  msg_ok "$(L "ai-ops-exec + authorized_keys (from=$MCP_IP, restrict) installiert" "Installed ai-ops-exec + authorized_keys (from=$MCP_IP, restrict)")"
fi

msg_info "$(L "Setze ACL-Ordnerschutz ..." "Locking folders with ACLs ...")"
# Many apps write their own log files, readable for everybody, e.g. /var/log/immich. A "no" to logs covers them too.
for ldir in /var/log/*/; do
  ldir="${ldir%/}"
  [[ -d "$ldir" && ! -L "$ldir" && "$ldir" != /var/log/journal ]] || continue
  if [[ "$DENY_LOGS" -eq 1 ]]; then
    setfacl -m u:ai-ops:--- "$ldir" || die "$(L "Log-Ordner $ldir kann nicht gesperrt werden" "Cannot lock the log folder $ldir")"
  else
    setfacl -x u:ai-ops "$ldir" 2>/dev/null || true
  fi
done
for ppath in "${PROTECT_PATHS[@]}"; do
  if [[ ! -e "$ppath" && "$SKIP_MISSING" -eq 1 ]]; then
    msg_warn "$(L "Gibt es nicht mehr: $ppath" "No longer exists: $ppath")"
    continue
  fi
  if [[ ! -e "$ppath" ]]; then
    die "$(L "Geschützter Pfad existiert nicht: $ppath" "Path to lock does not exist: $ppath")"
  fi
  if [[ -L "$ppath" ]]; then
    die "$(L "Geschützter Pfad darf kein Symlink sein: $ppath" "Path to lock must not be a symlink: $ppath")"
  fi
  if [[ "$NO_SHELL" -eq 1 ]]; then
    # Without a shell nobody can read the folder as ai-ops. The ACL is a second line of defence, if the file system has it.
    if setfacl -m u:ai-ops:--- "$ppath" 2>/dev/null; then msg_ok "$(L "Gesperrt: $ppath" "Locked: $ppath")"; else msg_ok "$(L "Gesperrt (kein Shell-Zugang): $ppath" "Locked (no shell access): $ppath")"; fi
    continue
  fi
  if [[ "$(stat -c '%U' "$ppath")" == "ai-ops" ]]; then
    die "$(L "$ppath gehört ai-ops (ACLs sperren den Eigentümer nicht!)" "$ppath belongs to ai-ops (ACLs do not lock the owner!)")"
  fi
  # Verify no ancestor directory is writable by ai-ops or a symlink
  cur="$(dirname "$ppath")"
  while true; do
    if [[ -L "$cur" ]]; then
      die "$(L "Symlink in der Elternkette von $ppath: $cur" "Symlink among the parents of $ppath: $cur")"
    fi
    if runuser -u ai-ops -- test -w "$cur"; then
      die "$(L "Elternordner $cur ist für ai-ops beschreibbar (erlaubt mv/rename von $ppath)" "ai-ops can write to the parent folder $cur (and so rename $ppath)")"
    fi
    [[ "$cur" == "/" ]] && break
    cur="$(dirname "$cur")"
  done
  setfacl -m u:ai-ops:--- "$ppath" \
    || die "$(L "$ppath kann nicht gesperrt werden (Dateisystem ohne ACLs oder Besitzer liegt auf dem Proxmox-Host)" "Cannot lock $ppath (file system without ACLs, or its owner is on the Proxmox host)")"
  if runuser -u ai-ops -- test -r "$ppath"; then
    die "$(L "ai-ops kann $ppath nach setfacl noch lesen!" "ai-ops can still read $ppath after setfacl!")"
  fi
  msg_ok "$(L "Gesperrt: $ppath (EACCES für ai-ops geprüft)" "Locked: $ppath (checked: ai-ops gets EACCES)")"
done
[[ ${#PROTECT_PATHS[@]} -eq 0 ]] && msg_info "$(L "${DM}Keine geschützten Ordner angegeben${CL}" "${DM}No folders to lock${CL}")"

for ppath in "${UNPROTECT_PATHS[@]}"; do
  if [[ -e "$ppath" && ! -L "$ppath" ]]; then
    setfacl -x u:ai-ops "$ppath" 2>/dev/null || true
    msg_ok "$(L "Sperre aufgehoben: $ppath" "Unlocked: $ppath")"
  fi
done

if [[ "$ENABLE_OPS" -eq 0 ]]; then
  remove_broker  # also revokes maintenance rights when a CT goes from ops back to unprivileged
else
  if [[ -z "$BROKER_PUBKEY" ]]; then
    die "$(L "--ops benötigt --broker-pubkey '<BROKER_ED25519_PUBKEY>'" "--ops needs --broker-pubkey '<BROKER_ED25519_PUBKEY>'")"
  fi
  if [[ ! -f "$SCRIPT_DIR/ct-ops-broker" ]]; then
    die "$(L "ct-ops-broker nicht neben enroll-ct.sh gefunden" "ct-ops-broker not found next to enroll-ct.sh")"
  fi
  msg_info "$(L "Installiere Ops-Broker (ai-broker UID 49151 + sudo, PermitRootLogin bleibt aus) ..." "Installing the broker (ai-broker UID 49151 + sudo, PermitRootLogin stays off) ...")"
  install -m 0755 -o root -g root "$SCRIPT_DIR/ct-ops-broker" /usr/local/sbin/ct-ops-broker
  id ai-broker >/dev/null 2>&1 || useradd -u 49151 -m -s /bin/sh ai-broker
  passwd -l ai-broker >/dev/null 2>&1 || true
  usermod -G "" ai-broker

  cat <<'EOF' > /etc/sudoers.d/ai-broker
ai-broker ALL=(root) NOPASSWD: /usr/local/sbin/ct-ops-broker ""
EOF
  chmod 0440 /etc/sudoers.d/ai-broker
  visudo -cf /etc/sudoers.d/ai-broker >/dev/null
  msg_ok "$(L "ai-broker + sudoers-Regel (nur ct-ops-broker) installiert" "Installed ai-broker + sudoers rule (only ct-ops-broker)")"

  install_authorized_key ai-broker "$(printf 'from="%s",restrict,command="/usr/bin/sudo -n /usr/local/sbin/ct-ops-broker" %s' "$MCP_IP" "$BROKER_PUBKEY")"

  # Signatures of the website are checked with this key. It is only valid for this container.
  install -d -m 0755 -o root -g root /etc/ct-ops-broker
  if [[ -f "$SCRIPT_DIR/approval_key" ]]; then
    install -m 0600 -o root -g root "$SCRIPT_DIR/approval_key" /etc/ct-ops-broker/approval_key
    msg_ok "$(L "Schlüssel für Freigaben installiert" "Installed the key for approvals")"
  else
    msg_warn "$(L "approval_key fehlt: Hier sind keine Änderungen möglich, nur Ansehen" "approval_key is missing: no changes are possible here, only looking")"
  fi

  # Secret-sweep compose dirs + write /etc/ct-ops-broker/config.json
  install -d -m 0755 -o root -g root /etc/ct-ops-broker
  python3 - "$ENABLE_OPS" "$DENY_LOGS" "$ALLOW_JOURNAL" "$NO_SHELL" "$APP_UPDATE" "$(printf '%s\n' "${PROTECT_PATHS[@]}")" "$(printf '%s\n' "${COMPOSE_ENTRIES[@]}")" <<'PY'
import json, os, re, subprocess, sys
ops_enabled = sys.argv[1] == "1"
deny_logs = sys.argv[2] == "1"
journal = sys.argv[3] == "1"
shell = sys.argv[4] != "1"
app_update = sys.argv[5] == "1"
protect = [p for p in sys.argv[6].split("\n") if p]
compose = {}
for item in sys.argv[7].split("\n"):
    if "=" in item:
        k, v = item.split("=", 1)
        compose[k] = v
        if not os.path.isdir(v):
            continue
        # Secret sweep
        out = subprocess.check_output(
            ["find", v, "-maxdepth", "2", "-type", "f",
             "(", "-name", ".env", "-o", "-name", ".env.*", "-o", "-name", "*.key", "-o", "-name", "*.pem", ")"],
            text=True,
        )
        # Many Compose files carry the password itself instead of ${DB_PASSWORD}
        for f in ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"):
            f = os.path.join(v, f)
            if os.path.isfile(f):
                with open(f, encoding="utf-8", errors="replace") as fh:
                    if re.search(r"(?im)^[^#\n]*(passw|passphrase|secret|token|api_?key|_key)[a-z0-9_]*[\"']?[ \t]*[:=][ \t]*[\"']?[^\s$\"'{]", fh.read()):
                        out += f + "\n"
        for sf in out.splitlines():
            if sf.strip():
                subprocess.run(["setfacl", "-m", "u:ai-ops:---", sf.strip()], check=False)
cfg = {"ops_enabled": ops_enabled, "deny_logs": deny_logs, "journal": journal, "shell": shell, "app_update": app_update, "protect_paths": protect, "compose": compose}
with open("/etc/ct-ops-broker/config.json", "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2)
os.chmod("/etc/ct-ops-broker/config.json", 0o644)
PY
  msg_ok "$(L "Broker-Konfiguration geschrieben (Secret-Sweep in Compose-Ordnern erledigt)" "Wrote the broker configuration (password files in Compose folders are locked)")"
fi

CT_IP="$(ip -4 route get "$MCP_IP" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}' | head -n1)"
ACCESS=unprivileged
[[ "$ENABLE_OPS" -eq 1 ]] && ACCESS=ops
printf '\n%s╭%s╮%s\n' "$GN" "$RULE" "$CL"
printf '   %s✓ %s%s  %s(%s)%s\n' "$GN$BD" "$(L "Container eingerichtet" "Container is set up")" "$CL" "$DM" "$(L "0 Änderungen am Proxmox-Host" "0 changes on the Proxmox host")" "$CL"
printf '   IP     : %s\n' "${CT_IP:-?}"
printf '   %s : %s\n' "$(L "Rechte" "Rights")" "$ACCESS"
printf '   %s : %s\n' "$(L "Gesperrt" "Locked")" "${PROTECT_PATHS[*]:--}"
printf '   %s\n' "$(L "SSH-Hostkey (in Gateway ct_known_hosts pinnen):" "SSH host key (pin it in ct_known_hosts on the gateway):")"
awk -v ip="${CT_IP:-<CT_IP>}" '{print "   " ip, $1, $2}' /etc/ssh/ssh_host_ed25519_key.pub
printf '%s╰%s╯%s\n' "$GN" "$RULE" "$CL"

# Machine-readable result for `pve-mcp add` (paths validated above: no quotes/backslashes/control chars)
HOST_KEY="$(awk '{print $1, $2}' /etc/ssh/ssh_host_ed25519_key.pub)"
json_list=""
for p in "${PROTECT_PATHS[@]}"; do json_list+="${json_list:+,}\"$p\""; done
json_compose=""
if [[ "$ENABLE_OPS" -eq 1 ]]; then
  for c in "${COMPOSE_ENTRIES[@]}"; do
    if [[ "$c" == *=* ]]; then json_compose+="${json_compose:+,}\"${c%%=*}\":\"${c#*=}\""; fi
  done
fi
DENY_JSON=false
[[ "$DENY_LOGS" -eq 1 ]] && DENY_JSON=true
printf 'ENROLL_JSON:{"ip":"%s","host_key":"%s","access":"%s","deny_logs":%s,"protect_paths":[%s],"compose":{%s}}\n' \
  "${CT_IP:-}" "$HOST_KEY" "$ACCESS" "$DENY_JSON" "$json_list" "$json_compose"
