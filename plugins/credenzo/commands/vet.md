---
description: Vet an MCP server package with Credenzo before you add it
argument-hint: <npm or PyPI package, for example @modelcontextprotocol/server-filesystem>
---

Call the `vet_mcp_server` tool of the `credenzo` MCP server with `package` set to: $ARGUMENTS

Then report, in this order:

1. Known malicious-package records. If there is one, say clearly: do not install this package.
2. Known CVEs and the fixed version.
3. Registry status and maintainer. If the package is not listed, say that Credenzo has no record of it, which is not proof that it is safe.
4. The capabilities the server gets (file read, file write, network, shell).
5. The exact pinned install line to use, if the user still wants the server.
