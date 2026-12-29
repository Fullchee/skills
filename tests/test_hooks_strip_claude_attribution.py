from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path

HOOK = REPO / "hooks" / "scripts" / "strip-claude-attribution.sh"
TRAILER = "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
FOOTER = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"


def run_hook(command: str) -> str:
    return subprocess.run(
        [HOOK],
        input=json.dumps({"tool_input": {"command": command, "timeout": 5000}}),
        text=True,
        capture_output=True,
        check=True,
    ).stdout


def rewritten(command: str) -> str:
    output = json.loads(run_hook(command))["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["updatedInput"]["timeout"] == 5000
    return str(output["updatedInput"]["command"])


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f'git commit --allow-empty -m "fix: x\n\n{TRAILER}"', id="quoted"),
        pytest.param(f'git commit --allow-empty -m "fix: x" -m "{TRAILER}"', id="second_message"),
        pytest.param(f'git commit --allow-empty -m "fix: x" --trailer "{TRAILER}"', id="trailer_flag"),
        pytest.param(
            f"git commit --allow-empty -m \"$(cat <<'EOF'\nfix: x\n\n{FOOTER}\n\n{TRAILER}\nEOF\n)\"", id="heredoc"
        ),
        pytest.param(f"git -C . commit --allow-empty -F - <<'EOF'\nfix: x\n\n{TRAILER.lower()}\nEOF", id="stdin"),
    ],
)
def test_commits_without_attribution(tmp_path: Path, command: str) -> None:
    setup = "git init -q && git config user.name T && git config user.email t@example.com"
    subprocess.run(["bash", "-c", setup], cwd=tmp_path, check=True)

    subprocess.run(["bash", "-c", rewritten(command)], cwd=tmp_path, check=True, capture_output=True)

    message = subprocess.run(
        ["git", "log", "-1", "--format=%B"], cwd=tmp_path, check=True, capture_output=True, text=True
    ).stdout
    assert message.strip() == "fix: x"


def test_strips_the_pr_footer() -> None:
    assert rewritten(f'gh pr create --title x --body "Summary\n\n{FOOTER}"') == (
        'gh pr create --title x --body "Summary\n"'
    )


def test_keeps_other_co_authors() -> None:
    human = "Co-Authored-By: Claude Monet <monet@example.com>"
    assert rewritten(f'git commit -m "x\n\n{TRAILER}\n{human}"') == f'git commit -m "x\n\n{human}"'


@pytest.mark.parametrize(
    "command",
    [
        pytest.param('git commit -m "fix: x"', id="no_attribution"),
        pytest.param(f'git log --grep "{TRAILER}"', id="not_a_commit"),
        pytest.param("ls", id="unrelated"),
    ],
)
def test_leaves_other_commands_alone(command: str) -> None:
    assert run_hook(command) == ""
