"""Console-script entry point for ``credenzo`` (and its old name, ``mcp-audit``).

``credenzo run`` sits on every wrapped MCP server's launch path, and
``credenzo guard`` runs before every MCP tool call of a Claude Code session, so
both are dispatched here, before the Typer app (and with it the scanner,
analyzers and registry) is imported. So is ``credenzo mcp``, a stdio MCP
server whose stdout must carry JSON-RPC only. Every other subcommand goes to
:mod:`mcp_audit.cli` unchanged.
"""

from __future__ import annotations

import sys


def _old_name_notice() -> None:
    """Say once, to a person, that the command has a new name.

    Only when the old name was typed and stderr is a terminal: a script, a CI
    job or a hook that calls ``mcp-audit`` sees no change in its output.
    """
    name = sys.argv[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name.startswith("mcp-audit") and sys.stderr.isatty():
        print(
            "mcp-audit is now credenzo. Both commands work; use `credenzo`.",
            file=sys.stderr,
        )


def _exit_now(code: int) -> None:
    """Leave with *code* without tearing the interpreter down.

    ``credenzo run`` loads the poisoning check on a background thread while
    the server starts.  When the server exits before that load ends, a normal
    exit finalises the interpreter under a thread that is still importing
    extension modules, and the process dies with SIGABRT or SIGSEGV in place
    of the server's exit code (seen on 4 of 200 launches of a server that
    exits at once, on a loaded two-core machine).  The relay writes with
    ``os.write`` and every report is flushed, so nothing is lost by leaving
    here.
    """
    import contextlib
    import os

    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(OSError, ValueError):
            stream.flush()
    os._exit(code)


def main() -> None:
    """Dispatch ``run`` to the lean runtime path, everything else to Typer."""
    if sys.argv[1:2] == ["run"]:
        from mcp_audit.runtime.cli import main as run_main

        _exit_now(run_main(sys.argv[2:]))

    if sys.argv[1:2] == ["guard"]:
        # A Claude Code hook that runs before every MCP tool call (STORY-0176):
        # same lean path, no Typer app, no scanner.
        from mcp_audit.runtime.guard import main as guard_main

        sys.exit(guard_main(sys.argv[2:]))

    if sys.argv[1:2] == ["mcp"]:
        # Credenzo as a stdio MCP server: stdout carries JSON-RPC only, so no
        # old-name notice and no star note (each tool runs the CLI in a child
        # process with the star note turned off).
        from mcp_audit.mcp_server import main as mcp_main

        sys.exit(mcp_main(sys.argv[2:]))

    _old_name_notice()

    from mcp_audit.cli import main as cli_main

    try:
        cli_main()
    except SystemExit as stop:
        _star_note(stop.code)
        raise
    _star_note(0)


def _star_note(code: object) -> None:
    """After the first ``scan`` or ``check`` in a terminal, ask for a star once.

    ``mcp_audit._star`` decides; it never raises and never changes the exit
    code. ``run`` and ``guard`` return above and never get here.
    """
    try:
        from mcp_audit import _star

        _star.after_command(sys.argv[1:], code)
    except Exception:  # noqa: BLE001 - a note must never change the exit code.
        return


if __name__ == "__main__":
    main()
