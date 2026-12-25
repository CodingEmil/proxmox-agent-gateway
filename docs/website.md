[← Back to the README](../README.md)

# Website and approvals

<img src="../assets/website.png" width="100%" alt="Requests to update an app, change the memory of a VM, change a file and run a root command">

Open `https://<GATEWAY_IP>:8444` on your computer or phone. The installer prints the password. The browser warns once, because the certificate comes from your own gateway. The page speaks English and German.

- **Requests** shows the target name and ID, the proposed changes and the exact command for root access. Select the guest name to review its rules.
- **All guests** lets you search by name or ID. Select a guest to see its access level, permissions and protected folders. Guests marked **Proxmox only** have no access configured inside the guest.
- **Connect AI** creates an access for each AI program and walks you through the connection test and container enrollment. It lists all access keys with their last activity, so you can block one. The optional host journal section explains how to grant or revoke read access on the Proxmox host.
- **Notifications:** a message to your phone when something waits for you. It uses the free app [ntfy](https://ntfy.sh) and only says that something is waiting, never what or where. A button in the message opens the website. Set `MCP_NTFY_SERVER` in `/etc/proxmox-mcp/env` to use your own server.
- **History:** what the AI has done in your containers, and what you have answered. It opens with what matters: changes, refusals and your own decisions. Filter by kind, guest and period, or search. **Everything** also shows what the AI has only looked at, summed up by guest. Pure monitoring through the Proxmox API is not listed.
- **Default rules** apply to every guest for which you have not set anything else.
- **Setup and state of the gateway** appear below the requests as long as something is missing: a new version, folders that are not locked yet, containers that are out of reach.
- **Emergency stop:** locks the AI out of all containers at once.

| Kind of action | Default | Can be changed to |
|---|---|---|
| Restarts | without asking | always ask, never |
| System updates, repair, cleanup | without asking | always ask, never |
| App updates (community scripts, `docker compose up`) | always ask | without asking, never |
| Packages and services: install, start, stop, turn on or off at boot | always ask | never |
| Change a text file | always ask | never |
| Root commands | always ask | never |
| Start a container or VM | always ask | without asking, never |
| Shut down, restart or switch off a container or VM | always ask | never |
| Change memory and CPU, make a disk larger | always ask | never |
| Make a snapshot or a backup | always ask | without asking, never |
| Go back to a snapshot | always ask | never |
| Commands in a VM | never | always ask |

You set this under **Default rules** for all guests, or for a single one. Root commands, file changes, going back to a snapshot and commands in VMs are never automatic, and each one needs your password again. In containers with `Fixed actions only` root commands and file changes are off.

- **Allow for 1 hour:** next to a request you can stop the questions for this kind of action in this guest for an hour. That needs your password, and you can end it at any time.
- **Deny with a reason:** the AI reads what you write and can try something that fits.
- **Undo a file change:** the history has a button that brings the old version back, as long as nobody has changed the file since then.
- **Brake for loops:** if the AI repeats the same automatic action five times within ten minutes, or does 40 in a guest within an hour, it has to ask.

Open **Permission profile** on a guest to change several rules together. **Diagnosis only** blocks all listed actions. **Ask first** requires approval for each action. **Automatic** allows the actions that support it without asking and requests approval for the rest. Blocked root commands remain blocked. Profiles leave shell access, log access, snapshot settings and running jobs unchanged. Review the proposed changes before applying them. Granting more access requires your password.

**Containers and VMs as a whole.** The rows from *Start a container or VM* on also cover guests that are not connected, VMs included. The AI cannot get into those, but it can ask to start them or to give them more memory. The request shows the old and the new value. This needs a token of its own, which only the website can read. The installer offers to set it up, `pve-mcp guest-control` does it later. The gateway cannot switch itself off.

**Backups, larger disks and VMs** need rights that the gateway does not have at first. **Default rules** shows the command for each of them. A backup goes only to the storage that you allow, and an old one is never deleted. A disk grows by at most 100 GiB per request and can never shrink. Commands in VMs run through the QEMU guest agent with full rights, so you also have to open each VM by itself.

An unanswered request expires after 24 hours. You are signed out after 12 hours without using the page. Private networks can open the website by default. Set `MCP_WEB_CLIENTS` in `/etc/proxmox-mcp/env` to a list of addresses for less, and never forward the port to the internet. New password: `pve-mcp web-password` on the gateway.

> [!IMPORTANT]
> Do not give the password to the AI, and do not save it in a browser that the AI can control.

## Snapshots before changes

Before updates, package repairs, `docker compose up` and root commands the website recommends a snapshot of the container. You decide:

- When you allow something, it asks: **run with snapshot** or **without**. If none is possible, it warns you, says why, and you can run it anyway.
- Changes that run without asking get a snapshot whenever that is possible. If it is not, for example while a backup is running, they wait for your answer this one time.
- For each container you can set it to **automatic**, **always ask** or **never**.

This needs guest control (the installer asks, or `pve-mcp guest-control`). Without it, changes that run without asking have no snapshot.

- **An existing snapshot counts.** If there is a complete one from the last 24 hours, for example your nightly one, no new one is made. A rollback then also undoes everything that changed since. Backups (`vzdump` or PBS) are not snapshots and do not count.
- **Old ones are deleted.** After three days the website deletes the snapshots that it has made, and no others.
- **If you have chosen a snapshot and it fails, the change does not start.** The AI can ask again, and you can then run it without one.

The token of the AI has no access to snapshots. It can only ask you to make one or to go back to one, and the website does it after your answer. It can never delete one.

> [!WARNING]
> **Keep off-host PBS backups and back up bind mounts separately.** Container snapshots exclude host bind mounts. Package upgrades and Compose deployments can break applications. Going back to a snapshot discards everything that has changed in the guest since then. With ZFS only the newest snapshot can be used.
