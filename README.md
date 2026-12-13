<img src="assets/icon.svg" width="64" height="64" alt="">

# proxmox-pi-agent

A **100 % host-free, policy-enforced Proxmox MCP gateway & safe container shell** for homelabs. Works with any MCP-compatible AI client (**Pi**, **OpenCode**, **Claude Code**, **Cursor**, or **NVIDIA OpenShell**).

**Zero files, zero scripts, zero SSH keys, and zero new users on your Proxmox host.** Your Proxmox host stays completely stock — the MCP server runs in its own tiny unprivileged LXC and talks to:
1. **Proxmox API (`:8006`)** with a read-only `PVEAuditor` token for cluster-wide monitoring.
2. **Explicitly enrolled target LXCs** via direct SSH as an unprivileged `ai-ops` user (with Linux ACL folder locks) and an optional, strictly allowlisted in-container maintenance broker (`ct-ops-broker`).

---

## Architecture

```text
  Any MCP Client (Pi, OpenCode, Claude Code, Cursor, OpenShell)
                         │  Streamable HTTP (HTTPS + Bearer)
                         ▼
          MCP Gateway LXC (server.py)
           ├─► Proxmox API (:8006)
           │    ├─ PVEAuditor token (10 read-only cluster tools)
           │    └─ Optional: separate per-VMID snapshot token (/vms/<id>)
           │
           └─► Direct SSH to explicitly enrolled target LXCs ONLY:
                ├─ ai-ops@<CT> (ai_ops_key, forced-command ai-ops-exec)
                │   └─ Unprivileged shell, no sudo/docker, protected paths locked via setfacl
                └─ Optional: ai-broker@<CT> (separate broker_key, sudo ct-ops-broker)
                    └─ Fixed maintenance verbs: restart, update, compose ps|logs|pull|up|restart
```

---

## Quickstart

### 1. MCP Gateway LXC
Run `server.py` inside a dedicated minimal Debian 13 LXC using `proxmox-mcp.service` (`DynamicUser=yes`, `EnvironmentFile=-/etc/proxmox-mcp/env`, `LoadCredential=token,bearer,key,ai_ops_key,broker_key`). Copy [env.example](env.example) to `/etc/proxmox-mcp/env` on the gateway LXC and fill in your Proxmox host, hostname, and allowed client IPs. For the optional OpenShell/Windows client scripts, copy `local.config.example.psd1` → `local.config.psd1`, `agent/local.env.example` → `agent/local.env`, and `agent/profile.example.yaml` → `agent/profile.yaml` (all gitignored).

### 2. Enroll target LXCs with `pve-mcp` (0 changes on the Proxmox host!)
Install the admin CLI on the gateway LXC as root: `install -m 0755 pve-mcp /usr/local/sbin/pve-mcp` and
`install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/`. It expects `ai_ops_key(.pub)`, `broker_key(.pub)`,
`token` and `pve.pem` in `/etc/proxmox-mcp/`.

**3-step workflow:**

```bash
pve-mcp add 121 --ops --compose app=/opt/app --protect /opt/secret        # 1. enroll
pve-mcp status                                                            # 2. overview
pve-mcp check --all                                                       # 3. verify (also: check 121)
```

1. **`pve-mcp add <VMID>`** reads name, IP, `unprivileged` flag and `mpX` mountpoints from the PVE API (mountpoints are
   offered as `--protect` paths). It refuses the gateway itself (`access: none` / own IP) and privileged LXCs, and
   checks TCP 22 first (prints the exact firewall rule `<MCP_IP> -> <CT_IP> TCP 22` if blocked).
   It then prints a ~350-char one-liner to paste **once** into the CT console (`pct enter` / Proxmox web console).
   That one-liner adds a fresh throwaway `ed25519` key (`from="<MCP_IP>"`, `expiry-time` = now + 15 min, `no-pty`, no
   forwarding) and shows the CT's host key fingerprint. Compare that fingerprint with the one `pve-mcp` shows, confirm
   with `j`, and `pve-mcp` pushes `enroll-ct.sh` (and `ct-ops-broker` with `--ops`) and runs it with `--remove-enroll-key`.
   Then it pins the host key in `ct_known_hosts`, writes `targets.json` atomically and runs `check`. The throwaway
   private key only ever exists in a `0700` temp dir on the gateway, and the bootstrap line is deleted from the CT's
   `/root/.ssh/authorized_keys`, even if enrollment fails.
2. **`pve-mcp status [--json]`** shows all LXCs: `VMID NAME IP PVE ZUGANG SSH BROKER SCHUTZ "LETZTER CHECK" "LETZTES AUDIT"`.
3. **`pve-mcp check [<vmid> | --all]`** tests TCP 22, `ai-ops` SSH with the pinned key and (for `ops`) the broker `check`
   verb. It writes `/var/lib/proxmox-mcp/status.json` (`0644`, readable by the MCP tool `list_enrolled_containers`).

**Remove:** `pve-mcp remove <VMID>` runs the same one-liner flow to call `enroll-ct.sh --uninstall` (removes
`ai-ops`/`ai-broker`, wrapper, broker, sudoers, limits and the cron/at deny entries) and then drops the CT from
`targets.json`, `ct_known_hosts` and `status.json`. `--keep-users` only revokes access on the gateway side.

Requirements in the target CT: Debian/Ubuntu, `openssh-server` running, and root key login allowed
(Debian default `PermitRootLogin prohibit-password`). Run `pve-mcp --selftest` for an offline check.

<details><summary>Manual enrollment (without pve-mcp)</summary>

```bash
./enroll-ct.sh --mcp-ip <MCP_GATEWAY_IP> --pubkey "$(cat ai_ops_key.pub)" --protect /mnt/photos \
  [--ops --broker-pubkey "<BROKER_PUBKEY>" --compose app=/opt/app]
```
Then pin the printed host key in `/etc/proxmox-mcp/ct_known_hosts`, register the CT in `targets.json` (see
[targets.example.json](targets.example.json)) and allow TCP `22` only from `<MCP_GATEWAY_IP>` to `<TARGET_CT_IP>`.
</details>

---

## MCP Tools (16 total)

| Category | Tools | Required Access |
|---|---|---|
| **Cluster Monitoring (PVE API)** | `list_nodes`, `list_guests`, `list_storage`, `recent_tasks`, `get_node_health`, `get_host_services`, `get_disk_health`, `get_backup_status`, `get_network_status`, `get_guest_details` | Always available (`PVEAuditor`, read-only) |
| **Enrollment Overview** | `list_enrolled_containers()` | Always available (reads `targets.json`, `status.json`, `audit.jsonl`; no keys) |
| **Unprivileged CT Shell** | `run_in_container(vmid, command)` | `unprivileged` or `ops` (runs as `ai-ops` via `ai-ops-exec`, 60s timeout + stray child cleanup + bounded capture) |
| **Safe Maintenance (`ct-ops-broker`)** | `restart_service(vmid, service)`, `update_container(vmid)`, `compose_action(vmid, project, action, service?)`, `check_container_policy(vmid)` | `ops` (PermitRootLogin stays `no`; separate `broker_key`) |

---

## Self-Tests

```bash
python3 tests/selfcheck.py          # 10 offline broker tests + pve-mcp --selftest
python3 tests/selfcheck.py --live   # Also tests live HTTPS MCP server on the gateway LXC
```

---

## Honest Security Boundaries

No security theater — know exactly what is enforced and where the real boundaries sit:

- **"`unprivileged`" ≠ strictly read-only:** `ai-ops` has an unprivileged shell inside enrolled CTs. It can write to `/tmp` or its own `$HOME`, and it can read any world-readable file *not* listed in `--protect` (including app configs if readable by `other`). Put sensitive directories in `--protect` or mount archives as `ro=1`.
- **The MCP Gateway LXC is the primary trust boundary:** Keep it minimal, lock down port `8443` to your client IP only, and never enroll the gateway LXC itself in `targets.json`.
- **Optional Proxmox API snapshots (`snapshot_before_change`):** Off by default. If enabled, create a dedicated `ai-snap@pve!snap` token scoped strictly to `/vms/<vmid>` with `VM.Snapshot` (never `VM.Snapshot.Rollback`). Note that Proxmox's `VM.Snapshot` privilege technically allows deleting snapshots on that VMID — age-safe retention (>24h) is enforced by `server.py`, not by Proxmox. **Off-host PBS backups remain mandatory.**
- **Bind-mounts & broken updates:** Proxmox snapshots do not cover host bind-mounts (`mpX` with `backup=0`), and `apt upgrade` / `compose up` can still break an app. Rollback is always human-only (`pct stop <ID> && pct rollback <ID> ai-... && pct start <ID>`).
- **Prompt injection:** Log lines or filenames can attempt prompt injection; enforcement lives in `targets.json`, Linux ACLs, and `ct-ops-broker`, never in the LLM prompt.
