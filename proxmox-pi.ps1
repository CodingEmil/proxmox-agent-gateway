param(
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$Prompt,
    [Alias('c')]
    [switch]$Continue,
    [switch]$PauseOnError
)

$sshHost = $env:PROXMOX_AGENT_SSH_HOST
$cfgPath = Join-Path $PSScriptRoot 'local.config.psd1'
if (-not $sshHost -and (Test-Path $cfgPath)) {
    $cfg = Import-PowerShellDataFile $cfgPath
    $sshHost = $cfg.AgentSshAlias
}
if (-not $sshHost) {
    throw 'local.config.psd1 fehlt (Vorlage: local.config.example.psd1) und PROXMOX_AGENT_SSH_HOST ist nicht gesetzt.'
}

if ($Prompt -and $Prompt.Count -gt 0) {
    $text = ($Prompt -join ' ').Trim()
    $b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($text))
    & ssh.exe -o BatchMode=yes $sshHost "prompt $b64"
} else {
    $mode = if ($Continue) { 'continue' } else { 'interactive' }
    & ssh.exe -t -o BatchMode=yes $sshHost $mode
}

$rc = $LASTEXITCODE
if ($PauseOnError -and $rc -ne 0) {
    Write-Host "`n $([char]0x26A0) Verbindung beendet (Exit $rc)." -ForegroundColor Yellow
    Read-Host "Enter zum Schliessen" | Out-Null
}
exit $rc
