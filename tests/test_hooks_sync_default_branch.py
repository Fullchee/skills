from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import time
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path

SYNC = REPO / "hooks" / "scripts" / "sync-default-branch.sh"
LOG = "claude-sync-main.log"
STAMP = "claude-sync-main.stamp"
GIT_ENV = {
    **{key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
    "LC_ALL": "C",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, env=GIT_ENV | (env or {}), text=True, capture_output=True, check=True
    ).stdout.strip()


def _commit(repo: Path, body: str, file: str = "file") -> str:
    (repo / file).write_text(body)
    _git(repo, "add", file)
    _git(repo, "commit", "-qm", body)
    return _git(repo, "rev-parse", "HEAD")


def _sync(cwd: Path) -> None:
    subprocess.run([SYNC], cwd=cwd, env=GIT_ENV, input="{}", text=True, check=True)


def _kill_like_claude(hook_pid: int) -> None:
    """Kill the hook's process group and every descendant, as Claude does when a session ends."""
    listing = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, check=True).stdout
    parents = {int(pid): int(ppid) for pid, ppid in map(str.split, listing.splitlines())}
    tree = [hook_pid]
    for pid in tree:
        tree += [child for child, parent in parents.items() if parent == pid]
    os.killpg(hook_pid, signal.SIGTERM)
    for pid in tree:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)


def _wait_for(path: Path) -> None:
    deadline = time.monotonic() + 20
    while not path.exists():
        assert time.monotonic() < deadline, f"{path} never appeared"
        time.sleep(0.02)


@pytest.fixture(params=["main", "trunk"])
def default(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture
def origin(tmp_path: Path, default: str) -> Path:
    repo = tmp_path / "origin"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", default)
    _commit(repo, "one")
    return repo


@pytest.fixture
def clone(tmp_path: Path, origin: Path) -> Path:
    _git(tmp_path, "clone", "-q", str(origin), "clone")
    return tmp_path / "clone"


def test_fast_forwards_the_default_branch_checkout_from_another_worktree(
    tmp_path: Path, origin: Path, clone: Path
) -> None:
    _git(clone, "worktree", "add", "-q", "-b", "feature", str(tmp_path / "feature"))
    merged = _commit(origin, "two")

    _sync(tmp_path / "feature")

    assert _git(clone, "rev-parse", "HEAD") == merged
    assert (clone / "file").read_text() == "two"


def test_moves_the_default_branch_when_no_worktree_has_it(origin: Path, clone: Path, default: str) -> None:
    _git(clone, "switch", "-qc", "feature")
    merged = _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", default) == merged


def test_leaves_a_checkout_with_uncommitted_edits(origin: Path, clone: Path) -> None:
    before = _git(clone, "rev-parse", "HEAD")
    (clone / "file").write_text("edit")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", "HEAD") == before
    assert (clone / "file").read_text() == "edit"
    assert "uncommitted edits" in (clone / ".git" / LOG).read_text()


@pytest.mark.parametrize("operation", ["MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG"])
def test_leaves_a_checkout_in_the_middle_of_a_git_operation(origin: Path, clone: Path, operation: str) -> None:
    before = _git(clone, "rev-parse", "HEAD")
    (clone / ".git" / operation).write_text(f"{before}\n")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", "HEAD") == before
    assert f"skipped: {clone} is in the middle of a git operation ({operation})" in (clone / ".git" / LOG).read_text()


def test_leaves_a_default_branch_that_is_being_rebased(origin: Path, clone: Path, default: str) -> None:
    before = _git(clone, "rev-parse", default)
    _git(clone, "rebase", "-i", "--root", env={"GIT_SEQUENCE_EDITOR": "echo break >"})
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", default) == before
    assert "refusing to fetch" in (clone / ".git" / LOG).read_text()


def test_keeps_an_ignored_file_that_origin_starts_to_track(origin: Path, clone: Path) -> None:
    (clone / ".git" / "info" / "exclude").write_text(".env\n")
    (clone / ".env").write_text("mine")
    _commit(origin, "theirs", file=".env")

    _sync(clone)

    assert (clone / ".env").read_text() == "mine"
    assert "would be overwritten" in (clone / ".git" / LOG).read_text()


def test_keeps_the_fetch_head_that_a_pull_in_the_same_worktree_reads(origin: Path, clone: Path, default: str) -> None:
    _git(clone, "switch", "-qc", "feature")
    _git(clone, "fetch", "-q", "origin", default)
    fetched = _git(clone, "rev-parse", "FETCH_HEAD")
    merged = _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", default) == merged
    assert _git(clone, "rev-parse", "FETCH_HEAD") == fetched


def test_never_locks_the_index_to_check_for_edits(clone: Path) -> None:
    os.utime(clone / "file", (0, 0))
    index = (clone / ".git" / "index").read_bytes()

    _sync(clone)

    assert (clone / ".git" / "index").read_bytes() == index


def test_keeps_local_commits_that_origin_does_not_have(origin: Path, clone: Path) -> None:
    local = _commit(clone, "local")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", "HEAD") == local
    assert "Not possible to fast-forward" in (clone / ".git" / LOG).read_text()


def test_logs_why_it_keeps_local_commits_when_no_worktree_has_the_branch(
    origin: Path, clone: Path, default: str
) -> None:
    local = _commit(clone, "local")
    _git(clone, "switch", "-qc", "feature")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", default) == local
    assert "non-fast-forward" in (clone / ".git" / LOG).read_text()


def test_syncs_again_only_after_the_throttle(origin: Path, clone: Path) -> None:
    _sync(clone)
    merged = _commit(origin, "two")

    _sync(clone)
    assert _git(clone, "rev-parse", "HEAD") != merged

    (clone / ".git" / STAMP).write_text("0\n")
    _sync(clone)
    assert _git(clone, "rev-parse", "HEAD") == merged


def test_finishes_the_merge_when_claude_exits_in_the_middle_of_it(tmp_path: Path, origin: Path, clone: Path) -> None:
    started, resume, finished = tmp_path / "started", tmp_path / "resume", tmp_path / "finished"
    pause = f"touch '{started}'; while [ ! -e '{resume}' ]; do sleep 0.02; done; cat"
    _git(clone, "config", "filter.pause.smudge", pause)
    (clone / ".git" / "info" / "attributes").write_text("slow filter=pause\n")
    post_merge = clone / ".git" / "hooks" / "post-merge"
    post_merge.parent.mkdir(exist_ok=True)
    post_merge.write_text(f"#!/bin/sh\ntouch '{finished}'\n")
    post_merge.chmod(0o755)
    _commit(origin, "two")
    merged = _commit(origin, "slow", file="slow")

    hook = subprocess.Popen([SYNC], cwd=clone, env=GIT_ENV, stdin=subprocess.DEVNULL, start_new_session=True)
    _wait_for(started)
    _kill_like_claude(hook.pid)
    hook.wait(timeout=20)
    resume.touch()

    _wait_for(finished)
    assert _git(clone, "rev-parse", "HEAD") == merged
    assert _git(clone, "status", "--porcelain") == ""


@pytest.mark.parametrize("is_repo", [pytest.param(False, id="no_repo"), pytest.param(True, id="no_origin")])
def test_does_nothing_without_an_origin(tmp_path: Path, is_repo: bool) -> None:
    if is_repo:
        _git(tmp_path, "init", "-q")

    _sync(tmp_path)

    assert not (tmp_path / ".git" / STAMP).exists()


def test_claude_never_waits_for_the_sync() -> None:
    events = json.loads((REPO / "hooks" / "hooks.json").read_text())["hooks"]
    syncs = {
        event: hook.get("async")
        for event, groups in events.items()
        for group in groups
        for hook in group["hooks"]
        if SYNC.name in hook["command"]
    }
    assert syncs == {"SessionStart": True, "UserPromptSubmit": True, "Stop": True}
