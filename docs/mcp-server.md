# `credenzo mcp`: ask Credenzo from your agent

`credenzo mcp` runs Credenzo as an MCP server on stdin and stdout. Your agent can then check an MCP server **before** it adds the server to a config, and review the servers that are already configured.

Every tool is offline and read-only. No tool installs, starts or writes anything, and no tool uses the network.

## Add it

Claude Code:

```bash
claude mcp add credenzo -- uvx credenzo@0.38.0 mcp
```

Any client that reads an `mcpServers` config (Claude Desktop, Cursor, Windsurf and others):

```json
{
  "mcpServers": {
    "credenzo": { "command": "uvx", "args": ["credenzo@0.38.0", "mcp"] }
  }
}
```

VS Code (`.vscode/mcp.json`):

```json
{
  "servers": {
    "credenzo": { "type": "stdio", "command": "uvx", "args": ["credenzo@0.38.0", "mcp"] }
  }
}
```

If Credenzo is already installed (`pip install credenzo`, `pipx install credenzo` or `uv tool install credenzo`), use `credenzo` as the command and `["mcp"]` as the arguments.

The registry name is `io.github.adudley78/credenzo`.

## Tools

| Tool | What it does | Command it runs |
|---|---|---|
| `vet_mcp_server` | Verdict for one package before install: registry status and maintainer, known CVEs and the fixed version, known malicious-package records (OSV `MAL-*`), and the capabilities the server gets | `credenzo vet <package> --format json` |
| `check_mcp_setup` | Grade and findings for the MCP configs on this machine, or for one config file, most severe first (at most 40 findings) | `credenzo check --json [--path FILE]` |
| `list_mcp_servers` | The AI clients and MCP config files that Credenzo finds | `credenzo discover --json` |
| `verify_mcp_lock` | Each server that was added, removed or changed since a project's `mcp-lock.json` was approved (LOCK-* findings) | `credenzo lock --verify --offline --format json` |

Every tool carries `readOnlyHint: true`, `destructiveHint: false` and `openWorldHint: false`.

## Try it

Ask your agent:

- "Before you add `@modelcontextprotocol/server-filesystem`, vet it with Credenzo."
- "Check my MCP setup with Credenzo and fix the worst finding."
- "Did anyone change the MCP servers in this repository since the lock was approved?"

## Safety rules

- **Offline.** `vet` and `check` read Credenzo's bundled data and your config files. `check` runs with `--read-only`, so it sends no registration ping. `lock --verify` gets `--offline`. No tool passes `--connect`, `--online`, `--check-vulns` or another network flag.
- **Read-only.** No tool runs `fix`, `lock` (write), `lock --accept`, `wrap` or `register`. `check --read-only` does not update the drift records (rug-pull, instruction-file and guardrail drift) that a plain `check` updates, so an agent cannot use up a drift alert by calling the tool twice. A test runs every tool twice and checks that nothing is written.
- **No code from the project runs.** Each command runs with Python's `-P` and `PYTHONSAFEPATH=1`, so a `.py` file in the directory under check is never imported. A test plants one and checks that it does not run.
- **Arguments are checked first.** The arguments come from a model that may have read hostile text. A package name must look like an npm or PyPI name; a path must exist; no argument can start with `-`. A refused argument returns an error result, and no command runs.
- **One child process for each call.** A crash or a time-out (180 s) is an error result. The server continues.
- **No telemetry.** The server sends nothing anywhere. See [telemetry.md](telemetry.md).

## Limits

- `vet_mcp_server` gives a verdict from Credenzo's bundled data. A package that is not in the data gets `listed: false`, which is not a verdict that the package is safe. See [vet.md](vet.md).
- `check_mcp_setup` reads configs. It does not start servers, so it does not see the tool text that a server sends at run time. For that, run `credenzo scan --connect` yourself.
- `check_mcp_setup` does not report drift (RUGPULL-*, INSTR-*, GUARD-*), because those checks update a record. Run `credenzo check` in a terminal for them.
- `vet_mcp_server` takes an exact version (`pkg@1.2.3`, `pkg==1.2.3`) or none. It refuses a range (`>=1.0`), because `vet` reads no range.
- The server is a gate for your agent's choice, not an enforcement point. To refuse an unapproved server at launch, use [`credenzo run`](run.md). To refuse a call to an unapproved tool in Claude Code, use [`credenzo guard`](guard.md).
