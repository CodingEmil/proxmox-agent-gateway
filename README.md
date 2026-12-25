<p align="center">
  <img src="assets/hero-banner.jpg" width="100%" alt="proxmox-agent-gateway">
</p>

# proxmox-agent-gateway

**Give your AI access to Proxmox, but only as much as you want.**

This tool sits between your AI agent (Claude Code, Cursor and others) and your Proxmox server. The AI never talks to Proxmox directly. It asks the gateway, and the gateway only does what you have allowed.

```mermaid
flowchart LR
    AI["Your AI agent"] -->|asks| GW["Gateway<br/>checks your rules"]
    You["You"] -->|set rules, approve| GW
    GW -->|reads status| PVE["Proxmox server"]
    GW -->|works inside| CT["Containers you connected"]
```

- **The gateway is a small container** on your Proxmox server. No software is installed on the server itself.
- **The AI can see the status of everything**, for example load, disks and backups.
- **The AI can only work in containers that you connect.** It cannot get into any other container or VM.
- **Risky actions wait for your OK** on a website that runs on the gateway.
- **The gateway watches your server by itself** and sends a message to your phone when something is wrong, also when no AI is connected.

## Install

**1. Create the gateway.** Paste this into the shell of your Proxmox host as root and answer the questions:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)"
```

At the end you get the address and password of the website.

**2. Connect your AI.** Open the website, click **Connect AI**, create an access, copy the prompt and paste it into your AI agent. Every AI gets a key of its own that you can block.

**3. Hand over.** The website has a ready task for the first day: the AI gets to know your server, writes notes and tells you what needs attention. It changes nothing.

**4. Choose containers.** The installer already offers to connect some. To add one later, paste the same command with `bash add` at the end. It suggests which folders to lock, for example photos, databases and passwords.

## What you can allow

You choose one level for each container:

| Level | What the AI can do there |
|---|---|
| Not connected | See status, load and backups. It cannot get in. |
| **Diagnosis** | Also run commands as a normal user, without root |
| **Maintenance** | Also restart services, install updates, free disk space and manage Docker Compose |
| **Fixed actions only** | Maintenance, but without commands of its own |

## Tools

These are the tools your AI gets. You do not call them yourself, you just ask in your own words.

### Always available, read only

| The AI can | Tools |
|---|---|
| See servers, containers, VMs, storage and network | `list_nodes` `list_guests` `get_guest_details` `list_storage` `get_network_status` |
| Check health, load and disks | `get_node_health` `get_host_services` `get_host_diagnostics` `get_guest_metrics` `get_disk_health` `get_disk_smart` |
| Check backups and failed tasks | `get_backup_status` `recent_tasks` `get_failed_task_log` |
| See which containers are connected | `list_enrolled_containers` |
| See what the gateway has found by itself | `get_open_problems` |
| Write a monthly report | `get_report` |
| Remember what each guest is for | `get_notes` `save_notes` |

### In containers you connect

| The AI can | Tools | Level | Asks you first? |
|---|---|---|---|
| Run commands without root | `run_in_container` | Diagnosis, Maintenance | No |
| Look at the health, Docker, large folders, permissions and running jobs | `container_health` `docker_status` `disk_usage` `check_container_policy` `job_status` | Maintenance | No |
| Restart services | `restart_service` | Maintenance | No* |
| Install or repair system updates | `update_container` `repair_packages` | Maintenance | No* |
| Free disk space | `cleanup` | Maintenance | No* |
| Manage Docker Compose | `compose_action` | Maintenance | Only for `up`* |
| Update apps from [community scripts](https://community-scripts.org) | `update_app` | Maintenance | Yes* |
| Change a text file, with an undo button for you | `edit_config` | Maintenance | **Always** |
| Install packages, turn services on and off | `install_packages` `set_service` | Maintenance | **Always** |
| Run one command as root | `run_as_root` | Maintenance | **Always** |

\* This is the default. On the website you can choose *without asking*, *always ask* or *never* for each container, or for all at once. You can also allow something for one hour.

### Optional extras

These are off until you set them up.

| Extra | Tools | How to turn it on | Asks you first? |
|---|---|---|---|
| Start, shut down and restart containers and VMs | `guest_power` | Installer or `pve-mcp guest-control` | Yes |
| Change memory and CPU | `set_guest_resources` | Installer or `pve-mcp guest-control` | Yes |
| Make a snapshot, go back to one | `guest_snapshot` | Installer or `pve-mcp guest-control` | Yes, going back needs your password |
| Start a backup | `guest_backup` | `pve-mcp guest-control --add backup` | Yes |
| Test whether a backup really works | `test_backup` | Both rights: `--add backup` and `--add create` | Yes, or by itself with the maintenance |
| Make a disk larger | `grow_disk` | `pve-mcp guest-control --add disk` | Yes |
| Look into a VM and run commands there | `get_vm_info` `run_in_vm` | `pve-mcp guest-control --add vm`, then each VM on the website | **Always** for commands |
| Choose what starts at boot | `set_start_at_boot` | `pve-mcp guest-control --add options` | Yes |
| Create new containers, in a pool of their own | `create_container` | `pve-mcp guest-control --add create` | Yes |
| Snapshot before risky changes | none, the gateway does it | Installer or `pve-mcp guest-control` | You decide |
| Read Proxmox Backup Server | `get_pbs_status` `get_pbs_backups` `get_pbs_task_log` | `pve-mcp pbs-init` | No |
| Read the logs of a container | `run_in_container` `compose_action` | `pve-mcp add` asks you | No |
| Read the log of the Proxmox host | `get_host_journal` | Steps on the website under **Connect AI** | No |

[All tools in detail](docs/tools.md)

## The website

Here you allow or deny requests, set the rules, see problems and what the AI has done. The **emergency stop** locks the AI out of all containers at once.

<img src="assets/website.png" width="100%" alt="Website with four requests: update an app, change the memory of a VM, change a file and run a root command">

## Useful commands

Run these on the gateway. To get there, type `pct enter <gateway number>` in the shell of your Proxmox host.

| Command | What it does |
|---|---|
| `pve-mcp add` | Connect a container or change its rights |
| `pve-mcp remove 110` | Disconnect container 110 |
| `pve-mcp status` | Show who has access to what |
| `pve-mcp upgrade` | Update the gateway and connected containers |
| `pve-mcp doctor` | Find problems |
| `pve-mcp freeze` | Emergency stop, `unfreeze` lifts it |

## Good to know

- **Never open the gateway to the internet.** It is made for your home network.
- **Do not give the website password to your AI.** Otherwise it could approve its own requests.
- **What the AI reads goes to your AI provider.** Lock folders and logs with private data.
- **Read a root command before you allow it.** It can do anything in that container.
- **Keep backups.** An update can break an app.

## More

| Page | Content |
|---|---|
| [Setup and commands](docs/setup.md) | Manual installation, other AI clients, all commands, uninstall |
| [Website and approvals](docs/website.md) | Rules, notifications, snapshots |
| [Security model](docs/security.md) | How the limits are enforced, and where they end |
| [Development](docs/development.md) | Tests and files in this repository |

[MIT License](LICENSE). This is an independent project, not affiliated with or endorsed by Proxmox Server Solutions GmbH. Proxmox is a registered trademark of that company.
