#!/usr/bin/env python3
"""Runs enroll-ct.sh and ct-ops-broker in real, throwaway Debian containers (systemd-nspawn), reached over real SSH.

    sudo python3 tests/container_test.py            # Debian 12 and 13 in parallel
    sudo python3 tests/container_test.py trixie     # one release
    sudo python3 tests/container_test.py --keep     # leave the containers running for debugging

Needs: apt install systemd-container debootstrap debian-archive-keyring
The base images are built once in /var/cache/proxmox-mcp-test (delete a folder there to rebuild it). Each run
works on an overlay of them, so nothing a test does survives. Docker and the Proxmox API are not covered.
"""
import argparse
import base64
import hashlib
import hmac
import importlib.machinery
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path("/var/cache/proxmox-mcp-test")
SUITES = {"bookworm": 12, "trixie": 13}
APPROVAL_KEY = "5e" * 32
PACKAGES = "systemd,systemd-sysv,dbus,libpam-systemd,openssh-server,sudo,python3,acl,procps,iproute2,nftables"


def sh(*args, check=True, timeout=60, stdin=None) -> subprocess.CompletedProcess:
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, input=stdin if stdin is not None else "")
    if check and p.returncode != 0:
        raise AssertionError(f"{shlex.join(args)[:300]}\nrc={p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")
    return p


def wait_for(probe, what: str, timeout: float = 30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := probe():
            return result
        time.sleep(0.2)
    raise AssertionError(f"Timeout: {what}")


class Container:
    def __init__(self, suite: str):
        self.suite, self.name = suite, f"mcpt-{SUITES[suite]}"  # short: interface names end at 15 characters
        self.tmp = Path(tempfile.mkdtemp(prefix=self.name + "-", dir="/var/tmp"))
        self.fs = self.tmp / "fs"
        self.host_ip, self.ip = f"10.213.{SUITES[suite]}.1", f"10.213.{SUITES[suite]}.2"
        self.leader = ""
        self.proc = None
        self.log = None

    def start(self) -> None:
        base = CACHE / self.suite
        if not base.is_dir():
            part = CACHE / f"{self.suite}.part"
            if part.exists():
                shutil.rmtree(part)  # an interrupted build
            CACHE.mkdir(parents=True, exist_ok=True)
            print(f"[{self.suite}] building the base image, only needed once ...", flush=True)
            sh("debootstrap", "--variant=minbase", "--keyring=/usr/share/keyrings/debian-archive-keyring.gpg",
               f"--include={PACKAGES}", self.suite, str(part), "http://deb.debian.org/debian", timeout=1500)
            part.rename(base)
        for d in ("up", "work", "fs"):
            (self.tmp / d).mkdir()
        sh("mount", "-t", "overlay", self.name, "-o",
           f"lowerdir={base},upperdir={self.tmp}/up,workdir={self.tmp}/work", str(self.fs))
        (self.fs / "var/log/journal").mkdir(exist_ok=True)
        (self.fs / "opt/enroll").mkdir(parents=True)
        for f in ("enroll-ct.sh", "ct-ops-broker"):
            shutil.copy(ROOT / f, self.fs / "opt/enroll" / f)
        (self.fs / "opt/enroll/approval_key").write_text(APPROVAL_KEY)
        # No name server: sudo looks up its own host name and would wait minutes for one that is out of reach
        (self.fs / "etc/hosts").write_text(f"127.0.0.1 localhost {self.name}\n")
        (self.fs / "etc/resolv.conf").unlink(missing_ok=True)
        (self.fs / "etc/resolv.conf").write_text("")
        self.log = (self.tmp / "boot.log").open("w")
        self.proc = subprocess.Popen(
            ["systemd-nspawn", "-q", "-D", str(self.fs), "-M", self.name, "-b", "--network-veth", "--private-users=no",
             "--register=no", "--resolv-conf=off", "--console=pipe", "--link-journal=no"],
            stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT)
        self.leader = wait_for(self._find_leader, "container init")
        wait_for(lambda: self.root("systemctl is-system-running", check=False).stdout.strip() in ("running", "degraded"),
                 "container boot", 60)
        veth = f"ve-{self.name}"
        sh("ip", "addr", "add", f"{self.host_ip}/30", "dev", veth)
        sh("ip", "link", "set", veth, "up")
        self.root(f"ip addr add {self.ip}/30 dev host0; ip link set host0 up; ip route add default via {self.host_ip}")

        for key in ("ai", "broker"):
            sh("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.tmp / key))

    def _find_leader(self) -> str:
        if self.proc.poll() is not None:
            raise AssertionError("systemd-nspawn ended: " + (self.tmp / "boot.log").read_text()[-1500:])
        return sh("pgrep", "-P", str(self.proc.pid), check=False).stdout.strip().split("\n")[0]

    def root(self, script: str, check=True, timeout=60, stdin=None) -> subprocess.CompletedProcess:
        """Run as root inside the container."""
        return sh("nsenter", "-t", self.leader, "-a", "env", "-i", "PATH=/usr/sbin:/usr/bin:/sbin:/bin", "HOME=/root",
                  "bash", "-c", script, check=check, timeout=timeout, stdin=stdin)

    def enroll(self, *args: str, check=True) -> subprocess.CompletedProcess:
        keys = ["--mcp-ip", self.host_ip, "--pubkey", (self.tmp / "ai.pub").read_text().strip()]
        if "--ops" in args:
            keys += ["--broker-pubkey", (self.tmp / "broker.pub").read_text().strip()]
        p = self.root(shlex.join(["bash", "/opt/enroll/enroll-ct.sh", *keys, *args]), check=check)
        if p.returncode == 0:
            res = json.loads(p.stdout.split("ENROLL_JSON:", 1)[1])
            assert res["ip"] == self.ip, res
            (self.tmp / "known").write_text(f"{self.ip} {res['host_key']}\n")
        return p

    def ssh(self, key: str, user: str, *cmd: str, stdin=None, timeout=90) -> subprocess.CompletedProcess:
        # Same options as ssh_base_args() in server.py
        return sh("ssh", "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
                  "-o", f"UserKnownHostsFile={self.tmp}/known", "-o", "ConnectTimeout=5", "-i", str(self.tmp / key),
                  "--", f"{user}@{self.ip}", *cmd, check=False, stdin=stdin, timeout=timeout)

    def ai(self, cmd: str) -> subprocess.CompletedProcess:
        return self.ssh("ai", "ai-ops", cmd)

    def broker(self, **req) -> dict:
        p = self.ssh("broker", "ai-broker", stdin=json.dumps(req) + "\n")
        assert p.returncode == 0, (req, p.stdout, p.stderr)
        return json.loads(p.stdout)

    def change(self, **action) -> dict:
        """One signed change. Long ones run as a job, wait for the result."""
        job_id = os.urandom(8).hex()
        if action["verb"] in ("restart", "cleanup"):
            return self.broker(**action, request_id=job_id, approval=self.sign(action, job_id))
        res = self.approved(action, job_id)
        return res if "error" in res else self.broker(verb="job", job_id=job_id, wait=45)["result"]

    def sign(self, job: dict, job_id: str, expires_in: int = 300) -> dict:
        """The signature that the website would make."""
        expires = int(time.time()) + expires_in
        text = json.dumps({"id": job_id, "job": job, "expires": expires}, sort_keys=True, separators=(",", ":"))
        return {"expires": expires, "mac": hmac.new(APPROVAL_KEY.encode(), text.encode(), hashlib.sha256).hexdigest()}

    def approved(self, job: dict, job_id: str, expires_in: int = 300) -> dict:
        """Start a signed job."""
        return self.broker(verb="start", job=job, request_id=job_id, approval=self.sign(job, job_id, expires_in))

    def changed(self, action: dict, job_id: str) -> dict:
        """A signed change that is done at once, with a given id."""
        return self.broker(**action, request_id=job_id, approval=self.sign(action, job_id, 300))

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)
        if self.log:
            self.log.close()
        if os.path.ismount(self.fs):
            sh("umount", str(self.fs))
        shutil.rmtree(self.tmp)


# ---- Checks: run in this order, each one builds on the container state of the one before ----

def check_unprivileged(c: Container) -> None:
    c.root("mkdir -p /srv/private /srv/open && echo geheim > /srv/private/f && logger -t app MARKER-JOURNAL && journalctl --sync")
    logind_pid = c.root("systemctl show -p MainPID --value systemd-logind").stdout.strip()
    assert logind_pid.isdigit() and int(logind_pid) > 0, logind_pid
    c.enroll("--protect", "/srv/private")
    assert c.root("systemctl is-active systemd-logind").stdout.strip() == "active"
    assert c.root("systemctl show -p MainPID --value systemd-logind").stdout.strip() == logind_pid, "SIGHUP must reload logind without restarting it"
    p = c.ai("id -un; id -Gn")
    assert p.stdout.split() == ["ai-ops", "ai-ops"], p
    assert c.ai("cat /srv/private/f").returncode != 0
    assert c.ai("sudo -n id").returncode != 0
    assert "MARKER" not in c.ai("journalctl --no-pager 2>&1").stdout, "journal readable without consent"
    assert c.ssh("ai", "ai-ops").returncode == 1, "interactive shell must be refused"
    assert c.ssh("broker", "ai-broker", stdin="{}\n").returncode == 255, "no broker without --ops"


def check_home_locked(c: Container) -> None:
    for cmd in ("touch ~/x", "mv ~/.ssh ~/.old", "echo x >> ~/.ssh/authorized_keys", "ln -sf /tmp ~/.ssh/y"):
        assert c.ai(cmd).returncode != 0, cmd
    # State left by an older version: ai-ops owns a .ssh that points into a root folder
    c.root("rm -rf /home/ai-ops/.ssh; mkdir -p /root/victim; echo keep > /root/victim/authorized_keys; "
           "ln -s /root/victim /home/ai-ops/.ssh; chown -h ai-ops /home/ai-ops /home/ai-ops/.ssh")
    c.enroll("--protect", "/srv/private")
    assert c.root("cat /root/victim/authorized_keys").stdout == "keep\n", "wrote through a symlink"
    assert c.root("stat -c %U /home/ai-ops /home/ai-ops/.ssh").stdout.split() == ["root", "root"]
    assert c.ai("true").returncode == 0


def check_process_cleanup(c: Container) -> None:
    # A second connection must survive the cleanup of the first one, a detached process must not
    with ThreadPoolExecutor(1) as pool:
        other = pool.submit(c.ai, "sleep 4; echo survived")
        wait_for(lambda: c.root("pgrep -u ai-ops -x sleep", check=False).returncode == 0, "second session")
        c.ai("setsid bash -c 'exec -a sshd sleep 301' >/dev/null 2>&1 </dev/null & "
             "cp /bin/sleep /tmp/sshd; (setsid /tmp/sshd 302 >/dev/null 2>&1 </dev/null &); sleep 0.3")
        left = c.root("pgrep -u ai-ops -af '30[12]$'", check=False).stdout
        assert not left, f"detached processes survive: {left}"
        p = other.result()
        assert p.stdout == "survived\n", ("other session was killed", p)
    # Even at the nproc limit (64) with an active forker, pure-bash /proc cleanup leaves no detached process behind
    c.ai("python3 -c 'import os, time\nd=os.open(\"/dev/null\", os.O_RDWR)\nif os.fork()==0:\n os.setsid(); [os.dup2(d,i) for i in (0,1,2)]; end=time.monotonic()+30\n while time.monotonic()<end:\n  try:\n   if os.fork()==0: os.setsid(); time.sleep(303); os._exit(0)\n  except OSError: time.sleep(0.05)\n os._exit(0)\ntime.sleep(0.5)'")
    left = c.root("pgrep -u ai-ops -af '303'", check=False).stdout
    assert not left, f"processes at ulimit survive: {left}"


def check_ops(c: Container) -> None:
    c.enroll("--protect", "/srv/private", "--ops", "--allow-journal")
    assert c.ai("id -Gn").stdout.split() == ["ai-ops", "systemd-journal"]
    assert "MARKER-JOURNAL" in c.ai("journalctl -t app --no-pager").stdout
    res = c.broker(verb="check")
    assert res.get("ok") is True, res
    assert c.ssh("broker", "ai-broker", "id", stdin="{}\n").stdout.startswith("{"), "forced command ignored"
    assert "error" in c.broker(verb="shell")


def check_restart(c: Container) -> None:
    action, rid = {"verb": "restart", "service": "cron"}, "77" * 8
    assert c.broker(**action, request_id=rid)["error"] == "policy_denied", "restart without signature"
    assert c.broker(**{**action, "service": "ssh"}, request_id=rid, approval=c.sign(action, rid))["error"] == "policy_denied"
    unit = "[Service]\nExecStart=/bin/bash -c '{}'\nRestart=always\nRestartSec=1\n"
    (c.fs / "etc/systemd/system/crash.service").write_text(unit.format("echo DB_PASSWORD=hunter2 boom; exit 3"))
    (c.fs / "etc/systemd/system/good.service").write_text(unit.format("sleep 1000"))
    c.root("systemctl daemon-reload && systemctl start good")
    good, crash = c.change(verb="restart", service="good"), c.change(verb="restart", service="crash")
    again = {"verb": "restart", "service": "good"}
    first, second = (c.broker(**again, request_id=rid, approval=c.sign(again, rid)) for _ in range(2))
    assert first["healthy"] and "error" in second, "an approval works once"
    assert good["healthy"] is True and "logs" not in good, good
    assert crash["healthy"] is False and "boom" in crash["logs"] and "hunter2" not in crash["logs"], crash
    for unit in ("ssh", "sshd", "systemd-poweroff", "systemd-reboot", "systemd-journald", "dbus", "user@0", "poweroff.target",
                 "nftables", "ai-ops-firewall", "systemd-halt", "systemd-kexec", "systemd-soft-reboot", "console-getty", "rescue", "emergency"):
        res = c.change(verb="restart", service=unit)
        assert "error" in res, (unit, res)
    assert c.root("systemctl is-system-running", check=False).stdout.strip() in ("running", "degraded")


def check_disk_usage(c: Container) -> None:
    c.root("mkdir -p /srv/private/sub /srv/alias /srv/open /root/x /home/bob/y; useradd -M bob; "
           "for d in /srv/private/sub /srv/open /root/x /home/bob/y; do head -c 3M /dev/zero > $d/name.bin; done; "
           "mount --bind /srv/private /srv/alias")
    for path in ("/", "/srv", "/home"):
        res = c.broker(verb="disk-usage", path=path)
        names = {r["path"] for r in res["largest"]}
        assert res["complete"] and names, res
        bad = [n for n in names if n.startswith(("/srv/private", "/srv/alias/", "/root/", "/home/bob/"))]
        assert not bad, bad
    assert "/srv/open/name.bin" in {r["path"] for r in c.broker(verb="disk-usage", path="/srv")["largest"]}
    for path in ("//root", "//", "/root/x", "/srv/private", "/srv/alias", "/srv/alias/sub", "/home/bob/y", "/srv/../root"):
        assert "error" in c.broker(verb="disk-usage", path=path), path
    c.root("umount /srv/alias")


def check_cleanup(c: Container) -> None:
    c.root("head -c 5M /dev/urandom > /var/cache/apt/archives/x_1_all.deb")
    assert c.broker(verb="cleanup", target="apt")["dry_run"] is True
    assert c.broker(verb="cleanup", target="apt", dry_run="false")["dry_run"] is True
    assert (c.fs / "var/cache/apt/archives/x_1_all.deb").exists(), "preview deleted something"
    res = c.change(verb="cleanup", target="apt", dry_run=False)
    assert res["exit_code"] == 0 and not (c.fs / "var/cache/apt/archives/x_1_all.deb").exists(), res
    assert c.change(verb="cleanup", target="journal", dry_run=False)["exit_code"] == 0
    assert "MARKER-JOURNAL" in c.root("journalctl -t app --no-pager").stdout, "recent log lines deleted"
    assert "error" in c.change(verb="cleanup", target="/srv", dry_run=False)


def check_repair(c: Container) -> None:
    # A package that was unpacked but never configured, as after a power loss
    c.root("mkdir -p /tmp/p/DEBIAN && printf 'Package: mcp-demo\\nVersion: 1\\nArchitecture: all\\nMaintainer: t <t@example.com>\\n"
           "Description: demo\\n' > /tmp/p/DEBIAN/control && dpkg-deb -b /tmp/p /tmp/p.deb && dpkg --unpack /tmp/p.deb")
    assert c.root("dpkg --audit").stdout, "test setup: nothing to repair"
    res = c.change(verb="repair")
    assert res["exit_code"] == 0 and not c.root("dpkg --audit").stdout, res
    assert "install ok installed" in c.root("dpkg -s mcp-demo").stdout


def check_compose_data_folders(c: Container) -> None:
    """Layout of the Immich template: photos and a private database inside the Compose folder."""
    c.root("mkdir -p /opt/immich/library/thumbs /opt/immich/postgres /opt/immich/cfg && cd /opt/immich && "
           "echo 'services: {}' > docker-compose.yml && echo DB_PASSWORD=x > .env && echo photo > library/thumbs/a.jpg && "
           "chown 999 postgres && chmod 700 postgres && chmod 777 library/thumbs")
    enroll = ("--ops", "--allow-journal", "--compose", "immich=/opt/immich", "--protect", "/srv/private")
    c.enroll(*enroll)
    assert c.ai("cat /opt/immich/library/thumbs/a.jpg").stdout == "photo\n", "test setup: photos should be readable"
    res = c.broker(verb="check")
    assert not res["ok"] and "writable_path_inside_compose_dir" in str(res), res
    c.enroll(*enroll, "--protect", "/opt/immich/library")
    res = c.broker(verb="check")
    assert res.get("ok") is True, res
    assert c.ai("cat /opt/immich/library/thumbs/a.jpg").returncode != 0, "photos readable"
    assert c.ai("ls /opt/immich/library").returncode != 0, "photo names readable"
    assert "error" in c.broker(verb="disk-usage", path="/opt/immich/library")
    # A folder ai-ops may enter but not list could hide something writable: still refused
    c.root("chmod 711 /opt/immich/cfg")
    assert c.broker(verb="check")["ok"] is False
    c.root("chmod 755 /opt/immich/cfg && chown ai-ops /opt/immich/cfg && chmod 0 /opt/immich/cfg")
    assert c.broker(verb="check")["ok"] is False, "ai-ops could chmod its own folder"
    c.root("chown root /opt/immich/cfg && chmod 755 /opt/immich/cfg")


def check_jobs(c: Container) -> None:
    """A slow package update outlives the connection, blocks other changes and reports its result later."""
    c.root("mkdir -p /tmp/s/DEBIAN && printf 'Package: mcp-slow\\nVersion: 1\\nArchitecture: all\\nMaintainer: t <t@example.com>\\n"
           "Description: demo\\n' > /tmp/s/DEBIAN/control && printf '#!/bin/sh\\nsleep 6\\n' > /tmp/s/DEBIAN/postinst && "
           "chmod 755 /tmp/s/DEBIAN/postinst && dpkg-deb -b /tmp/s /tmp/s.deb && dpkg --unpack /tmp/s.deb")
    job = "ab" * 8
    res = c.approved({"verb": "repair"}, job)
    assert res == {"job_id": job, "state": "running", "request_id": job}, res
    assert c.broker(verb="job", job_id=job)["state"] == "running"
    assert "job_status" in c.change(verb="restart", service="good")["detail"], "restart in the middle of an update"
    assert "error" in c.approved({"verb": "update"}, "cd" * 8)
    assert "approval" in c.broker(verb="start", job={"verb": "update"}, request_id="ce" * 8)["detail"], "system update without signature"
    assert c.root(f"systemctl restart ct-ops-job-{job}", check=False).returncode != 0, "needrestart could kill the job"
    res = c.broker(verb="job", wait=40)
    assert res["state"] == "finished" and res["job_id"] == job and res["result"]["exit_code"] == 0, res
    assert "install ok installed" in c.root("dpkg -s mcp-slow").stdout
    assert "error" in c.approved({"verb": "restart", "service": "good"}, "ef" * 8)
    assert "error" in c.broker(verb="job", job_id="../../etc")
    assert c.root("stat -c %a /var/lib/ct-ops-broker/jobs").stdout == "700\n"
    # Killed job, as after stopping the container
    c.root("dpkg --unpack /tmp/s.deb")
    c.approved({"verb": "repair"}, "12" * 8)
    c.root(f"systemctl kill -s KILL ct-ops-job-{'12' * 8}")
    assert c.broker(verb="job", wait=20)["state"] == "interrupted"
    assert c.change(verb="repair")["exit_code"] == 0


FAKE_DOCKER = """#!/bin/sh
case "$1 $2" in
  "ps -aq") echo 1234 ;;
  "inspect --type") printf 'A\\tghcr.io/immich-app/immich-server:release\\nM\\tghcr.io/immich-app/immich-server:release\\t/srv/fotos\\t/data\\n\\n' ;;
  "compose ps") ;;
  "compose config") printf 'services:\\n  db:\\n    image: postgres:16\\n    volumes:\\n      - type: bind\\n        source: /srv/pg\\n        target: /var/lib/postgresql/data\\n' ;;
esac
"""


def check_app_detection(c: Container) -> None:
    """The scan of `pve-mcp add` finds the folders of an app, its proposal can be enrolled, later folders are reported."""
    loader = importlib.machinery.SourceFileLoader("pve_mcp_ct", str(ROOT / "pve-mcp"))
    cli = importlib.util.module_from_spec(importlib.util.spec_from_loader("pve_mcp_ct", loader))
    loader.exec_module(cli)
    (c.fs / "usr/bin/docker").write_text(FAKE_DOCKER)
    c.root("chmod 755 /usr/bin/docker; mkdir -p /srv/fotos /srv/pg /opt/stacks/app/config /opt/stacks/daten; "
           "echo 'services: {db: {environment: {POSTGRES_PASSWORD: hunter2}}}' > /opt/stacks/app/compose.yml; touch /srv/fotos/{1..25}.jpg")

    def remote(cmd, data=b"", timeout=60, show=None):
        p = c.root(cmd, check=False, timeout=timeout, stdin=data.decode())
        return p.returncode, p.stdout
    scan = cli.scan_ct(remote, [])
    assert cli.find_apps(scan) == ["Immich"], scan
    assert {m[2] for m in scan["mounts"]} == {"/srv/fotos", "/srv/pg"}, scan["mounts"]
    assert scan["folders"]["/srv/fotos"]["content"] == cli.LABELS["photos"] and scan["compose"]["/opt/stacks/app"], scan
    acc = cli.choose_access(argparse.Namespace(ops=True, no_shell=False, app_update=False, compose=["app=/opt/stacks/app"], protect=[]), remote, {}, {}, False)
    assert acc.shell and {"/srv/fotos", "/srv/pg", "/opt/stacks/daten", "/opt/stacks/app/config"} <= set(acc.protect), acc
    c.enroll("--ops", "--allow-journal", "--compose", "app=/opt/stacks/app", *[x for p in acc.protect for x in ("--protect", p)])
    assert c.broker(verb="check").get("ok") is True, c.broker(verb="check")
    assert "hunter2" not in c.ai("cat /opt/stacks/app/compose.yml 2>&1").stdout, "password in the Compose file is readable"
    entry = {"open_paths": acc.left_open, "compose": acc.compose}

    def new_open():
        p = c.ai(f"sh -c {shlex.quote(cli.OPEN_SH)} sh /opt/stacks/app")
        assert p.returncode == 0, p
        return cli.new_open_folders(p.stdout, entry)
    assert new_open() == [], new_open()
    c.root("mkdir -p /srv/neu /opt/stacks/neu /opt/stacks/app/neu; setfacl -b /srv/fotos")
    assert new_open() == ["/opt/stacks/app/neu", "/opt/stacks/neu", "/srv/fotos", "/srv/neu"], new_open()
    c.root("rm -r /usr/bin/docker /srv/neu /opt/stacks /srv/pg")


def check_app_update(c: Container) -> None:
    updater = c.fs / "usr/bin/update"
    updater.write_text("""#!/usr/bin/env bash
export SCRIPT_SLUG="demo"
export COMMUNITY_SCRIPTS_URL="https://raw.githubusercontent.com/community-scripts/ProxmoxVE/main"
[ "$PHS_SILENT" = 1 ] && [ "$HOME" = /root ] && [ "$(id -u)" = 0 ] || exit 9
if : 2>/dev/null </dev/tty; then exit 8; fi
read -r answer && exit 7
printf '\\033[33mworking\\033[0m\\rdone\\n'; sleep 2; echo 1.1.0 > ~/.demo
rm -r /srv/demo; mkdir /srv/demo
""")
    c.root("chmod 755 /usr/bin/update; echo 1.0.0 > /root/.demo; echo 1234 > /root/.pin; mkdir /srv/demo")
    c.enroll("--ops", "--protect", "/srv/private")
    assert "error" in c.broker(verb="plan-app-update") and "error" in c.broker(verb="app-update"), "runs without permission"
    c.enroll("--ops", "--protect", "/srv/private", "--protect", "/srv/demo", "--app-update")
    assert c.ai("ls /srv/demo").returncode != 0
    plan = c.broker(verb="plan-app-update")
    assert plan["app"] == "demo" and plan["versions"] == {"demo": "1.0.0"}, plan
    job = "34" * 8
    assert "approval" in c.broker(verb="start", job={"verb": "app-update"}, request_id=job)["detail"], "no signature"
    res = c.approved({"verb": "app-update"}, job)
    assert res.get("state") == "running", res
    res = c.broker(verb="job", wait=30)["result"]
    assert res["exit_code"] == 0 and res["changed"] == {"demo": ["1.0.0", "1.1.0"]} and res["stdout"].strip() == "done", res
    assert c.ai("ls /srv/demo").returncode != 0, "a replaced folder lost its lock"
    c.root("chmod 757 /usr/bin/update")
    assert "error" in c.approved({"verb": "app-update"}, "56" * 8), "updater writable by others"
    c.root("rm -r /usr/bin/update /srv/demo")


def check_root_commands(c: Container) -> None:
    """Root needs a signature for exactly this command. It works once, and folder locks survive it."""
    assert c.root("stat -c '%a %U' /etc/ct-ops-broker/approval_key").stdout == "600 root\n"
    assert c.ai("cat /etc/ct-ops-broker/approval_key").returncode != 0
    c.root("mkdir -p /srv/demo")
    c.enroll("--ops", "--protect", "/srv/private", "--protect", "/srv/demo")
    cmd = {"verb": "root-exec", "command": "id -u; echo 'ü $HOME'; rm -r /srv/demo; mkdir /srv/demo"}
    for res in (c.broker(verb="start", job=cmd, request_id="a1" * 8), c.broker(**cmd), c.approved(cmd, "a1" * 8, -5)):
        assert res["error"] == "policy_denied", res
    res = c.approved(cmd, "a1" * 8)
    assert res.get("state") == "running", res
    res = c.broker(verb="job", job_id="a1" * 8, wait=20)["result"]
    assert res["exit_code"] == 0 and res["stdout"] == "0\nü $HOME\n", res
    assert c.ai("ls /srv/demo").returncode != 0, "a replaced folder lost its lock"
    assert "error" in c.approved(cmd, "a1" * 8), "approval used twice"
    c.root("rm -r /srv/demo")


def check_file_edit(c: Container) -> None:
    """Change a file with a signature, take it back, and refuse links, locked folders and protected places."""
    c.enroll("--ops", "--protect", "/srv/private")
    c.root("printf 'workers: 8\\n' > /etc/demo.conf; chmod 640 /etc/demo.conf; chown root:adm /etc/demo.conf; ln -sf /etc/shadow /etc/demo-link; install -d -m 777 /srv/writable; echo a > /srv/writable/f")
    assert c.ai("touch /srv/writable/x").returncode == 0, "test setup: ai-ops must be able to write here"
    edit = {"verb": "file-edit", "path": "/etc/demo.conf", "old": "workers: 8", "new": "workers: 2"}
    assert c.broker(**edit, request_id="c1" * 8)["error"] == "policy_denied", "change without signature"
    # ai-ops cannot read this file, so the preview says nothing about it
    assert c.broker(**{**edit, "verb": "plan-file-edit", "old": "guess"}) .get("checked") is False
    res = c.changed(edit, "c1" * 8)
    assert res["undo"] is True and c.root("cat /etc/demo.conf; stat -c '%a %U:%G' /etc/demo.conf").stdout == "workers: 2\n640 root:adm\n", res
    assert "error" in c.changed(edit, "c1" * 8), "approval used twice"
    c.changed({"verb": "file-undo", "edit": "c1" * 8}, "c2" * 8)
    assert c.root("cat /etc/demo.conf").stdout == "workers: 8\n"
    for i, path in enumerate(("/etc/demo-link", "/etc/shadow", "/srv/private/f", "/etc/ct-ops-broker/config.json", "/srv/writable/f")):
        res = c.changed({**edit, "path": path, "old": "a", "new": "b"}, f"f{i}" * 8)
        assert "error" in res and "already exists" not in str(res), (path, res)
    c.root("rm -rf /etc/demo.conf /etc/demo-link /srv/writable")


def check_access(c: Container) -> None:
    """The gateway sees what ai-ops can read, and nothing in locked folders."""
    loader = importlib.machinery.SourceFileLoader("pve_mcp_access", str(ROOT / "pve-mcp"))
    cli = importlib.util.module_from_spec(importlib.util.spec_from_loader("pve_mcp_access", loader))
    loader.exec_module(cli)
    c.root("mkdir -p /srv/pictures /srv/secret-pictures /opt/tool /var/backups; for i in 1 2 3 4 5 6; do head -c 20000 /dev/zero > /srv/pictures/$i.jpg; done; cp /srv/pictures/* /srv/secret-pictures; "
           "echo DB_PASSWORD=hunter2secret > /opt/tool/.env; head -c 20000 /dev/zero > /var/backups/all.sql; chmod 644 /opt/tool/.env /var/backups/all.sql; "
           "printf '[Service]\\nExecStart=/bin/sleep 900\\nEnvironment=API_TOKEN=abc12345\\n' > /etc/systemd/system/demo-secret.service; "
           "setsid python3 -c 'import time; time.sleep(60)' --password=hunter2secret >/dev/null 2>&1 </dev/null &")
    c.enroll("--ops", "--protect", "/srv/private", "--protect", "/srv/secret-pictures")
    p = c.ssh("ai", "ai-ops", "python3 -I - 0", stdin=cli.ACCESS_PY)
    assert p.returncode == 0 and "hunter2" not in p.stdout, p
    found = {(f["kind"], f["path"]) for f in cli.access_found(p.stdout)["found"]}
    want = {("media", "/srv/pictures"), ("secret", "/opt/tool"), ("backup", "/var/backups"), ("secret", "/etc/systemd/system"), ("cmdline", "python3")}
    assert want <= found and not any("secret-pictures" in path or "/srv/private" in path for _, path in found), found
    c.root("pkill -f hunter2secret; rm -r /srv/pictures /srv/secret-pictures /opt/tool /var/backups/all.sql /etc/systemd/system/demo-secret.service", check=False)


def check_services(c: Container) -> None:
    c.enroll("--ops", "--protect", "/srv/private")
    c.root("systemd-run --unit demo-broken /bin/false; sleep 1", check=False)
    res = c.broker(verb="health")
    assert "demo-broken.service" in res["failed_units"] and type(res["oom_kills"]) is int and "error" not in res, res
    c.root("systemctl reset-failed")
    # The cleanup after a command kills the session manager of ai-ops. Without our setting that looks like a crash, with it not.
    unit, conf = "user@49150.service", "/etc/systemd/system/user@49150.service.d/ai-ops.conf"
    c.root(f"mv {conf} /root/ai-ops.conf; systemctl daemon-reload")
    c.ai("sleep 1")
    wait_for(lambda: unit in c.broker(verb="health")["failed_units"], "test setup: session manager counts as crashed", 15)
    c.root(f"mv /root/ai-ops.conf {conf}; systemctl daemon-reload; systemctl reset-failed")
    c.ai("sleep 1")
    wait_for(lambda: c.root(f"systemctl is-active {unit}", check=False).stdout.strip() in ("inactive", "failed"), "session manager ended", 15)
    assert c.broker(verb="health")["failed_units"] == []
    c.root("printf '[Service]\\nExecStart=/bin/sleep 900\\n[Install]\\nWantedBy=multi-user.target\\n' > /etc/systemd/system/demo-sleep.service; systemctl daemon-reload")
    for i, (action, state, boot) in enumerate((("enable", "active", "enabled"), ("stop", "inactive", "enabled"), ("start", "active", "enabled"), ("disable", "inactive", "disabled"))):
        res = c.changed({"verb": "service", "service": "demo-sleep", "action": action}, f"e{i}" * 8)
        assert res["healthy"] and res["active_state"] == state and res["at_boot"] == boot, res
    assert "error" in c.changed({"verb": "service", "service": "ssh", "action": "stop"}, "e9" * 8), "ssh is protected"
    assert "protected" in c.broker(verb="plan-service", service="ssh")["detail"] and c.broker(verb="plan-service", service="demo-sleep")["service"] == "demo-sleep.service"
    c.root("rm /etc/systemd/system/demo-sleep.service; systemctl daemon-reload")


def check_upgrade(c: Container) -> None:
    """`pve-mcp upgrade` replaces the broker through the broker and keeps the rights."""
    c.root("mkdir -p /srv/gone")
    c.enroll("--ops", "--protect", "/srv/private", "--protect", "/srv/gone", "--deny-logs")
    c.root("rm -r /srv/gone")
    files = {f: (ROOT / f).read_bytes() for f in ("enroll-ct.sh", "ct-ops-broker")}
    files["ct-ops-broker"] += b"# new version\n"
    job = {"verb": "upgrade", "files": {k: base64.b64encode(zlib.compress(v)).decode() for k, v in files.items()},
           "args": ["--lang", "de", "--mcp-ip", c.host_ip, "--pubkey", (c.tmp / "ai.pub").read_text().strip(), "--protect", "/srv/private",
                    "--protect", "/srv/gone", "--ops", "--broker-pubkey", (c.tmp / "broker.pub").read_text().strip(), "--deny-logs"]}
    assert c.broker(verb="start", job=job, request_id="b1" * 8)["error"] == "policy_denied", "upgrade without signature"
    res = c.approved(job, "b1" * 8)
    assert res.get("state") == "running", res
    res = c.broker(verb="job", job_id="b1" * 8, wait=40)
    assert res["result"]["exit_code"] == 0 and "Benutzer ai-ops bereit" in res["result"]["stdout"], res
    assert c.root("tail -n 1 /usr/local/sbin/ct-ops-broker").stdout == "# new version\n"
    assert c.root("cat /etc/ct-ops-broker/approval_key").stdout == APPROVAL_KEY
    assert c.ai("cat /srv/private/f").returncode != 0 and c.ai("true").returncode == 0
    cfg = json.loads(c.root("cat /etc/ct-ops-broker/config.json").stdout)
    assert cfg["deny_logs"] is True and cfg["ops_enabled"] is True, cfg
    assert not c.root("ls -d /var/lib/ct-ops-broker/ct-ops-upgrade-* 2>/dev/null", check=False).stdout, "temporary files left"


def check_remote_uninstall(c: Container) -> None:
    """`pve-mcp remove` without a pasted key: the broker removes itself and lifts the locks."""
    c.enroll("--ops", "--protect", "/srv/private", "--deny-logs")
    files = {f: base64.b64encode(zlib.compress((ROOT / f).read_bytes())).decode() for f in ("enroll-ct.sh", "ct-ops-broker")}
    job = {"verb": "upgrade", "files": files, "args": ["--uninstall", "--unprotect", "/srv/private"]}
    assert "error" in c.broker(verb="start", job=job, request_id="d1" * 8), "uninstall without signature"
    res = c.approved(job, "d1" * 8)
    assert res.get("state") == "running", res
    wait_for(lambda: c.ssh("broker", "ai-broker", stdin="{}\n").returncode == 255, "the broker removes itself")
    wait_for(lambda: c.root("getent passwd ai-ops ai-broker; ls -d /etc/ct-ops-broker /usr/local/sbin/ct-ops-broker 2>/dev/null",
                            check=False).stdout == "", "nothing left")
    wait_for(lambda: c.root("systemctl list-units --no-legend 'ct-ops-job-*'").stdout == "", "job ended")
    assert "49150" not in c.root("getfacl -pn /srv/private /var/log/journal/.. 2>/dev/null").stdout, "lock left behind"
    assert not c.root("ls -d /var/lib/ct-ops-broker /etc/systemd/system/user@49150.service.d 2>/dev/null", check=False).stdout, "files left behind"
    c.enroll("--ops", "--protect", "/srv/private", "--allow-journal")  # connected again for the next checks


def check_network_guard(c: Container) -> None:
    listen = "import socket,time; s=[socket.create_server(('127.0.0.1',p)) for p in (5432,8099)]; time.sleep(60)"
    c.root(f'setsid python3 -c "{listen}" >/dev/null 2>&1 </dev/null & sleep 1; '
           "ip link add br-test type dummy; ip addr add 172.30.0.1/24 dev br-test; ip link set br-test up")

    def connect(port_at: str) -> str:
        return f"timeout 3 bash -c '</dev/tcp/{port_at}'"
    assert c.root(connect("127.0.0.1/5432"), check=False).returncode == 0, "test setup: no listener"
    assert c.ai(connect("127.0.0.1/8099")).returncode == 0, "health checks on loopback must work"
    assert c.ai(connect("127.0.0.1/5432")).returncode == 1, "database reachable"
    assert c.root(connect("172.30.0.2/80"), check=False).returncode != 1, "test setup: root is not rejected"
    assert c.ai(connect("172.30.0.2/80")).returncode == 1, "Docker network reachable"
    c.root("for i in {1..12}; do systemctl restart ai-ops-firewall || exit 1; done")  # wizard run several times
    c.root("nft delete table inet ai_ops_guard")
    assert "network guard" in str(c.broker(verb="check")), "check misses the guard"
    c.root("systemctl restart ai-ops-firewall; ip link del br-test; pkill -f create_server")


def check_fixed_actions_only(c: Container) -> None:
    c.root("mkdir -p /srv/shared && chmod 777 /srv/shared")
    c.enroll("--ops", "--no-shell", "--allow-journal", "--protect", "/srv/private", "--protect", "/srv/shared")
    assert c.ai("true").returncode == 255, "shell still open"
    assert c.broker(verb="check").get("ok") is True, c.broker(verb="check")
    assert c.change(verb="restart", service="good")["healthy"] is True
    assert "error" in c.broker(verb="disk-usage", path="/srv/shared")
    assert c.root("nft list table inet ai_ops_guard", check=False).returncode != 0
    assert c.root("bash /opt/enroll/enroll-ct.sh --mcp-ip 1.2.3.4 --pubkey x --no-shell", check=False).returncode != 0


def check_deny_logs_again(c: Container) -> None:
    """Re-enrolling with --deny-logs takes the journal away, also from a process that is already running."""
    c.root("runuser -u ai-ops -- setsid journalctl -f >/dev/null 2>&1 </dev/null & sleep 0.5")
    assert c.root("pgrep -u ai-ops journalctl", check=False).returncode == 0, "test setup: no process"
    c.root("mkdir -p /var/log/immich && echo IMG_1.jpg > /var/log/immich/web.log")
    c.enroll("--protect", "/srv/private", "--ops", "--allow-journal")
    assert c.ai("cat /var/log/immich/web.log").returncode == 0, "test setup: log should be readable"
    c.root("runuser -u ai-ops -- setsid journalctl -f >/dev/null 2>&1 </dev/null & sleep 0.5")
    c.enroll("--protect", "/srv/private", "--ops", "--allow-journal", "--deny-logs")
    assert c.root("pgrep -u ai-ops", check=False).returncode == 1, "old process keeps the journal group"
    assert c.ai("id -Gn").stdout.split() == ["ai-ops"]
    assert "MARKER" not in c.ai("journalctl --no-pager 2>&1").stdout
    assert c.ai("cat /var/log/immich/web.log").returncode != 0, "log file of an app is readable"
    crash = c.change(verb="restart", service="crash")
    assert crash["healthy"] is False and "logs" not in crash, crash
    assert "error" in c.change(verb="cleanup", target="journal", dry_run=False)
    assert c.broker(verb="check").get("ok") is True
    c.root("usermod -aG systemd-journal ai-ops")
    assert c.broker(verb="check").get("ok") is False, "check misses a forbidden group"


def check_downgrade_and_uninstall(c: Container) -> None:
    c.enroll("--unprotect", "/srv/private")
    assert c.ai("cat /var/log/immich/web.log").returncode == 0, "log lock not lifted"
    assert c.ai("cat /srv/private/f").stdout == "geheim\n", "lock not lifted"
    assert c.ssh("broker", "ai-broker", stdin="{}\n").returncode == 255, "broker survives the downgrade"
    c.root("mkdir -p /root/.ssh && printf 'ssh-ed25519 AAAA admin\\nssh-ed25519 BBBB pve-mcp-enroll\\n' > /root/.ssh/authorized_keys")
    c.root("bash /opt/enroll/enroll-ct.sh --uninstall --remove-enroll-key")
    assert c.root("cat /root/.ssh/authorized_keys").stdout == "ssh-ed25519 AAAA admin\n"
    assert c.ai("true").returncode == 255
    left = c.root("ls -d /home/ai-* /etc/ct-ops-broker /var/lib/ct-ops-broker /etc/sudoers.d/ai-broker /usr/local/sbin/* /etc/systemd/system/ai-ops-firewall.service /etc/security/limits.d/ai-ops.conf "
                  "2>/dev/null; getent passwd ai-ops ai-broker", check=False).stdout
    assert not left, left


CHECKS = [check_unprivileged, check_home_locked, check_process_cleanup, check_ops, check_restart, check_disk_usage,
          check_cleanup, check_repair, check_compose_data_folders, check_jobs, check_app_detection, check_app_update, check_root_commands, check_file_edit, check_access, check_services, check_upgrade, check_remote_uninstall,
          check_network_guard, check_fixed_actions_only, check_deny_logs_again, check_downgrade_and_uninstall]


def run_suite(suite: str, keep: bool) -> bool:
    c = Container(suite)
    ok = True
    try:
        c.start()
        for check in CHECKS:
            start = time.monotonic()
            try:
                check(c)
                print(f"[PASS] {suite}: {check.__name__[6:]} ({time.monotonic() - start:.1f}s)", flush=True)
            except Exception as exc:  # go on: one run should show every problem
                ok = False
                print(f"[FAIL] {suite}: {check.__name__[6:]}: {type(exc).__name__}: {exc}", flush=True)
    except Exception as exc:
        ok = False
        print(f"[FAIL] {suite}: start: {exc}", flush=True)
    finally:
        if keep:
            print(f"[{suite}] still running, shell: nsenter -t {c.leader} -a bash   files: {c.tmp}\n"
                  f"[{suite}] stop: kill {c.proc.pid if c.proc else '-'}; umount {c.fs}; rm -r {c.tmp}")
        else:
            c.stop()
    return ok


def main() -> int:
    args = sys.argv[1:]
    keep = "--keep" in args
    suites = [a for a in args if a != "--keep"] or list(SUITES)
    if unknown := set(suites) - set(SUITES):
        sys.exit(f"Unknown release: {', '.join(unknown)} (use {', '.join(SUITES)})")
    if os.geteuid() != 0:
        sys.exit("Run as root: sudo python3 tests/container_test.py")
    if missing := [t for t in ("systemd-nspawn", "debootstrap", "ssh", "ssh-keygen", "nsenter") if not shutil.which(t)]:
        sys.exit(f"Missing: {', '.join(missing)} (apt install systemd-container debootstrap debian-archive-keyring openssh-client)")
    with ThreadPoolExecutor(len(suites)) as pool:
        return 0 if all(list(pool.map(lambda s: run_suite(s, keep), suites))) else 1


if __name__ == "__main__":
    sys.exit(main())
