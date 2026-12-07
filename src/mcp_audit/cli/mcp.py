"""``credenzo mcp`` as listed in the Typer app's help.

The console script dispatches ``mcp`` to :mod:`mcp_audit.mcp_server` before
this app is imported (see :mod:`mcp_audit._entry`), so a stdio session never
pays for the scanner import. This command is only reached when the Typer app
is driven directly (for example by tests); it forwards every argument to the
same implementation.
"""

from __future__ import annotations

import typer

from mcp_audit.cli import app
from mcp_audit.mcp_server import main as mcp_main


@app.command(
    "mcp",
    help=(
        "Run Credenzo as an MCP server (stdio), so an AI agent can vet an MCP "
        "server before it adds one. Offline and read-only. "
        "Add it to Claude Code: claude mcp add credenzo -- credenzo mcp"
    ),
    context_settings={
        "allow_extra_args": True,
        "ignore_unknown_options": True,
        "help_option_names": [],
    },
    add_help_option=False,
)
def mcp(ctx: typer.Context) -> None:
    """Serve the Credenzo MCP tools on stdin/stdout."""
    raise typer.Exit(mcp_main(list(ctx.args)))
