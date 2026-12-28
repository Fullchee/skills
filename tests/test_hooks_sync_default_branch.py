import json
import os
import subprocess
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
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, env=GIT_ENV, text=True, capture_output=True, check=True
    ).stdout.strip()


def _commit(repo: Path, body: str) -> str:
    (repo / "file").write_text(body)
    _git(repo, "add", "file")
    _git(repo, "commit", "-qm", body)
    return _git(repo, "rev-parse", "HEAD")


def _sync(cwd: Path) -> None:
    subprocess.run([SYNC], cwd=cwd, env=GIT_ENV, input="{}", text=True, check=True)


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


def test_leaves_a_checkout_in_the_middle_of_a_merge(origin: Path, clone: Path) -> None:
    before = _git(clone, "rev-parse", "HEAD")
    (clone / ".git" / "MERGE_HEAD").write_text(f"{before}\n")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", "HEAD") == before
    assert "MERGE_HEAD" in (clone / ".git" / LOG).read_text()


def test_keeps_local_commits_that_origin_does_not_have(origin: Path, clone: Path) -> None:
    local = _commit(clone, "local")
    _commit(origin, "two")

    _sync(clone)

    assert _git(clone, "rev-parse", "HEAD") == local
    assert "failed: exit" in (clone / ".git" / LOG).read_text()


def test_syncs_again_only_after_the_throttle(origin: Path, clone: Path) -> None:
    _sync(clone)
    merged = _commit(origin, "two")

    _sync(clone)
    assert _git(clone, "rev-parse", "HEAD") != merged

    (clone / ".git" / STAMP).write_text("0\n")
    _sync(clone)
    assert _git(clone, "rev-parse", "HEAD") == merged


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
