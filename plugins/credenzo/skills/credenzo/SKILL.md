---
name: credenzo
description: Vet an MCP server with Credenzo before you add, install or try it, and review the security of the MCP servers already configured. Use when the user asks to add an MCP server, edits .mcp.json or another MCP config, asks if a server is safe, or asks to check their MCP setup.
---

# Credenzo: vet MCP servers before you trust them

An MCP server is software from another person. It gets your agent's trust: it can read files, call the network and put text in front of the model. Credenzo checks a server before that trust is given.

This plugin starts the `credenzo` MCP server (`uvx credenzo==0.38.0 mcp`). Its tools are offline and read-only.

## Before you add an MCP server

1. Find the package that the server runs: the npm or PyPI name in its install command (for example `@modelcontextprotocol/server-filesystem` from `npx -y @modelcontextprotocol/server-filesystem`).
2. Call `vet_mcp_server` with that package name. Add the version if the user gave one.
3. Tell the user the result before you change any config:
   - A `malicious` record: stop. Do not add the server. Name the record ID and its link.
   - `typosquat_of` is set: stop. The name is close to the name of a known server. Name the real server and ask the user which one they meant.
   - `other_ecosystem_malicious` has a record: say that a package with the same name is known malware in the other registry (npm or PyPI), and check that the user named the right registry.
   - Known CVEs: give the fixed version, and pin the server to it or a later version.
   - Not in the registry (`registry.listed: false`): say that Credenzo has no record of this package. That is not proof that it is safe. Ask the user to confirm the source.
   - `capabilities`: say what the server can do (file read, file write, network, shell). An empty list for a package that is not listed means "not known", not "no capabilities".
4. When you add the server, pin the exact version (`npx -y pkg@1.2.3`, `uvx pkg==1.2.3`), not the newest release.

## To review the servers already configured

Call `check_mcp_setup`. Give the grade and the most severe findings first. For each finding, give the server, the finding ID and the fix. Offer to make the fix. Do not change a config before the user agrees.

## Before you trust a repository that someone else changed

If the project has `mcp-lock.json`, call `verify_mcp_lock`. Report each server that was added, removed or changed since the lock was approved.

## Limits

- Credenzo reads bundled data and config files. It does not start the servers, so it does not see tool text that a server sends at run time. For that, the user can run `credenzo scan --connect` in a terminal.
- A clean result is not a guarantee. It means that Credenzo found no known problem.

More: https://github.com/adudley78/credenzo/blob/main/docs/mcp-server.md
