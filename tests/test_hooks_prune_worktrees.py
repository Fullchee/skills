from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from collections.abc import Callable

prune_worktrees = load_script("hooks/scripts/prune_worktrees.py")

THIRTY_DAYS_AGO = f"@{int(time.time()) - 30 * 86_400} +0000"

# Answers the REST default-branch lookup from a file, and each merged pulls page from a TSV file; no first-page TSV
# is a gh failure.
GH_STUB = """#!/usr/bin/env bash
state={state}
case "$2" in
  "repos/{{owner}}/{{repo}}") cat "$state/default" ;;
  "repos/{{owner}}/{{repo}}/pulls?state=closed&per_page=100&page=1") cat "$state/merged-prs.tsv" ;;
  "repos/{{owner}}/{{repo}}/pulls?state=closed&per_page=100&page=2") cat "$state/merged-prs-page-2.tsv" 2>/dev/null ;;
  *) exit 1 ;;
esac
"""


def git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True, env=env and {**os.environ, **env}
    ).stdout.strip()


class Repo:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.state = root / "state"
        self.state.mkdir()
        (self.state / "default").write_text("main\n")
        self.origin = root / "origin.git"
        self.checkout = root / "checkout"
        git(root, "init", "--quiet", "--bare", "-b", "main", str(self.origin))
        git(root, "init", "--quiet", "-b", "main", str(self.checkout))
        git(self.checkout, "remote", "add", "origin", str(self.origin))
        self.commit_file(self.checkout, "README.md")
        git(self.checkout, "push", "--quiet", "-u", "origin", "main")

    def commit_file(self, cwd: Path, name: str, env: dict[str, str] | None = None) -> None:
        (cwd / name).write_text(name)
        git(cwd, "add", name)
        git(cwd, "commit", "--quiet", "-m", name, env=env)

    def start_worktree(self, branch: str) -> Path:
        worktree = self.root / branch
        git(self.checkout, "worktree", "add", "--quiet", "-b", branch, str(worktree), "origin/main")
        self.commit_file(worktree, f"{branch}.txt")
        git(worktree, "push", "--quiet", "-u", "origin", branch)
        return worktree

    def commit_on_branch(self, branch: str, env: dict[str, str] | None = None) -> None:
        git(self.checkout, "switch", "--quiet", "-c", branch, env=env)
        self.commit_file(self.checkout, f"{branch}.txt", env=env)
        git(self.checkout, "switch", "--quiet", "main")

    def squash_merge(self, branch: str) -> None:
        git(self.checkout, "merge", "--quiet", "--squash", branch)
        git(self.checkout, "commit", "--quiet", "-m", f"squash {branch}")
        git(self.checkout, "push", "--quiet", "origin", "main")

    def report_merged_pr(self, branch: str, worktree: Path) -> None:
        (self.state / "merged-prs.tsv").write_text(f"{branch}\t{git(worktree, 'rev-parse', 'HEAD')}\n")

    def has_branch(self, branch: str) -> bool:
        return git(self.checkout, "branch", "--list", branch) != ""


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    for key, value in {
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }.items():
        monkeypatch.setenv(key, value)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH_STUB.format(state=tmp_path / "state"))
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{Path(sys.executable).parent}:/usr/bin:/bin:/opt/homebrew/bin")
    return Repo(tmp_path)


def prune(repo: Repo, capsys: pytest.CaptureFixture[str], *, min_age_days: int = 0, cwd: Path | None = None) -> str:
    prune_worktrees.prune(cwd or repo.checkout, min_age_days=min_age_days)
    return capsys.readouterr().out


# Cleans up finished work


def test_clean_worktree_squash_merged_removes_worktree_and_branch(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree = repo.start_worktree("b1-done")
    repo.squash_merge("b1-done")

    assert "pruned: b1-done" in prune(repo, capsys)
    assert not worktree.exists()
    assert not repo.has_branch("b1-done")


def test_branch_with_no_worktree_squash_merged_is_deleted(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit_on_branch("b2-no-worktree")
    repo.squash_merge("b2-no-worktree")

    prune(repo, capsys)

    assert not repo.has_branch("b2-no-worktree")


def test_pr_merged_today_from_the_worktree_head_removes_it(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b3-merged-pr")
    repo.report_merged_pr("b3-merged-pr", worktree)

    prune(repo, capsys, min_age_days=3)

    assert not worktree.exists()


def test_pr_merged_on_the_second_page_removes_it(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b3-older-merged-pr")
    (repo.state / "merged-prs.tsv").write_text("")
    (repo.state / "merged-prs-page-2.tsv").write_text(f"b3-older-merged-pr\t{git(worktree, 'rev-parse', 'HEAD')}\n")

    prune(repo, capsys, min_age_days=3)

    assert not worktree.exists()


def test_worktree_moved_away_by_another_session_does_not_stop_the_run(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = repo.start_worktree("b3-moved-away")
    repo.commit_on_branch("b4-merged")
    repo.squash_merge("b4-merged")
    real_status = prune_worktrees.Pruner.has_uncommitted_changes

    def moved_first(self: prune_worktrees.Pruner, path: str) -> bool:
        shutil.rmtree(worktree, ignore_errors=True)
        return bool(real_status(self, path))

    monkeypatch.setattr(prune_worktrees.Pruner, "has_uncommitted_changes", moved_first)

    out = prune(repo, capsys)

    assert "pruned: b4-merged" in out


def test_unwritable_worktree_parent_does_not_stop_the_run(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = repo.start_worktree("b3-unwritable")
    repo.report_merged_pr("b3-unwritable", worktree)
    repo.commit_on_branch("b4-merged")
    repo.squash_merge("b4-merged")

    def refuse(*_args: object, **_kwargs: object) -> str:
        raise PermissionError("read-only")

    monkeypatch.setattr(prune_worktrees.tempfile, "mkdtemp", refuse)

    out = prune(repo, capsys)

    assert worktree.exists()
    assert "pruned: b4-merged" in out


def test_pr_merged_into_another_pr_branch_keeps_the_branch(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b4-stacked")
    repo.report_merged_pr("b4-stacked", worktree)

    assert "kept unmerged branch: b4-stacked" in prune(repo, capsys)
    assert not worktree.exists()
    assert repo.has_branch("b4-stacked")


def test_branch_blocked_by_a_rebase_still_prunes_the_next(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit_on_branch("b13-rebasing")
    repo.squash_merge("b13-rebasing")
    worktree = repo.root / "b13-rebasing"
    git(repo.checkout, "worktree", "add", "--quiet", str(worktree), "b13-rebasing")
    subprocess.run(["git", "rebase", "--exec", "exit 1", "HEAD~1"], cwd=worktree, capture_output=True, check=False)
    repo.commit_on_branch("b14-done")
    repo.squash_merge("b14-done")

    prune(repo, capsys)

    assert repo.has_branch("b13-rebasing")
    assert not repo.has_branch("b14-done")


def test_reads_the_default_branch_from_github(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    git(repo.checkout, "push", "--quiet", "origin", "main:trunk")
    (repo.state / "default").write_text("trunk\n")
    repo.commit_on_branch("b17-done")
    repo.squash_merge("b17-done")
    git(repo.checkout, "push", "--quiet", "origin", "main:trunk")

    assert "pruned: b17-done" in prune(repo, capsys)


def test_without_github_uses_origin_head(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    (repo.state / "default").unlink()
    git(repo.checkout, "remote", "set-head", "origin", "main")
    repo.commit_on_branch("b18-done")
    repo.squash_merge("b18-done")

    assert "pruned: b18-done" in prune(repo, capsys)


# Never deletes work in progress


def _untracked(repo: Repo, worktree: Path) -> None:
    (worktree / "notes.txt").write_text("wip")


def _hidden_untracked(repo: Repo, worktree: Path) -> None:
    git(repo.checkout, "config", "status.showUntrackedFiles", "no")
    (worktree / "notes.txt").write_text("wip")


def _corrupt_index(repo: Repo, worktree: Path) -> None:
    (Path(git(worktree, "rev-parse", "--absolute-git-dir")) / "index").write_text("corrupt")


@pytest.mark.parametrize(
    "leave_work",
    [
        pytest.param(_untracked, id="untracked_file"),
        pytest.param(_hidden_untracked, id="untracked_file_hidden_by_config"),
        pytest.param(_corrupt_index, id="unreadable_index"),
    ],
)
def test_merged_worktree_with_work_is_kept(
    repo: Repo, capsys: pytest.CaptureFixture[str], leave_work: Callable[[Repo, Path], None]
) -> None:
    worktree = repo.start_worktree("b5-dirty")
    repo.squash_merge("b5-dirty")
    leave_work(repo, worktree)

    prune(repo, capsys)

    assert worktree.exists()


def test_merged_worktree_with_another_worktree_inside_is_kept(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    outer = repo.start_worktree("b-outer")
    repo.squash_merge("b-outer")
    (repo.checkout / ".git" / "info" / "exclude").write_text(".claude/worktrees/\n")
    inner = outer / ".claude" / "worktrees" / "b-inner"
    git(outer, "worktree", "add", "--quiet", "-b", "b-inner", str(inner))
    (inner / "unsaved.txt").write_text("work")

    prune(repo, capsys)

    assert (inner / "unsaved.txt").exists()
    assert repo.has_branch("b-outer")


def test_worktree_just_created_from_an_old_commit_is_kept(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    git(repo.checkout, "commit", "--quiet", "--allow-empty", "-m", "old", env={"GIT_COMMITTER_DATE": THIRTY_DAYS_AGO})
    git(repo.checkout, "push", "--quiet", "origin", "main")
    worktree = repo.root / "b6-fresh"
    git(repo.checkout, "worktree", "add", "--quiet", "-b", "b6-fresh", str(worktree), "origin/main")

    prune(repo, capsys, min_age_days=3)

    assert worktree.exists()


def test_new_worktree_on_an_old_merged_branch_is_kept(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit_on_branch("b15-resumed", env={"GIT_COMMITTER_DATE": THIRTY_DAYS_AGO})
    repo.squash_merge("b15-resumed")
    worktree = repo.root / "b15-resumed"
    git(repo.checkout, "worktree", "add", "--quiet", str(worktree), "b15-resumed")

    prune(repo, capsys, min_age_days=3)

    assert worktree.exists()


def test_commit_past_the_merged_pr_head_is_kept(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b16-more-work")
    repo.report_merged_pr("b16-more-work", worktree)
    repo.commit_file(worktree, "follow-up.txt")

    prune(repo, capsys)

    assert worktree.exists()


def test_run_inside_a_merged_worktree_keeps_it_unlocked(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b7-current")
    repo.squash_merge("b7-current")

    prune(repo, capsys, cwd=worktree)

    assert worktree.exists()
    assert "locked" not in git(repo.checkout, "worktree", "list", "--porcelain")


def test_lock_left_by_a_killed_run_is_reclaimed(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b19-killed")
    git(repo.checkout, "worktree", "lock", "--reason", prune_worktrees.LOCK_REASON, str(worktree))

    prune(repo, capsys, cwd=worktree)

    assert "locked" not in git(repo.checkout, "worktree", "list", "--porcelain")


def test_github_unreachable_keeps_the_unmerged_worktree(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b8-open")

    prune(repo, capsys)

    assert worktree.exists()


def test_tag_named_like_the_unmerged_branch_keeps_both(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    worktree = repo.start_worktree("b9-tagged")
    git(repo.checkout, "tag", "b9-tagged", "main")

    prune(repo, capsys)

    assert worktree.exists()
    assert repo.has_branch("b9-tagged")


def test_main_checkout_on_another_branch_keeps_local_main(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    git(repo.checkout, "switch", "--quiet", "-c", "b10-elsewhere")
    repo.commit_file(repo.checkout, "b10.txt")

    prune(repo, capsys)

    assert repo.has_branch("main")


def test_repo_without_the_opt_in_is_left_alone(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = repo.start_worktree("b20-not-opted-in")
    repo.report_merged_pr("b20-not-opted-in", worktree)
    monkeypatch.chdir(repo.checkout)
    monkeypatch.delenv(prune_worktrees.OPT_IN_ENV, raising=False)

    prune_worktrees.main()

    assert worktree.exists()


def test_opted_in_session_start_prunes(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = repo.start_worktree("b22-opted-in")
    repo.report_merged_pr("b22-opted-in", worktree)
    monkeypatch.chdir(repo.checkout)
    monkeypatch.setenv(prune_worktrees.OPT_IN_ENV, "1")

    prune_worktrees.main()

    assert not worktree.exists()
    output = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert output["hookEventName"] == "SessionStart"
    assert "b22-opted-in" in output["additionalContext"]


@pytest.fixture
def prune_runs(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Opt the repo in and record where each prune runs instead of pruning."""
    runs: list[Path] = []
    monkeypatch.chdir(repo.checkout)
    monkeypatch.setenv(prune_worktrees.OPT_IN_ENV, "1")
    monkeypatch.setattr(prune_worktrees, "prune", runs.append)
    return runs


def test_prunes_once_a_day_for_every_worktree_of_a_repo(
    repo: Repo, prune_runs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    linked = repo.start_worktree("b23-linked")

    prune_worktrees.main()
    monkeypatch.chdir(linked)
    prune_worktrees.main()
    assert prune_runs == [repo.checkout]

    (repo.checkout / ".git" / "prune-worktrees.stamp").write_text(str(time.time() - 25 * 3600))
    prune_worktrees.main()
    prune_worktrees.main()
    assert prune_runs == [repo.checkout, linked]


def test_a_prune_that_did_not_finish_runs_again(
    repo: Repo, prune_runs: list[Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(_: Path) -> None:
        print("pruned: b24-done")
        raise FileNotFoundError

    with monkeypatch.context() as patch:
        patch.setattr(prune_worktrees, "prune", fail)
        with pytest.raises(FileNotFoundError):
            prune_worktrees.main()
    assert "pruned: b24-done" in capsys.readouterr().out

    prune_worktrees.main()
    assert prune_runs == [repo.checkout]


def test_skips_while_another_session_prunes(repo: Repo, prune_runs: list[Path]) -> None:
    with (repo.checkout / ".git" / "prune-worktrees.stamp").open("a+") as stamp:
        fcntl.flock(stamp, fcntl.LOCK_EX)
        prune_worktrees.main()
    assert prune_runs == []


def test_work_started_during_the_prune_keeps_the_worktree(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = repo.start_worktree("b25-live")
    repo.squash_merge("b25-live")
    real_check = prune_worktrees.Pruner.is_worktree_old_enough

    def edited_meanwhile(self: prune_worktrees.Pruner, path: str) -> bool:
        (worktree / "notes.txt").write_text("wip")
        return bool(real_check(self, path))

    monkeypatch.setattr(prune_worktrees.Pruner, "is_worktree_old_enough", edited_meanwhile)

    prune(repo, capsys)

    assert worktree.exists()


# Reports abandoned branches


def test_unmerged_branch_gone_on_the_remote_is_reported(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.start_worktree("b11-gone")
    git(repo.checkout, "push", "--quiet", "origin", "--delete", "b11-gone")

    assert "remote gone, unmerged: b11-gone" in prune(repo, capsys)


def test_unmerged_branch_idle_for_30_days_is_reported(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit_on_branch("b12-idle", env={"GIT_COMMITTER_DATE": THIRTY_DAYS_AGO})

    assert re.search(r"idle since \d{4}-\d{2}-\d{2}, unmerged: b12-idle", prune(repo, capsys))


# Cleans up after the merge driver


def test_day_old_merge_files_are_removed(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    old, new = repo.checkout / ".merge_file_old", repo.checkout / ".merge_file_new"
    old.write_text("x")
    new.write_text("x")
    two_days_ago = time.time() - 2 * 86_400
    os.utime(old, (two_days_ago, two_days_ago))

    prune(repo, capsys)

    assert not old.exists()
    assert new.exists()
