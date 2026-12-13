# Copy to local.config.psd1 (gitignored) and fill in your host values.
@{
    AgentSshAlias        = 'agent-host'
    AgentTarget          = 'admin@192.0.2.20'
    AgentSshKey          = '~/.ssh/agent-host'
    McpGatewayTarget     = 'root@192.0.2.157'
    McpGatewaySshKey     = '~/.ssh/proxmox-mcp-setup'
    McpGatewayKnownHosts = '~/.ssh/proxmox-mcp-setup.host'
}
