# Credenzo

**The taste test for agent tools.** Credenzo (formerly mcp-audit) is an offline security scanner and committable lock for the MCP servers your AI coding tools run.

```bash
pip install credenzo
credenzo check
```

This package installs the same version of [`mcp-audit-scanner`](https://pypi.org/project/mcp-audit-scanner/), which holds the code. The command is `credenzo`. The old command, `mcp-audit`, continues to work.

Ask Credenzo from your agent: `credenzo mcp` is an MCP server with offline, read-only tools that vet an MCP server before your agent adds it.

```bash
claude mcp add credenzo -- uvx credenzo@0.38.0 mcp
```

Site: https://credenzo.io
Source and documentation: https://github.com/adudley78/credenzo

<!-- mcp-name: io.github.adudley78/credenzo -->
