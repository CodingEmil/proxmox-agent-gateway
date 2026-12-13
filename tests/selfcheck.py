#!/usr/bin/env python3
"""Automated security & policy self-tests for host-free ct-ops-broker, pve-mcp, and MCP server.

Usage:
  python3 tests/selfcheck.py          # Offline security invariant tests
  python3 tests/selfcheck.py --live   # Also tests live MCP server on the gateway LXC over HTTPS
"""
import ast
import http.client
import importlib.machinery
import importlib.util
import io
import json
import re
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


def _extract_func_source(path: Path, func_name: str) -> str:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            return ast.get_source_segment(src, node) or ""
    raise AssertionError(f"{func_name} not found in {path}")


def run_offline_tests():
    br = load_broker()
    tmpdir = Path(tempfile.mkdtemp(prefix="ct-broker-test-"))
    br.AUDIT_LOG = tmpdir / "audit.jsonl"
    br.LOCK_FILE = tmpdir / "broker.lock"

    ops_cfg = {
        "ops_enabled": True,
        "deny_logs": False,
        "protect_paths": ["/opt/protected-demo"],
        "compose": {"app": "/opt/app"},
    }
    disabled_cfg = {"ops_enabled": False, "deny_logs": True, "protect_paths": [], "compose": {}}
    deny_logs_cfg = {"ops_enabled": True, "deny_logs": True, "protect_paths": [], "compose": {"vw": "/opt/vw"}}

    # 1. Fail-closed when ops_enabled=False
    for req in (
        {"verb": "restart", "service": "nginx"},
        {"verb": "update"},
        {"verb": "plan-update"},
        {"verb": "plan-compose", "project": "app"},
        {"verb": "compose", "project": "app", "action": "ps"},
    ):
        try:
            br.handle_request(req, disabled_cfg)
            raise AssertionError(f"ops_enabled=False must block {req['verb']}")
        except PermissionError:
            pass
    print("[PASS] 1. Fail-closed when ops_enabled=False (incl. plan-update & plan-compose)")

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
            br.handle_request({"verb": "compose", "project": "app", "action": "up", "service": bad_svc}, ops_cfg)
            raise AssertionError(f"Compose option injection {bad_svc!r} must fail")
        except ValueError:
            pass
    for bad_act in ("exec", "run", "down", "rm", "config"):
        try:
            br.handle_request({"verb": "compose", "project": "app", "action": bad_act}, ops_cfg)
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
            br.handle_request({"verb": "compose", "project": "app", "action": "up"}, ops_cfg)
            raise AssertionError("Writable compose dir must fail-closed")
        except PermissionError as exc:
            assert "fail-closed" in str(exc)
    print("[PASS] 4. Compose writable directory fails closed")

    # 5. Parent-dir check fails closed on rc!=1 (missing runuser) (B5)
    with mock.patch.object(br.os.path, "islink", return_value=False), \
         mock.patch.object(br.os.path, "exists", return_value=True), \
         mock.patch.object(br.os.path, "realpath", side_effect=lambda p: p), \
         mock.patch.object(br, "run_cmd", return_value=(127, "", "runuser not found")):
        ok_p, reason = br.check_dir_safe_for_ai_ops("/opt/app")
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

    # 8. Secret redaction, stealth-Unicode stripping & byte-identical server.py parity
    huge = "Bearer supersecret123 " + ("Z" * 100000)
    red = br.sanitize_text(huge, limit=256)
    assert "supersecret123" not in red and len(red) < 320
    red2 = br.sanitize_text("PVEAPIToken=ai@pve!m=abc123 pass\u200bword=myPass99 \u202e\U000e0041hex=0123456789abcdef0123456789abcdef01234567 Ümlaut")
    assert all(s not in red2 for s in ("abc123", "myPass99", "0123456789abcdef0123456789abcdef", "\u200b", "\u202e", "\U000e0041")), red2
    assert "Ümlaut" in red2, red2
    assert _extract_func_source(ROOT / "server.py", "sanitize_text") == _extract_func_source(ROOT / "ct-ops-broker", "sanitize_text")
    print("[PASS] 8. Secret redaction, stealth-Unicode strip & server.py sanitize_text parity")

    # 9. main() rejects oversized/malformed requests & correlates request_id safely (no log injection)
    with mock.patch.object(sys, "stdin", io.StringIO("x" * (br.MAX_REQUEST_BYTES + 10))), \
         mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out_s:
        br.main()
        assert json.loads(out_s.getvalue())["error"] == "invalid_request_size"
    with mock.patch.object(br, "load_config", return_value=disabled_cfg), \
         mock.patch.object(sys, "stdin", io.StringIO('{"verb":"update","request_id":"deadbeef12345678"}\n')), \
         mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out_s:
        br.main()
        assert json.loads(out_s.getvalue())["error"] == "policy_denied"
    with mock.patch.object(br, "load_config", return_value=ops_cfg), \
         mock.patch.object(sys, "stdin", io.StringIO('{"verb":"check","request_id":"BAD\\nINJECT"}\n')), \
         mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out_s:
        br.main()
        assert json.loads(out_s.getvalue())["error"] == "invalid_argument"
    audit_entries = [json.loads(l) for l in br.AUDIT_LOG.read_text().splitlines()]
    assert any(e["verb"] == "denied:update" and e["request_id"] == "deadbeef12345678" for e in audit_entries), audit_entries
    assert all("INJECT" not in json.dumps(e) for e in audit_entries), audit_entries
    assert any(e["verb"] == "invalid:check" and e["request_id"] is None for e in audit_entries), audit_entries
    print("[PASS] 9. Stdin cap, request_id correlation & log-injection rejection")

    # 10. Exclusive ops_lock prevents concurrent writes
    with br.ops_lock():
        try:
            with br.ops_lock():
                raise AssertionError("Concurrent ops_lock must fail")
        except RuntimeError:
            pass
    print("[PASS] 10. Exclusive ops_lock prevents concurrent broker writes")

    # 11. plan-update parser & dry-run (no ops_lock needed)
    sample_apt = (
        "Reading package lists...\n"
        "Inst openssl [3.0.11-1] (3.0.15-1 Debian-Security:12/stable [amd64])\n"
        "Inst curl [7.88.1-10] (7.88.1-11 Debian:12/stable [amd64])\n"
        "Conf openssl (3.0.15-1 Debian-Security:12/stable [amd64])\n"
    )
    with mock.patch.object(br, "run_cmd", return_value=(0, sample_apt, "")):
        plan = br.handle_request({"verb": "plan-update", "request_id": "0123456789abcdef"}, ops_cfg)
        assert plan["dry_run"] is True and plan["count"] == 2 and plan["request_id"] == "0123456789abcdef", plan
        assert plan["upgradable"][0] == {"package": "openssl", "from": "3.0.11-1", "to": "3.0.15-1"}, plan
    print("[PASS] 11. plan-update parser & read-only simulation")

    # 12. compose ps NDJSON + Array parsing & pre/post service_diff
    ndjson_ps = '{"Service":"web","State":"running","Health":"healthy","Image":"nginx:1","ID":"aaa"}\n' \
                '{"Service":"db","State":"running","Health":"-","Image":"pg:16","ID":"bbb"}\n'
    arr_ps = json.dumps([
        {"Service": "web", "State": "running", "Health": "healthy", "Image": "nginx:2", "ID": "ccc"},
        {"Service": "db", "State": "exited", "Health": "unhealthy", "Image": "pg:16", "ID": "bbb"},
    ])
    b_comp = {r["service"]: r for r in br.parse_compose_ps_json(ndjson_ps)}
    a_comp = {r["service"]: r for r in br.parse_compose_ps_json(arr_ps)}
    diff = br.build_service_diff({"old.service", "stay.service"}, {"new.service", "stay.service"}, b_comp, a_comp)
    assert diff["newly_failed"] == ["new.service"] and diff["recovered"] == ["old.service"] and diff["still_failed"] == ["stay.service"], diff
    changes = {c["service"]: c for c in diff["compose_changes"]}
    assert changes["web"]["recreated"] is True and changes["db"]["after"] == "exited/unhealthy", changes
    print("[PASS] 12. compose ps (NDJSON + JSON array) & pre/post service_diff")

    print("\nALL 12 HOST-FREE BROKER SECURITY TESTS PASSED!")


def run_pve_mcp_selftest():
    import subprocess
    proc = subprocess.run([sys.executable, "-I", str(ROOT / "pve-mcp"), "--selftest"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    print("[PASS] 13. pve-mcp --selftest (11 CLI tests)")


def run_upid_regex_test():
    tree = ast.parse((ROOT / "server.py").read_text(encoding="utf-8"))
    pattern = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UPID_RE" for t in node.targets):
            if isinstance(node.value, ast.Call) and node.value.args and isinstance(node.value.args[0], ast.Constant):
                pattern = node.value.args[0].value
    assert isinstance(pattern, str), "UPID_RE not found in server.py"
    upid_re = re.compile(pattern)
    good = "UPID:proxmox:0001A2B3:00123456:675AB123:vzdump:110:root@pam:"
    assert upid_re.fullmatch(good) and upid_re.fullmatch(good).group(1) == "proxmox"
    for bad in ("UPID:../etc:0001A2B3:00123456:675AB123:vzdump:110:root@pam:", "UPID:pve:nothex", ""):
        assert not upid_re.fullmatch(bad), bad
    print("[PASS] 14. UPID_RE validation")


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
    init = call("initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="selfcheck", version="0.2")))
    tool_list = call("tools/list", {})["tools"]
    tools = {t["name"]: t for t in tool_list}
    expected_tools = {
        "list_nodes", "list_guests", "list_storage", "recent_tasks",
        "get_node_health", "get_host_services", "get_disk_health",
        "get_backup_status", "get_network_status", "get_guest_details",
        "get_failed_task_log", "get_guest_metrics", "list_enrolled_containers",
        "run_in_container", "restart_service", "update_container",
        "compose_action", "check_container_policy",
    }
    assert set(tools) == expected_tools, f"Tool mismatch: {set(tools) ^ expected_tools}"
    # Verify MCP tool annotations exist on all 18 tools
    for name, spec in tools.items():
        ann = spec.get("annotations") or {}
        assert "readOnlyHint" in ann and "destructiveHint" in ann, (name, ann)
    assert tools["list_nodes"]["annotations"]["readOnlyHint"] is True
    assert tools["run_in_container"]["annotations"]["destructiveHint"] is True

    guests = call("tools/call", dict(name="list_guests", arguments={}))["structuredContent"]["result"]
    sample_vmid = guests[0]["vmid"] if guests else None

    ro_no_args = expected_tools - {
        "get_guest_details", "get_guest_metrics", "get_failed_task_log",
        "run_in_container", "restart_service", "update_container",
        "compose_action", "check_container_policy",
    }
    for name in sorted(ro_no_args):
        res = call("tools/call", dict(name=name, arguments={}))
        assert not res.get("isError"), f"{name} failed"

    if sample_vmid is not None:
        assert not call("tools/call", dict(name="get_guest_details", arguments={"vmid": sample_vmid})).get("isError")
        m_res = call("tools/call", dict(name="get_guest_metrics", arguments={"vmid": sample_vmid, "timeframe": "hour"}))
        assert not m_res.get("isError"), m_res

    bad_vmid = call("tools/call", dict(name="get_guest_details", arguments={"vmid": 1}))
    assert bad_vmid.get("isError"), "invalid vmid must fail"
    bad_upid = call("tools/call", dict(name="get_failed_task_log", arguments={"node": "proxmox", "upid": "UPID:evil:bad"}))
    assert bad_upid.get("isError"), "invalid upid must fail"
    denied = call("tools/call", dict(name="run_in_container", arguments={"vmid": 999999, "command": "id"}))
    assert denied.get("isError"), "unenrolled vmid must fail"

    # Prompts & Resources
    prompts = {p["name"] for p in call("prompts/list", {})["prompts"]}
    assert prompts == {"cluster_health_check", "backup_audit", "triage_ct_disk_full"}, prompts
    resources = {r["uri"] for r in call("resources/list", {})["resources"]}
    assert {"audit://recent", "targets://policy"} <= resources, resources
    pol_res = call("resources/read", {"uri": "targets://policy"})
    pol_data = json.loads(pol_res["contents"][0]["text"])
    assert "freeze" in pol_data and "containers" in pol_data, pol_data
    aud_res = call("resources/read", {"uri": "audit://recent"})
    aud_data = json.loads(aud_res["contents"][0]["text"])
    assert "entries" in aud_data and all("cmd_preview" not in (e.get("detail") or {}) for e in aud_data["entries"]), aud_data

    print(f"[PASS] Live MCP check on https://{host}:{port}/mcp (protocol {init['protocolVersion']}, "
          f"{len(tools)} tools + annotations, {len(prompts)} prompts, {len(resources)} resources, sample vmid={sample_vmid})")


if __name__ == "__main__":
    try:
        import fcntl  # noqa: F401  (ct-ops-broker is Linux-only)
        run_offline_tests()
    except ImportError:
        print("[SKIP] 1-12. Broker tests need Linux (fcntl/select on pipes); run them on Linux/WSL")
    run_pve_mcp_selftest()
    run_upid_regex_test()
    if "--live" in sys.argv:
        run_live_mcp_tests()
