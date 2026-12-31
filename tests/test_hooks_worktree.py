from __future__ import annotations

import io
import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from pathlib import Path

worktree_hook = load_script("hooks/scripts/worktree.py")
SETUP_SCRIPT = worktree_hook.SETUP_SCRIPT
create = worktree_hook.create

SETUP = "#!/usr/bin/env bash\necho setup-ran\ntouch setup-marker\n"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def _commit(repo: Path, message: str) -> str:
    _git(repo, "commit", "--allow-empty", "-qm", message)
    return _git(repo, "rev-parse", "HEAD")


def _add_setup(repo: Path, body: str = SETUP) -> None:
    script = repo / SETUP_SCRIPT
    script.parent.mkdir(parents=True)
    script.write_text(body)
    script.chmod(0o755)
    _git(repo, "add", str(SETUP_SCRIPT))


@pytest.fixture
def origin(tmp_path: Path) -> Path:
    origin = tmp_path / "origin"
    _git(tmp_path, "init", "-q", "-b", "main", str(origin))
    _commit(origin, "first")
    return origin


@pytest.fixture
def clone(tmp_path: Path, origin: Path) -> Path:
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    return clone


def test_branches_from_the_freshly_fetched_default_branch(
    origin: Path, clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # On a busy machine the fetch can pass the hook's limit, and the hook then uses the older base.
    monkeypatch.setattr(worktree_hook, "FETCH_TIMEOUT_SECONDS", 120)
    newer = _commit(origin, "pushed after the clone")

    worktree = create(clone, "bold-oak")

    assert worktree == clone / ".claude" / "worktrees" / "bold-oak"
    assert _git(worktree, "branch", "--show-current") == "worktree-bold-oak"
    assert _git(worktree, "rev-parse", "HEAD") == newer


def test_repo_without_remote_branches_from_head(origin: Path) -> None:
    head = _git(origin, "rev-parse", "HEAD")

    assert _git(create(origin, "x"), "rev-parse", "HEAD") == head


def test_runs_setup_script_with_its_output_on_stderr(
    origin: Path, clone: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    _add_setup(origin)
    _commit(origin, "add setup")

    worktree = create(clone, "x")

    assert (worktree / "setup-marker").exists()
    captured = capfd.readouterr()
    assert "setup-ran" in captured.err
    assert "setup-ran" not in captured.out


def test_failed_setup_fails_and_a_retry_reuses_the_worktree(origin: Path, clone: Path) -> None:
    _add_setup(origin, "#!/usr/bin/env bash\n[[ -f retry ]] || exit 3\n")
    _commit(origin, "add flaky setup")
    with pytest.raises(subprocess.CalledProcessError):
        create(clone, "x")
    worktree = clone / ".claude" / "worktrees" / "x"
    (worktree / "retry").touch()

    assert create(clone, "x") == worktree


def test_reuses_a_branch_left_by_a_removed_worktree(clone: Path) -> None:
    worktree = create(clone, "x")
    kept = _commit(worktree, "work on the branch")
    _git(clone, "worktree", "remove", str(worktree))

    assert _git(create(clone, "x"), "rev-parse", "HEAD") == kept


def test_hook_prints_only_the_worktree_path(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"cwd": str(clone), "name": "x"})))

    worktree_hook.main()

    assert capfd.readouterr().out == f"{clone / '.claude' / 'worktrees' / 'x'}\n"


def _enable_dev_tools(repo: Path) -> None:
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"dev-tools@dev-tools": True}}))


def test_with_dev_tools_creates_the_worktree_but_leaves_setup_to_dev_tools(origin: Path, clone: Path) -> None:
    _add_setup(origin)
    _commit(origin, "add setup")
    _enable_dev_tools(clone)

    worktree = create(clone, "x", dev_tools_wait=0)

    assert _git(worktree, "branch", "--show-current") == "worktree-x"
    assert not (worktree / "setup-marker").exists()


def test_with_dev_tools_reuses_the_worktree_dev_tools_added_meanwhile(clone: Path) -> None:
    _enable_dev_tools(clone)
    worktree = clone / ".claude" / "worktrees" / "x"
    _git(clone, "worktree", "add", "-q", "-b", "worktree-x", str(worktree))

    assert create(clone, "x", dev_tools_wait=0) == worktree


def test_add_that_loses_the_race_to_dev_tools_keeps_its_worktree(clone: Path) -> None:
    worktree = clone / ".claude" / "worktrees" / "x"
    _git(clone, "worktree", "add", "-q", "-b", "worktree-x", str(worktree))

    worktree_hook.add_worktree(clone, worktree, "x")

    assert _git(worktree, "branch", "--show-current") == "worktree-x"
