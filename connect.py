"""How to connect an AI client: one prompt to copy and give to your agent. Shown by the website (web.py)."""

CA_FILE = "proxmox-mcp-ca.crt"


def prompt(lang: str, url: str, ca: str, key: str) -> str:
    """Contains the key of this client: only for the signed-in admin."""
    ca = ca.strip()
    if lang == "de":
        return f"""Richte den MCP-Server "proxmox" für dieses KI-Programm ein, damit du auf mein Proxmox-Gateway zugreifen kannst.

Verbindungsdaten:
- Name: proxmox
- Transport: Streamable HTTP
- URL: {url}
- Header: Authorization: Bearer {key}

Schritte:
1. Speichere das CA-Zertifikat unten als ~/{CA_FILE} und sorge dafür, dass dieses KI-Programm ihm zusätzlich vertraut. Programme auf Basis von Node (z. B. Claude Code, Cursor, VS Code): Umgebungsvariable NODE_EXTRA_CA_CERTS auf den vollen Pfad setzen. Andere Programme: Zertifikat in den Zertifikatsspeicher des Systems aufnehmen, frag mich vorher.
2. Setze nicht SSL_CERT_FILE oder REQUESTS_CA_BUNDLE auf diese Datei allein. Das ersetzt alle anderen Zertifikate und stört andere Verbindungen. Schalte die Zertifikatsprüfung niemals ab.
3. Trage den MCP-Server mit URL und Header in deine eigene MCP-Konfiguration ein. Gibt es schon einen Eintrag "proxmox", ersetze ihn.
4. Gib den Schlüssel in deinen Antworten nicht wieder aus und speichere ihn nur in der Konfiguration.
5. Sag mir, ob ich dich neu starten muss. Prüfe danach die Verbindung und nenne mir die laufenden Container.

CA-Zertifikat:
{ca}"""
    return f"""Set up the MCP server "proxmox" for this AI program, so that you can use my Proxmox gateway.

Connection details:
- Name: proxmox
- Transport: Streamable HTTP
- URL: {url}
- Header: Authorization: Bearer {key}

Steps:
1. Save the CA certificate below as ~/{CA_FILE} and make this AI program trust it in addition to the others. Programs based on Node (such as Claude Code, Cursor, VS Code): set the environment variable NODE_EXTRA_CA_CERTS to the full path. Other programs: add the certificate to the trust store of the system, ask me first.
2. Do not point SSL_CERT_FILE or REQUESTS_CA_BUNDLE to this file alone. That replaces all other certificates and breaks other connections. Never turn off certificate checks.
3. Add the MCP server with the URL and the header to your own MCP configuration. If there already is an entry "proxmox", replace it.
4. Do not repeat the key in your answers and store it only in the configuration.
5. Tell me if I have to restart you. Then check the connection and tell me which containers are running.

CA certificate:
{ca}"""
