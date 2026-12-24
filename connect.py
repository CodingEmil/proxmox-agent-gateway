"""How to connect an AI client: one block to paste, or one link to click. Shown by the website (web.py).

Every block can be pasted again, for example with a new password. It replaces only what it wrote itself.
"""
import base64
import json
import urllib.parse

CLIENTS = {
    "prompt": "", "claude-code": "Claude Code", "codex": "Codex", "desktop": "Claude Desktop", "cursor": "Cursor",
    "vscode": "VS Code", "pi": "Pi", "vibe": "Mistral Vibe", "other": "",
}
SYSTEMS = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}
CA_FILE = "proxmox-mcp-ca.crt"
OURS = "PROXMOX_MCP_BEARER|proxmox-mcp-ca\\.crt"  # lines that this file has written earlier

# Merges one entry into the configuration of Claude Desktop, everything else in the file stays
DESKTOP_JS = """const fs = require("fs"), os = require("os"), path = require("path");
const home = os.homedir(), win = process.platform === "win32";
const dir = win ? path.join(process.env.APPDATA, "Claude") : process.platform === "darwin"
  ? path.join(home, "Library", "Application Support", "Claude") : path.join(home, ".config", "Claude");
const file = path.join(dir, "claude_desktop_config.json");
fs.mkdirSync(dir, { recursive: true });
const old = fs.existsSync(file) ? fs.readFileSync(file, "utf8").replace(/^\\uFEFF/, "") : "";
const config = old.trim() ? JSON.parse(old) : {};
if (old) fs.writeFileSync(file + ".bak", old);
const args = ["-y", "mcp-remote", "%URL%", "--header", "Authorization:${AUTH}"];
config.mcpServers = { ...config.mcpServers, proxmox: {
  command: win ? "cmd" : "npx", args: win ? ["/c", "npx", ...args] : args,
  env: { AUTH: "Bearer %BEARER%", NODE_EXTRA_CA_CERTS: path.join(home, "%CA%") } } };
fs.writeFileSync(file, JSON.stringify(config, null, 2));
console.log("OK: " + file);"""


def unix_lines(path: str, lines: list[str]) -> str:
    """Replace our own lines in a file, keep all others. $HOME in the lines is filled in when the block runs."""
    new = "\n".join(lines)
    return f"""F={path}; mkdir -p "$(dirname "$F")"; touch "$F"
{{ grep -vE '{OURS}' "$F"; cat <<EOF
{new}
EOF
}} > "$F.new"; cat "$F.new" > "$F"; rm "$F.new\""""


def windows_lines(path: str, lines: list[str]) -> str:
    new = ", ".join(f'"{line}"' for line in lines)
    return (f"$f = \"{path}\"; New-Item -ItemType Directory -Force (Split-Path $f) | Out-Null\n"
            f"$old = @(if (Test-Path $f) {{ Get-Content $f | Where-Object {{ $_ -notmatch '{OURS}' }} }})\n"
            # WriteAllLines: no BOM, which Set-Content of Windows PowerShell would add
            f"[IO.File]::WriteAllLines($f, [string[]]($old + @({new})))")


def save_ca(system: str, ca: str) -> str:
    if system == "windows":
        return f"@'\n{ca}\n'@ | Set-Content -Encoding ascii \"$HOME\\{CA_FILE}\""
    return f"cat > ~/{CA_FILE} <<'EOF'\n{ca}\nEOF"


def user_environment(system: str, values: dict[str, str], graphical: bool) -> str:
    """Environment variables that last. Programs with a window do not read the files of the shell."""
    if system == "windows":
        return "\n".join(f'[Environment]::SetEnvironmentVariable("{k}", "{v}", "User")' for k, v in values.items())
    if not graphical:
        return ('case "$SHELL" in *zsh) R=~/.zshrc;; *) R=~/.bashrc;; esac\n'
                + unix_lines('"$R"', [f'export {k}="{v}"' for k, v in values.items()]))
    if system == "linux":
        return ("mkdir -p ~/.config/environment.d\ncat > ~/.config/environment.d/proxmox-gateway.conf <<EOF\n"
                + "\n".join(f"{k}={v}" for k, v in values.items()) + "\nEOF")
    script = "; ".join(f"launchctl setenv {k} '{v}'" for k, v in values.items())
    return f"""mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/proxmox-gateway.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>Label</key><string>proxmox-gateway</string>
<key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string><string>{script}</string></array>
<key>RunAtLoad</key><true/>
</dict></plist>
EOF
{script.replace("'", '"')}"""


def add_server(client: str, url: str, bearer: str) -> str:
    if client == "claude-code":
        return (f"claude mcp remove --scope user proxmox\n"
                f"claude mcp add --scope user --transport http proxmox {url} --header \"Authorization: Bearer {bearer}\"")
    if client == "vibe":
        return f"vibe mcp add proxmox --url {url} --api-key-env PROXMOX_MCP_BEARER"
    return f"{client} mcp add proxmox --url {url} --bearer-token-env-var PROXMOX_MCP_BEARER"


def guide(client: str, system: str, lang: str, url: str, ca: str, bearer: str) -> dict:
    """{"steps": [{"title", "text", "code", "link", "label"}]}. Contains the bearer: only for the signed-in admin."""
    if client not in CLIENTS or system not in SYSTEMS:
        raise ValueError("Unknown client or system")

    def t(de: str, en: str) -> str:
        return de if lang == "de" else en
    name, ca = CLIENTS[client], ca.strip()
    home = "$HOME\\" if system == "windows" else "$HOME/"
    ca_path = home + CA_FILE
    shell = "PowerShell" if system == "windows" else "Terminal"
    das = "PowerShell" if system == "windows" else "das Terminal"
    paste = {"title": t("In PowerShell einfügen" if system == "windows" else "Ins Terminal einfügen", f"Paste into {shell}"),
             "text": t(f"Öffne {das} auf dem Rechner mit {name} und füge alles auf einmal ein. Das Passwort steckt schon darin, "
                       "zeig den Text also niemandem.",
                       f"Open {shell} on the computer with {name} and paste everything at once. The password is already in it, "
                       "so do not show this text to anybody.")}
    test = {"title": t("Ausprobieren", "Try it"),
            "text": t(f"Schließe {name} ganz und öffne es neu. Frag dann: „Welche Container laufen auf meinem Proxmox?“",
                      f"Quit {name} completely and open it again. Then ask: “Which containers are running on my Proxmox?”")}
    if client == "prompt":
        prompt = t(
            f"Richte den Proxmox-MCP-Server namens \"proxmox\" für dich bzw. dieses KI-Programm ein, "
            f"damit du auf mein Proxmox-Agent-Gateway zugreifen kannst.\n\n"
            f"Verbindungsdaten:\n"
            f"- Name: proxmox\n"
            f"- Transport: Streamable HTTP\n"
            f"- URL: {url}\n"
            f"- Header: Authorization: Bearer {bearer}\n\n"
            f"Schritte:\n"
            f"1. Speichere das folgende CA-Zertifikat als ~/{CA_FILE} und hinterlege es so, dass dein Client dem Zertifikat vertraut "
            f"(z. B. NODE_EXTRA_CA_CERTS / SSL_CERT_FILE oder System-Zertifikatsspeicher).\n"
            f"2. Füge den MCP-Server \"proxmox\" mit URL und Authorization-Header zu deiner eigenen MCP-Konfiguration hinzu "
            f"(falls bereits ein Eintrag \"proxmox\" existiert, ersetze ihn).\n"
            f"3. Gib das Bearer-Passwort in deiner Antwort nicht wieder aus.\n"
            f"4. Sag mir am Ende Bescheid, ob ich dich kurz neu starten muss, und prüfe nach dem Verbinden, welche Container laufen.\n\n"
            f"CA-Zertifikat:\n{ca}",
            f"Set up the Proxmox MCP server named \"proxmox\" for yourself / this AI client "
            f"so you can connect to my Proxmox Agent Gateway.\n\n"
            f"Connection details:\n"
            f"- Name: proxmox\n"
            f"- Transport: Streamable HTTP\n"
            f"- URL: {url}\n"
            f"- Header: Authorization: Bearer {bearer}\n\n"
            f"Steps:\n"
            f"1. Save the CA certificate below as ~/{CA_FILE} and configure trust for your client "
            f"(e.g. NODE_EXTRA_CA_CERTS / SSL_CERT_FILE or system trust store).\n"
            f"2. Register the MCP server \"proxmox\" with the URL and Authorization header in your MCP configuration "
            f"(replace any existing \"proxmox\" entry).\n"
            f"3. Do not repeat the bearer token in your reply.\n"
            f"4. Tell me if a restart is needed, and once connected verify by listing running containers.\n\n"
            f"CA certificate:\n{ca}",
        )
        return {"steps": [
            {"title": t("Prompt an deinen KI-Agenten schicken", "Send this prompt to your AI agent"),
             "text": t("Kopiere diesen Text und füge ihn einfach in deinen KI-Agenten ein — er richtet Zertifikat und MCP-Verbindung selbst ein. "
                       "Das Passwort steckt schon darin, zeig den Text also niemandem.",
                       "Copy this text and paste it into your AI agent — it will set up the certificate and MCP connection itself. "
                       "The password is already in it, so do not show this text to anybody."),
             "code": prompt}]}
    if client == "other":
        return {"steps": [
            {"title": t("Einstellungen", "Settings"), "text": t("Für jedes Programm, das MCP über HTTP kann.", "For every program that supports MCP over HTTP."),
             "code": f"URL: {url}\nTransport: Streamable HTTP\nHeader: Authorization: Bearer {bearer}"},
            {"title": t("Zertifikat", "Certificate"), "text": t("Das Programm muss diesem Zertifikat vertrauen.", "The program has to trust this certificate."),
             "code": ca}]}
    if client == "desktop":
        script = DESKTOP_JS.replace("%URL%", url).replace("%BEARER%", bearer).replace("%CA%", CA_FILE)
        if system == "windows":
            run = f"@'\n{script}\n'@ | Set-Content -Encoding ascii \"$env:TEMP\\proxmox-gateway.js\"\nnode \"$env:TEMP\\proxmox-gateway.js\"; Remove-Item \"$env:TEMP\\proxmox-gateway.js\""
        else:
            run = f"node - <<'EOF'\n{script}\nEOF"
        return {"steps": [
            {"title": t("Node.js installieren", "Install Node.js"), "link": "https://nodejs.org", "label": "nodejs.org",
             "text": t("Claude Desktop braucht es für die Verbindung. Überspring das, wenn es schon da ist.",
                       "Claude Desktop needs it for the connection. Skip this if you already have it.")},
            {**paste, "code": save_ca(system, ca) + "\n" + run}, test]}
    if client in ("cursor", "vscode"):
        config = {"url": url, "headers": {"Authorization": f"Bearer {bearer}"}}
        if client == "cursor":
            link = "cursor://anysphere.cursor-deeplink/mcp/install?" + urllib.parse.urlencode(
                {"name": "proxmox", "config": base64.b64encode(json.dumps(config).encode()).decode()})
        else:
            link = "vscode:mcp/install?" + urllib.parse.quote(json.dumps({"name": "proxmox", "type": "http", **config}))
        prepare = save_ca(system, ca) + "\n" + user_environment(system, {"NODE_EXTRA_CA_CERTS": ca_path}, graphical=True)
        if system == "mac":
            prepare += f"\nsecurity add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db ~/{CA_FILE}"
        elif system == "windows":
            prepare += f"\nImport-Certificate -CertStoreLocation Cert:\\CurrentUser\\Root -FilePath \"{ca_path}\" | Out-Null"
        restart = {"title": t(f"{name} neu starten", f"Restart {name}"),
                   "text": t(f"Schließe {name} ganz und öffne es neu, damit es dem Gateway vertraut."
                             + (" Unter Linux musst du dich dafür einmal ab- und wieder anmelden." if system == "linux" else ""),
                             f"Quit {name} completely and open it again so that it trusts the gateway."
                             + (" On Linux, sign out of your desktop and in again." if system == "linux" else ""))}
        return {"steps": [{**paste, "code": prepare, "text": t(
            f"Damit vertraut {name} dem Zertifikat deines Gateways. Fragt dein System nach, bestätige es.",
            f"This makes {name} trust the certificate of your gateway. Confirm it if your system asks.")}, restart,
            {"title": t(f"Zu {name} hinzufügen", f"Add to {name}"), "link": link, "label": t(f"In {name} öffnen", f"Open in {name}"),
             "text": t(f"Der Link öffnet {name} und fragt, ob der Server hinzugefügt werden soll.",
                       f"The link opens {name}, which asks whether to add the server.")},
            {"title": test["title"], "text": test["text"].split(". ", 1)[1]}]}
    if client in ("codex", "vibe"):
        folder = ".codex" if client == "codex" else ".vibe"
        lines = [f"SSL_CERT_FILE='{ca_path}'", f"PROXMOX_MCP_BEARER={bearer}"]
        env = windows_lines(f"$HOME\\{folder}\\.env", lines) if system == "windows" else unix_lines(f"~/{folder}/.env", lines)
    else:
        values = {"NODE_EXTRA_CA_CERTS": ca_path, **({"PROXMOX_MCP_BEARER": bearer} if client == "pi" else {})}
        env = user_environment(system, values, graphical=False)
    return {"steps": [{**paste, "code": "\n".join([save_ca(system, ca), env, add_server(client, url, bearer)])},
                      {**test, "text": t("Öffne ein neues Terminal, starte ", "Open a new terminal, start ") + name
                       + t(" und frag: „Welche Container laufen auf meinem Proxmox?“", " and ask: “Which containers are running on my Proxmox?”")}]}
