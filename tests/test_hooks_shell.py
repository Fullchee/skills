from __future__ import annotations

import json
import os
import re
import socket
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path

SCRIPTS = REPO / "hooks" / "scripts"
UNLESS_DEV_TOOLS = SCRIPTS / "unless-dev-tools.sh"
LOAD_TOOLCHAIN = SCRIPTS / "load-toolchain.sh"
# Records its arguments and prints its stdin, so a test sees whether the wrapped hook ran and what it got.
ECHO_HOOK = '#!/usr/bin/env bash\necho "ran $*"\ncat\n'
MISE_STUB = """#!/usr/bin/env bash
case "$1" in
  ls) echo "shfmt 3.15.0 (missing)" ;;
  install) echo "installed" >&2 ;;
  env) echo 'export PATH="/mise/tools:$PATH"' ;;
esac
"""


def _executable(path: Path, body: str) -> Path:
    path.write_text(body)
    path.chmod(0o755)
    return path


def _enable_plugins(project: Path, plugins: dict[str, bool]) -> None:
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": plugins}))


def _unless_dev_tools(project: Path, hook: Path) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "CLAUDE_PROJECT_DIR"}
    return subprocess.run(
        [UNLESS_DEV_TOOLS, hook, "arg"],
        input=json.dumps({"cwd": str(project)}),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize(
    "plugins",
    [
        pytest.param(None, id="no_settings"),
        pytest.param({"dev-tools@dev-tools": False}, id="dev_tools_disabled"),
        pytest.param({"other@x": True}, id="other_plugin"),
    ],
)
def test_runs_the_hook_with_its_stdin_without_dev_tools(tmp_path: Path, plugins: dict[str, bool] | None) -> None:
    if plugins is not None:
        _enable_plugins(tmp_path, plugins)

    result = _unless_dev_tools(tmp_path, _executable(tmp_path / "hook", ECHO_HOOK))

    assert result.returncode == 0
    assert result.stdout == f'ran arg\n{{"cwd": "{tmp_path}"}}\n'


def test_skips_the_hook_when_the_project_enables_dev_tools(tmp_path: Path) -> None:
    _enable_plugins(tmp_path, {"dev-tools@dev-tools": True})

    result = _unless_dev_tools(tmp_path, _executable(tmp_path / "hook", ECHO_HOOK))

    assert result.returncode == 0
    assert result.stdout == ""


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        pytest.param([UNLESS_DEV_TOOLS, "cat"], (0, "make check | tail"), id="unless_dev_tools"),
        pytest.param([SCRIPTS / "block-filtered-check-output.sh"], (2, ""), id="block_filtered"),
    ],
)
def test_hooks_read_a_socket_as_stdin(command: list[str | Path], expected: tuple[int, str]) -> None:
    ours, theirs = socket.socketpair()
    with ours, theirs:
        ours.sendall(json.dumps({"cwd": "/nowhere", "tool_input": {"command": "make check | tail"}}).encode())
        ours.shutdown(socket.SHUT_WR)
        result = subprocess.run(command, stdin=theirs.fileno(), capture_output=True, text=True, check=False)
    code, output = expected
    assert result.returncode == code
    assert output in result.stdout


@pytest.mark.parametrize("script", ["block-filtered-check-output.sh", "strip-claude-attribution.sh"])
def test_bash_hooks_start_no_jq_for_a_command_that_cannot_match(tmp_path: Path, script: str) -> None:
    _enable_plugins(tmp_path, {"other@x": True})

    result = subprocess.run(
        ["bash", "-x", UNLESS_DEV_TOOLS, "bash", "-x", SCRIPTS / script],
        input=json.dumps({"transcript_path": "/home/me/.claude/x.jsonl", "tool_input": {"command": "ls -la | head"}}),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)},
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0
    assert script in result.stderr
    assert not re.search(r"^\++ (PATH=\S+ )?jq ", result.stderr, re.MULTILINE)


def _load_toolchain(project: Path, bin_dir: Path, env_file: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", LOAD_TOOLCHAIN],
        env={"PATH": f"{bin_dir}:/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project), "CLAUDE_ENV_FILE": str(env_file)},
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.fixture
def bin_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir()
    return folder


def test_load_toolchain_puts_mise_tools_on_path(tmp_path: Path, bin_dir: Path) -> None:
    _executable(bin_dir / "mise", MISE_STUB)
    (tmp_path / "mise.toml").write_text("[tools]\n")
    env_file = tmp_path / "env"

    result = _load_toolchain(tmp_path, bin_dir, env_file)

    assert result.returncode == 0
    assert env_file.read_text() == 'export PATH="/mise/tools:$PATH"\n'
    assert result.stdout == ""
    assert result.stderr == "installed\n"


def test_load_toolchain_skips_the_install_when_no_tool_is_missing(tmp_path: Path, bin_dir: Path) -> None:
    _executable(bin_dir / "mise", MISE_STUB.replace('echo "shfmt 3.15.0 (missing)"', ":"))
    (tmp_path / "mise.toml").write_text("[tools]\n")
    env_file = tmp_path / "env"

    result = _load_toolchain(tmp_path, bin_dir, env_file)

    assert result.returncode == 0
    assert result.stderr == ""
    assert env_file.read_text() == 'export PATH="/mise/tools:$PATH"\n'


@pytest.mark.parametrize(
    ("has_mise", "has_mise_toml"),
    [pytest.param(True, False, id="no_mise_toml"), pytest.param(False, True, id="no_mise")],
)
def test_load_toolchain_does_nothing_without_mise_or_mise_toml(
    tmp_path: Path, bin_dir: Path, has_mise: bool, has_mise_toml: bool
) -> None:
    if has_mise:
        _executable(bin_dir / "mise", MISE_STUB)
    if has_mise_toml:
        (tmp_path / "mise.toml").write_text("[tools]\n")
    env_file = tmp_path / "env"

    result = _load_toolchain(tmp_path, bin_dir, env_file)

    assert result.returncode == 0
    assert not env_file.exists()


def test_load_toolchain_reports_a_failed_install(tmp_path: Path, bin_dir: Path) -> None:
    _executable(bin_dir / "mise", "#!/usr/bin/env bash\n[[ $1 == install ]] && exit 1\necho missing\n")
    (tmp_path / "mise.toml").write_text("[tools]\n")
    env_file = tmp_path / "env"

    result = _load_toolchain(tmp_path, bin_dir, env_file)

    assert result.returncode == 1
    assert "mise install failed" in result.stderr
    assert not env_file.exists()


def test_every_script_hooks_json_runs_exists() -> None:
    commands = (REPO / "hooks" / "hooks.json").read_text()
    scripts = set(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\\\"]+)", commands))
    assert scripts
    assert [script for script in scripts if not (REPO / script).is_file()] == []
