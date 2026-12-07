---
description: Check the MCP servers on this machine with Credenzo and list the worst findings first
---

Call the `check_mcp_setup` tool of the `credenzo` MCP server. If the user gave a config file path in $ARGUMENTS, pass it as `config_path`.

Then report:

1. The grade and the number of servers.
2. The findings, most severe first. For each: the server, the finding ID, one line on the risk, and the fix.
3. One offer to fix the most severe finding. Do not change a config before the user agrees.
