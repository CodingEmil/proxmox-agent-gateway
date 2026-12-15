#!/usr/bin/env bash
# add-ct.sh: Verbindet einen LXC mit dem MCP-Gateway. Einmalig als root auf dem Proxmox-Host starten:
#
#   bash add-ct.sh [VMID] [--gateway VMID] [weitere Optionen von `pve-mcp add`]
#
# Es bleibt nichts auf dem Host zurück. Das Skript trägt per `pct exec` einen 15-Minuten-Schlüssel des
# Gateways im Ziel-CT ein und startet dann den Assistenten `pve-mcp add` im Gateway.
# Antworten aus Containern gelten als nicht vertrauenswürdig und werden geprüft, nie ausgeführt.
set -euo pipefail

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  BL=$'\033[36m' GN=$'\033[32m' RD=$'\033[31m' YW=$'\033[33m' BD=$'\033[1m' DM=$'\033[2m' CL=$'\033[0m'
else
  BL="" GN="" RD="" YW="" BD="" DM="" CL=""
fi
RULE="──────────────────────────────────────────────────────────"
msg_info()  { printf ' %s→%s %s\n' "$BL" "$CL" "$1"; }
msg_ok()    { printf ' %s✓%s %s\n' "$GN" "$CL" "$1"; }
die()       { printf ' %s✗ FEHLER:%s %s\n' "$RD$BD" "$CL" "$1" >&2; exit 1; }

PVE_MCP=/usr/local/sbin/pve-mcp
GW="" VMID="" KEY_SET=0

cleanup() {
  [[ "$KEY_SET" -eq 1 ]] || return 0
  pct exec "$VMID" -- sed -i '/pve-mcp-enroll/d' /root/.ssh/authorized_keys </dev/null >/dev/null 2>&1 || true
  pct exec "$GW" -- rm -rf "/run/pve-mcp/enroll-$VMID" </dev/null >/dev/null 2>&1 || true
}

# Runs inside the target CT with $1 = authorized_keys entry without expiry, $2 = expiry epoch
TARGET_SH='
set -e
if [ ! -x /usr/sbin/sshd ]; then
  command -v apt-get >/dev/null || { echo "Nur Debian und Ubuntu werden unterstützt" >&2; exit 1; }
  log=$(apt-get update -qq 2>&1 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server 2>&1) \
    || { echo "$log" >&2; exit 1; }
fi
systemctl enable --now ssh >/dev/null 2>&1 || systemctl enable --now sshd >/dev/null 2>&1 || true
umask 077
mkdir -p /root/.ssh
printf "\n%s\n" "expiry-time=\"$(date -d "@$2" +%Y%m%d%H%M)\",$1" >> /root/.ssh/authorized_keys
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
'

# Wrapped in main() so that an incomplete download never runs half a script
main() {
  local extra=() running found id out pub from fp ans
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --gateway) [[ $# -ge 2 ]] || die "$1 braucht einen Wert"; GW="$2"; shift 2 ;;
      [0-9]*) VMID="$1"; shift ;;
      --protect|--compose|--ip) [[ $# -ge 2 ]] || die "$1 braucht einen Wert"; extra+=("$1" "$2"); shift 2 ;;
      *) extra+=("$1"); shift ;;
    esac
  done

  printf '\n%s╭%s╮%s\n   %sProxmox MCP%s  •  Container verbinden\n%s╰%s╯%s\n\n' \
    "$BL" "$RULE" "$CL" "$BD" "$CL" "$BL" "$RULE" "$CL"
  [[ "$(id -u)" -eq 0 ]] || die "Bitte als root starten."
  command -v pct >/dev/null || die "pct nicht gefunden. Dieses Skript gehört auf den Proxmox-Host. Im Gateway stattdessen: pve-mcp add"
  running="$(pct list | awk 'NR > 1 && $2 == "running" {print $1, $NF}')"

  if [[ -z "$GW" ]]; then
    msg_info "Suche das MCP-Gateway ..."
    found=()
    while read -r id _; do
      [[ -n "$id" ]] && pct exec "$id" -- test -x "$PVE_MCP" </dev/null >/dev/null 2>&1 && found+=("$id")
    done <<<"$running"
    [[ ${#found[@]} -gt 0 ]] || die "Kein laufendes Gateway auf diesem Host. Liegt es auf einem anderen Node, dort im Gateway starten: pve-mcp add"
    # Any CT could pretend to be a gateway, so never guess between several
    [[ ${#found[@]} -eq 1 ]] || die "Mehrere Gateways gefunden (${found[*]}). Bitte mit --gateway <VMID> festlegen."
    GW="${found[0]}"
    read -rp " ${YW}?${CL} Ist CT ${BD}${GW}${CL} ($(awk -v i="$GW" '$1 == i {print $2}' <<<"$running")) dein Gateway? [J/n] " ans
    [[ "$ans" =~ ^([jJyY].*)?$ ]] || die "Abgebrochen. Gateway mit --gateway <VMID> angeben."
  fi
  [[ "$GW" =~ ^[0-9]+$ ]] || die "Ungültige Gateway-VMID: $GW"

  if [[ -z "$VMID" ]]; then
    printf '\n   %sLaufende Container%s\n   %s%s%s\n' "$BD" "$CL" "$DM" "$RULE" "$CL"
    awk -v gw="$GW" '$1 != gw {printf "   %-8s %s\n", $1, $2}' <<<"$running"
    printf '\n'
    read -rp " ${YW}?${CL} Welchen Container verbinden? VMID: " VMID
  fi
  [[ "$VMID" =~ ^[0-9]+$ ]] || die "Ungültige VMID: $VMID"
  [[ "$VMID" != "$GW" ]] || die "Das Gateway selbst darf nicht verbunden werden."
  grep -q "^$VMID " <<<"$running" || die "CT $VMID läuft nicht auf diesem Host."

  msg_info "Gateway prüft CT $VMID und erzeugt einen Einmal-Schlüssel ..."
  out="$(pct exec "$GW" -- "$PVE_MCP" add "$VMID" --prepare "${extra[@]}" </dev/null | tr -d '\r')" \
    || die "Das Gateway hat CT $VMID abgelehnt (Grund siehe oben)."
  pub="$(sed -n 's/^PUBKEY //p' <<<"$out")"
  from="$(sed -n 's/^FROM //p' <<<"$out")"
  [[ "$pub" =~ ^ssh-ed25519\ [A-Za-z0-9+/]{68}$ ]] || die "Das Gateway lieferte keinen gültigen Schlüssel."
  [[ "$from" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || die "Das Gateway lieferte keine gültige IP."

  msg_info "Bereite CT $VMID vor ..."
  trap cleanup EXIT
  KEY_SET=1
  out="$(pct exec "$VMID" -- sh -c "$TARGET_SH" sh \
    "from=\"$from\",no-pty,no-agent-forwarding,no-port-forwarding,no-X11-forwarding $pub pve-mcp-enroll" \
    "$(($(date +%s) + 900))" </dev/null | tr -d '\r')" || die "CT $VMID konnte nicht vorbereitet werden."
  fp="$(grep -oE 'SHA256:[A-Za-z0-9+/]{43}' <<<"$out" | head -n1)" || die "Hostkey von CT $VMID nicht lesbar."
  msg_ok "Einmal-Schlüssel hinterlegt (nur für $from, 15 Minuten gültig)"

  pct exec "$GW" -- "$PVE_MCP" add "$VMID" --resume "$fp" "${extra[@]}"
}

main "$@"
