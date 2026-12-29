[← Back to the README](../README.md)

# Setup and commands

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
- proposes a free, fixed IP address
- asks whether the AI may request to start, stop and resize guests, and creates a separate token for that
- sets up the website and prints its address and password
- lets you tick the containers the AI may enter and connects them one after another, without pasting keys

The list shows running, unprivileged Debian and Ubuntu containers on this host. The script places the temporary key through `pct exec` and installs `openssh-server` if it is missing. For containers on other cluster nodes, use `pve-mcp add` on the gateway.

On the host it leaves only the container, its Debian template, the API users and a role. If a step fails, it removes the token and offers to delete the unfinished container.

Give the gateway a fixed IP address, because its certificate and keys are tied to it. The certificate is valid for ten years. [Change the address](#change-the-address) later with `pve-mcp change-ip`.

Every device in your home network can reach the gateway, a long random password protects it. Never forward its ports to the internet. To let in only some computers, set `MCP_ALLOWED_CLIENTS` in `/etc/proxmox-mcp/env` to their addresses and run `systemctl restart proxmox-mcp`.

At the end the script prints the address and password of the website. There you [connect your AI client](#connect-your-ai-client).

### Connect more containers later

Paste this into the **Proxmox host shell**. Without a number it shows a list to tick, with numbers it starts right away:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)" bash add 121
```

### Uninstall, or try a local checkout

From a checkout on the host, `bash install.sh` installs the files of that checkout instead of the version on GitHub.

To remove everything, run this in the **Proxmox host shell**:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/install.sh)" bash uninstall
```

It disconnects all containers, lifts the folder locks, deletes the gateway and removes its API users and role, unless another gateway uses them. Containers with `Diagnosis` cannot be cleaned up from outside. Run `pve-mcp remove <number>` for them first if the users `ai-ops` should not stay there.

### Manual installation without the script

You need an **unprivileged Debian 13 LXC** with nesting enabled, used only as the gateway, with a fixed IP address. Run all commands as root.

#### 1. Create a read-only Proxmox token

Run this in the **Proxmox host shell**. It creates a user and token that can only read:

```bash
pveum user add ai-agent@pve --comment "MCP read-only"
pveum acl modify / --users ai-agent@pve --roles PVEAuditor
pveum user token add ai-agent@pve monitoring --privsep 1
pveum acl modify / --tokens 'ai-agent@pve!monitoring' --roles PVEAuditor
cat /etc/pve/pve-root-ca.pem
```

Keep two things from the output for step 4: the token secret next to `value`, which is shown only once, and the certificate.

#### 2. Install the gateway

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
install -m 0644 server.py watch.py web.py guests.py connect.py /opt/proxmox-mcp/
install -m 0644 web/* /opt/proxmox-mcp/web/
install -m 0755 enroll-ct.sh ct-ops-broker /opt/proxmox-mcp/
install -m 0755 pve-mcp proxmox-mcp-filter /usr/local/sbin/
ln -sf /usr/local/sbin/pve-mcp /usr/bin/pve-mcp   # `pct enter` has no /usr/local/sbin in PATH
install -m 0644 proxmox-mcp.service proxmox-mcp-web.service proxmox-mcp-check.service proxmox-mcp-check.timer proxmox-mcp-check.path /etc/systemd/system/
install -m 0640 env.example /etc/proxmox-mcp/env
# Show the container overview in every new root shell
grep -qs 'pve-mcp status' /root/.bashrc || echo '[[ $- == *i* ]] && timeout --foreground 10 pve-mcp status' >> /root/.bashrc
```

#### 3. Create keys and certificates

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

The gateway certificate is valid for 820 days. Clients trust `mcp-ca.crt`, so a later certificate from the same CA needs no change on the clients. To renew only `server.crt` with the existing `mcp-ca.key` (keeping `bearer` and SSH keys; if `mcp-ca.key` was not kept, run the CA command above first and trust the new `mcp-ca.crt` on your clients):

```bash
GATEWAY_IP=192.0.2.157
(
  set -e
  cd /etc/proxmox-mcp
  umask 077
  trap 'rm -f server.csr server.ext server.crt.new' EXIT
  openssl req -new -key server.key -subj "/CN=proxmox-mcp" -out server.csr
  printf 'subjectAltName=IP:%s,IP:127.0.0.1,DNS:localhost\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n' "$GATEWAY_IP" > server.ext
  openssl x509 -req -in server.csr -CA mcp-ca.crt -CAkey mcp-ca.key -CAcreateserial -days 820 \
    -extfile server.ext -out server.crt.new
  chmod 0644 server.crt.new
  mv server.crt.new server.crt
  systemctl restart proxmox-mcp.service proxmox-mcp-web.service
)
```

#### 4. Enter your settings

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

#### 5. Start and check

```bash
systemctl daemon-reload
pve-mcp web-password    # sets up the website and prints its password
systemctl enable --now proxmox-mcp.service proxmox-mcp-check.timer proxmox-mcp-check.path
pve-mcp doctor
```

`doctor` checks keys, certificates, API access, token rights and the service, and names anything that is missing.

### Connect your AI client

Open the website of the gateway and click **Connect AI**. The installer prints the address and the password.

Give the AI a name and choose **Create access**. Then copy the prompt and paste it into your trusted AI agent. It asks the agent to configure the MCP server and to trust the gateway certificate. The key inside is shown only this once, the website keeps only a hash of it.

Every AI program gets an access of its own. The website shows when it was last active, and you can block each one. With **May only monitor** an AI sees status, logs and metrics, but cannot run commands or ask for changes. From the second one on, a key that may change things needs your password. The history names the AI that has asked for something.

Then ask your AI: *Which containers are running on my Proxmox?* Monitoring now works for the whole cluster. For work inside a container, connect it as described below.

#### Other MCP clients, by hand

| Setting | Value |
|---|---|
| Transport | Streamable HTTP over TLS |
| Endpoint | `https://<GATEWAY_IP>:8443/mcp` |
| Header | `Authorization: Bearer <contents of /etc/proxmox-mcp/bearer>` |
| Trust | `/etc/proxmox-mcp/mcp-ca.crt` |

This is the shared key of the gateway. Programs that were connected before every AI had a key of its own use it as well. Once nobody needs it any more, block it on the website under **Connect AI**.

## Connect a container

From the Proxmox host it is [one command without pasting keys](#connect-more-containers-later). For containers on other cluster nodes, run this on the gateway:

```bash
pve-mcp add
```

The container must be an unprivileged Debian or Ubuntu LXC with `openssh-server`. The wizard shows one line to paste into the container's root console. Compare the fingerprint. The wizard then looks at the container, recognizes the apps in it and proposes what to allow and what to lock. Press Enter to accept, or choose `Customize` to decide on every folder:

<img src="../assets/wizard.svg" width="760" alt="The pve-mcp add wizard recognizes Immich, locks photos, database and passwords and asks whether to accept">

**When in doubt, a folder is locked.** Updates, restarts and Compose logs work without reading it. The wizard recognizes apps and folders in five ways:

- **Docker** reports which folders each app really uses, also when the Compose file only says `${UPLOAD_LOCATION}`.
- **Community scripts** leave an updater behind that names the app. Every app from [community-scripts.org](https://community-scripts.org) is recognized this way.
- **A list of known apps** such as Immich, Nextcloud, Paperless, Vaultwarden and Jellyfin explains what is in them. It also covers installations without Docker. An app that is not on the list is locked all the same.
- **File endings** are counted to recognize photos, documents or databases. No file is opened, and no file name leaves the container.
- **Storage** mounted from the host or a NAS. If it cannot be locked inside the container, the wizard proposes `Fixed actions only`.

The gateway checks once a day whether new folders have appeared that nobody has decided on. The website and `pve-mcp status` then tell you to run `pve-mcp add` again.

The wizard also asks whether the AI may read the logs of this container. Choose `No` if they contain credentials or private data. To change or unlock something later, run the wizard again for the same container.

### What happens in the background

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

### Options, limits and troubleshooting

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

### Manual setup without temporary root SSH

Copy `enroll-ct.sh` and the gateway’s `ai_ops_key.pub` into a working directory on the target. Run as root inside that LXC.

```bash
bash enroll-ct.sh --mcp-ip 192.0.2.157 \
  --pubkey "$(cat ai_ops_key.pub)" --protect /opt/secret
```

This gives access for diagnosis. Maintenance needs a key that belongs to this container, use the wizard for that. The journal stays locked unless you append `--allow-journal`.

On the gateway, verify and pin the reported key as `<target-ip> ssh-ed25519 <key>` in `ct_known_hosts`. Register the VMID, host, tier and matching policy in `targets.json`, then run `pve-mcp check 110`. [targets.example.json](../targets.example.json) shows the format.

## Update everything

```bash
pve-mcp upgrade
```

It shows what is new, updates the gateway and then every connected container with maintenance rights. Your rights, locked folders and keys stay as they are. If the new version does not start, the old one comes back by itself. `pve-mcp upgrade --check` only looks.

It installs the newest [release](https://github.com/CodingEmil/proxmox-agent-gateway/releases). As long as there is none, it follows the branch `master`. `--ref master` always follows the branch, `--ref release` goes back to releases. Once a day the gateway asks GitHub whether there is something new and shows it on the website. `MCP_UPDATE_CHECK=off` in `/etc/proxmox-mcp/env` turns that off.

Containers with `Diagnosis` have no maintenance access, so nothing can update them from outside. The command lists them, run `pve-mcp add` there once. `pve-mcp doctor` also shows containers that are not up to date.

### Your gateway does not know the command yet

Run this once in the gateway container:

```bash
python3 -c "import urllib.request as u; exec(u.urlopen('https://raw.githubusercontent.com/CodingEmil/proxmox-agent-gateway/master/pve-mcp').read())" upgrade
```

It also sets up the website and prints its password. After that, run `pve-mcp add` once for each connected container. From then on `pve-mcp upgrade` does everything.

## Change the address

The certificate, the containers and the AI programs all depend on the IP address of the gateway. To change it, run this on the gateway **before** you change the address in Proxmox:

```bash
pve-mcp change-ip 192.0.2.60
```

It makes a new certificate and tells containers with maintenance rights the new address. Then set the address in Proxmox and restart the gateway container. Every AI program needs a new access from the website, and containers with `Diagnosis` have to be [connected again](#connect-more-containers-later). If the address has already changed, `pve-mcp change-ip` without a number uses the current one. Then all containers have to be connected again.

## All commands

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
| `pve-mcp guest-control` | Let the AI ask to start, stop and resize containers and VMs, and make snapshots before changes (`--remove` turns it off). `--add backup --storage NAME`, `--add disk --storage NAME`, `--add vm`, `--add options` and `--add create` show how to allow backups, larger disks, work in VMs, the start at boot and new containers. For new containers it finds the storages and the network bridge itself and asks if there are several (`--storage` and `--bridge` name them) |
| `pve-mcp host-logs` | Let the AI read the journal of the Proxmox host (`--remove` turns it off) |
| `pve-mcp change-ip [IP]` | Give the gateway a new address |
| `pve-mcp language en` | Change the language of the command line (`en` or `de`) |
| `pve-mcp token-help` | Print the commands for Proxmox tokens with minimal rights |
| `pve-mcp pbs-init` | Connect a Proxmox Backup Server (optional, read-only) |

`remove --keep-users` clears only the gateway records and leaves the AI users and their keys in the container.

## Container overview

`pve-mcp status` shows who has access to what. The overview also appears whenever you open a root shell on the gateway:

<img src="../assets/status.svg" width="100%" alt="Example output of pve-mcp status: five containers, three of them connected, one with a failed SSH check">

| Column | Meaning |
|---|---|
| `ACCESS` | Level from the table below. `-` means not connected, `none (self)` is the gateway. |
| `SSH` · `BROKER` | Result of the last check: `✓` works, `✗` failed, `·` not checked or not used |
| `LOCKED` | Number of folders locked for the AI |
| `LAST CHECK` | Last connection test, by `pve-mcp add` or `pve-mcp check` |
| `LAST AUDIT` | Last action by the AI in this container and whether it succeeded |

| Level | In the wizard | What the AI can do |
|---|---|---|
| `-` | | See status, metrics and backups only |
| `unprivileged` | Diagnosis | Also run commands as a normal user, without root, and read the system log if you allow it |
| `ops` | Maintenance | Everything from Diagnosis, plus restart services, install and repair updates, update apps from community scripts, find large folders, free disk space and manage Docker Compose |
| `ops, no shell` | Fixed actions only | The maintenance actions, but no commands of the AI's own. For containers with storage that cannot be locked, for example a NAS share |

The installer, the command line and the website speak English and German. The installer asks which one you want, `pve-mcp language de` changes it later.
