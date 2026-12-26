[← Back to the README](../README.md)

# Tools

All **49 tools** require an authenticated MCP connection and carry standard MCP `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). `vmid` is an integer. Other arguments are strings unless noted.

## Cluster monitoring · 15

| Signature | Result | Access |
|---|---|---|
| `list_nodes()` | Node state, CPU and memory | `PVEAuditor` |
| `list_guests()` | VMs and LXCs with resource usage | `PVEAuditor` |
| `list_storage()` | Storage capacity and usage by node | `PVEAuditor` |
| `recent_tasks()` | Up to 30 visible tasks (UPID included only for failed/warning tasks) | `PVEAuditor` |
| `get_node_health()` | PVE version, kernel, load, RAM, swap, rootfs and cached pending updates (if permitted; `None` under stock `PVEAuditor`) | `PVEAuditor` |
| `get_host_services()` | Host service states | `PVEAuditor` |
| `get_host_diagnostics(node)` | Estimated boot time, missing CPU samples over 24 hours, up to six pre-boot RRD averages and up to 128 PCI devices | `PVEAuditor` |
| `get_host_journal(node, window="pre_boot", max_lines=80, service="", hours=1)` | Newest journal lines of the last 1 to 24 `hours` before the estimated boot or before now (`recent`), up to 200 lines, optionally of one `service`. Lines that look like secrets are left out and counted in `redacted_lines` | `Sys.Syslog` on that node, otherwise unavailable. `pve-mcp host-logs` shows how to allow it |
| `get_disk_health()` | Disk health, wear and ZFS pools | `PVEAuditor` |
| `get_disk_smart(node, disk)` | SMART attributes or text for a physical `devpath` from `get_disk_health()` | `PVEAuditor` |
| `get_backup_status()` | Jobs, uncovered guests, up to 30 recent backup runs, latest backup age/PBS verification per VMID, `partial`, `errors` and `storages_checked` | `PVEAuditor` |
| `get_network_status()` | Interfaces and bridges | `PVEAuditor` |
| `get_guest_details(vmid)` | Filtered configuration including numbered devices, mounts, disks and interfaces, metrics and snapshots | `PVEAuditor` |
| `get_failed_task_log(node, upid, max_lines=100, first_line=0)` | End of the redacted log of a stopped task with `exitstatus != OK`, plus earlier lines with errors or warnings. `first_line=1` reads all of it, part by part (marked untrusted) | `PVEAuditor` |
| `get_guest_metrics(vmid, timeframe="day")` | Server-aggregated RRD trends (`min`/`avg`/`max`/`last`) for `hour`, `day`, `week` or `month`. For LXCs also disk growth per day and days until full | `PVEAuditor` |

### Investigating a reboot without host changes

Start with `list_nodes()` and `get_host_diagnostics(node)`. The boot estimate uses the node clock and uptime. RRD timestamps are Unix seconds. Missing CPU samples can also indicate a monitoring gap. They cannot distinguish power loss from a lockup. For GPU issues, compare PCI inventory with `devN`, `mpN` and `hostpciN` in `get_guest_details(vmid)`. These fields describe configuration. They cannot confirm host device files or their permissions.

The gateway uses the existing monitoring token for GET requests. Keep its audit-only scope. If the [Proxmox syslog API](https://github.com/proxmox/pve-manager/blob/master/PVE/API2/Nodes.pm) denies access, `get_host_journal` returns `available=false`. There is no SSH or privileged fallback. Where permitted, the gateway reads the last 500 journal rows, for one service up to 10,000, and applies best-effort redaction. Treat returned logs as sensitive. The time window can miss a previous boot, especially after extended downtime or when the journal is volatile.

If `get_backup_status()` reports `partial=true`, review `errors` and `storages_checked` before assessing coverage. An empty inventory does not rule out backups on inaccessible storage. Cross-check with `get_pbs_backups()` when available.

## Proxmox Backup Server monitoring (optional) · 3

Enabled when configured via `pve-mcp pbs-init` (returns `{"configured": false}` on PVE-only deployments). Structurally GET-only in `server.py` and verified by `pve-mcp doctor` to hold only `*.Audit` privileges (never `Datastore.Read`, `Datastore.Prune` or `Sys.Modify`).

| Signature | Result | Access |
|---|---|---|
| `get_pbs_status()` | PBS version, resources, cached pending updates (GET-only), datastores, GC/verify/prune/sync jobs, failed tasks (7d) and disks/ZFS | PBS `Audit` |
| `get_pbs_backups(vmid=None)` | Server-summarized backup coverage, verification issues and uncovered PVE guests across stores/namespaces, or latest 10 snapshots for one `vmid` | PBS `Audit` |
| `get_pbs_task_log(upid, max_lines=100, first_line=0)` | The same for a stopped PBS task with `exitstatus != OK` (marked untrusted) | PBS `Audit` |

To remove PBS integration later: `rm -f /etc/systemd/system/proxmox-mcp.service.d/pbs.conf /etc/proxmox-mcp/pbs_token /etc/proxmox-mcp/pbs.pem`, remove `PBS_*` from `/etc/proxmox-mcp/env`, then run `systemctl daemon-reload && systemctl restart proxmox-mcp.service`.

## Overview and memory · 5

| Signature | Result | Access |
|---|---|---|
| `list_enrolled_containers()` | Policy, protected paths, projects, last check, last audit event and `frozen` | Gateway records only |
| `get_open_problems(refresh=False)` | What the gateway has found, worst first, and how much waits for you. `refresh=True` looks again now | Gateway records only |
| `get_report(days=30)` | Changes and their outcome, problems found and solved, tests of backups | Gateway records only |
| `get_notes(vmid=0)` | Notes about a guest or the whole server | Gateway records only |
| `save_notes(vmid, text)` | Replace these notes, up to 4,000 characters. Shown in the history | Not for keys that may only monitor |

## Unprivileged CT shell · 1

| Signature | Result | Access |
|---|---|---|
| `run_in_container(vmid, command)` | Exit code, `request_id` and bounded output as `ai-ops`. Reads the system journal with `journalctl` if you allowed it. Maximum 2,000 command characters, long output keeps the end. Blocked during `FREEZE`. | `unprivileged` or `ops` |

## Safe maintenance broker · 15

All changes follow the rules on the [website](website.md). If one has to wait for you, the tool returns `state: waiting_for_approval` with a `job_id`.

| Signature | Action | Access |
|---|---|---|
| `restart_service(vmid, service)` | Restart a systemd service subject to protected-unit and alias checks. Looks again after 5 seconds: `healthy=false` reports a failure or crash loop, with the last log lines if journal access is allowed | `ops` |
| `update_container(vmid, dry_run=False)` | Noninteractive `apt-get update` & `upgrade` with pre/post `systemctl --failed` diff (`dry_run=True` runs read-only `apt-get -s upgrade`) | `ops` |
| `update_app(vmid, dry_run=False)` | Run the official updater of an app installed with a [community script](https://community-scripts.org), with old and new versions in the result. Only if you allowed it for this container (`dry_run=True` shows the app and its versions) | `ops` |
| `compose_action(vmid, project, action, service="", dry_run=False, since="", lines=80)` | Run `ps`, `logs`, `pull`, `up` or `restart` with pre/post service & container diff (`dry_run=True` previews images & running services without leaking `.env`). `since` (`30m`, `24h`) and `lines` (up to 500) apply to `logs` | `ops` |
| `container_health(vmid)` | Failed services, Docker containers with problems, file systems and how often memory ran out | `ops` |
| `docker_status(vmid)` | All Docker containers, also outside registered projects: state, exit code, OOM kill, restarts, health. Never environment variables | `ops` |
| `disk_usage(vmid, path="/")` | Largest folders and files below `path` seen as root (names and sizes only), free space, inodes, journal and Docker usage. Skips locked folders, also when they are bind-mounted at a second path, and hides names inside `/root` and `/home/<user>` | `ops` |
| `cleanup(vmid, target, dry_run=True)` | Free space in `apt` (package cache), `journal` (archived logs older than 14 days, only with journal access) or `docker` (untagged images and build cache, never volumes). After a Compose update the previous image is untagged: cleaning up removes the local way back. Only previews unless `dry_run=False` | `ops` |
| `repair_packages(vmid)` | Finish an interrupted package update (`dpkg --configure -a`, `apt-get -f install`), never removes packages | `ops` |
| `job_status(vmid, job_id="")` | State of a change that waits for approval or takes long: `waiting_for_approval`, `running`, `finished` with the full result, `denied`, `expired` or `interrupted`. Waits up to 40 seconds. Without `job_id` it reports the last job | `ops` |
| `run_as_root(vmid, command, reason)` | Ask for one command as root, for example to edit a configuration file. Runs only after you have read and allowed exactly this command on the website | `ops` + approval |
| `edit_config(vmid, path, old_text, new_text, reason)` | Replace one passage of a text file as root, or create a file. You see both texts. The old version is kept for the undo button. Symbolic links are not followed. Locked folders, accounts, SSH, sudo and the files of the gateway are refused | `ops` + approval |
| `set_service(vmid, service, action, reason)` | `start`, `stop`, `enable` or `disable` a service. Protected units as in `restart_service` | `ops` + approval |
| `install_packages(vmid, packages, reason)` | Install up to 20 packages with apt, never removes one. Runs as a job | `ops` + approval |
| `check_container_policy(vmid)` | Check account groups, ACLs, parent directories and Compose permissions | `ops` |

**Long changes run as jobs.** `update_container`, `update_app`, `repair_packages`, `install_packages`, `run_as_root` and Compose `pull` and `up` run in their own systemd unit inside the container, for up to one hour, app updates for up to three. They survive a lost connection and a restart of the gateway. The tool waits up to 40 seconds and returns the result, or `state: running` with a `job_id` for `job_status`. While a job runs, the broker refuses other changes in that container. `pve-mcp freeze` does not stop a running job.

## Containers and VMs from the outside · 10

| Signature | Action | Access |
|---|---|---|
| `guest_power(vmid, action, reason)` | `start`, `shutdown`, `reboot` or `stop` (like pulling the plug) a container or VM, also one that is not connected | approval |
| `set_guest_resources(vmid, reason, memory_mib=0, cores=0)` | Change memory and CPU cores. `after_restart: true` means a VM needs a restart | approval |
| `guest_snapshot(vmid, action, reason, name="")` | `create` a snapshot, which is deleted after three days, or `rollback` to one | approval, rollback with password |
| `guest_backup(vmid, storage, reason)` | Start a backup to an allowed storage | approval + extra right |
| `test_backup(vmid, reason)` | Restore the newest backup as a copy without network, start it, delete it | approval + extra rights |
| `grow_disk(vmid, disk, add_gib, reason)` | Make a disk 1 to 100 GiB larger | approval + extra right |
| `set_start_at_boot(vmid, on, reason)` | Start with the Proxmox host or not | approval + extra right |
| `create_container(name, template, storage, reason, cores=1, memory_mib=1024, disk_gib=8, bridge="", vlan=0)` | New unprivileged container with DHCP in the pool `ai`. The file name of the template is enough, `storage` can be empty if only one is allowed | approval + extra right |
| `get_vm_info(vmid)` | System, file systems and addresses of a VM through the QEMU guest agent | VM opened on the website |
| `run_in_vm(vmid, command, reason)` | One command in a VM, as root or in PowerShell | approval with password + extra right |

The extra rights come from `pve-mcp guest-control --add backup`, `disk`, `vm`, `options` or `create`.

## MCP prompts & resources · 6 + 2

- **Instructions:** when it connects, every AI gets the working rules of an administrator: look first, smallest change, check afterwards, write notes, never work around a denial.
- **Prompts:** `take_over` (first day: inventory and notes), `solve_problems`, `monthly_report`, `cluster_health_check`, `backup_audit`, `triage_ct_disk_full(vmid)` (read-only guided workflows).
- **Resources:** `audit://recent` (last 50 sanitized gateway audit events, `cmd_preview` omitted) and `targets://policy` (sanitized enrollment tiers, limits and `FREEZE` state — zero secrets or compose directories).
