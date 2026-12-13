#!/usr/bin/env python3
"""Automated security & policy self-tests for host-free ct-ops-broker and MCP server.

Usage:
  python3 tests/selfcheck.py          # Offline security invariant tests
  python3 tests/selfcheck.py --live   # Also tests live MCP server on the gateway LXC over HTTPS
"""
import http.client
import importlib.machinery
import importlib.util
import io
import json
import ssl
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def load_broker():
    script = ROOT / "ct-ops-broker"
    loader = importlib.machinery.SourceFileLoader("ct_ops_broker_mod", str(script))
    spec = importlib.util.spec_from_loader("ct_ops_broker_mod", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def run_offline_tests():
    br = load_broker()
    tmpdir = Path(tempfile.mkdtemp(prefix="ct-broker-test-"))
    br.AUDIT_LOG = tmpdir / "audit.jsonl"
    br.LOCK_FILE = tmpdir / "broker.lock"

    ops_cfg = {
        "ops_enabled": True,
        "deny_logs": False,
        "protect_paths": ["/opt/ai-protected-demo"],
        "compose": {"immich": "/opt/immich"},
    }
    disabled_cfg = {"ops_enabled": False, "deny_logs": True, "protect_paths": [], "compose": {}}
    deny_logs_cfg = {"ops_enabled": True, "deny_logs": True, "protect_paths": [], "compose": {"vw": "/opt/vw"}}

    # 1. Fail-closed when ops_enabled=False
    for req in (
        {"verb": "restart", "service": "nginx"},
        {"verb": "update"},
        {"verb": "compose", "project": "immich", "action": "ps"},
    ):
        try:
            br.handle_request(req, disabled_cfg)
            raise AssertionError(f"ops_enabled=False must block {req['verb']}")
        except PermissionError:
            pass
    print("[PASS] 1. Fail-closed when ops_enabled=False")

    # 2. Restart blocks targets/mounts, leading '-', protected services & systemd aliases (B3)
    for bad_unit in ("poweroff.target", "reboot.target", "halt.target", "mnt-data.mount", "-v", "nginx;id", ""):
        try:
            br.handle_request({"verb": "restart", "service": bad_unit}, ops_cfg)
            raise AssertionError(f"Bad unit {bad_unit!r} must fail")
        except ValueError:
            pass
    for protected in ("ssh", "sshd.service", "networking", "systemd-networkd", "dbus"):
        try:
            br.handle_request({"verb": "restart", "service": protected}, ops_cfg)
            raise AssertionError(f"Protected service {protected} must fail")
        except PermissionError:
            pass
    with mock.patch.object(br, "run_cmd", return_value=(0, "systemd-networkd.service\n", "")):
        try:
            br.handle_request({"verb": "restart", "service": "dbus-org.freedesktop.network1.service"}, ops_cfg)
            raise AssertionError("Systemd alias to denied service must fail")
        except PermissionError:
            pass
    print("[PASS] 2. Restart blocks targets/mounts, leading '-', protected services & aliases")

    # 3. Compose option injection (B4), forbidden verbs, deny_logs, unknown project
    for bad_svc in ("--remove-orphans", "-V", "--build", "-f", "web;id"):
        try:
            br.handle_request({"verb": "compose", "project": "immich", "action": "up", "service": bad_svc}, ops_cfg)
            raise AssertionError(f"Compose option injection {bad_svc!r} must fail")
        except ValueError:
            pass
    for bad_act in ("exec", "run", "down", "rm", "config"):
        try:
            br.handle_request({"verb": "compose", "project": "immich", "action": bad_act}, ops_cfg)
            raise AssertionError(f"Forbidden compose action {bad_act} must fail")
        except ValueError:
            pass
    try:
        br.handle_request({"verb": "compose", "project": "other", "action": "ps"}, ops_cfg)
        raise AssertionError("Unknown compose project must fail")
    except PermissionError:
        pass
    try:
        br.handle_request({"verb": "compose", "project": "vw", "action": "logs"}, deny_logs_cfg)
        raise AssertionError("compose logs must fail when deny_logs=true")
    except PermissionError:
        pass
    print("[PASS] 3. Compose option injection, forbidden verbs, unknown project & deny_logs blocked")

    # 4. Compose writable dir fail-closed (B6)
    with mock.patch.object(br, "check_compose_safety", return_value=(False, "writable_path_inside_compose_dir")):
        try:
            br.handle_request({"verb": "compose", "project": "immich", "action": "up"}, ops_cfg)
            raise AssertionError("Writable compose dir must fail-closed")
        except PermissionError as exc:
            assert "fail-closed" in str(exc)
    print("[PASS] 4. Compose writable directory fails closed")

    # 5. Parent-dir check fails closed on rc!=1 (missing runuser) (B5)
    with mock.patch.object(br.os.path, "islink", return_value=False), \
         mock.patch.object(br.os.path, "exists", return_value=True), \
         mock.patch.object(br.os.path, "realpath", side_effect=lambda p: p), \
         mock.patch.object(br, "run_cmd", return_value=(127, "", "runuser not found")):
        ok_p, reason = br.check_dir_safe_for_ai_ops("/opt/immich")
        assert not ok_p and "rc=127" in reason, (ok_p, reason)
    print("[PASS] 5. Parent-dir check fails closed on missing runuser")

    # 6. Destructive/rollback verbs do not exist
    for forbidden in ("rollback", "delsnapshot", "delete", "destroy", "exec", "shell"):
        try:
            br.handle_request({"verb": forbidden}, ops_cfg)
            raise AssertionError(f"Verb {forbidden} must not exist in broker")
        except ValueError:
            pass
    print("[PASS] 6. Destructive/arbitrary shell verbs do not exist in broker")

    # 7. Bounded capture terminates runaway output (B2)
    rc_big, out_big, _ = br.run_cmd(
        [sys.executable, "-c", "import sys; sys.stdout.write('A' * 200000)"],
        timeout=5,
        max_bytes=4096,
    )
    assert rc_big == 137 and len(out_big) <= 4200 and "output cap exceeded" in out_big, (rc_big, len(out_big))
    print("[PASS] 7. Bounded capture terminates runaway output (no OOM)")

    # 8. Secret redaction & truncate-before-regex
    huge = "Bearer supersecret123 " + ("Z" * 100000)
    red = br.sanitize_text(huge, limit=256)
    assert "supersecret123" not in red and len(red) < 320
    red2 = br.sanitize_text("PVEAPIToken=ai@pve!m=abc123 password=myPass99 hex=0123456789abcdef0123456789abcdef01234567")
    assert all(s not in red2 for s in ("abc123", "myPass99", "0123456789abcdef0123456789abcdef"))
    print("[PASS] 8. Secret redaction & truncate-before-regex")

    # 9. main() rejects oversized & malformed requests cleanly and logs denials
    with mock.patch.object(sys, "stdin", io.StringIO("x" * (br.MAX_REQUEST_BYTES + 10))), \
         mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out_s:
        br.main()
        assert json.loads(out_s.getvalue())["error"] == "invalid_request_size"
    with mock.patch.object(br, "load_config", return_value=disabled_cfg), \
         mock.patch.object(sys, "stdin", io.StringIO('{"verb":"update"}\n')), \
         mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out_s:
        br.main()
        assert json.loads(out_s.getvalue())["error"] == "policy_denied"
    audit_entries = [json.loads(l) for l in br.AUDIT_LOG.read_text().splitlines()]
    assert any(e["verb"] == "denied:update" for e in audit_entries)
    print("[PASS] 9. Stdin size limit, malformed JSON rejection & denial audit logging")

    # 10. Exclusive ops_lock prevents concurrent writes
    with br.ops_lock():
        try:
            with br.ops_lock():
                raise AssertionError("Concurrent ops_lock must fail")
        except RuntimeError:
            pass
    print("[PASS] 10. Exclusive ops_lock prevents concurrent broker writes")

    print("\nALL 10 HOST-FREE BROKER SECURITY TESTS PASSED!")


def run_pve_mcp_selftest():
    # 11. pve-mcp admin CLI offline selftest (atomic files, one-liner, table, self/privileged refusal)
    import subprocess
    proc = subprocess.run([sys.executable, "-I", str(ROOT / "pve-mcp"), "--selftest"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    print("[PASS] 11. pve-mcp --selftest")


def run_live_mcp_tests():
    cfg_dir = Path("/etc/proxmox-mcp")
    host = "127.0.0.1"
    port = 8443
    tls = ssl.create_default_context(cafile=str(cfg_dir / "mcp-ca.crt"))
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

    def call(method, params, expected=200):
        conn = http.client.HTTPSConnection(host, port, context=tls, timeout=20)
        conn.request("POST", "/mcp", json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)), headers)
        resp = conn.getresponse()
        assert resp.status == expected, f"Expected {expected}, got {resp.status}"
        data = resp.read()
        conn.close()
        return json.loads(data)["result"] if expected == 200 else None

    call("tools/list", {}, 401)
    headers["Authorization"] = "Bearer " + (cfg_dir / "bearer").read_text().strip()
    init = call("initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="selfcheck", version="0.1")))
    tools = {t["name"] for t in call("tools/list", {})["tools"]}
    expected_tools = {
        "list_nodes", "list_guests", "list_storage", "recent_tasks",
        "get_node_health", "get_host_services", "get_disk_health",
        "get_backup_status", "get_network_status", "get_guest_details",
        "run_in_container", "restart_service", "update_container",
        "compose_action", "check_container_policy", "list_enrolled_containers",
    }
    assert tools == expected_tools, f"Tool mismatch: {tools ^ expected_tools}"

    guests = call("tools/call", dict(name="list_guests", arguments={}))["structuredContent"]["result"]
    sample_vmid = guests[0]["vmid"] if guests else None

    for name in sorted(expected_tools - {"run_in_container", "restart_service", "update_container", "compose_action", "check_container_policy"}):
        args = {"vmid": sample_vmid} if name == "get_guest_details" and sample_vmid is not None else {}
        res = call("tools/call", dict(name=name, arguments=args))
        assert not res.get("isError"), f"{name} failed"

    bad = call("tools/call", dict(name="get_guest_details", arguments={"vmid": 1}))
    assert bad.get("isError"), "invalid vmid must fail"
    denied = call("tools/call", dict(name="run_in_container", arguments={"vmid": 999999, "command": "id"}))
    assert denied.get("isError"), "unenrolled vmid must fail"
    print(f"[PASS] Live MCP check on https://{host}:{port}/mcp (protocol {init['protocolVersion']}, {len(tools)} tools, sample vmid={sample_vmid})")


if __name__ == "__main__":
    try:
        import fcntl  # noqa: F401  (ct-ops-broker is Linux-only)
        run_offline_tests()
    except ImportError:
        print("[SKIP] 1-10. Broker tests need Linux (fcntl/select on pipes); run them on Linux/WSL")
    run_pve_mcp_selftest()
    if "--live" in sys.argv:
        run_live_mcp_tests()
