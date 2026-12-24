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
msg_error() { printf ' %s✗ FEHLER:%s %s\n' "$RD$BD" "$CL" "$1" >&2; }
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
    --no-shell) NO_SHELL=1; shift ;;
    --app-update) APP_UPDATE=1; shift ;;
    --skip-missing) SKIP_MISSING=1; shift ;;  # upgrade: a folder that is gone must not stop it
    --uninstall) UNINSTALL=1; shift ;;
    --remove-enroll-key) REMOVE_ENROLL_KEY=1; shift ;;
    *) die "Unbekanntes Argument: $1" ;;
  esac
done

[[ "$DENY_LOGS" -eq 1 ]] && ALLOW_JOURNAL=0
if [[ "$NO_SHELL" -eq 1 && "$ENABLE_OPS" -eq 0 ]]; then
  die "--no-shell ohne --ops ergibt einen Zugang ohne jede Funktion."
fi

if [[ $EUID -ne 0 ]]; then
  die "enroll-ct.sh muss als root im Ziel-LXC laufen."
fi
remove_enroll_key() {
  # Drop only the throwaway pve-mcp bootstrap key; all other root keys stay untouched.
  if [[ -f /root/.ssh/authorized_keys ]] && grep -q 'pve-mcp-enroll' /root/.ssh/authorized_keys; then
    sed -i '/pve-mcp-enroll/d' /root/.ssh/authorized_keys
    msg_ok "Einmal-Bootstrap-Key (pve-mcp-enroll) aus /root/.ssh/authorized_keys entfernt"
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
  [[ "$rc" -eq 1 ]] || die "Laufende Prozesse von $1 lassen sich nicht beenden"
}
remove_user() {
  if id "$1" >/dev/null 2>&1; then
    [[ "$(id -u "$1")" == "0" ]] && die "$1 hat UID 0 – Löschen verweigert!"
    kill_user "$1"
    # Not userdel -r: it fails on the root-owned home, but only after it has deleted the user
    userdel "$1"
    rm -rf "/home/${1:?}" "/var/mail/${1:?}"
    msg_ok "Benutzer $1 entfernt"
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
  banner "Container-Deinstallation"
  msg_info "Entferne Zugänge ai-ops / ai-broker ..."
  remove_user ai-ops
  remove_broker
  remove_firewall
  rm -rf /usr/local/sbin/ai-ops-exec /etc/security/limits.d/ai-ops.conf /etc/systemd/logind.conf.d/ai-ops.conf
  msg_ok "Wrapper, Broker, sudoers, Limits und logind-Konfiguration entfernt"
  for deny_file in /etc/cron.deny /etc/at.deny; do
    if [[ -f "$deny_file" ]]; then sed -i '/^ai-ops$/d' "$deny_file"; fi
  done
  msg_ok "cron/at-Sperreinträge bereinigt"
  msg_info "${DM}Hinweis: verbliebene ACL-Einträge für die gelöschte UID 49150 sind wirkungslos.${CL}"
  printf '\n %s✓ Deinstallation abgeschlossen.%s\n' "$GN$BD" "$CL"
  exit 0
fi

for p in "${PROTECT_PATHS[@]}" "${UNPROTECT_PATHS[@]}" "${COMPOSE_ENTRIES[@]}"; do
  if [[ "$p" == *[[:cntrl:]]* || "$p" == *'"'* || "$p" == *'\'* ]]; then
    die "Ungültige Zeichen in Pfad-Argument"
  fi
done

if [[ -z "$MCP_IP" || -z "$AI_PUBKEY" ]]; then
  msg_error "Aufruf: $0 --mcp-ip <MCP_CT_IP> --pubkey '<AI_OPS_ED25519_PUBKEY>' [--protect /path ...] [--ops --broker-pubkey '<BROKER_PUBKEY>' [--compose name=/dir ...]]" >&2
  exit 1
fi

banner "Container-Einrichtung"
msg_info "Prüfe Pakete (openssh-server, acl, procps) ..."
MISSING=()
command -v sshd >/dev/null 2>&1 || MISSING+=(openssh-server)
command -v setfacl >/dev/null 2>&1 || MISSING+=(acl)
command -v pkill >/dev/null 2>&1 || MISSING+=(procps)
if [[ "$NO_SHELL" -eq 0 ]]; then command -v nft >/dev/null 2>&1 || MISSING+=(nftables); fi
if [[ "$ENABLE_OPS" -eq 1 ]]; then
  command -v sudo >/dev/null 2>&1 || MISSING+=(sudo)
  command -v python3 >/dev/null 2>&1 || MISSING+=(python3)
fi
if [[ ${#MISSING[@]} -gt 0 ]]; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${MISSING[@]}"
  msg_ok "Installiert: ${MISSING[*]}"
else
  msg_ok "Alle Pakete vorhanden"
fi
systemctl enable --now ssh >/dev/null 2>&1 || systemctl enable --now sshd >/dev/null 2>&1 || true
msg_ok "SSH-Dienst aktiv"

msg_info "Lege Benutzer ai-ops an (UID 49150, kein sudo, keine Gruppen, kein cron/at) ..."
if id ai-ops >/dev/null 2>&1; then
  if [[ "$(id -u ai-ops)" == "0" ]]; then
    die "ai-ops hat UID 0!"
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
    msg_ok "ai-ops darf das System-Journal dieses Containers lesen"
  else
    msg_warn "Gruppe systemd-journal fehlt: ai-ops sieht das System-Journal nicht"
  fi
fi
# Running processes keep their old groups (and an open journal) until they end.
kill_user ai-ops
loginctl disable-linger ai-ops >/dev/null 2>&1 || true

for deny_file in /etc/cron.deny /etc/at.deny; do
  touch "$deny_file"
  grep -qxF ai-ops "$deny_file" || echo ai-ops >> "$deny_file"
done
msg_ok "Benutzer ai-ops bereit (gesperrtes Passwort, cron/at verboten)"

msg_info "Setze Limits (Dateigröße) und logind-Aufräumen für ai-ops ..."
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
msg_ok "Limits und logind-Konfiguration gesetzt"

msg_info "Installiere Forced-Command-Wrapper /usr/local/sbin/ai-ops-exec ..."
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
for p in $(pgrep -u ai-ops 2>/dev/null); do
  in_connection "$p" || kill -KILL "$p" 2>/dev/null || true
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
  msg_ok "Kein Shell-Zugang: nur feste Wartungsaktionen"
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
    tcp dport { 1433, 3306, 5432, 5984, 6379, 8086, 9200, 11211, 27017 } counter reject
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
    || die "Die Netzwerk-Sperre für ai-ops lässt sich nicht einrichten. Wähle im Assistenten den Zugang ohne Shell (Nur feste Aktionen)."
  msg_ok "Netzwerk-Sperre: ai-ops erreicht keine Docker-Netze und Datenbanken"

  install_authorized_key ai-ops "$(printf 'from="%s",restrict,command="/usr/local/sbin/ai-ops-exec" %s' "$MCP_IP" "$AI_PUBKEY")"
  msg_ok "ai-ops-exec + authorized_keys (from=$MCP_IP, restrict) installiert"
fi

msg_info "Setze ACL-Ordnerschutz ..."
# Many apps write their own log files, readable for everybody, e.g. /var/log/immich. A "no" to logs covers them too.
for ldir in /var/log/*/; do
  ldir="${ldir%/}"
  [[ -d "$ldir" && ! -L "$ldir" && "$ldir" != /var/log/journal ]] || continue
  if [[ "$DENY_LOGS" -eq 1 ]]; then
    setfacl -m u:ai-ops:--- "$ldir" || die "Log-Ordner $ldir kann nicht gesperrt werden"
  else
    setfacl -x u:ai-ops "$ldir" 2>/dev/null || true
  fi
done
for ppath in "${PROTECT_PATHS[@]}"; do
  if [[ ! -e "$ppath" && "$SKIP_MISSING" -eq 1 ]]; then
    msg_warn "Gibt es nicht mehr: $ppath"
    continue
  fi
  if [[ ! -e "$ppath" ]]; then
    die "Geschützter Pfad existiert nicht: $ppath"
  fi
  if [[ -L "$ppath" ]]; then
    die "Geschützter Pfad darf kein Symlink sein: $ppath"
  fi
  if [[ "$NO_SHELL" -eq 1 ]]; then
    # Without a shell nobody can read the folder as ai-ops. The ACL is a second line of defence, if the file system has it.
    if setfacl -m u:ai-ops:--- "$ppath" 2>/dev/null; then msg_ok "Gesperrt: $ppath"; else msg_ok "Gesperrt (kein Shell-Zugang): $ppath"; fi
    continue
  fi
  if [[ "$(stat -c '%U' "$ppath")" == "ai-ops" ]]; then
    die "$ppath gehört ai-ops (ACLs sperren den Eigentümer nicht!)"
  fi
  # Verify no ancestor directory is writable by ai-ops or a symlink
  cur="$(dirname "$ppath")"
  while true; do
    if [[ -L "$cur" ]]; then
      die "Symlink in der Elternkette von $ppath: $cur"
    fi
    if runuser -u ai-ops -- test -w "$cur"; then
      die "Elternordner $cur ist für ai-ops beschreibbar (erlaubt mv/rename von $ppath)"
    fi
    [[ "$cur" == "/" ]] && break
    cur="$(dirname "$cur")"
  done
  setfacl -m u:ai-ops:--- "$ppath" \
    || die "$ppath kann nicht gesperrt werden (Dateisystem ohne ACLs oder Besitzer liegt auf dem Proxmox-Host)"
  if runuser -u ai-ops -- test -r "$ppath"; then
    die "ai-ops kann $ppath nach setfacl noch lesen!"
  fi
  msg_ok "Gesperrt: $ppath (EACCES für ai-ops geprüft)"
done
[[ ${#PROTECT_PATHS[@]} -eq 0 ]] && msg_info "${DM}Keine geschützten Ordner angegeben${CL}"

for ppath in "${UNPROTECT_PATHS[@]}"; do
  if [[ -e "$ppath" && ! -L "$ppath" ]]; then
    setfacl -x u:ai-ops "$ppath" 2>/dev/null || true
    msg_ok "Sperre aufgehoben: $ppath"
  fi
done

if [[ "$ENABLE_OPS" -eq 0 ]]; then
  remove_broker  # also revokes maintenance rights when a CT goes from ops back to unprivileged
else
  if [[ -z "$BROKER_PUBKEY" ]]; then
    die "--ops benötigt --broker-pubkey '<BROKER_ED25519_PUBKEY>'"
  fi
  if [[ ! -f "$SCRIPT_DIR/ct-ops-broker" ]]; then
    die "ct-ops-broker nicht neben enroll-ct.sh gefunden"
  fi
  msg_info "Installiere Ops-Broker (ai-broker UID 49151 + sudo, PermitRootLogin bleibt aus) ..."
  install -m 0755 -o root -g root "$SCRIPT_DIR/ct-ops-broker" /usr/local/sbin/ct-ops-broker
  id ai-broker >/dev/null 2>&1 || useradd -u 49151 -m -s /bin/sh ai-broker
  passwd -l ai-broker >/dev/null 2>&1 || true
  usermod -G "" ai-broker

  cat <<'EOF' > /etc/sudoers.d/ai-broker
ai-broker ALL=(root) NOPASSWD: /usr/local/sbin/ct-ops-broker ""
EOF
  chmod 0440 /etc/sudoers.d/ai-broker
  visudo -cf /etc/sudoers.d/ai-broker >/dev/null
  msg_ok "ai-broker + sudoers-Regel (nur ct-ops-broker) installiert"

  install_authorized_key ai-broker "$(printf 'from="%s",restrict,command="/usr/bin/sudo -n /usr/local/sbin/ct-ops-broker" %s' "$MCP_IP" "$BROKER_PUBKEY")"

  # Signatures of the website are checked with this key. It is only valid for this container.
  install -d -m 0755 -o root -g root /etc/ct-ops-broker
  if [[ -f "$SCRIPT_DIR/approval_key" ]]; then
    install -m 0600 -o root -g root "$SCRIPT_DIR/approval_key" /etc/ct-ops-broker/approval_key
    msg_ok "Schlüssel für Freigaben installiert"
  else
    msg_warn "approval_key fehlt: App-Updates und Root-Befehle sind hier nicht möglich"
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
  msg_ok "Broker-Konfiguration geschrieben (Secret-Sweep in Compose-Ordnern erledigt)"
fi

CT_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}' | head -n1)"
ACCESS=unprivileged
[[ "$ENABLE_OPS" -eq 1 ]] && ACCESS=ops
printf '\n%s╭%s╮%s\n' "$GN" "$RULE" "$CL"
printf '   %s✓ Container eingerichtet%s  %s(0 Änderungen am Proxmox-Host)%s\n' "$GN$BD" "$CL" "$DM" "$CL"
printf '   Container-IP : %s\n' "${CT_IP:-<unbekannt>}"
printf '   Modus        : %s\n' "$ACCESS"
printf '   Geschützt    : %s\n' "${PROTECT_PATHS[*]:-–}"
printf '   SSH-Hostkey (in Gateway ct_known_hosts pinnen):\n'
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
