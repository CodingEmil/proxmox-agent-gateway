#!/usr/bin/env python3
"""Render the README terminal pictures from the real pve-mcp output: python3 assets/render.py"""
import importlib.machinery
import importlib.util
import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
loader = importlib.machinery.SourceFileLoader("pve_mcp", str(HERE.parent / "pve-mcp"))
cli = importlib.util.module_from_spec(importlib.util.spec_from_loader("pve_mcp", loader))
loader.exec_module(cli)

CW, LH, PAD, TOP = 8.4, 21, 22, 50  # cell width, line height, padding, title bar
COLORS = {"31": "#ff7b72", "32": "#3fb950", "33": "#e3b341", "36": "#56d4dd"}


def svg(name: str, title: str, text: str) -> None:
    lines = text.split("\n")
    w = max(cli.cells(line) for line in lines) * CW + 2 * PAD
    h = TOP + len(lines) * LH + PAD
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h}" role="img" aria-label="{escape(title)}">',
           f'<rect x=".5" y=".5" width="{w - 1:.0f}" height="{h - 1}" rx="10" fill="#0d1117" stroke="#30363d"/>',
           *[f'<circle cx="{PAD + i * 18}" cy="20" r="5.5" fill="{c}"/>' for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840"))],
           f'<text x="{w / 2:.0f}" y="25" text-anchor="middle" font-family="ui-sans-serif,system-ui,sans-serif"'
           f' font-size="13" fill="#8b949e">{escape(title)}</text>',
           '<g font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="14" fill="#e6edf3" xml:space="preserve">']
    for row, line in enumerate(lines):
        x, style = 0, ""
        for part in re.split(r"(\033\[[0-9;]*m)", line):
            if part.startswith("\033"):
                codes = part[2:-1].split(";")
                fill = next((COLORS[c] for c in codes if c in COLORS), "#8b949e" if "2" in codes else "")
                style = (f' fill="{fill}"' if fill else "") + (' font-weight="700"' if "1" in codes else "")
                continue
            for word in re.finditer(r"\S+(?: \S+)*", part):  # pin every run to its column, whatever font the viewer has
                n = cli.cells(word[0])
                out.append(f'<text x="{PAD + (x + cli.cells(part[:word.start()])) * CW:.1f}" y="{TOP + (row + .7) * LH:.1f}"'
                           f' textLength="{n * CW:.1f}" lengthAdjust="spacingAndGlyphs"{style}>{escape(word[0])}</text>')
            x += cli.cells(part)
    (HERE / name).write_text("\n".join(out + ["</g>", "</svg>", ""]), encoding="utf-8", newline="\n")


# Example data only: documentation addresses, no real cluster
GUESTS = [{"type": "lxc", "vmid": v, "name": n, "status": s} for v, n, s in (
    (110, "web", "running"), (121, "app", "running"), (122, "files", "running"), (130, "media", "running"), (199, "proxmox-mcp", "running"))]
IPS = {"110": "198.51.100.10", "121": "198.51.100.20", "122": "198.51.100.22", "130": "198.51.100.30", "199": "192.0.2.157"}
TARGETS = {"containers": {
    "110": {"access": "unprivileged", "protect_paths": ["/home/max"]},
    "121": {"access": "ops", "protect_paths": ["/mnt/photos", "/opt/vault"]},
    "122": {"access": "unprivileged", "protect_paths": ["/srv/private"]},
    "199": {"access": "none", "host": "192.0.2.157"}}}
STATUS = {"containers": {"110": {"ssh": "ok", "ts": "2026-05-04T09:42"}, "121": {"ssh": "ok", "broker": "ok", "ts": "2026-05-04T09:42"},
                         "122": {"ssh": "fail rc=255", "ts": "2026-05-04T09:42"}}}
AUDITS = {"110": {"ts": "2026-05-04T09:40", "verb": "exec", "ok": True}, "121": {"ts": "2026-05-04T08:15", "verb": "restart", "ok": True}}


def main() -> None:
    rows = cli.build_rows(GUESTS, IPS, TARGETS, STATUS, AUDITS, "192.0.2.157")
    svg("status.svg", "pve-mcp status", cli.render_table(rows, True) + "\n\n" + cli.status_footer(rows, True))
    folder = {"uid": 0, "open": True, "secret": False, "must": False, "nolock": False, "content": ""}
    server, db = "ghcr.io/immich-app/immich-server:release", "ghcr.io/immich-app/postgres:14"
    scan = {"folders": {p: folder for p in ("/opt/immich", "/opt/immich/postgres", "/mnt/photos", "/home/max")},
            "compose": {"/opt/immich": True}, "script": "", "images": [server, db],
            "mounts": [(server, "/data", "/mnt/photos"), (db, "/var/lib/postgresql/data", "/opt/immich/postgres")]}
    compose = {"immich": "/opt/immich"}
    items, locked, _, _ = cli.folder_choices(scan, [], [], ["/opt/immich"])
    svg("wizard.svg", "pve-mcp add", "\n".join(
        cli.summary_lines(cli.find_apps(scan), True, True, compose, [items[i] for i in sorted(locked)]) + [""]
        + cli.menu_lines("Does this look right?", [("Accept the proposal", "you can change it at any time"),
                                           ("Customize", "choose rights and folders one by one")], 0, set(), None, 90, 30, True)))


if __name__ == "__main__":
    main()
