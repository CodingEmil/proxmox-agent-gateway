[← Back to the README](../README.md)

# Development

## Self-tests

Run from the checkout on Linux or WSL. The standalone CLI check also works without a live cluster.

```bash
python3 tests/selfcheck.py          # 19 broker, 17 CLI, 17 server and 3 installer checks
python3 tests/web_test.py           # Website and approvals over real HTTPS, needs the packages mcp and uvicorn (28 checks)
pve-mcp --selftest                  # Installed CLI only (14 checks)
sudo python3 tests/container_test.py  # Real enrollment over SSH in throwaway Debian 12 and 13 containers (about 30 seconds)
python3 tests/selfcheck.py --live   # Offline suite + gateway HTTPS checks (49 tools, 6 prompts, 2 resources)
```

| Suite | Coverage |
|---|---|
| **Broker · 19** | Disabled operations, protected services and aliases, Compose input and log policy, writable directories, failed parent checks, forbidden verbs, bounded output, stealth-Unicode stripping & `server.py` parity, `request_id` correlation & log-injection rejection, exclusive locking, `plan-update` simulation, NDJSON/array `compose ps` & pre/post `service_diff`, log tail and redaction, crash loop detection, `disk-usage` path policy, cleanup preview and `deny_logs`, jobs, app updates |
| **CLI · 17** | Atomic target and host-key updates, bootstrap restrictions, status rendering, self and privileged guest refusal, enrollment parsing and fingerprints, latest audit lookup, terminal behavior, `FREEZE` fail-closed handling, Anti-SSRF blocked IPs, `client-config` (no bearer leak), `token-help`, PBS setup, wizard suggestions, log consent, upgrade and complete translation |
| **Server · 17** | UPID validation, PBS monitoring, partial backup results, PCI and guest device fields, SMART disk validation, journal filtering and permission denial, disk growth trend, snapshot reuse and job replies |
| **Website · 28** | Login, cookies, foreign origins and hosts, guessing the password, automatic and approved actions, denial, signatures bound to action, container and time, rules, rules for all guests, permission for an hour, loops, history filters, an old database, keys for each AI over the real MCP endpoint, file changes and undo, problems, notes, planned maintenance, new containers, watched apps, tests of backups, backups, disks, VMs, snapshots, notifications, starting and resizing guests against a small stand-in for the Proxmox API, emergency stop, website not running |
| **Installer · 3** | `install.sh` copies existing files and writes every required setting, firewall rule for listed clients, all clients and invalid input, temporary key handling, uninstall |
| **Live** | Missing bearer rejection, MCP initialization, exact 49-tool inventory + annotations, monitoring & RRD calls, invalid VMID/UPID and unenrolled shell denial, 6 prompts and 2 resources (`audit://recent`, `targets://policy`) |
| **Container · 21** | Real `enroll-ct.sh`, SSH and broker: user rights, locked home, process cleanup with parallel connections, journal consent and its withdrawal, crash loop, protected units, bind mounts, cleanup, package repair, locked data folders in a Compose project, jobs, app detection, app updates, signed root commands, upgrade, removal without a key, network guard, access without a shell, downgrade and uninstall. Not covered: Docker and the Proxmox API |

`container_test.py` never runs on your Proxmox host or a real container. It needs a Linux machine or WSL with systemd and `apt install systemd-container debootstrap debian-archive-keyring`. The first run downloads the base images to `/var/cache/proxmox-mcp-test` (about 640 MB). `--keep` leaves the containers running for debugging.

Run `--live` on the gateway with access to `bearer` and `mcp-ca.crt`. It uses loopback port 8443, expects at least one visible guest and assumes VMID `999999` is unenrolled.

## Repository layout

| Location | Role |
|---|---|
| [install.sh](../install.sh) | Creates and sets up the gateway container from the Proxmox host |
| [server.py](../server.py) · [watch.py](../watch.py) · [service](../proxmox-mcp.service) · [daily check](../proxmox-mcp-check.timer) · [filter](../proxmox-mcp-filter) | HTTPS gateway, systemd credentials and nftables |
| [web.py](../web.py) · [guests.py](../guests.py) · [connect.py](../connect.py) · [web/](../web) · [service](../proxmox-mcp-web.service) | Website: approvals, rules and history. Look based on [T3 Code](https://github.com/pingdotgg/t3code), [licenses](../web/LICENSES.txt) of font and icons |
| [pve-mcp](../pve-mcp) · [enroll-ct.sh](../enroll-ct.sh) · [ct-ops-broker](../ct-ops-broker) | Gateway CLI, target installer and privileged maintenance |
| [env.example](../env.example) · [targets.example.json](../targets.example.json) | Gateway configuration and per-VMID policy |
| [tests/selfcheck.py](../tests/selfcheck.py) | Offline and live verification |
| [tests/web_test.py](../tests/web_test.py) | Website and approvals end to end |
| [tests/gateway_test.sh](../tests/gateway_test.sh) | Installation, both services under systemd, upgrade and rollback, only on a CI runner |
| [tests/container_test.py](../tests/container_test.py) | Enrollment and broker in real throwaway containers |
| [assets/render.py](../assets/render.py) | Renders the terminal pictures in [Setup and commands](setup.md) from the real CLI output |
