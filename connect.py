"""How to connect an AI client: one prompt to copy and give to your agent. Shown by the website (web.py)."""

CA_FILE = "proxmox-mcp-ca.crt"


def guide(lang: str, url: str, ca: str, bearer: str) -> dict:
    """{"steps": [{"title", "text", "code"}]}. Contains the bearer: only for the signed-in admin."""
    def t(de: str, en: str) -> str:
        return de if lang == "de" else en

    ca = ca.strip()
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
