---
description: Vet an MCP server package with Credenzo before you add it
argument-hint: <npm or PyPI package, for example @modelcontextprotocol/server-filesystem>
---

Call the `vet_mcp_server` tool of the `credenzo` MCP server with `package` set to: $ARGUMENTS

Then report, in this order:

1. Known malicious-package records (`malicious`, and `other_ecosystem_malicious` for the same name in the other registry). If there is one in `malicious`, say clearly: do not install this package.
2. A typosquat (`typosquat_of`): stop. Name the real server whose name it is close to, and ask the user which one they meant.
3. Known CVEs and the fixed version.
4. Registry status and maintainer. If the package is not listed, say that Credenzo has no record of it, which is not proof that it is safe.
5. The capabilities the server gets (file read, file write, network, shell). For a package that is not listed, an empty list means "not known".
6. The exact pinned install line to use, if the user still wants the server.
