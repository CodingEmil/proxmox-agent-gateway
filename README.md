<p align="center">
  <img src="assets/hero-banner.jpg" width="100%" alt="proxmox-pi-agent — Host-free Proxmox MCP gateway and container shell">
</p>
<p align="center">
  <img src="https://img.shields.io/badge/Proxmox-VE-E57000?logo=proxmox&logoColor=white" alt="Proxmox VE">
  <img src="https://img.shields.io/badge/MCP-2025--06--18-4766B0" alt="MCP 2025-06-18">
  <img src="https://img.shields.io/badge/Host_files-0-087F70" alt="Zero host files">
  <img src="https://img.shields.io/badge/Linux-POSIX_ACLs-087F70" alt="Linux POSIX ACLs">
  <img src="https://img.shields.io/badge/CLI_%2B_broker-Python_stdlib-3776AB" alt="Python standard library CLI and broker">
  <img src="https://img.shields.io/badge/Offline_tests-12_%2B_14_%2B_15-6555A5" alt="12 broker, 14 CLI and 15 server, PBS and add-ct tests">
</p>
<p align="center">
  <a href="#why-this-exists">Why this exists</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#tools">Tools</a> ·
  <a href="#security-model">Security model</a> ·
  <a href="#comparison">Comparison</a> ·
  <a href="#self-tests">Self-tests</a>
</p>

# proxmox-pi-agent

**Monitor the cluster. Open a shell only where you choose.** A dedicated LXC gives MCP clients read-only Proxmox visibility, direct SSH into enrolled containers and optional maintenance tools. **Zero files and zero SSH on the Proxmox host.**

## Why this exists

A backup report needs the cluster API. Diagnosing a full filesystem needs a command inside the affected container. Restarting an application needs more privilege still. Give each container just the access it needs.

| Access in `targets.json` | What the client can do | Example |
|---|---|---|
| Missing or `none` | See API inventory only for that guest | Check backup coverage for `media` |
| `unprivileged` | Also run commands as `ai-ops` | Run `df -h` inside `web` |
| `ops` | Also invoke specific maintenance actions through a separate key | Restart a service inside `app` |

## Comparison

Compare the **execution path** when choosing a deployment. Individual projects may offer additional modes.

| Approach | How it reaches the workload | Trust placed in the gateway |
|---|---|---|
| API only · [ProxmoxMCP-Plus](https://github.com/RekklesNA/ProxmoxMCP-Plus), Docker `proxmox-mcp` variants, [Proximo](https://github.com/john-broadway/proximo) | Cluster monitoring and lifecycle control via API | Token privileges determine scope. API-only monitoring provides no in-container maintenance shell. |
| Host SSH · [husniadil/proxmox-mcp-server](https://github.com/husniadil/proxmox-mcp-server), [lidless-labs/proxmox-mcp](https://github.com/lidless-labs/proxmox-mcp) | SSH to the hypervisor, then `pct exec` | A root SSH credential extends the impact of compromise to the host. |
| **proxmox-pi-agent** | Read-only monitoring API plus direct SSH to each enrolled LXC | Gateway holds target keys. Linux ACLs restrict shell access and an optional broker handles privileged work. |

## Architecture

<img src="assets/security-layers.jpg" width="100%" alt="An MCP client connects over HTTPS to the gateway LXC. The gateway queries the Proxmox API and opens SSH only to enrolled containers. Unenrolled containers deny shell access.">

**Discovery never grants a shell.** The gateway can list every visible VM and LXC over TCP 8006. Only a matching VMID and access tier unlock direct SSH. Across VLANs, allow gateway → target TCP 22. The target needs no route back to fetch installation scripts. On a multihomed gateway, set `MCP_IP` to the source IP the target sees if it differs from the route to Proxmox.

### How a container is connected

```mermaid
sequenceDiagram
    actor Admin as Operator
    participant PVE as Proxmox host shell
    participant GW as Gateway LXC
    participant CT as Target LXC
    Admin->>PVE: add-ct.sh, pick a container
    PVE->>GW: pct exec: check guest, create 15-minute key
    GW-->>PVE: Public key
    PVE->>CT: pct exec: install key, read host key fingerprint
    PVE->>GW: pct exec: start wizard with fingerprint
    GW->>CT: Verify host key, scan folders and Compose projects (read-only)
    GW-->>Admin: Suggest rights, projects and folders to lock
    Admin->>GW: Adjust and confirm
    GW->>CT: Run enroll-ct.sh, create users, set ACLs, remove key
    GW->>GW: Save targets.json and ct_known_hosts
    GW->>CT: Test shell and optional broker
```

Without host access, `pve-mcp add` runs the same wizard on the gateway. You paste one line into the target console and compare its fingerprint yourself.

The temporary root key is restricted to the gateway IP, with forwarding and PTY disabled. Its private half stays in a `0700` directory on the gateway. It is removed after setup, on errors and when you abort the wizard. If you paste the line but never confirm the fingerprint, it stays in `authorized_keys` and expires after 15 minutes.

`add-ct.sh` stores nothing on the host and opens no access to it. It runs as root there, so read it first. Replies from the gateway are validated as data and never executed.

## Live CLI experience

Run `pve-mcp status` on the gateway. This example uses the CLI’s German labels and documentation addresses.

```text
VMID  NAME         IP             PVE      ZUGANG        SSH  BROKER  SCHUTZ  LETZTER CHECK     LETZTES AUDIT
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
110   web          198.51.100.10  running  unprivileged  ✓    ·       1       2026-05-04 09:42  2026-05-04 09:40 exec ok
121   app          198.51.100.20  running  ops           ✓    ✓       2       2026-05-04 09:42  -
130   media        198.51.100.30  running  -             ·    ·       -       -                 -
199   proxmox-mcp  192.0.2.157    running  none (self)   ·    ·       0       -                 -

4 LXCs gesamt  •  2 verbunden (1 ops, 1 unprivileged)  •  2 isoliert
```

**Zugang** shows the access tier, **Schutz** counts protected paths and **verbunden** counts enrolled targets. SSH and broker results come from the last check. Use `status --json` for automation.

```bash
pve-mcp add                                                         # 1. Connect a container (guided)
pve-mcp status                                                      # 2. Inspect
pve-mcp check --all                                                 # 3. Verify targets
pve-mcp doctor                                                      # 4. Verify gateway trust spine
pve-mcp pbs-init                                                    # Optional: connect Proxmox Backup Server (read-only)
pve-mcp freeze --reason "incident"                                  # Emergency kill-switch (pve-mcp unfreeze to restore)
pve-mcp client-config claude-code                                   # Safe client snippet (never prints bearer)
pve-mcp token-help                                                  # Least-privilege pveum commands
```

To retire a target, run `pve-mcp remove 121` and confirm the temporary-key uninstall. This removes the target accounts and helpers, then clears gateway policy, host pin and status. Existing ACL entries can remain. **`--keep-users` clears only the gateway records** and leaves authorized keys in place.

## Quickstart

### 1. Prepare the gateway LXC

Use a dedicated **unprivileged Debian 13 LXC** with systemd. Run these commands as root from a fresh checkout inside the gateway.

```bash
apt-get update
apt-get install -y python3-venv openssh-client nftables openssl
install -d -m 0755 /etc/proxmox-mcp /opt/proxmox-mcp
python3 -m venv /opt/proxmox-mcp
/opt/proxmox-mcp/bin/pip install 'mcp>=1,<2' uvicorn
install -m 0644 server.py /opt/proxmox-mcp/
install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/
install -m 0755 pve-mcp proxmox-mcp-filter /usr/local/sbin/
ln -sf /usr/local/sbin/pve-mcp /usr/bin/pve-mcp   # `pct enter` has no /usr/local/sbin in PATH
install -m 0644 proxmox-mcp.service /etc/systemd/system/
install -m 0640 env.example /etc/proxmox-mcp/env
```

Edit [env](env.example) with the Proxmox IP, certificate hostname, token ID and gateway IP. Set `MCP_ALLOWED_HOSTS` to accepted HTTP host and port pairs and `MCP_ALLOWED_CLIENTS` to trusted IPv4 addresses. Keep loopback enabled for live tests. The service runs [proxmox-mcp-filter](proxmox-mcp-filter) before startup to restrict inbound traffic with nftables.

On a **new installation only**, generate the bearer and two distinct key pairs. The [systemd unit](proxmox-mcp.service) loads both private keys even if no target uses `ops`.

```bash
(
  cd /etc/proxmox-mcp || exit 1
  umask 077
  openssl rand -hex 32 > bearer
  ssh-keygen -q -t ed25519 -N '' -f ai_ops_key
  ssh-keygen -q -t ed25519 -N '' -f broker_key
)
```

Supply the remaining files under `/etc/proxmox-mcp/` before starting the service.

| File | Contents |
|---|---|
| `token` | Secret value of a read-only `PVEAuditor` API token. Its ID goes in `PVE_TOKEN_ID`. |
| `pve.pem` | Verified trust anchor for the Proxmox API certificate |
| `server.crt` and `server.key` | Gateway TLS certificate chain and matching private key. Include the gateway IP and loopback IP in the certificate SANs for live testing. |
| `mcp-ca.crt` | Gateway CA certificate for clients and the live test |

Keep secrets root-only (`0600`). The dynamic service user needs read access to public certificates, `targets.json` and `ct_known_hosts`. The CLI creates the latter two on enrollment. Use [targets.example.json](targets.example.json) as a schema reference only.

```bash
systemctl daemon-reload
systemctl enable --now proxmox-mcp.service
systemctl status proxmox-mcp.service
```

### 2. Enroll a target LXC

Use an unprivileged Debian or Ubuntu container that allows root **public-key** login, which is the default. Run this in the **Proxmox host shell**:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-pi-agent/master/add-ct.sh)"
```

It finds the gateway, lets you pick a container, installs OpenSSH if needed and starts the wizard:

```text
? Welche Ordner soll die KI NICHT lesen dürfen?
  ↑↓ bewegen  •  Leertaste umschalten  •  a alle  •  Enter weiter  •  q Abbruch

› ■ gesperrt /home/max    Benutzerdaten
  ■ gesperrt /mnt/photos  eingebundener Speicher
  ■ gesperrt /opt/vault   enthält Geheimnisse (.env, Schlüssel)
  □ offen    /opt/web     App-Daten
```

Mounted storage, home directories and folders with readable secrets are preselected. Folders marked `□ offen` keep their normal Linux permissions. The wizard also asks for the access tier and finds Compose projects. Run it again for the same container to change or unlock something.

| Situation | Command |
|---|---|
| Gateway and target on different nodes, or no host access | `pve-mcp add` on the gateway |
| Several gateways on one host | Append `_ 121 --gateway 199` |
| No questions about rights and folders | `pve-mcp add 121 --ops --compose app=/opt/app --protect /opt/secret --yes` |

- A folder that overlaps a managed Compose project cannot be locked as a whole. Its `.env`, `*.key` and `*.pem` files are locked individually, up to two levels deep.
- Bind mounts owned by a host user cannot be locked from inside the container. The wizard warns you. Use host permissions instead.
- `--ip 198.51.100.10` helps if discovery fails, `--deny-logs` disables broker Compose logs.
- Privileged LXCs, the gateway itself and entries marked `none` are rejected.
- If the final check fails, the entry is already saved. Fix connectivity or policy and repeat `pve-mcp check 110`.

<details>
<summary>Manual enrollment without temporary root SSH</summary>

Copy `enroll-ct.sh` and the gateway’s `ai_ops_key.pub` into a working directory on the target. Run as root inside that LXC.

```bash
bash enroll-ct.sh --mcp-ip 192.0.2.157 \
  --pubkey "$(cat ai_ops_key.pub)" --protect /opt/secret
```

For maintenance, place `ct-ops-broker` and `broker_key.pub` alongside the installer and append `--ops --broker-pubkey "$(cat broker_key.pub)" --compose app=/opt/app`. Never copy private keys.

On the gateway, verify and pin the reported key as `<target-ip> ssh-ed25519 <key>` in `ct_known_hosts`. Register the VMID, host, tier and matching policy in `targets.json`, then run `pve-mcp check 110`.

</details>

### 3. Connect an MCP client

| Setting | Value |
|---|---|
| Transport | Streamable HTTP over TLS |
| Endpoint | `https://<GATEWAY_IP>:8443/mcp` |
| Header | `Authorization: Bearer <contents-of-bearer>` |
| Trust | Install the gateway CA in the client’s trust store |

Call `list_nodes()` to verify API access, then `list_enrolled_containers()` to inspect policy. Try `run_in_container(110, "id")` and verify the identity is `ai-ops`.

For Claude Code, Cursor, VS Code and Claude Desktop, `pve-mcp client-config <client>` prints a ready-made configuration.

## Tools

All **24 tools** require an authenticated MCP connection and carry standard MCP `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). `vmid` is an integer. Other arguments are strings unless noted.

### Cluster monitoring · 15

| Signature | Result | Access |
|---|---|---|
| `list_nodes()` | Node state, CPU and memory | `PVEAuditor` |
| `list_guests()` | VMs and LXCs with resource usage | `PVEAuditor` |
| `list_storage()` | Storage capacity and usage by node | `PVEAuditor` |
| `recent_tasks()` | Up to 30 visible tasks (UPID included only for failed/warning tasks) | `PVEAuditor` |
| `get_node_health()` | PVE version, kernel, load, RAM, swap, rootfs and cached pending updates (if permitted; `None` under stock `PVEAuditor`) | `PVEAuditor` |
| `get_host_services()` | Host service states | `PVEAuditor` |
| `get_host_diagnostics(node)` | Estimated boot time, missing CPU samples over 24 hours, up to six pre-boot RRD averages and up to 128 PCI devices | `PVEAuditor` |
| `get_host_journal(node, window="pre_boot", max_lines=80)` | Selected kernel, storage and shutdown messages from the hour before estimated boot or the last hour (`recent`), up to 100 lines | Existing `Sys.Syslog` on that node, otherwise unavailable |
| `get_disk_health()` | Disk health, wear and ZFS pools | `PVEAuditor` |
| `get_disk_smart(node, disk)` | SMART attributes or text for a physical `devpath` from `get_disk_health()` | `PVEAuditor` |
| `get_backup_status()` | Jobs, uncovered guests, up to 30 recent backup runs, latest backup age/PBS verification per VMID, `partial`, `errors` and `storages_checked` | `PVEAuditor` |
| `get_network_status()` | Interfaces and bridges | `PVEAuditor` |
| `get_guest_details(vmid)` | Filtered configuration including numbered devices, mounts, disks and interfaces, metrics and snapshots | `PVEAuditor` |
| `get_failed_task_log(node, upid, max_lines=100)` | Bounded, redacted tail log for a stopped task with `exitstatus != OK` (marked untrusted) | `PVEAuditor` |
| `get_guest_metrics(vmid, timeframe="day")` | Server-aggregated RRD trends (`min`/`avg`/`max`/`last`) for `hour`, `day` or `week` | `PVEAuditor` |

#### Investigating a reboot without host changes

Start with `list_nodes()` and `get_host_diagnostics(node)`. The boot estimate uses the node clock and uptime. RRD timestamps are Unix seconds. Missing CPU samples can also indicate a monitoring gap. They cannot distinguish power loss from a lockup. For GPU issues, compare PCI inventory with `devN`, `mpN` and `hostpciN` in `get_guest_details(vmid)`. These fields describe configuration. They cannot confirm host device files or their permissions.

The gateway uses the existing monitoring token for GET requests. Keep its audit-only scope. If the [Proxmox syslog API](https://github.com/proxmox/pve-manager/blob/master/PVE/API2/Nodes.pm) denies access, `get_host_journal` returns `available=false`. There is no SSH or privileged fallback. Where already permitted, the gateway filters the last 500 journal rows by source and applies best-effort redaction. Treat returned logs as sensitive. The time window can miss a previous boot, especially after extended downtime or when the journal is volatile.

If `get_backup_status()` reports `partial=true`, review `errors` and `storages_checked` before assessing coverage. An empty inventory does not rule out backups on inaccessible storage. Cross-check with `get_pbs_backups()` when available.

### Proxmox Backup Server monitoring (optional) · 3

Enabled when configured via `pve-mcp pbs-init` (returns `{"configured": false}` on PVE-only deployments). Structurally GET-only in `server.py` and verified by `pve-mcp doctor` to hold only `*.Audit` privileges (never `Datastore.Read`, `Datastore.Prune` or `Sys.Modify`).

| Signature | Result | Access |
|---|---|---|
| `get_pbs_status()` | PBS version, resources, cached pending updates (GET-only), datastores, GC/verify/prune/sync jobs, failed tasks (7d) and disks/ZFS | PBS `Audit` |
| `get_pbs_backups(vmid=None)` | Server-summarized backup coverage, verification issues and uncovered PVE guests across stores/namespaces, or latest 10 snapshots for one `vmid` | PBS `Audit` |
| `get_pbs_task_log(upid, max_lines=100)` | Bounded, redacted tail log for a stopped PBS task with `exitstatus != OK` (marked untrusted) | PBS `Audit` |

To remove PBS integration later: `rm -f /etc/systemd/system/proxmox-mcp.service.d/pbs.conf /etc/proxmox-mcp/pbs_token /etc/proxmox-mcp/pbs.pem`, remove `PBS_*` from `/etc/proxmox-mcp/env`, then run `systemctl daemon-reload && systemctl restart proxmox-mcp.service`.

### Enrollment overview · 1

| Signature | Result | Access |
|---|---|---|
| `list_enrolled_containers()` | Policy, protected paths, projects, last check and last audit event | Gateway records only |

### Unprivileged CT shell · 1

| Signature | Result | Access |
|---|---|---|
| `run_in_container(vmid, command)` | Exit code, `request_id` and bounded output as `ai-ops`. Maximum 2,000 command characters. Blocked during `FREEZE`. | `unprivileged` or `ops` |

### Safe maintenance broker · 4

| Signature | Action | Access |
|---|---|---|
| `restart_service(vmid, service)` | Restart a systemd service subject to protected-unit and alias checks | `ops` |
| `update_container(vmid, dry_run=False)` | Noninteractive `apt-get update` & `upgrade` with pre/post `systemctl --failed` diff (`dry_run=True` runs read-only `apt-get -s upgrade`) | `ops` |
| `compose_action(vmid, project, action, service="", dry_run=False)` | Run `ps`, `logs`, `pull`, `up` or `restart` with pre/post service & container diff (`dry_run=True` previews images & running services without leaking `.env`) | `ops` |
| `check_container_policy(vmid)` | Check account groups, ACLs, parent directories and Compose permissions | `ops` |

### MCP prompts & resources · 3 + 2

- **Prompts:** `cluster_health_check`, `backup_audit`, `triage_ct_disk_full(vmid)` (read-only guided workflows).
- **Resources:** `audit://recent` (last 50 sanitized gateway audit events, `cmd_preview` omitted) and `targets://policy` (sanitized enrollment tiers, limits and `FREEZE` state — zero secrets or compose directories).

## Security model

> [!WARNING]
> **The gateway LXC is the primary trust boundary.** It holds credentials shared across enrolled targets. Keep it minimal, restrict TCP 8443 to trusted clients and never enroll the gateway itself. Anyone with the bearer and network access can exercise the configured tiers.

**Shell access is writable.** `ai-ops` has no sudo or Docker group membership by default. It can write to its home and `/tmp`, read world-readable configuration and reach services available from the container. Use read-only mounts (`ro=1`) for archives.

**Folder locks are enforced by Linux.** Enrollment rejects symlinks, paths owned by `ai-ops` and parent directories writable by that account. It applies `setfacl -m u:ai-ops:---` to each protected path and tests read denial. Protect alternate paths to the same data separately.

**Commands have limits.** The forced command `ai-ops-exec` attempts `ulimit -u 64` after the UID switch, applies a 60-second timeout with a 5-second kill grace period and attempts stray-process cleanup. The gateway also bounds capture and serializes work per VMID.

> [!NOTE]
> Linux accounts for `RLIMIT_NPROC` by real UID. Unprivileged LXCs with overlapping UID maps can share accounting for common UIDs. New installations use UID **49150** for `ai-ops` to reduce collisions. The limit is best effort and does not guarantee a separate process budget per LXC.

**Maintenance runs as root inside the target.** A separate key forces `ai-broker` (new UID **49151**) through sudo into `ct-ops-broker`. The broker allowlists verbs and Compose projects. Service restarts use a denylist for protected units. Review what each service or Compose project executes before granting `ops`.

**Emergency kill-switch & Anti-SSRF.** `pve-mcp freeze` creates `/etc/proxmox-mcp/FREEZE` (`0644 root:root`), checked fail-closed via `os.stat` on every SSH/broker call without restarting the gateway (monitoring stays online; running operations are not aborted). Target entries in `targets.json` must be literal IPv4 addresses — hostnames, loopback/link-local ranges, the gateway IP, `PVE_HOST` and discovered cluster node IPs are refused fail-closed.

**Treat tool output as untrusted.** Filenames and logs can contain prompt injections. `sanitize_text()` (byte-identical on gateway and broker) truncates, strips invisible Unicode bidi/zero-width/tag characters and redacts secrets. Keep authorization in `targets.json`, SSH restrictions, ACLs and broker policy. Every SSH/broker call carries a 16-hex `request_id` correlated across gateway `/var/lib/proxmox-mcp/audit.jsonl` and target `/var/log/ct-ops-broker-audit.jsonl`.

### Optional pre-change snapshots

Fresh enrollments default to `snapshot_before_change: false`. Enable it per VMID for package updates and Compose `pull` or `up`. A failed snapshot or a locked container (`lock` set) stops the operation fail-closed.

1. Scope a separate token to `/vms/<vmid>` with `VM.Snapshot` and `VM.Audit` (see `pve-mcp token-help`). Never grant `VM.Snapshot.Rollback`. Set `PVE_SNAP_TOKEN_ID` if the ID differs from `ai-snap@pve!snap`.
2. Store the secret in `/etc/proxmox-mcp/snap_token`. Add `LoadCredential=snap_token:/etc/proxmox-mcp/snap_token` under `[Service]` in a systemd drop-in, reload systemd and restart the gateway service.
3. Set the target flag to `true`. The gateway prunes matching `ai-` snapshots beyond `keep_snapshots` (default 5) only when at least 24 hours old, and skips pruning if `protection=1` is set on the guest. **Proxmox permits deletion with `VM.Snapshot`.** The age check lives in `server.py`.

> [!WARNING]
> **Keep off-host PBS backups and back up bind mounts separately.** Container snapshots exclude host bind mounts. Package upgrades and Compose deployments can break applications. Rollback stays human-only. An administrator can stop the CT, run `pct rollback <VMID> <snapshot>` and start it again from the Proxmox console.

## Self-tests

Run from the checkout on Linux or WSL. The standalone CLI check also works without a live cluster.

```bash
python3 tests/selfcheck.py          # 12 broker, 14 CLI, 14 server and 1 add-ct checks
pve-mcp --selftest                  # Installed CLI only (14 checks)
python3 tests/selfcheck.py --live   # Offline suite + gateway HTTPS checks (24 tools, 3 prompts, 2 resources)
```

| Suite | Coverage |
|---|---|
| **Broker · 12** | Disabled operations, protected services and aliases, Compose input and log policy, writable directories, failed parent checks, forbidden verbs, bounded output, stealth-Unicode stripping & `server.py` parity, `request_id` correlation & log-injection rejection, exclusive locking, `plan-update` simulation, NDJSON/array `compose ps` & pre/post `service_diff` |
| **CLI · 14** | Atomic target and host-key updates, bootstrap restrictions, status rendering, self and privileged guest refusal, enrollment parsing and fingerprints, latest audit lookup, terminal behavior, `FREEZE` fail-closed handling, Anti-SSRF blocked IPs, `client-config` (no bearer leak), `token-help`, PBS setup and wizard suggestions |
| **Server · 14** | UPID validation, PBS monitoring, partial backup results, PCI and guest device fields, SMART disk validation, journal filtering and permission denial |
| **add-ct · 1** | Forged gateway replies never reach another container, temporary key is always removed (Linux only) |
| **Live** | Missing bearer rejection, MCP initialization, exact 24-tool inventory + annotations, monitoring & RRD calls, invalid VMID/UPID and unenrolled shell denial, 3 prompts and 2 resources (`audit://recent`, `targets://policy`) |

Run `--live` on the gateway with access to `bearer` and `mcp-ca.crt`. It uses loopback port 8443, expects at least one visible guest and assumes VMID `999999` is unenrolled.

## Repository layout

| Location | Role |
|---|---|
| [server.py](server.py) · [service](proxmox-mcp.service) · [filter](proxmox-mcp-filter) | HTTPS gateway, systemd credentials and nftables |
| [pve-mcp](pve-mcp) · [enroll-ct.sh](enroll-ct.sh) · [ct-ops-broker](ct-ops-broker) | Gateway CLI, target installer and privileged maintenance |
| [env.example](env.example) · [targets.example.json](targets.example.json) | Gateway configuration and per-VMID policy |
| [add-ct.sh](add-ct.sh) | One-command onboarding from the Proxmox host shell |
| [tests/selfcheck.py](tests/selfcheck.py) | Offline and live verification |

## License

[MIT](LICENSE)
