from __future__ import annotations

import json
import os
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path

HOOK = REPO / "hooks" / "scripts" / "block-unguarded-cd.sh"
# Moved the shared checkout to an empty branch on 2026-12-31, shortened.
ORPHANED_CHECKOUT = """W=$(ls -d $TMPDIR/rn.*)
cd $W/r; p(){ python3 x "$@"; }
git tag v1; p v1; git checkout -q --orphan n; git commit -qm a"""


def run_hook(command: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    hook = json.dumps({"tool_input": {"command": command}})
    return subprocess.run([HOOK], input=hook, text=True, capture_output=True, check=False, env=env)


@pytest.mark.parametrize(
    "command",
    [
        ORPHANED_CHECKOUT,
        "cd x; git reset --hard",
        "cd x\ngit commit -m a",
        "cd x && git fetch\ngit reset --hard FETCH_HEAD",
        "cd x || true; git commit -m a",
        "cd x || echo missing; git commit -m a",
        "cd x || git init",
        "cd x || { git init; }",
        "(cd x; git add .)",
        "cd x; (git add .)",
        "cd x; git add . | cat",
        "cd x; GIT_EDITOR=true git rebase --continue",
        "cd x; git -c user.name=a commit -m b",
        "if true; then cd x; git commit -m a; fi",
        "for d in a b; do cd $d; git pull; done",
        "cd x 2>/dev/null; git push",
        "cd x; git tag -d v1",
        "cd x; git tag -a v1 -m a",
        "cd x; git branch -D old",
        "cd x; git stash",
        "cd x; cat <<'EOF' > f\ntext\nEOF\ngit commit -m a",
        "cd x # go there\ngit commit -m a",
    ],
)
def test_refuses_git_change_after_unguarded_cd(command: str) -> None:
    result = run_hook(command)
    assert result.returncode == 2
    assert "|| exit 1" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "cd x || exit 1; git commit -m a",
        "cd x || exit 1\ngit commit -m a",
        "cd $(git rev-parse --show-toplevel) || exit 1; git commit -m a",
        'cd "$W/a b" || exit 1; git commit -m a',
        "cd x && git add . && git commit -m a",
        "cd x || { echo missing; exit 1; }\ngit commit -m a",
        "cd x || {\n  echo missing\n  exit 1\n}\ngit commit -m a",
        "cd x && git fetch || exit 1\ngit reset --hard",
        "cd x ||\n  exit 1\ngit commit -m a",
        "set -euo pipefail\ncd x\ngit commit -m a",
        "set -o errexit; cd x; git commit -m a",
        "cd x; git status; git log | head; git diff",
        "cd x; git tag -l; git tag 2>&1; git branch --list 'a*'; git branch -a > f; git stash list; git stash show -p",
        "cd x; git -C /repo commit -m a",
        "(cd x; ls); git commit -m a",
        "cd x; (cd y && git commit -m a)",
        "f=$(cd x; pwd); git commit -m a",
        "for d in a b; do cd $d || continue; git pull; done",
        "cd ..; git commit -m a",
        "cd; git init",
        "git commit -m 'cd x; git push'",
        "python3 - <<'E'\ncd x\ngit push\nE",
        "cd x; echo 'git commit'",
    ],
)
def test_allows(command: str) -> None:
    assert run_hook(command).returncode == 0


@pytest.mark.parametrize("command", ["git commit -m a", "cd x; ls"])
def test_starts_python_only_for_cd_with_git(command: str, tmp_path: Path) -> None:
    python = tmp_path / "python3"
    python.write_text("#!/usr/bin/env bash\nexit 99\n")
    python.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    assert run_hook("cd x; git push", env).returncode == 99
    assert run_hook(command, env).returncode == 0


def test_is_registered_for_bash() -> None:
    hooks = json.loads((REPO / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]
    commands = [hook["command"] for group in hooks if group["matcher"] == "Bash" for hook in group["hooks"]]
    assert any(HOOK.name in command for command in commands)
