param([switch]$PrepareTrust, [switch]$ActivateTrust)
$ErrorActionPreference = 'Stop'
$cfgPath = Join-Path $PSScriptRoot 'local.config.psd1'
if (-not (Test-Path $cfgPath)) {
    throw 'local.config.psd1 fehlt. Bitte local.config.example.psd1 nach local.config.psd1 kopieren und anpassen.'
}
$cfg = Import-PowerShellDataFile $cfgPath
function Resolve-HomePath([string]$p) { if ($p -match '^~[\\/]') { Join-Path $HOME $p.Substring(2) } else { $p } }
$agent = [string]$cfg.AgentTarget
$agentKey = Resolve-HomePath ([string]$cfg.AgentSshKey)
$mcpTarget = [string]$cfg.McpGatewayTarget
$mcpKey = Resolve-HomePath ([string]$cfg.McpGatewaySshKey)
$mcpKnownHosts = Resolve-HomePath ([string]$cfg.McpGatewayKnownHosts)
$options = @('-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-i',$agentKey)
$remote = 'cd ~/projekte/proxmox-agent && bash agent/setup.sh'
# Symbols via [char]: this file stays ASCII because PowerShell 5.1 misreads BOM-less UTF-8 scripts
function Write-Step([string]$m) { Write-Host " $([char]0x279C) $m" -ForegroundColor Cyan }
function Write-Ok([string]$m) { Write-Host " $([char]0x2714) $m" -ForegroundColor Green }
$prevEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}  # agent/setup.sh prints UTF-8 symbols
$rule = [string][char]0x2500 * 52
Write-Host ''
Write-Host "$([char]0x256D)$rule$([char]0x256E)" -ForegroundColor Cyan
Write-Host "   Proxmox Pi-Agent  $([char]0x2022)  Einrichtung auf $agent" -ForegroundColor Cyan
Write-Host "$([char]0x2570)$rule$([char]0x256F)" -ForegroundColor Cyan
Push-Location $PSScriptRoot
try {
    Write-Step 'Lade agent/ auf den Agent-Host hoch ...'
    scp @options -r agent "${agent}:projekte/proxmox-agent/"
    if ($LASTEXITCODE) { throw 'Upload fehlgeschlagen' }
    Write-Ok 'Upload abgeschlossen'
    if ($PrepareTrust -or $ActivateTrust) {
        $action = if ($ActivateTrust) { 'activate' } else { 'prepare' }
        Write-Step "Supervisor-Test ($action) ..."
        ssh -n @options $agent "cd ~/projekte/proxmox-agent && bash agent/trust.sh $action"
        if ($LASTEXITCODE) { throw 'Supervisor-Test fehlgeschlagen' }
        Write-Ok "Supervisor-Test ($action) erfolgreich"
        return
    }
    Write-Step 'Vorpruefung auf dem Agent-Host (agent/setup.sh) ...'
    $probe = ssh -n @options $agent $remote | ForEach-Object { Write-Host $_; $_ }
    if ($LASTEXITCODE) { throw 'Vorpruefung fehlgeschlagen. Kein MCP-Schluessel uebertragen.' }
    if ($probe -notcontains 'TLS-Probe OK') { Write-Ok 'Agent bereits eingerichtet'; return }
    Write-Step 'Hole MCP-Schluessel vom Gateway-LXC ...'
    $lxc = @('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes',
        '-o',"UserKnownHostsFile=$mcpKnownHosts",
        '-i',$mcpKey,$mcpTarget)
    $bearer = ssh @lxc 'cat /etc/proxmox-mcp/bearer'
    if ($LASTEXITCODE -or $bearer -isnot [string] -or $bearer -cnotmatch '^[a-f0-9]{64}$') {
        throw 'LXC-Zugang oder MCP-Schluessel pruefen'
    }
    Write-Step 'Aktiviere MCP-Schluessel und starte Live-Test ...'
    $bearer | ssh @options $agent "$remote activate"
    if ($LASTEXITCODE) { throw 'Aktivierung oder Live-Test fehlgeschlagen' }
    Write-Ok 'Pi-Agent eingerichtet und mit dem MCP-Gateway verbunden'
} finally {
    Remove-Variable bearer -ErrorAction SilentlyContinue
    try { [Console]::OutputEncoding = $prevEncoding } catch {}
    Pop-Location
}
