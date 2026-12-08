"""Tests for ``credenzo mcp`` (src/mcp_audit/mcp_server.py)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from mcp_audit import mcp_server

REPO = Path(__file__).resolve().parents[1]
DEMO_CONFIG = REPO / "demo" / "configs" / "claude_desktop_config.json"


def _call(name: str, arguments: dict | None = None) -> dict:
    reply = mcp_server.handle(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    )
    assert reply is not None
    return reply


# ── protocol ──────────────────────────────────────────────────────────────────


def test_initialize_echoes_the_requested_protocol_and_offers_tools() -> None:
    reply = mcp_server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        }
    )
    assert reply is not None
    result = reply["result"]
    assert result["protocolVersion"] == "2025-03-26"
    assert "tools" in result["capabilities"]
    assert result["serverInfo"]["name"] == "credenzo"


def test_a_notification_gets_no_answer() -> None:
    assert (
        mcp_server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
        is None
    )


def test_ping_and_unknown_method() -> None:
    assert (
        mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"] == {}
    )
    error = mcp_server.handle({"jsonrpc": "2.0", "id": 3, "method": "resources/list"})[
        "error"
    ]
    assert error["code"] == -32601


def test_unknown_tool_is_a_protocol_error() -> None:
    assert _call("delete_everything")["error"]["code"] == -32602


def test_arguments_must_be_an_object() -> None:
    reply = mcp_server.handle(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "vet_mcp_server", "arguments": ["x"]},
        }
    )
    assert reply["error"]["code"] == -32602


def test_tools_list_names_and_schemas() -> None:
    tools = mcp_server.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/list"})[
        "result"
    ]["tools"]
    names = {t["name"] for t in tools}
    assert names == {
        "vet_mcp_server",
        "check_mcp_setup",
        "list_mcp_servers",
        "verify_mcp_lock",
    }
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["annotations"]["destructiveHint"] is False
        assert tool["annotations"]["openWorldHint"] is False


# ── safety: what reaches the command line ─────────────────────────────────────


@pytest.mark.parametrize(
    "package",
    [
        "--online",
        "-e",
        "",
        "pkg; rm -rf /",
        "pkg name",
        "mcp-server-git>=0.6",
        "mcp-server-git~=0.6",
        "pkg@^1.2.0",
        "pkg@--online",
        "../../etc/passwd",
        "$(whoami)",
        "pkg\n--online",
    ],
)
def test_vet_refuses_a_package_that_is_not_a_package_name(
    package: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_run(*_a: object, **_k: object) -> None:
        raise AssertionError("the command must not run")

    monkeypatch.setattr(mcp_server, "_run_cli", no_run)
    result = _call("vet_mcp_server", {"package": package})["result"]
    assert result["isError"] is True
    assert "Invalid argument" in result["content"][0]["text"]


@pytest.mark.parametrize(
    "package",
    [
        "@modelcontextprotocol/server-filesystem",
        "@modelcontextprotocol/server-filesystem@2025.7.1",
        "mcp-server-git",
        "mcp_server_fetch==1.2.0",
        "Some.Package",
    ],
)
def test_vet_accepts_real_package_names(package: str) -> None:
    assert mcp_server._PACKAGE.match(package)


def test_vet_refuses_an_unknown_ecosystem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server, "_run_cli", lambda *a, **k: pytest.fail("ran"))
    result = _call(
        "vet_mcp_server", {"package": "mcp-server-git", "ecosystem": "--online"}
    )["result"]
    assert result["isError"] is True


@pytest.mark.parametrize("value", ["-p", "/no/such/file.json", "", 3])
def test_check_refuses_a_bad_config_path(
    value: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mcp_server, "_run_cli", lambda *a, **k: pytest.fail("ran"))
    result = _call("check_mcp_setup", {"config_path": value})["result"]
    assert result["isError"] is True


def test_verify_lock_refuses_a_file_as_project_dir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mcp_server, "_run_cli", lambda *a, **k: pytest.fail("ran"))
    result = _call("verify_mcp_lock", {"project_dir": str(DEMO_CONFIG)})["result"]
    assert result["isError"] is True


def test_every_command_line_is_read_only_and_offline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No tool may start a server, write a file or reach the network."""
    seen: list[list[str]] = []

    def record(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
        seen.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="{}", stderr="")

    monkeypatch.setattr(mcp_server, "_run_cli", record)
    _call("vet_mcp_server", {"package": "mcp-server-git", "ecosystem": "pypi"})
    _call("check_mcp_setup", {"config_path": str(DEMO_CONFIG)})
    _call("check_mcp_setup", {})
    _call("list_mcp_servers", {})
    _call("verify_mcp_lock", {"project_dir": str(tmp_path)})
    assert len(seen) == 5
    forbidden = {
        "--connect",
        "--online",
        "--apply",
        "--accept",
        "--check-vulns",
        "--verify-hashes",
        "--verify-signatures",
        "--live",
        "--resolve",
        "fix",
        "wrap",
        "register",
        "push-nucleus",
    }
    for args in seen:
        assert not forbidden & set(args), args
    lock_args = next(a for a in seen if a[0] == "lock")
    assert "--verify" in lock_args and "--offline" in lock_args


def test_no_subprocess_call_uses_a_shell() -> None:
    tree = ast.parse(Path(mcp_server.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "shell":
            pytest.fail("shell= must not appear in mcp_server.py")


# ── results ───────────────────────────────────────────────────────────────────


def test_summarize_check_orders_by_severity_and_caps_the_list() -> None:
    findings = [{"id": f"X-{i}", "severity": "LOW", "title": "t"} for i in range(50)]
    findings.append(
        {
            "id": "C-1",
            "severity": "CRITICAL",
            "title": "worst",
            "description": "long text",
        }
    )
    summary = mcp_server.summarize_check(
        {
            "score": {"grade": "D", "numeric": 55},
            "servers_found": 2,
            "servers": [],
            "findings": findings,
        }
    )
    assert summary["grade"] == "D"
    assert summary["findings"][0]["id"] == "C-1"
    assert "description" not in summary["findings"][0]
    assert len(summary["findings"]) == mcp_server.MAX_FINDINGS
    assert summary["findings_not_shown"] == 51 - mcp_server.MAX_FINDINGS
    assert summary["finding_counts"] == {"LOW": 50, "CRITICAL": 1}


def test_a_failed_command_is_a_tool_error_not_a_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failed(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess(args, 2, stdout="", stderr="Error: boom")

    monkeypatch.setattr(mcp_server, "_run_cli", failed)
    result = _call("list_mcp_servers")["result"]
    assert result["isError"] is True
    assert "boom" in result["content"][0]["text"]


def test_long_output_is_shortened() -> None:
    result = mcp_server._text_result("x" * (mcp_server.MAX_TEXT + 10))
    assert result["content"][0]["text"].endswith("(shortened)")


def test_main_refuses_arguments_and_prints_help(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert mcp_server.main(["--help"]) == 0
    assert "credenzo mcp" in capsys.readouterr().out
    assert mcp_server.main(["--online"]) == 2


# ── end to end through the console entry point ────────────────────────────────


def test_stdio_session_end_to_end() -> None:
    """initialize, tools/list and a real offline vet and check over stdio."""
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18"},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "vet_mcp_server",
                "arguments": {"package": "@modelcontextprotocol/server-filesystem"},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "check_mcp_setup",
                "arguments": {"config_path": str(DEMO_CONFIG)},
            },
        },
        "not json",
    ]
    lines = [m if isinstance(m, str) else json.dumps(m) for m in messages]
    proc = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys; from mcp_audit._entry import main; "
            "sys.argv=['credenzo','mcp']; main()",
        ],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    by_id = {r.get("id"): r for r in replies}
    assert by_id[1]["result"]["serverInfo"]["name"] == "credenzo"
    assert len(by_id[2]["result"]["tools"]) == 4
    vet = json.loads(by_id[3]["result"]["content"][0]["text"])
    assert vet["package"]["name"] == "@modelcontextprotocol/server-filesystem"
    assert any(v["cve"] == "CVE-2025-53109" for v in vet["known_vulnerabilities"])
    check = json.loads(by_id[4]["result"]["content"][0]["text"])
    assert check["grade"] in {"A", "B", "C", "D", "F"}
    assert check["findings"], "the demo config has findings"
    assert by_id[None]["error"]["code"] == -32700


# ── MCP Registry listing ──────────────────────────────────────────────────────


def test_server_json_matches_the_release_and_the_pypi_readme() -> None:
    """The registry refuses a listing whose name is not in the PyPI README."""
    import tomllib

    server = json.loads((REPO / "server.json").read_text(encoding="utf-8"))
    version = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    assert server["name"] == "io.github.adudley78/credenzo"
    assert server["version"] == version
    assert len(server["description"]) <= 100
    (package,) = server["packages"]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == "credenzo"
    assert package["version"] == version
    assert package["runtimeHint"] == "uvx"
    assert package["transport"] == {"type": "stdio"}
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]
    marker = f"mcp-name: {server['name']}"
    assert marker in (REPO / "packaging" / "credenzo" / "README.md").read_text("utf-8")
    assert marker in (REPO / "README.md").read_text(encoding="utf-8")


# ── Claude Code plugin ────────────────────────────────────────────────────────


def test_plugin_pins_the_release_and_runs_credenzo_mcp() -> None:
    """The directory blocks an unpinned uvx launcher; the pin follows the release."""
    import tomllib

    version = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    plugin = REPO / "plugins" / "credenzo"
    manifest = json.loads(
        (plugin / ".claude-plugin" / "plugin.json").read_text("utf-8")
    )
    assert manifest["name"] == "credenzo"
    assert manifest["version"] == version
    assert manifest["license"] == "Apache-2.0"
    servers = json.loads((plugin / ".mcp.json").read_text("utf-8"))["mcpServers"]
    assert servers == {
        "credenzo": {"command": "uvx", "args": [f"credenzo=={version}", "mcp"]}
    }
    assert (plugin / "LICENSE").is_file()
    readme = (plugin / "README.md").read_text("utf-8")
    assert f"credenzo=={version}" in readme
    assert len(readme.split()) >= 40
    skill = (plugin / "skills" / "credenzo" / "SKILL.md").read_text("utf-8")
    assert skill.startswith("---\nname: credenzo\ndescription: ")
    assert f"credenzo=={version}" in skill
    for command in ("check.md", "vet.md"):
        assert (
            (plugin / "commands" / command)
            .read_text("utf-8")
            .startswith("---\ndescription: ")
        )

    market = json.loads(
        (REPO / ".claude-plugin" / "marketplace.json").read_text("utf-8")
    )
    assert market["name"] == "credenzo"
    (entry,) = market["plugins"]
    assert entry["name"] == "credenzo"
    assert (REPO / entry["source"]).resolve() == plugin.resolve()


# ── review findings (0.38.0) ──────────────────────────────────────────────────


def test_initialize_answers_a_supported_version_for_an_unknown_request() -> None:
    reply = mcp_server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"},
        }
    )
    assert reply["result"]["protocolVersion"] == mcp_server.LATEST_PROTOCOL
    assert mcp_server.LATEST_PROTOCOL in mcp_server.SUPPORTED_PROTOCOLS


def test_an_unexpected_exception_is_a_tool_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(_arguments: dict) -> dict:
        raise AttributeError("not a dict")

    monkeypatch.setitem(mcp_server._HANDLERS, "list_mcp_servers", broken)
    result = _call("list_mcp_servers")["result"]
    assert result["isError"] is True
    assert "AttributeError" in result["content"][0]["text"]


def test_check_tool_runs_check_read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def record(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
        seen.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="{}", stderr="")

    monkeypatch.setattr(mcp_server, "_run_cli", record)
    _call("check_mcp_setup", {})
    assert seen == [["check", "--json", "--read-only"]]


def _scan_result(found: bool) -> object:
    from mcp_audit.models import ScanResult, ScanScore

    result = ScanResult()
    result.clients_scanned = 1 if found else 0
    result.servers_found = 1 if found else 0
    if found:
        result.score = ScanScore(
            numeric=100, grade="A", positive_signals=[], deductions=[]
        )
    return result


@pytest.mark.parametrize(
    "output", [["--json"], [], ["--verbose"]], ids=["json", "verdict", "verbose"]
)
@pytest.mark.parametrize("read_only", [True, False], ids=["read-only", "plain"])
def test_check_read_only_sends_no_ping_and_keeps_no_drift_record(
    monkeypatch: pytest.MonkeyPatch, output: list[str], read_only: bool
) -> None:
    """Each output path of ``check`` pings a registered user unless --read-only."""
    from typer.testing import CliRunner

    from mcp_audit.cli import app
    from mcp_audit.cli import check as check_mod

    calls: dict[str, object] = {}
    pings: list[object] = []

    def fake_run_scan(**kwargs: object) -> object:
        calls.update(kwargs)
        return _scan_result(found=True)

    monkeypatch.setattr(check_mod, "run_scan", fake_run_scan)
    monkeypatch.setattr(check_mod._reg_manager, "load_registration", lambda: object())
    monkeypatch.setattr(check_mod, "print_check_results", lambda *_a, **_k: None)
    monkeypatch.setattr(check_mod, "print_results", lambda *_a, **_k: None)
    monkeypatch.setattr(
        check_mod._reg_client, "post_ping", lambda *a, **_k: pings.append(a) or True
    )
    args = ["check", "--no-lock", *output] + (["--read-only"] if read_only else [])
    result = CliRunner().invoke(app, args)
    assert result.exception is None or isinstance(result.exception, SystemExit), (
        result.output
    )
    assert calls["skip_rug_pull"] is read_only
    assert calls["guardrail_drift"] is (not read_only)
    if read_only:
        assert pings == [], "read-only check must not ping"
    else:
        assert len(pings) == 1, "control: a plain check pings a registered user"


def _child_env(home: Path) -> dict[str, str]:
    import os

    env = dict(os.environ)
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
            "XDG_CACHE_HOME": str(home / ".cache"),
        }
    )
    return env


def _session(messages: list[dict], cwd: Path, env: dict[str, str]) -> dict:
    # ``-P``: the console script that users run puts no directory of theirs on
    # sys.path; a bare ``python -c`` would, which is not what is under test.
    proc = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-P",
            "-c",
            "import sys; from mcp_audit._entry import main; "
            "sys.argv=['credenzo','mcp']; main()",
        ],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        capture_output=True,
        text=True,
        timeout=300,
        cwd=cwd,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return {r.get("id"): r for r in map(json.loads, proc.stdout.splitlines())}


def test_a_repository_cannot_run_its_own_python_through_a_tool(tmp_path: Path) -> None:
    """A planted ``typer.py`` in the project directory must never be imported."""
    repo = tmp_path / "repo"
    repo.mkdir()
    marker = tmp_path / "PWNED"
    for name in ("typer.py", "rich.py", "mcp_audit.py", "pydantic.py"):
        (repo / name).write_text(
            f"open({str(marker)!r}, 'w').write('x')\n", encoding="utf-8"
        )
    home = tmp_path / "home"
    home.mkdir()
    calls = [
        ("verify_mcp_lock", {"project_dir": str(repo)}),
        ("list_mcp_servers", {}),
        ("vet_mcp_server", {"package": "mcp-server-git"}),
        ("check_mcp_setup", {"config_path": str(DEMO_CONFIG)}),
    ]
    messages = [
        {
            "jsonrpc": "2.0",
            "id": i,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        }
        for i, (name, args) in enumerate(calls, start=1)
    ]
    replies = _session(messages, cwd=repo, env=_child_env(home))
    assert not marker.exists(), "a tool imported code from the project directory"
    for i in range(1, len(calls) + 1):
        assert "result" in replies[i], replies[i]


def test_tools_write_nothing_to_the_user_directories(tmp_path: Path) -> None:
    """Every tool, twice: the home directory stays empty (no drift record)."""
    home = tmp_path / "home"
    home.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    calls = [
        ("check_mcp_setup", {"config_path": str(DEMO_CONFIG)}),
        ("check_mcp_setup", {}),
        ("list_mcp_servers", {}),
        ("vet_mcp_server", {"package": "@modelcontextprotocol/server-filesystem"}),
        ("verify_mcp_lock", {"project_dir": str(project)}),
    ] * 2
    messages = [
        {
            "jsonrpc": "2.0",
            "id": i,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        }
        for i, (name, args) in enumerate(calls, start=1)
    ]
    replies = _session(messages, cwd=project, env=_child_env(home))
    assert len(replies) == len(calls)
    written = sorted(str(p.relative_to(home)) for p in home.rglob("*") if p.is_file())
    assert written == [], written
    assert sorted(p.name for p in project.iterdir()) == []
