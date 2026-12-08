# Credenzo plugin for Claude Code

**The taste test for agent tools.** This plugin lets Claude vet an MCP server before it adds the server to your config, and check the MCP servers that you already run.

## Install

```text
/plugin marketplace add adudley78/credenzo
/plugin install credenzo@credenzo
```

The plugin needs [uv](https://docs.astral.sh/uv/) on your PATH.

## What it adds

- **An MCP server**, `credenzo`, started with `uvx credenzo==0.38.0 mcp`. It has four tools: `vet_mcp_server`, `check_mcp_setup`, `list_mcp_servers` and `verify_mcp_lock`.
- **A skill**, `credenzo`. It tells Claude to vet a server before it adds one, to stop on a known malicious package, and to pin the version it installs.
- **Two commands**: `/credenzo:vet <package>` and `/credenzo:check`.

## What it runs, reads and sends

- **Runs:** `uvx credenzo==0.38.0 mcp`. The version is pinned. uv downloads the `credenzo` package and its dependencies from PyPI the first time.
- **Reads:** the MCP config files of the AI clients on your machine (for example `~/.claude.json`, `.mcp.json`, `~/.cursor/mcp.json`) and the `mcp-lock.json` of a project, when Claude calls a tool.
- **Sends:** nothing. Every tool is offline. Credenzo has no telemetry ([docs/telemetry.md](https://github.com/adudley78/credenzo/blob/main/docs/telemetry.md)).
- **Writes:** nothing. Every tool is read-only. No tool installs or starts a server.

## Limits

Credenzo checks packages against its bundled data: a registry of known MCP servers, published CVEs and OSV malicious-package records. A package that is not in the data gets no verdict, which is not proof that it is safe. The tools read configs; they do not start servers, so they do not see the tool text that a server sends at run time.

## Source and licence

Source: https://github.com/adudley78/credenzo. Licence: Apache 2.0. Full tool reference: [docs/mcp-server.md](https://github.com/adudley78/credenzo/blob/main/docs/mcp-server.md).
