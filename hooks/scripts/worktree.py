#!/usr/bin/env python3
"""Create the worktree for Claude Code's WorktreeCreate hook, then run the repo's own setup script.

Reads the hook JSON on stdin. A WorktreeCreate hook replaces Claude's default, so it repeats that default:
`.claude/worktrees/<name>` on branch `worktree-<name>`, from the remote default branch as fetched now (local HEAD
when the repo has no `origin`). Then it runs `scripts/setup-worktree.sh` in the new worktree if the repo has one.
Claude reads the worktree path from stdout, so every other line goes to stderr. A failed setup fails the creation;
creating the same name again reuses the worktree. `.worktreeinclude` is not read, as in the team dev-tools plugin.

A WorktreeCreate hook cannot be skipped, so in a repo that enables dev-tools, whose hook does the same, this one
gives dev-tools time to create the worktree and leaves the setup script to it.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import cast

SETUP_SCRIPT = Path("scripts/setup-worktree.sh")
DEV_TOOLS_PLUGIN = "dev-tools@dev-tools"
# Claude's own default caps this fetch at 5 seconds too.
FETCH_TIMEOUT_SECONDS = 5
# Long enough for dev-tools' fetch and `git worktree add`; its hook starts with a `uv run` of its own venv.
DEV_TOOLS_WAIT_SECONDS = 20
STDERR = 2


def main() -> None:
    hook = cast("dict[str, object]", json.load(sys.stdin))
    print(create(Path(str(hook["cwd"])), str(hook["name"])))


def create(cwd: Path, name: str, *, dev_tools_wait: float = DEV_TOOLS_WAIT_SECONDS) -> Path:
    root = Path(_git(cwd, "rev-parse", "--show-toplevel"))
    worktree = root / ".claude" / "worktrees" / name
    dev_tools = dev_tools_enabled(root)
    if dev_tools:
        _wait_for(worktree, dev_tools_wait)
    if not (worktree / ".git").exists():
        add_worktree(root, worktree, name)
    setup = worktree / SETUP_SCRIPT
    if setup.exists() and not dev_tools:
        subprocess.run([str(setup)], cwd=worktree, check=True, stdout=STDERR)
    return worktree


def dev_tools_enabled(root: Path) -> bool:
    try:
        settings = json.loads((root / ".claude" / "settings.json").read_text())
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(settings, dict) and settings.get("enabledPlugins", {}).get(DEV_TOOLS_PLUGIN) is True


def _wait_for(worktree: Path, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while not (worktree / ".git").exists() and time.monotonic() < deadline:
        time.sleep(0.2)


def add_worktree(root: Path, worktree: Path, name: str) -> None:
    branch = f"worktree-{name}"
    if _git_ok(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        add = [str(worktree), branch]
    else:
        add = ["-b", branch, str(worktree), _base(root)]
    added = subprocess.run(["git", "-C", str(root), "worktree", "add", *add], check=False, stdout=STDERR)
    # dev-tools' hook runs alongside this one and can add the same worktree first.
    if added.returncode != 0 and not (worktree / ".git").exists():
        raise subprocess.CalledProcessError(added.returncode, added.args)


def _base(root: Path) -> str:
    if not _git_ok(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"):
        return "HEAD"
    remote_default = _git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    try:
        subprocess.run(
            ["git", "-C", str(root), "fetch", "--quiet", "origin", remote_default.removeprefix("origin/")],
            check=True,
            stdout=STDERR,
            timeout=FETCH_TIMEOUT_SECONDS,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return remote_default
    return _git(root, "rev-parse", "FETCH_HEAD")


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def _git_ok(cwd: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(cwd), *args], check=False, capture_output=True).returncode == 0


if __name__ == "__main__":
    main()
