"""``credenzo mcp``: Credenzo as a stdio MCP server (standard library only).

An agent that is about to add an MCP server can ask Credenzo first. The
server answers newline-delimited JSON-RPC on stdin and exposes four tools:

* ``vet_mcp_server``: the offline pre-install verdict for one package
  (``credenzo vet --format json``).
* ``check_mcp_setup``: the security verdict for the MCP configs on this
  machine, or for one config file (``credenzo check --json``), shortened.
* ``list_mcp_servers``: the MCP clients and servers found on this machine
  (``credenzo discover --json``).
* ``verify_mcp_lock``: ``credenzo lock --verify --offline`` in one project.

Rules that keep it safe to give to an agent:

* Every tool is read-only. Nothing is written, installed or started: no
  ``--connect``, no ``fix``, no ``lock`` write, and ``check --read-only``
  keeps the drift records (rug-pull, instruction-file, guardrail) as they are.
* Nothing goes to the network: ``vet`` is offline by default, ``check
  --read-only`` sends no registration ping, and ``lock --verify`` gets
  ``--offline``.
* The child never imports code from the directory it runs in: ``-P`` and
  ``PYTHONSAFEPATH=1`` keep the working directory (a repository that the
  model named) off ``sys.path``, so a planted ``typer.py`` does not run.
* Tool arguments come from a model that may have read hostile text, so each
  one is checked before it reaches a command line: package names must look
  like npm or PyPI names, paths must exist, and no argument can start with
  ``-``.
* Each tool runs the normal command in a child process, so a crash in a scan
  is an error result, not a dead server.
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess  # nosec B404 — runs this same program, list form
import sys
from pathlib import Path
from typing import Any

SERVER_NAME = "credenzo"
# Protocol revisions this server answers with. The server uses only
# initialize, ping, tools/list and tools/call, which do not differ between
# them. A request for another revision gets the newest one here.
SUPPORTED_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
LATEST_PROTOCOL = SUPPORTED_PROTOCOLS[-1]
TIMEOUT_SECONDS = 180
MAX_TEXT = 60_000
MAX_FINDINGS = 40

# npm: optional @scope/, then a name; PyPI: a name. An optional exact
# version, ``@1.2.3`` or ``==1.2.3`` (``vet`` reads no range). A leading "-"
# can never match.
_PACKAGE = re.compile(
    r"^(?:@[A-Za-z0-9][\w.\-]*/)?[A-Za-z0-9][\w.\-]*"
    r"(?:(?:@|==)[A-Za-z0-9][\w.\-+]*)?$"
)

_SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}

_READ_ONLY = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "vet_mcp_server",
        "title": "Vet an MCP server package before install",
        "description": (
            "Check an MCP server package before you add it to a client config. "
            "Returns: whether the package is in Credenzo's registry of known MCP "
            "servers and who maintains it, known CVEs with the fixed version, "
            "a match against known malicious-package records, and the "
            "capabilities the server gets (file read, network, shell). "
            "Offline: reads Credenzo's bundled data, installs and runs nothing. "
            "Use it each time a user asks you to add, install or try an MCP server."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "package": {
                    "type": "string",
                    "description": (
                        "Package name as it is installed, for example "
                        "@modelcontextprotocol/server-filesystem or mcp-server-git. "
                        "A version is optional (name@1.2.3 or name==1.2.3)."
                    ),
                },
                "ecosystem": {
                    "type": "string",
                    "enum": ["npm", "pypi"],
                    "description": "npm or pypi. Omit to let Credenzo decide.",
                },
            },
            "required": ["package"],
        },
        "annotations": _READ_ONLY,
    },
    {
        "name": "check_mcp_setup",
        "title": "Check the MCP setup on this machine",
        "description": (
            "Scan the MCP server configs of the AI clients on this machine "
            "(Claude Code, Claude Desktop, Cursor, VS Code, Windsurf and others) "
            "and return a grade and the findings, most severe first: hidden "
            "instructions in tool text, credentials in configs, unpinned or "
            "known-vulnerable packages, malicious packages, and server pairs "
            "that together can read files and send them out. Offline: reads "
            "config files, starts no server. Give config_path to check one file."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {
                    "type": "string",
                    "description": (
                        "Optional. One MCP config file to check, for example "
                        ".mcp.json. Omit to check every config Credenzo finds."
                    ),
                },
            },
        },
        "annotations": _READ_ONLY,
    },
    {
        "name": "list_mcp_servers",
        "title": "List the MCP servers on this machine",
        "description": (
            "List the AI clients that Credenzo finds on this machine, their MCP "
            "config files and the servers in each. Offline and read-only."
        ),
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": _READ_ONLY,
    },
    {
        "name": "verify_mcp_lock",
        "title": "Verify a project's MCP lock",
        "description": (
            "Compare the MCP servers of a project with its committed "
            "mcp-lock.json and report each server that was added, removed or "
            "changed since the lock was approved (LOCK-* findings). Offline and "
            "read-only: it does not update the lock. Use it before you trust a "
            "repository that someone else changed."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_dir": {
                    "type": "string",
                    "description": (
                        "Optional. The project directory that holds "
                        "mcp-lock.json. Default: the server's working directory."
                    ),
                },
            },
        },
        "annotations": _READ_ONLY,
    },
]


class ToolInputError(ValueError):
    """An argument that the tool refuses before it runs anything."""


class UnknownToolError(LookupError):
    """A ``tools/call`` for a tool this server does not have."""


def _version() -> str:
    try:
        from importlib.metadata import version

        return version("mcp-audit-scanner")
    except Exception:  # noqa: BLE001 - a missing distribution is not fatal.
        return "0"


def _run_cli(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    """Run ``credenzo <args>`` in a child process of this same interpreter."""
    env = dict(os.environ)
    env["CREDENZO_NO_STAR_PROMPT"] = "1"
    env["PYTHONSAFEPATH"] = "1"
    env["NO_COLOR"] = "1"
    env.setdefault("COLUMNS", "200")
    if getattr(sys, "frozen", False):
        command = [sys.executable, *args]
    else:
        command = [sys.executable, "-P", "-m", "mcp_audit.cli", *args]
    return subprocess.run(  # noqa: S603  # nosec B603 — list form, shell=False
        command,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
        cwd=cwd,
        env=env,
        check=False,
    )


def _json_from(proc: subprocess.CompletedProcess) -> Any:
    """Parse the JSON document that a command printed, or raise RuntimeError."""
    out = proc.stdout.strip()
    if out:
        start = min((i for i in (out.find("{"), out.find("[")) if i >= 0), default=-1)
        if start >= 0:
            try:
                return json.loads(out[start:])
            except json.JSONDecodeError:
                pass
    detail = (proc.stderr.strip() or out or f"exit code {proc.returncode}")[-2000:]
    raise RuntimeError(detail)


def _existing_path(value: Any, *, kind: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ToolInputError(f"{kind} must be a non-empty string")
    if value.startswith("-"):
        raise ToolInputError(f"{kind} must not start with '-'")
    path = Path(value).expanduser()
    if kind == "project_dir" and not path.is_dir():
        raise ToolInputError(f"project_dir is not a directory: {value}")
    if kind == "config_path" and not path.is_file():
        raise ToolInputError(f"config_path is not a file: {value}")
    return str(path.resolve())


def _vet(arguments: dict[str, Any]) -> Any:
    package = arguments.get("package")
    if not isinstance(package, str) or not _PACKAGE.match(package.strip()):
        raise ToolInputError(
            "package must be an npm or PyPI package name, for example "
            "@scope/server-name or mcp-server-name"
        )
    args = ["vet", package.strip(), "--format", "json"]
    ecosystem = arguments.get("ecosystem")
    if ecosystem is not None:
        if ecosystem not in ("npm", "pypi"):
            raise ToolInputError("ecosystem must be 'npm' or 'pypi'")
        args += ["--ecosystem", ecosystem]
    return _json_from(_run_cli(args))


def _short_finding(f: dict[str, Any]) -> dict[str, Any]:
    keep = ("id", "severity", "client", "server", "tool", "title", "remediation")
    short = {k: f.get(k) for k in keep if f.get(k) not in (None, "")}
    remediation = short.get("remediation")
    if isinstance(remediation, str) and len(remediation) > 400:
        short["remediation"] = remediation[:400] + "…"
    return short


def summarize_check(result: dict[str, Any]) -> dict[str, Any]:
    """Keep what an agent needs from ``check --json``; drop the bulk."""
    findings = sorted(
        (f for f in result.get("findings") or [] if isinstance(f, dict)),
        key=lambda f: _SEVERITY_ORDER.get(str(f.get("severity")).upper(), 9),
    )
    counts: dict[str, int] = {}
    for f in findings:
        sev = str(f.get("severity")).upper()
        counts[sev] = counts.get(sev, 0) + 1
    score = result.get("score") or {}
    servers = [
        {k: s.get(k) for k in ("name", "client", "config_path") if s.get(k)}
        for s in result.get("servers") or []
        if isinstance(s, dict)
    ]
    summary: dict[str, Any] = {
        "grade": score.get("grade"),
        "score": score.get("numeric"),
        "servers_found": result.get("servers_found"),
        "servers": servers,
        "finding_counts": counts,
        "findings": [_short_finding(f) for f in findings[:MAX_FINDINGS]],
    }
    if len(findings) > MAX_FINDINGS:
        summary["findings_not_shown"] = len(findings) - MAX_FINDINGS
    if result.get("lock_status"):
        summary["lock_status"] = result["lock_status"]
    if result.get("errors"):
        summary["errors"] = result["errors"][:10]
    summary["full_report"] = "Run `credenzo check --verbose` for every detail."
    return summary


def _check(arguments: dict[str, Any]) -> Any:
    args = ["check", "--json", "--read-only"]
    if arguments.get("config_path") is not None:
        args += ["--path", _existing_path(arguments["config_path"], kind="config_path")]
    return summarize_check(_json_from(_run_cli(args)))


def _list(_arguments: dict[str, Any]) -> Any:
    return _json_from(_run_cli(["discover", "--json"]))


def _verify_lock(arguments: dict[str, Any]) -> Any:
    cwd = None
    if arguments.get("project_dir") is not None:
        cwd = _existing_path(arguments["project_dir"], kind="project_dir")
    proc = _run_cli(["lock", "--verify", "--offline", "--format", "json"], cwd=cwd)
    try:
        report = _json_from(proc)
    except RuntimeError as exc:
        return {"verified": False, "exit_code": proc.returncode, "message": str(exc)}
    return {
        "verified": proc.returncode == 0,
        "exit_code": proc.returncode,
        "report": report,
    }


_HANDLERS = {
    "vet_mcp_server": _vet,
    "check_mcp_setup": _check,
    "list_mcp_servers": _list,
    "verify_mcp_lock": _verify_lock,
}


def _text_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=1)
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + "\n… (shortened)"
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """Run one tool and return an MCP ``tools/call`` result."""
    handler = _HANDLERS.get(name)
    if handler is None:
        raise UnknownToolError(name)
    try:
        return _text_result(handler(arguments or {}))
    except ToolInputError as exc:
        return _text_result(f"Invalid argument: {exc}", is_error=True)
    except subprocess.TimeoutExpired:
        return _text_result(
            f"{name} did not finish in {TIMEOUT_SECONDS} s", is_error=True
        )
    except Exception as exc:  # noqa: BLE001 - one bad call must not end the server.
        return _text_result(
            f"{name} failed: {type(exc).__name__}: {exc}", is_error=True
        )


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle(msg: Any) -> dict[str, Any] | None:
    """Answer one JSON-RPC message. ``None`` for a notification."""
    if not isinstance(msg, dict):
        return _error(None, -32600, "invalid request")
    if "id" not in msg:
        return None
    msg_id = msg["id"]
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": (
                    requested if requested in SUPPORTED_PROTOCOLS else LATEST_PROTOCOL
                ),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": SERVER_NAME,
                    "title": "Credenzo",
                    "version": _version(),
                },
                "instructions": (
                    "Credenzo checks MCP servers. Call vet_mcp_server before you "
                    "add a server to a config; call check_mcp_setup to review "
                    "the servers already configured. All tools are offline and "
                    "read-only."
                ),
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        if not isinstance(params, dict):
            return _error(msg_id, -32602, "params must be an object")
        arguments = params.get("arguments")
        if arguments is not None and not isinstance(arguments, dict):
            return _error(msg_id, -32602, "arguments must be an object")
        try:
            result = call_tool(str(params.get("name")), arguments)
        except UnknownToolError:
            return _error(msg_id, -32602, f"unknown tool: {params.get('name')}")
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}
    return _error(msg_id, -32601, f"method not found: {method}")


_USAGE = """\
Usage: credenzo mcp

Run Credenzo as an MCP server on stdin/stdout, so an AI agent can vet an MCP
server before it adds one. Tools: vet_mcp_server, check_mcp_setup,
list_mcp_servers, verify_mcp_lock. Every tool is offline and read-only.

Add it to Claude Code:
  claude mcp add credenzo -- uvx credenzo@{version} mcp

See https://github.com/adudley78/credenzo/blob/main/docs/mcp-server.md
"""


def main(argv: list[str] | None = None) -> int:
    """Serve until stdin closes."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help", "help"):
        sys.stdout.write(_USAGE.format(version=_version()))
        return 0
    if argv:
        sys.stderr.write(f"credenzo mcp takes no arguments (got {argv[0]!r})\n")
        return 2
    stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    for line in stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply: dict[str, Any] | None = _error(None, -32700, "parse error")
        else:
            try:
                reply = handle(msg)
            except Exception as exc:  # noqa: BLE001 - answer, do not die.
                msg_id = msg.get("id") if isinstance(msg, dict) else None
                reply = _error(msg_id, -32603, f"internal error: {type(exc).__name__}")
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
    return 0
