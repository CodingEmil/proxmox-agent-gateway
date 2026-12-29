[← Back to the README](../README.md)

# Security model

> [!WARNING]
> **The gateway LXC is the primary trust boundary.** It holds credentials shared across enrolled targets. Keep it minimal, restrict TCP 8443 to trusted clients and never enroll the gateway itself. Anyone with the bearer and network access can exercise the configured tiers.

**Shell access is writable.** `ai-ops` has no sudo or Docker group membership. It can write to `/tmp`, but not to its home, read world-readable configuration and reach services available from the container. Use read-only mounts (`ro=1`) for archives.

**Folder locks are enforced by Linux.** Enrollment rejects symlinks, paths owned by `ai-ops` and parent directories writable by that account. It applies `setfacl -m u:ai-ops:---` to each protected path and tests read denial. Protect alternate paths to the same data separately.

**No detour over the network.** A locked database folder is useless if the AI can log in to the database. Inside the container `ai-ops` is therefore cut off from Docker networks and from the usual database ports (`ai-ops-firewall.service`, nftables). Other ports on `localhost` stay reachable for health checks. Bridges with a name of their own, databases on unusual ports and local Unix sockets are not covered (for Unix sockets, file permissions and database authentication apply). Passwords written directly into a Compose file make the file unreadable for `ai-ops`.

**Log access is a choice per container.** If you answer yes in the wizard, `ai-ops` joins the group `systemd-journal` and can read the journal of its own container, but not the one of the host. Containers connected before this question existed keep their Compose logs, the journal stays locked until you answer it. Logs can contain credentials and personal data that the redaction does not recognize, and they are sent to your AI provider. Through `run_in_container` the AI can read the journal in any encoding, so there the redaction is no barrier. `deny_logs` covers the journal, Compose logs and the log lines of `restart_service`. It also locks the folders in `/var/log`, where many apps write their own logs. It does not cover single files such as `/var/log/dpkg.log`, or folders that appear later.

**Commands have limits.** The forced command `ai-ops-exec` attempts `ulimit -u 64` after the UID switch, applies a 60-second timeout with a 5-second kill grace period and attempts stray-process cleanup. The gateway also bounds capture and serializes work per VMID.

> [!NOTE]
> Linux accounts for `RLIMIT_NPROC` by real UID. Unprivileged LXCs with overlapping UID maps can share accounting for common UIDs. New installations use UID **49150** for `ai-ops` to reduce collisions. The limit is best effort and does not guarantee a separate process budget per LXC.

**Maintenance runs as root inside the target.** A separate key forces `ai-broker` (new UID **49151**) through sudo into `ct-ops-broker`. The broker allowlists verbs and Compose projects. Service restarts use a denylist for protected units. Review what each service or Compose project executes before granting `ops`.

**The AI cannot approve itself.** The website is a separate process with its own user, password and key. The MCP server hands in requests over a Unix socket that offers no way to answer them. The website signs every change: the exact action, the container and an expiry time of ten minutes. The broker in the container checks this signature before it starts anything, and each container has a key of its own. An approval works once. So even a compromised MCP server can change nothing that your rules do not allow. If the website is not running, all changes are refused.

**Every AI has a key of its own.** The website creates it, shows it once and keeps only its SHA-256 hash. The MCP server reads that list for every request, so a blocked key stops working at once. If the list cannot be read, nobody gets in. A key for monitoring only is refused by every tool that can run or change something. All keys share the rules of the website: a key says who is asking, not what is allowed.

**Notes are a memory, and a memory can be poisoned.** An AI that has read a manipulated log could write it into its notes. Notes are therefore given to the AI as information and never as an instruction, they are shown in the history with the name of the writer, and you can correct them. They change nothing about what needs your approval.

**File changes are narrower than root commands.** The broker opens every part of the path without following symbolic links, refuses folders that `ai-ops` can write to, and keeps the old version readable for root only. Before you are asked, the AI learns whether its text occurs in the file, but only for files that `ai-ops` can read itself. A changed file can still run code as root later, for example a cron job. So it needs your password like a root command.

**Commands in VMs have no limits.** The QEMU guest agent runs them with full rights, there is no broker and no locked folder. The right `VM.GuestAgent.Unrestricted` belongs to the token of the website, never to the one of the AI.

**Updates use the same lock.** `pve-mcp upgrade` runs as root on the gateway, signs the new broker with the key of each container and hands it over through the old one. The MCP server cannot do that. The new version comes from this repository on GitHub over HTTPS, like the installer.

**Power, memory, CPU and snapshots use a token that the MCP server does not have.** Its role holds only `VM.Audit`, `VM.PowerMgmt`, `VM.Config.Memory`, `VM.Config.CPU` and `VM.Snapshot`, and `pve-mcp doctor` reports anything beyond that and the extra rights for backups, disks and VMs that you can add. The website process carries out these actions itself after your answer. If the configuration was changed in the meantime, Proxmox refuses the old request. By default the token covers all guests, `pve-mcp guest-control` shows how to limit it to some.

**An approved root command can do everything in that container.** It can read locked folders, and the AI sees the output. The website shows the command exactly as it will run and refuses invisible characters, but it cannot judge it. An AI that controls your signed-in browser could click `Allow` for an app update. Root commands, looser rules and lifting the emergency stop therefore ask for the password again.

**App updates run code from the internet.** `update_app` starts `/usr/bin/update` as root, exactly like you would by typing `update`. It downloads the current script of the community project. The AI can neither choose the script nor pass anything to it, and the broker accepts only an updater of the community scripts that nobody but root can change. Questions get their safe default. An app that insists on an answer has to be updated by hand. The wizard shows the permission in its proposal, `Customize` turns it off.

**Emergency kill-switch & Anti-SSRF.** `pve-mcp freeze` creates `/etc/proxmox-mcp/FREEZE` (`0644 root:root`), the button on the website a file of its own. Both are checked fail-closed via `os.stat` on every SSH/broker call without restarting the gateway (monitoring stays online; running operations are not aborted). Target entries in `targets.json` must be literal IPv4 addresses — hostnames, loopback/link-local ranges, the gateway IP, `PVE_HOST` and discovered cluster node IPs are refused fail-closed.

**Treat tool output as untrusted.** Filenames and logs can contain prompt injections. `sanitize_text()` (byte-identical on gateway and broker) truncates, strips invisible Unicode bidi/zero-width/tag characters and redacts secrets. Keep authorization in `targets.json`, SSH restrictions, ACLs and broker policy. Every SSH/broker call carries a 16-hex `request_id` correlated across gateway `/var/lib/proxmox-mcp/audit.jsonl` and target `/var/log/ct-ops-broker-audit.jsonl`.

## Connections

<img src="../assets/architecture.svg" width="100%" alt="The AI client reaches the gateway over HTTPS. The gateway reads the Proxmox and optional Backup Server APIs and opens SSH only to connected containers. All others refuse a shell.">

- **Monitoring** uses the Proxmox API with a read-only token.
- **Shell access** goes from the gateway directly into the container over SSH, never through the host.
- **Maintenance** uses a second key and a small broker in the container that accepts only fixed actions.
- **Approvals** are made on a website that runs as a user of its own. The part the AI talks to can ask, but not answer.
- **Everything else is refused.** The AI can list a container that is not connected, but cannot open a shell in it.

| From | To | Port |
|---|---|---|
| AI client | Gateway | TCP 8443 |
| Your browser | Website of the gateway | TCP 8444 |
| Gateway | Proxmox VE | TCP 8006 |
| Gateway | Proxmox Backup Server (optional) | TCP 8007 |
| Gateway | Connected containers | TCP 22 |

## Comparison

Compare the **execution path** when choosing a deployment. Individual projects may offer additional modes.

| Approach | How it reaches the workload | Trust placed in the gateway |
|---|---|---|
| API only · Docker `proxmox-mcp` variants, [Proximo](https://github.com/john-broadway/proximo) | Cluster monitoring and lifecycle control via API | Token privileges determine scope. API-only monitoring provides no in-container maintenance shell. |
| Host SSH · [ProxmoxMCP-Plus](https://github.com/im-xiangda-li/ProxmoxMCP-Plus) (commands are optional), [husniadil/proxmox-mcp-server](https://github.com/husniadil/proxmox-mcp-server), [lidless-labs/proxmox-mcp](https://github.com/lidless-labs/proxmox-mcp) | SSH to the hypervisor, then `pct exec` | An SSH credential with root or `pct exec` rights extends the impact of compromise to the host or all its containers. |
| **proxmox-agent-gateway** | Read-only monitoring API plus direct SSH to each enrolled LXC | Gateway holds target keys. Linux ACLs restrict shell access and an optional broker handles privileged work. |

## What can the AI really read?

After connecting a container and then once a day, the gateway checks this by itself, with the rights of the AI but without the AI. It looks for readable passwords and private keys, photos, documents, databases, backups, passwords in command lines and access to Docker. It reports only the kind, the folder and a number. The page **AI access** shows it for all containers and can start the check at once. The page of a container shows the details, with the command for locking or a button for what is intended. The AI only learns which kinds were found, not where.

A result without findings is no guarantee. The check knows typical places and file names, looks only at a part of very large folders, does not search all of `/etc`, and does not test whether a local service answers without a login. An approved root command can still read everything.
