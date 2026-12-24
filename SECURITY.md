# Security policy

## Supported versions

Only the current `master` branch gets security fixes. There are no release branches.

## Report a vulnerability

**Please do not open a public issue or pull request for a vulnerability.**

Report it privately through GitHub: [Report a vulnerability](https://github.com/CodingEmil/proxmox-agent-gateway/security/advisories/new). If the link does not work, open an issue that only asks for a private contact, without any details.

Helpful details:

- the commit you use and the affected file or tool
- the starting point of the attacker, for example a prompt injection in a log, the `ai-ops` shell or a compromised container
- the steps to reproduce it and what the attacker gains

Remove tokens, keys, IP addresses and hostnames from logs before you send them. Test only on systems that belong to you.

This is a private project without guaranteed response times and without a bug bounty. You will be credited in the advisory if you want that.

## What counts as a vulnerability

- access to the gateway without the bearer, or past the firewall rule
- a change to Proxmox or its backup server without an approval, more than power, memory and CPU with one, or access to the Proxmox host
- root rights, or commands outside the allowed ones, through `ct-ops-broker`
- a way for `ai-ops` around folder locks, `deny_logs`, missing journal consent or the forced command
- a compromised container that gains control over the gateway or other containers
- a secret of the gateway in tool output, logs or audit entries
- an app update, a root command, a change to a guest as a whole or a looser rule without the password holder, or an approval that works for another action, container or a second time
- access to the website without its password
- an AI action that works although `FREEZE` is active, except for one that was already running

## Known limits

These follow from the design and are described in the [security model](README.md#security-model):

- Anyone with the bearer and network access can use every right you granted.
- The AI can run any command as the unprivileged user `ai-ops` and read every file that all users can read.
- The redaction of secrets in logs is best effort. With journal access the AI can encode logs and get around it. Lock the logs of sensitive containers.
- A root command that you allow can do anything in that container. Read it first.
- `ops` can restart services and update packages, which can cause an outage.
- Tool output can contain prompt injections. The rights per container limit the damage, not the text filter.

A new way to get more out of these limits than described is still worth a report.

## Emergency

Press the emergency stop on the website or run `pve-mcp freeze` on the gateway. It locks the AI out of all containers at once, monitoring keeps running. Commands that are already running are not stopped.
