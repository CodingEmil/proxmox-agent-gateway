[← Back to the README](../README.md)

# Website and approvals

<img src="../assets/website.png" width="100%" alt="Requests to update an app, change VM memory and run a root command, with the exact command and target IDs">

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

## Snapshots before changes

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
