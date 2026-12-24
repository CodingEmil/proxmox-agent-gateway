<p align="center">
  <img src="assets/hero-banner.jpg" width="100%" alt="proxmox-agent-gateway: host-free Proxmox MCP gateway and container shell">
</p>
<p align="center">
  <img src="https://img.shields.io/badge/Proxmox-VE-E57000?logo=proxmox&logoColor=white" alt="Proxmox VE">
  <img src="https://img.shields.io/badge/MCP-2025--06--18-4766B0" alt="MCP 2025-06-18">
  <img src="https://img.shields.io/badge/Host_files-0-087F70" alt="Zero host files">
  <img src="https://img.shields.io/badge/License-MIT-3776AB" alt="MIT license">
</p>
<p align="center">
  <a href="#how-it-works">How it works</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#everyday-use">Everyday use</a> ·
  <a href="#the-website">Website</a> ·
  <a href="#tools">Tools</a> ·
  <a href="#security-model">Security model</a> ·
  <a href="#comparison">Comparison</a>
</p>

# proxmox-agent-gateway

**Let your AI look after Proxmox without giving it the keys to the host.** A small LXC acts as a gateway. Through it, your AI client can monitor the whole cluster, but it only gets a shell in the containers you choose. No software is installed on the Proxmox host, and the gateway has no SSH access to it.

You decide per container what the AI may do:

| Level | In the wizard | What the AI can do | Example |
|---|---|---|---|
| Not connected | | See status, metrics and backups only | Is `media` covered by a backup? |
| `unprivileged` | Diagnosis | Also run commands as a normal user, without root, and read the system log if you allow it | Why is the disk in `web` full? |
| `ops` | Maintenance | Everything from Diagnosis, plus restart services, install and repair updates, update apps from community scripts, find large folders, free disk space and manage Docker Compose | Restart the stack in `app` |

On the [website of the gateway](#the-website) you allow or deny what matters: app updates and every single root command wait there for your answer.

A fourth choice, `Fixed actions only` (`ops, no shell`), allows the maintenance actions but no commands of the AI's own. Use it for containers with storage that cannot be locked, for example a NAS share.

`pve-mcp status` shows who has access to what. The overview also appears whenever you open a root shell on the gateway:

<img src="assets/status.svg" width="100%" alt="Example output of pve-mcp status: five containers, three of them connected, one with a failed SSH check">

| Column | Meaning |
|---|---|
| `ACCESS` | Level from the table above. `-` means not connected, `none (self)` is the gateway. |
| `SSH` · `BROKER` | Result of the last check: `✓` works, `✗` failed, `·` not checked or not used |
| `LOCKED` | Number of folders locked for the AI |
| `LAST CHECK` | Last connection test, by `pve-mcp add` or `pve-mcp check` |
| `LAST AUDIT` | Last action by the AI in this container and whether it succeeded |

The installer, the command line and the website speak English and German. The installer asks which one you want, `pve-mcp language de` changes it later.

## How it works

<img src="assets/architecture.svg" width="100%" alt="The AI client reaches the gateway over HTTPS. The gateway reads the Proxmox and optional Backup Server APIs and opens SSH only to connected containers. All others refuse a shell.">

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

## Installation

Paste this into the **Proxmox host shell** as root:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)"
```

The script asks for language, container number, storage and network, then does the rest:

- creates a small unprivileged Debian 13 container (1 core, 512 MB RAM, 4 GB disk)
- installs the gateway in it with new keys and a TLS certificate
- creates the user `ai-agent@pve` with a token that can only read (`PVEAuditor`)
- checks everything with `pve-mcp doctor`
- asks whether the AI may request to start, stop and resize guests, and creates a separate token for that
- sets up the website and prints its address and password
- lets you tick the containers the AI may enter and connects them one after another, without pasting keys

The list shows running, unprivileged Debian and Ubuntu containers on this host. The script places the temporary key through `pct exec` and installs `openssh-server` if it is missing. For containers on other cluster nodes, use `pve-mcp add` on the gateway.

On the host it leaves only the container, its Debian template, the API users and a role. If a step fails, it removes the token and offers to delete the unfinished container.

Give the gateway a fixed IP address, because its certificate and keys are tied to it. The certificate is valid for ten years. For a new address, install a new gateway.

Every device in your home network can reach the gateway, a long random password protects it. Never forward its ports to the internet. To let in only some computers, set `MCP_ALLOWED_CLIENTS` in `/etc/proxmox-mcp/env` to their addresses and run `systemctl restart proxmox-mcp`.

At the end the script prints the address and password of the website. There you [connect your AI client](#connect-your-ai-client).

<details>
<summary>Uninstall, or try a local checkout</summary>

From a checkout on the host, `bash install.sh` installs the files of that checkout instead of the version on GitHub.

To remove everything, run this in the **Proxmox host shell**:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)" bash uninstall
```

It disconnects all containers, lifts the folder locks, deletes the gateway and removes its API users and role, unless another gateway uses them. Containers with `Diagnosis` cannot be cleaned up from outside. Run `pve-mcp remove <number>` for them first if the users `ai-ops` should not stay there.

</details>

<details>
<summary>Manual installation without the script</summary>

You need an **unprivileged Debian 13 LXC** with nesting enabled, used only as the gateway, with a fixed IP address. Run all commands as root.

### 1. Create a read-only Proxmox token

Run this in the **Proxmox host shell**. It creates a user and token that can only read:

```bash
pveum user add ai-agent@pve --comment "MCP read-only"
pveum acl modify / --users ai-agent@pve --roles PVEAuditor
pveum user token add ai-agent@pve monitoring --privsep 1
pveum acl modify / --tokens 'ai-agent@pve!monitoring' --roles PVEAuditor
cat /etc/pve/pve-root-ca.pem
```

Keep two things from the output for step 4: the token secret next to `value`, which is shown only once, and the certificate.

### 2. Install the gateway

All remaining steps run **inside the gateway LXC**.

```bash
apt-get update
apt-get install -y git python3-venv openssh-client nftables openssl
git clone https://github.com/CodingEmil/proxmox-agent-gateway.git
cd proxmox-agent-gateway

install -d -m 0755 /etc/proxmox-mcp /opt/proxmox-mcp
python3 -m venv /opt/proxmox-mcp
/opt/proxmox-mcp/bin/pip install 'mcp>=1,<2' uvicorn
install -d -m 0755 /opt/proxmox-mcp/web
install -m 0644 server.py web.py guests.py connect.py /opt/proxmox-mcp/
install -m 0644 web/* /opt/proxmox-mcp/web/
install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/
install -m 0755 pve-mcp proxmox-mcp-filter /usr/local/sbin/
ln -sf /usr/local/sbin/pve-mcp /usr/bin/pve-mcp   # `pct enter` has no /usr/local/sbin in PATH
install -m 0644 proxmox-mcp.service proxmox-mcp-web.service proxmox-mcp-check.service proxmox-mcp-check.timer /etc/systemd/system/
install -m 0640 env.example /etc/proxmox-mcp/env
# Show the container overview in every new root shell
grep -qs 'pve-mcp status' /root/.bashrc || echo '[[ $- == *i* ]] && timeout --foreground 10 pve-mcp status' >> /root/.bashrc
```

### 3. Create keys and certificates

Only for a **new** installation, because it replaces existing keys. Set the IP address of your gateway in the first line:

```bash
GATEWAY_IP=192.0.2.157
(
  set -e
  cd /etc/proxmox-mcp
  umask 077
  openssl rand -hex 32 > bearer
  ssh-keygen -q -t ed25519 -N '' -f ai_ops_key
  ssh-keygen -q -t ed25519 -N '' -f broker_key
  openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=Proxmox MCP CA" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" -keyout mcp-ca.key -out mcp-ca.crt
  openssl req -newkey rsa:3072 -nodes -subj "/CN=proxmox-mcp" -keyout server.key -out server.csr
  printf 'subjectAltName=IP:%s,IP:127.0.0.1,DNS:localhost\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n' "$GATEWAY_IP" > server.ext
  openssl x509 -req -in server.csr -CA mcp-ca.crt -CAkey mcp-ca.key -CAcreateserial -days 820 \
    -extfile server.ext -out server.crt
  rm -f server.csr server.ext
  chmod 0644 mcp-ca.crt server.crt
)
```

The gateway certificate is valid for 820 days. Clients trust `mcp-ca.crt`, so a later certificate from the same CA needs no change on the clients.

### 4. Enter your settings

```bash
nano /etc/proxmox-mcp/env        # see the table below
nano /etc/proxmox-mcp/pve.pem    # paste the certificate from step 1
(umask 077; nano /etc/proxmox-mcp/token)   # paste the token secret from step 1
```

| Setting in `env` | Value |
|---|---|
| `PVE_HOST` | IP address of the Proxmox host |
| `PVE_SERVER_HOSTNAME` | Name in the Proxmox certificate, usually the node name such as `pve` |
| `MCP_HOST_IP` | IP address of the gateway |
| `MCP_ALLOWED_HOSTS` | Replace the example IP with the gateway IP, keep the `127.0.0.1` and `localhost` entries |
| `MCP_ALLOWED_CLIENTS` | Who may reach the MCP server: `lan` for private networks, or a list of addresses. A firewall rule blocks everyone else. `*` allows every address, so only the bearer protects the gateway. |

If Proxmox uses its own certificate, for example from Let's Encrypt, put the CA of that certificate into `pve.pem` instead.

### 5. Start and check

```bash
systemctl daemon-reload
pve-mcp web-password    # sets up the website and prints its password
systemctl enable --now proxmox-mcp.service proxmox-mcp-check.timer
pve-mcp doctor
```

`doctor` checks keys, certificates, API access, token rights and the service, and names anything that is missing.

</details>

### Connect your AI client

Open the website of the gateway and click **Connect AI**. The installer prints the address and the password.

Choose **Copy prompt** and paste it into your trusted AI agent. The prompt asks the agent to configure the MCP server and trust the gateway certificate. The preview hides the access password. The copied prompt contains it, so keep it private.

Then ask your AI: *Which containers are running on my Proxmox?* Monitoring now works for the whole cluster. For work inside a container, connect it as described below.

<details>
<summary>Other MCP clients, by hand</summary>

| Setting | Value |
|---|---|
| Transport | Streamable HTTP over TLS |
| Endpoint | `https://<GATEWAY_IP>:8443/mcp` |
| Header | `Authorization: Bearer <contents of /etc/proxmox-mcp/bearer>` |
| Trust | `/etc/proxmox-mcp/mcp-ca.crt` |

</details>

## The website

<img src="assets/website.png" width="100%" alt="Requests to update an app, change VM memory and run a root command, with the exact command and target IDs">

Open `https://<GATEWAY_IP>:8444` on your computer or phone. The installer prints the password. The browser warns once, because the certificate comes from your own gateway. The page speaks English and German.

- **Requests** shows the target name and ID, the proposed changes and the exact command for root access. Select the guest name to review its rules.
- **All guests** lets you search by name or ID. Select a guest to see its access level, permissions and protected folders. Guests marked **Proxmox only** have no access configured inside the guest.
- **Connect AI** walks you through the setup prompt, connection test and container enrollment. The optional host journal section explains how to grant or revoke read access on the Proxmox host.
- **Notifications:** a message to your phone when something waits for you. It uses the free app [ntfy](https://ntfy.sh) and only says that something is waiting, never what or where. A button in the message opens the website. Set `MCP_NTFY_SERVER` in `/etc/proxmox-mcp/env` to use your own server.
- **History:** everything the AI has done, and what you have answered.
- **Emergency stop:** locks the AI out of all containers at once.

| Kind of action | Default | Can be changed to |
|---|---|---|
| Restarts | without asking | always ask, never |
| System updates, repair, cleanup | without asking | always ask, never |
| App updates (community scripts, `docker compose up`) | always ask | without asking, never |
| Root commands | always ask | never |
| Start a container or VM | always ask | without asking, never |
| Shut down, restart or switch off a container or VM | always ask | never |
| Change memory and CPU | always ask | never |

You set this for each container. Root commands are never automatic, and each one needs your password again. In containers with `Fixed actions only` they are off.

Open **Permission profile** on a guest to change several rules together. **Diagnosis only** blocks all listed actions. **Ask first** requires approval for each action. **Automatic** allows the actions that support it without asking and requests approval for the rest. Blocked root commands remain blocked. Profiles leave shell access, log access, snapshot settings and running jobs unchanged. Review the proposed changes before applying them. Granting more access requires your password.

**Containers and VMs as a whole.** The last three rows also cover guests that are not connected, VMs included. The AI cannot get into those, but it can ask to start them or to give them more memory. The request shows the old and the new value. This needs a token of its own, which only the website can read. The installer offers to set it up, `pve-mcp guest-control` does it later. The gateway cannot switch itself off.

An unanswered request expires after 24 hours. Private networks can open the website by default. Set `MCP_WEB_CLIENTS` in `/etc/proxmox-mcp/env` to a list of addresses for less, and never forward the port to the internet. New password: `pve-mcp web-password` on the gateway.

> [!IMPORTANT]
> Do not give the password to the AI, and do not save it in a browser that the AI can control.

## Everyday use

### Connect a container

```bash
pve-mcp add
```

The container must be an unprivileged Debian or Ubuntu LXC with `openssh-server`. The wizard shows one line to paste into the container's root console. Compare the fingerprint. The wizard then looks at the container, recognizes the apps in it and proposes what to allow and what to lock. Press Enter to accept, or choose `Customize` to decide on every folder:

<img src="assets/wizard.svg" width="760" alt="The pve-mcp add wizard recognizes Immich, locks photos, database and passwords and asks whether to accept">

**When in doubt, a folder is locked.** Updates, restarts and Compose logs work without reading it. The wizard recognizes apps and folders in five ways:

- **Docker** reports which folders each app really uses, also when the Compose file only says `${UPLOAD_LOCATION}`.
- **Community scripts** leave an updater behind that names the app. Every app from [community-scripts.org](https://community-scripts.org) is recognized this way.
- **A list of known apps** such as Immich, Nextcloud, Paperless, Vaultwarden and Jellyfin explains what is in them. It also covers installations without Docker. An app that is not on the list is locked all the same.
- **File endings** are counted to recognize photos, documents or databases. No file is opened, and no file name leaves the container.
- **Storage** mounted from the host or a NAS. If it cannot be locked inside the container, the wizard proposes `Fixed actions only`.

The gateway checks once a day whether new folders have appeared that nobody has decided on. `pve-mcp status` then tells you to run `pve-mcp add` again.

The wizard also asks whether the AI may read the logs of this container. Choose `No` if they contain credentials or private data. To change or unlock something later, run the wizard again for the same container.

<details>
<summary>What happens in the background</summary>

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant GW as Gateway
    participant CT as Container
    You->>GW: pve-mcp add
    GW-->>You: One line with a 15-minute key
    You->>CT: Paste it into the root console
    CT-->>You: Fingerprint
    GW-->>You: Fingerprint seen by the gateway
    You->>GW: Confirm that both match
    GW->>CT: Look for folders and Compose projects (read-only)
    GW-->>You: Suggest rights and folders to lock
    You->>GW: Confirm
    GW->>CT: Create users, lock folders, remove the key
    GW->>CT: Test the connection
```

The temporary root key works only from the gateway IP, without forwarding or PTY. It is removed after setup, on errors and when you abort the wizard. If you paste the line but never confirm the fingerprint, it stays in `authorized_keys` and expires after 15 minutes.

</details>

<details>
<summary>Options, limits and troubleshooting</summary>

To skip the questions about rights and folders, pass them as options:

```bash
pve-mcp add 121 --ops --compose app=/opt/app --protect /opt/secret --yes
```

- The folder of a managed Compose project cannot be locked as a whole, but its subfolders can. The wizard locks them by default, for example `library` and `postgres` of Immich. `.env`, `*.key` and `*.pem` files are locked individually, up to two levels deep.
- Bind mounts owned by a host user, NFS and SMB shares and ZFS datasets without ACLs cannot be locked from inside the container. The wizard then proposes access without a shell. With `--yes` this happens only together with `--ops`, otherwise it prints a warning. `--no-shell` chooses it directly.
- `--ip 198.51.100.10` helps if discovery fails, `--deny-logs` locks the system journal and Compose logs for the AI. `--yes` never grants more log access than before: only the wizard opens the journal or lifts a lock.
- Privileged LXCs, the gateway itself and entries marked `none` are rejected.
- If the final check fails, the entry is already saved. Fix the connection and repeat `pve-mcp check 110`.
- If the gateway has several IP addresses, set `MCP_IP` to the one the container sees.

</details>

<details>
<summary>Manual setup without temporary root SSH</summary>

Copy `enroll-ct.sh` and the gateway’s `ai_ops_key.pub` into a working directory on the target. Run as root inside that LXC.

```bash
bash enroll-ct.sh --mcp-ip 192.0.2.157 \
  --pubkey "$(cat ai_ops_key.pub)" --protect /opt/secret
```

This gives access for diagnosis. Maintenance needs a key that belongs to this container, use the wizard for that. The journal stays locked unless you append `--allow-journal`.

On the gateway, verify and pin the reported key as `<target-ip> ssh-ed25519 <key>` in `ct_known_hosts`. Register the VMID, host, tier and matching policy in `targets.json`, then run `pve-mcp check 110`. [targets.example.json](targets.example.json) shows the format.

</details>

### Update everything

```bash
pve-mcp upgrade
```

It shows what is new, updates the gateway and then every connected container with maintenance rights. Your rights, locked folders and keys stay as they are. If the new version does not start, the old one comes back by itself. `pve-mcp upgrade --check` only looks.

Containers with `Diagnosis` have no maintenance access, so nothing can update them from outside. The command lists them, run `pve-mcp add` there once. `pve-mcp doctor` also shows containers that are not up to date.

<details>
<summary>Your gateway does not know the command yet</summary>

Run this once in the gateway container:

```bash
python3 -c "import urllib.request as u; exec(u.urlopen('https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/pve-mcp').read())" upgrade
```

It also sets up the website and prints its password. After that, run `pve-mcp add` once for each connected container. From then on `pve-mcp upgrade` does everything.

</details>

### All commands

| Command | What it does |
|---|---|
| `pve-mcp add [VMID]` | Connect a container, or change its rights and locked folders |
| `pve-mcp status` | Show all containers with rights, connection and last AI action (`--json` for scripts) |
| `pve-mcp check VMID` | Test the connection to a container (`--all` for every one) |
| `pve-mcp remove VMID` | Disconnect a container and delete the AI users in it (`--all` for every one) |
| `pve-mcp freeze` | **Emergency stop:** lock the AI out of all containers at once. Monitoring keeps running. |
| `pve-mcp unfreeze` | Lift the emergency stop |
| `pve-mcp doctor` | Check the whole gateway |
| `pve-mcp client-config` | Show where to connect an AI client, and the settings for doing it by hand |
| `pve-mcp upgrade` | Update the gateway and all connected containers (`--check` only looks) |
| `pve-mcp web-password` | Set up the website or give it a new password (`--ask` to choose it yourself) |
| `pve-mcp guest-control` | Let the AI ask to start, stop and resize containers and VMs, and make snapshots before changes (`--remove` turns it off) |
| `pve-mcp language en` | Change the language of the command line (`en` or `de`) |
| `pve-mcp token-help` | Print the commands for Proxmox tokens with minimal rights |
| `pve-mcp pbs-init` | Connect a Proxmox Backup Server (optional, read-only) |

`remove --keep-users` clears only the gateway records and leaves the AI users and their keys in the container.

## Tools

All **33 tools** require an authenticated MCP connection and carry standard MCP `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). `vmid` is an integer. Other arguments are strings unless noted.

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
| `get_guest_metrics(vmid, timeframe="day")` | Server-aggregated RRD trends (`min`/`avg`/`max`/`last`) for `hour`, `day`, `week` or `month`. For LXCs also disk growth per day and days until full | `PVEAuditor` |

<details>
<summary>Investigating a reboot without host changes</summary>

Start with `list_nodes()` and `get_host_diagnostics(node)`. The boot estimate uses the node clock and uptime. RRD timestamps are Unix seconds. Missing CPU samples can also indicate a monitoring gap. They cannot distinguish power loss from a lockup. For GPU issues, compare PCI inventory with `devN`, `mpN` and `hostpciN` in `get_guest_details(vmid)`. These fields describe configuration. They cannot confirm host device files or their permissions.

The gateway uses the existing monitoring token for GET requests. Keep its audit-only scope. If the [Proxmox syslog API](https://github.com/proxmox/pve-manager/blob/master/PVE/API2/Nodes.pm) denies access, `get_host_journal` returns `available=false`. There is no SSH or privileged fallback. Where already permitted, the gateway filters the last 500 journal rows by source and applies best-effort redaction. Treat returned logs as sensitive. The time window can miss a previous boot, especially after extended downtime or when the journal is volatile.

If `get_backup_status()` reports `partial=true`, review `errors` and `storages_checked` before assessing coverage. An empty inventory does not rule out backups on inaccessible storage. Cross-check with `get_pbs_backups()` when available.

</details>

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
| `list_enrolled_containers()` | Policy, protected paths, projects, last check, last audit event and `frozen` | Gateway records only |

### Unprivileged CT shell · 1

| Signature | Result | Access |
|---|---|---|
| `run_in_container(vmid, command)` | Exit code, `request_id` and bounded output as `ai-ops`. Reads the system journal with `journalctl` if you allowed it. Maximum 2,000 command characters, long output keeps the end. Blocked during `FREEZE`. | `unprivileged` or `ops` |

### Safe maintenance broker · 11

All changes follow the rules on the [website](#the-website). If one has to wait for you, the tool returns `state: waiting_for_approval` with a `job_id`.

| Signature | Action | Access |
|---|---|---|
| `restart_service(vmid, service)` | Restart a systemd service subject to protected-unit and alias checks. Looks again after 5 seconds: `healthy=false` reports a failure or crash loop, with the last log lines if journal access is allowed | `ops` |
| `update_container(vmid, dry_run=False)` | Noninteractive `apt-get update` & `upgrade` with pre/post `systemctl --failed` diff (`dry_run=True` runs read-only `apt-get -s upgrade`) | `ops` |
| `update_app(vmid, dry_run=False)` | Run the official updater of an app installed with a [community script](https://community-scripts.org), with old and new versions in the result. Only if you allowed it for this container (`dry_run=True` shows the app and its versions) | `ops` |
| `compose_action(vmid, project, action, service="", dry_run=False, since="", lines=80)` | Run `ps`, `logs`, `pull`, `up` or `restart` with pre/post service & container diff (`dry_run=True` previews images & running services without leaking `.env`). `since` (`30m`, `24h`) and `lines` (up to 500) apply to `logs` | `ops` |
| `docker_status(vmid)` | All Docker containers, also outside registered projects: state, exit code, OOM kill, restarts, health. Never environment variables | `ops` |
| `disk_usage(vmid, path="/")` | Largest folders and files below `path` seen as root (names and sizes only), free space, inodes, journal and Docker usage. Skips locked folders, also when they are bind-mounted at a second path, and hides names inside `/root` and `/home/<user>` | `ops` |
| `cleanup(vmid, target, dry_run=True)` | Free space in `apt` (package cache), `journal` (archived logs older than 14 days, only with journal access) or `docker` (untagged images and build cache, never volumes). After a Compose update the previous image is untagged: cleaning up removes the local way back. Only previews unless `dry_run=False` | `ops` |
| `repair_packages(vmid)` | Finish an interrupted package update (`dpkg --configure -a`, `apt-get -f install`), never removes packages | `ops` |
| `job_status(vmid, job_id="")` | State of a change that waits for approval or takes long: `waiting_for_approval`, `running`, `finished` with the full result, `denied`, `expired` or `interrupted`. Waits up to 40 seconds. Without `job_id` it reports the last job | `ops` |
| `run_as_root(vmid, command, reason)` | Ask for one command as root, for example to edit a configuration file. Runs only after you have read and allowed exactly this command on the website | `ops` + approval |
| `check_container_policy(vmid)` | Check account groups, ACLs, parent directories and Compose permissions | `ops` |

**Long changes run as jobs.** `update_container`, `update_app`, `repair_packages` and Compose `pull` and `up` run in their own systemd unit inside the container, for up to one hour, app updates for up to three. They survive a lost connection and a restart of the gateway. The tool waits up to 40 seconds and returns the result, or `state: running` with a `job_id` for `job_status`. While a job runs, the broker refuses other changes in that container. `pve-mcp freeze` does not stop a running job.

### Containers and VMs from the outside · 2

| Signature | Action | Access |
|---|---|---|
| `guest_power(vmid, action, reason)` | `start`, `shutdown`, `reboot` or `stop` (like pulling the plug) a container or VM, also one that is not connected | approval |
| `set_guest_resources(vmid, reason, memory_mib=0, cores=0)` | Change memory and CPU cores. `after_restart: true` means a VM needs a restart | approval |

### MCP prompts & resources · 3 + 2

- **Prompts:** `cluster_health_check`, `backup_audit`, `triage_ct_disk_full(vmid)` (read-only guided workflows).
- **Resources:** `audit://recent` (last 50 sanitized gateway audit events, `cmd_preview` omitted) and `targets://policy` (sanitized enrollment tiers, limits and `FREEZE` state — zero secrets or compose directories).

## Security model

> [!WARNING]
> **The gateway LXC is the primary trust boundary.** It holds credentials shared across enrolled targets. Keep it minimal, restrict TCP 8443 to trusted clients and never enroll the gateway itself. Anyone with the bearer and network access can exercise the configured tiers.

**Shell access is writable.** `ai-ops` has no sudo or Docker group membership. It can write to `/tmp`, but not to its home, read world-readable configuration and reach services available from the container. Use read-only mounts (`ro=1`) for archives.

**Folder locks are enforced by Linux.** Enrollment rejects symlinks, paths owned by `ai-ops` and parent directories writable by that account. It applies `setfacl -m u:ai-ops:---` to each protected path and tests read denial. Protect alternate paths to the same data separately.

**No detour over the network.** A locked database folder is useless if the AI can log in to the database. Inside the container `ai-ops` is therefore cut off from Docker networks and from the usual database ports (`ai-ops-firewall.service`, nftables). Other ports on `localhost` stay reachable for health checks. Bridges with a name of their own and databases on unusual ports are not covered. Passwords written directly into a Compose file make the file unreadable for `ai-ops`.

**Log access is a choice per container.** If you answer yes in the wizard, `ai-ops` joins the group `systemd-journal` and can read the journal of its own container, but not the one of the host. Containers connected before this question existed keep their Compose logs, the journal stays locked until you answer it. Logs can contain credentials and personal data that the redaction does not recognize, and they are sent to your AI provider. Through `run_in_container` the AI can read the journal in any encoding, so there the redaction is no barrier. `deny_logs` covers the journal, Compose logs and the log lines of `restart_service`. It also locks the folders in `/var/log`, where many apps write their own logs. It does not cover single files such as `/var/log/dpkg.log`, or folders that appear later.

**Commands have limits.** The forced command `ai-ops-exec` attempts `ulimit -u 64` after the UID switch, applies a 60-second timeout with a 5-second kill grace period and attempts stray-process cleanup. The gateway also bounds capture and serializes work per VMID.

> [!NOTE]
> Linux accounts for `RLIMIT_NPROC` by real UID. Unprivileged LXCs with overlapping UID maps can share accounting for common UIDs. New installations use UID **49150** for `ai-ops` to reduce collisions. The limit is best effort and does not guarantee a separate process budget per LXC.

**Maintenance runs as root inside the target.** A separate key forces `ai-broker` (new UID **49151**) through sudo into `ct-ops-broker`. The broker allowlists verbs and Compose projects. Service restarts use a denylist for protected units. Review what each service or Compose project executes before granting `ops`.

**The AI cannot approve itself.** The website is a separate process with its own user, password and key. The MCP server hands in requests over a Unix socket that offers no way to answer them. The website signs every change: the exact action, the container and an expiry time of ten minutes. The broker in the container checks this signature before it starts anything, and each container has a key of its own. An approval works once. So even a compromised MCP server can change nothing that your rules do not allow. If the website is not running, all changes are refused.

**Updates use the same lock.** `pve-mcp upgrade` runs as root on the gateway, signs the new broker with the key of each container and hands it over through the old one. The MCP server cannot do that. The new version comes from this repository on GitHub over HTTPS, like the installer.

**Power, memory, CPU and snapshots use a token that the MCP server does not have.** Its role holds only `VM.Audit`, `VM.PowerMgmt`, `VM.Config.Memory`, `VM.Config.CPU` and `VM.Snapshot`, and `pve-mcp doctor` reports anything beyond that. The website process carries out these actions itself after your answer. If the configuration was changed in the meantime, Proxmox refuses the old request. By default the token covers all guests, `pve-mcp guest-control` shows how to limit it to some.

**An approved root command can do everything in that container.** It can read locked folders, and the AI sees the output. The website shows the command exactly as it will run and refuses invisible characters, but it cannot judge it. An AI that controls your signed-in browser could click `Allow` for an app update. Root commands, looser rules and lifting the emergency stop therefore ask for the password again.

**App updates run code from the internet.** `update_app` starts `/usr/bin/update` as root, exactly like you would by typing `update`. It downloads the current script of the community project. The AI can neither choose the script nor pass anything to it, and the broker accepts only an updater of the community scripts that nobody but root can change. Questions get their safe default. An app that insists on an answer has to be updated by hand. The wizard shows the permission in its proposal, `Customize` turns it off.

**Emergency kill-switch & Anti-SSRF.** `pve-mcp freeze` creates `/etc/proxmox-mcp/FREEZE` (`0644 root:root`), the button on the website a file of its own. Both are checked fail-closed via `os.stat` on every SSH/broker call without restarting the gateway (monitoring stays online; running operations are not aborted). Target entries in `targets.json` must be literal IPv4 addresses — hostnames, loopback/link-local ranges, the gateway IP, `PVE_HOST` and discovered cluster node IPs are refused fail-closed.

**Treat tool output as untrusted.** Filenames and logs can contain prompt injections. `sanitize_text()` (byte-identical on gateway and broker) truncates, strips invisible Unicode bidi/zero-width/tag characters and redacts secrets. Keep authorization in `targets.json`, SSH restrictions, ACLs and broker policy. Every SSH/broker call carries a 16-hex `request_id` correlated across gateway `/var/lib/proxmox-mcp/audit.jsonl` and target `/var/log/ct-ops-broker-audit.jsonl`.

### Snapshots before changes

Before updates, package repairs, `docker compose up` and root commands the website recommends a snapshot of the container. You decide:

- When you allow something, it asks: **run with snapshot** or **without**. If none is possible, it warns you, says why, and you can run it anyway.
- Changes that run without asking get a snapshot whenever that is possible. If it is not, for example while a backup is running, they wait for your answer this one time.
- For each container you can set it to **automatic**, **always ask** or **never**.

This needs guest control (the installer asks, or `pve-mcp guest-control`). Without it, changes that run without asking have no snapshot.

- **An existing snapshot counts.** If there is a complete one from the last 24 hours, for example your nightly one, no new one is made. A rollback then also undoes everything that changed since. Backups (`vzdump` or PBS) are not snapshots and do not count.
- **Old ones are deleted.** After three days the website deletes the snapshots that it has made, and no others.
- **If you have chosen a snapshot and it fails, the change does not start.** The AI can ask again, and you can then run it without one.

The AI has no access to snapshots: neither its token nor its tools can make, delete or roll back one.

> [!WARNING]
> **Keep off-host PBS backups and back up bind mounts separately.** Container snapshots exclude host bind mounts. Package upgrades and Compose deployments can break applications. Rollback stays human-only. An administrator can stop the CT, run `pct rollback <VMID> <snapshot>` and start it again from the Proxmox console.

## Comparison

Compare the **execution path** when choosing a deployment. Individual projects may offer additional modes.

| Approach | How it reaches the workload | Trust placed in the gateway |
|---|---|---|
| API only · Docker `proxmox-mcp` variants, [Proximo](https://github.com/john-broadway/proximo) | Cluster monitoring and lifecycle control via API | Token privileges determine scope. API-only monitoring provides no in-container maintenance shell. |
| Host SSH · [ProxmoxMCP-Plus](https://github.com/im-xiangda-li/ProxmoxMCP-Plus) (commands are optional), [husniadil/proxmox-mcp-server](https://github.com/husniadil/proxmox-mcp-server), [lidless-labs/proxmox-mcp](https://github.com/lidless-labs/proxmox-mcp) | SSH to the hypervisor, then `pct exec` | An SSH credential with root or `pct exec` rights extends the impact of compromise to the host or all its containers. |
| **proxmox-agent-gateway** | Read-only monitoring API plus direct SSH to each enrolled LXC | Gateway holds target keys. Linux ACLs restrict shell access and an optional broker handles privileged work. |

## Self-tests

Run from the checkout on Linux or WSL. The standalone CLI check also works without a live cluster.

```bash
python3 tests/selfcheck.py          # 18 broker, 17 CLI, 16 server and 3 installer checks
python3 tests/web_test.py           # Website and approvals over real HTTPS, needs the packages mcp and uvicorn (14 checks)
pve-mcp --selftest                  # Installed CLI only (14 checks)
sudo python3 tests/container_test.py  # Real enrollment over SSH in throwaway Debian 12 and 13 containers (about 30 seconds)
python3 tests/selfcheck.py --live   # Offline suite + gateway HTTPS checks (33 tools, 3 prompts, 2 resources)
```

| Suite | Coverage |
|---|---|
| **Broker · 18** | Disabled operations, protected services and aliases, Compose input and log policy, writable directories, failed parent checks, forbidden verbs, bounded output, stealth-Unicode stripping & `server.py` parity, `request_id` correlation & log-injection rejection, exclusive locking, `plan-update` simulation, NDJSON/array `compose ps` & pre/post `service_diff`, log tail and redaction, crash loop detection, `disk-usage` path policy, cleanup preview and `deny_logs`, jobs, app updates |
| **CLI · 17** | Atomic target and host-key updates, bootstrap restrictions, status rendering, self and privileged guest refusal, enrollment parsing and fingerprints, latest audit lookup, terminal behavior, `FREEZE` fail-closed handling, Anti-SSRF blocked IPs, `client-config` (no bearer leak), `token-help`, PBS setup, wizard suggestions, log consent, upgrade and complete translation |
| **Server · 16** | UPID validation, PBS monitoring, partial backup results, PCI and guest device fields, SMART disk validation, journal filtering and permission denial, disk growth trend, snapshot reuse and job replies |
| **Website · 14** | Login, cookies, foreign origins and hosts, guessing the password, automatic and approved actions, denial, signatures bound to action, container and time, rules, the blocks that connect AI clients, snapshots, notifications, starting and resizing guests against a small stand-in for the Proxmox API, emergency stop, website not running |
| **Installer · 3** | `install.sh` copies existing files and writes every required setting, firewall rule for listed clients, all clients and invalid input, temporary key handling, uninstall |
| **Live** | Missing bearer rejection, MCP initialization, exact 33-tool inventory + annotations, monitoring & RRD calls, invalid VMID/UPID and unenrolled shell denial, 3 prompts and 2 resources (`audit://recent`, `targets://policy`) |
| **Container · 19** | Real `enroll-ct.sh`, SSH and broker: user rights, locked home, process cleanup with parallel connections, journal consent and its withdrawal, crash loop, protected units, bind mounts, cleanup, package repair, locked data folders in a Compose project, jobs, app detection, app updates, signed root commands, upgrade, removal without a key, network guard, access without a shell, downgrade and uninstall. Not covered: Docker and the Proxmox API |

`container_test.py` never runs on your Proxmox host or a real container. It needs a Linux machine or WSL with systemd and `apt install systemd-container debootstrap debian-archive-keyring`. The first run downloads the base images to `/var/cache/proxmox-mcp-test` (about 640 MB). `--keep` leaves the containers running for debugging.

Run `--live` on the gateway with access to `bearer` and `mcp-ca.crt`. It uses loopback port 8443, expects at least one visible guest and assumes VMID `999999` is unenrolled.

## Repository layout

| Location | Role |
|---|---|
| [install.sh](install.sh) | Creates and sets up the gateway container from the Proxmox host |
| [server.py](server.py) · [service](proxmox-mcp.service) · [daily check](proxmox-mcp-check.timer) · [filter](proxmox-mcp-filter) | HTTPS gateway, systemd credentials and nftables |
| [web.py](web.py) · [guests.py](guests.py) · [connect.py](connect.py) · [web/](web) · [service](proxmox-mcp-web.service) | Website: approvals, rules and history. Look based on [T3 Code](https://github.com/pingdotgg/t3code), [licenses](web/LICENSES.txt) of font and icons |
| [pve-mcp](pve-mcp) · [enroll-ct.sh](enroll-ct.sh) · [ct-ops-broker](ct-ops-broker) | Gateway CLI, target installer and privileged maintenance |
| [env.example](env.example) · [targets.example.json](targets.example.json) | Gateway configuration and per-VMID policy |
| [tests/selfcheck.py](tests/selfcheck.py) | Offline and live verification |
| [tests/web_test.py](tests/web_test.py) | Website and approvals end to end |
| [tests/gateway_test.sh](tests/gateway_test.sh) | Installation, both services under systemd, upgrade and rollback, only on a CI runner |
| [tests/container_test.py](tests/container_test.py) | Enrollment and broker in real throwaway containers |
| [assets/render.py](assets/render.py) | Renders the terminal pictures above from the real CLI output |

## License

[MIT](LICENSE)

This is an independent project. It is not affiliated with or endorsed by Proxmox Server Solutions GmbH. Proxmox is a registered trademark of that company.
