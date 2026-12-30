#!/usr/bin/env python3
"""Remove merged worktrees and branches, then list unmerged branches that look abandoned.

Merged means in the default branch, or at the head of a merged PR. The plugin's async `SessionStart` hook runs this on
startup, and it prunes at most once a day per repo. It deletes worktrees and branches, so it does nothing unless the
repo opts in with `"env": {"PRUNE_WORKTREES": "1"}` in `.claude/settings.json`. Claude sees its report on the next turn.
"""

from __future__ import annotations

import fcntl
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

OPT_IN_ENV = "PRUNE_WORKTREES"
MIN_AGE_DAYS = 3
IDLE_DAYS = 14
DAY_SECONDS = 86_400
# The team dev-tools plugin uses this reason too, so each reclaims a lock the other leaked.
LOCK_REASON = "prune-worktrees: in use"


@dataclass(frozen=True)
class Worktree:
    path: str
    branch: str
    head: str
    locked: bool


def main() -> None:
    if os.environ.get(OPT_IN_ENV) != "1":
        return
    cwd = Path.cwd()
    common_dir = _git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common_dir.returncode != 0:
        return
    with (Path(common_dir.stdout.strip()) / "prune-worktrees.stamp").open("a+") as stamp:
        try:
            fcntl.flock(stamp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        stamp.seek(0)
        last = stamp.read()
        if last and time.time() - float(last) < DAY_SECONDS:
            return
        _prune_and_report(cwd)
        # `claude -p` kills an async hook when it exits, so only a finished prune counts as the day's run.
        stamp.truncate(0)
        stamp.write(str(time.time()))


def _prune_and_report(cwd: Path) -> None:
    printed = io.StringIO()
    try:
        with redirect_stdout(printed):
            prune(cwd)
    finally:
        # A prune that fails partway has already deleted what it printed.
        if report := printed.getvalue().strip():
            context = f"prune-worktrees report for the repo of {cwd}:\n{report}"
            # An async hook's output reaches Claude only as JSON.
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}))


def prune(cwd: Path, *, min_age_days: int = MIN_AGE_DAYS, idle_days: int = IDLE_DAYS) -> None:
    toplevel = _git(cwd, "rev-parse", "--show-toplevel")
    if toplevel.returncode != 0:
        return
    top = Path(toplevel.stdout.strip())
    # Squash merges and deleted remote branches are only visible after a fetch.
    if _git(top, "fetch", "--prune", "--quiet", "origin").returncode != 0:
        print("prune-worktrees: fetch failed; using local refs", file=sys.stderr)
    _git(top, "worktree", "prune")
    default_branch = _default_branch(top)
    now = time.time()
    pruner = Pruner(
        top,
        default_branch,
        min_age_cutoff=now - min_age_days * DAY_SECONDS,
        idle_cutoff=now - idle_days * DAY_SECONDS,
    )
    locked = pruner.lock_current()
    try:
        pruner.prune_worktrees(_merged_pr_heads(top))
        pruner.prune_branches()
    finally:
        if locked:
            _git(top, "worktree", "unlock", str(top))
    pruner.remove_stale_merge_files()


def _default_branch(top: Path) -> str:
    """Read over REST, as GraphQL is 403 in cloud sessions."""
    if default := _gh(top, "api", "repos/{owner}/{repo}", "--jq", ".default_branch"):
        return default.strip()
    print("prune-worktrees: gh api failed; using origin/HEAD", file=sys.stderr)
    origin_head = _git(top, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD").stdout.strip()
    return origin_head.removeprefix("origin/") or "main"


def _merged_pr_heads(top: Path) -> set[tuple[str, str]]:
    """Return the (branch, head SHA) of recently merged PRs."""
    heads: set[tuple[str, str]] = set()
    # Closed but unmerged PRs share the pages, so two pages reach about as far back as 100 merged PRs.
    for page in (1, 2):
        pulls = _gh(
            top,
            "api",
            f"repos/{{owner}}/{{repo}}/pulls?state=closed&per_page=100&page={page}",
            "--jq",
            '.[] | select(.merged_at) | "\\(.head.ref)\\t\\(.head.sha)"',
        )
        if pulls is None:
            print("prune-worktrees: gh api failed; skipping merged-PR check", file=sys.stderr)
            return heads
        heads |= {(branch, sha) for branch, _, sha in (line.partition("\t") for line in pulls.splitlines())}
    return heads


class Pruner:
    def __init__(self, top: Path, default_branch: str, *, min_age_cutoff: float, idle_cutoff: float) -> None:
        self.top = top
        self.default_branch = default_branch
        self.target = f"origin/{default_branch}"
        self.min_age_cutoff = min_age_cutoff
        self.idle_cutoff = idle_cutoff
        self.main_checkout = self.worktree_lines()[0].removeprefix("worktree ")

    def git(self, *args: str, cwd: Path | str | None = None) -> subprocess.CompletedProcess[str]:
        return _git(cwd or self.top, *args)

    def worktree_lines(self) -> list[str]:
        return self.git("worktree", "list", "--porcelain").stdout.splitlines()

    # Pruning treats the current worktree like any other, so lock it to keep this session's directory.
    def lock_current(self) -> bool:
        if str(self.top) == self.main_checkout:
            return False
        if self.git("worktree", "lock", "--reason", LOCK_REASON, str(self.top)).returncode == 0:
            return True
        # A killed run skips its unlock, so a lock with this reason is a leftover to reclaim.
        git_dir = Path(self.git("rev-parse", "--absolute-git-dir").stdout.strip())
        try:
            return (git_dir / "locked").read_text().rstrip("\n") == LOCK_REASON
        except OSError:
            return False

    def linked_worktrees(self) -> list[Worktree]:
        """Every worktree but the main checkout and detached ones."""
        worktrees: list[Worktree] = []
        fields: dict[str, str] = {}
        for line in [*self.worktree_lines(), ""]:
            if line:
                key, _, value = line.partition(" ")
                fields[key] = value
                continue
            branch = fields.get("branch", "").removeprefix("refs/heads/")
            if fields and fields["worktree"] != self.main_checkout and branch:
                worktrees.append(Worktree(fields["worktree"], branch, fields.get("HEAD", ""), "locked" in fields))
            fields = {}
        return worktrees

    def prune_worktrees(self, merged_heads: set[tuple[str, str]]) -> None:
        for worktree in self.linked_worktrees():
            # A second session in this worktree finds the first one's lock and releases it on exit, so the lock
            # alone cannot protect it.
            if worktree.path == str(self.top) or worktree.locked or self.has_uncommitted_changes(worktree.path):
                continue
            if self.has_worktree_inside(worktree.path):
                continue
            # A merged PR whose head is the worktree's HEAD proves the branch holds no new work, so it skips the
            # age guard.
            finished = (worktree.branch, worktree.head) in merged_heads or (
                self.is_integrated(worktree.branch)
                and self.is_old_enough(worktree.branch)
                and self.is_worktree_old_enough(worktree.path)
            )
            # A live session can edit, commit, switch branches or lock the worktree while the prune runs, so look again.
            if finished and worktree in self.linked_worktrees() and not self.has_uncommitted_changes(worktree.path):
                self.remove_worktree(worktree)

    def prune_branches(self) -> None:
        checked_out = {
            line.removeprefix("branch refs/heads/")
            for line in self.worktree_lines()
            if line.startswith("branch refs/heads/")
        }
        main_branch = self.git("branch", "--show-current", cwd=self.main_checkout).stdout.strip()
        refs = self.git(
            "for-each-ref", "--format=%(refname:lstrip=2)\t%(committerdate:unix)\t%(upstream:track)", "refs/heads"
        ).stdout
        for line in refs.splitlines():
            branch, committed_at, track = line.split("\t")
            if branch in {main_branch, self.default_branch}:
                continue
            if self.is_integrated(branch):
                if branch not in checked_out and self.is_old_enough(branch):
                    self.delete_branch(branch)
            elif track == "[gone]":
                print(f"remote gone, unmerged: {branch}")
            elif int(committed_at) < self.idle_cutoff:
                last = self.git("log", "-1", "--format=%cs", f"refs/heads/{branch}").stdout.strip()
                print(f"idle since {last}, unmerged: {branch}")

    # A squash merge leaves no shared commit, so a branch also counts as merged when merging it into the default
    # branch changes nothing. Full refs, because a tag with the branch's name would win over the bare name.
    def is_integrated(self, branch: str) -> bool:
        ref = f"refs/heads/{branch}"
        if self.git("merge-base", "--is-ancestor", ref, self.target).returncode == 0:
            return True
        merged = self.git("merge-tree", "--write-tree", self.target, ref)
        if merged.returncode != 0:
            return False
        return merged.stdout.strip() == self.git("rev-parse", f"{self.target}^{{tree}}").stdout.strip()

    # A branch just created from the default branch looks merged, so its age comes from its oldest reflog entry, not
    # its commit; no reflog counts as new.
    def is_old_enough(self, branch: str) -> bool:
        reflog = self.git("reflog", "show", "--date=unix", "--format=%gd", f"refs/heads/{branch}").stdout.splitlines()
        if not reflog:
            return False
        created = reflog[-1].rpartition("@{")[2].removesuffix("}")
        return created.isdigit() and int(created) <= self.min_age_cutoff

    # An old merged branch can get a new worktree to resume it, so the worktree's own age counts too: git writes its
    # gitdir file once, at creation.
    def is_worktree_old_enough(self, path: str) -> bool:
        admin_dir = self.git("rev-parse", "--absolute-git-dir", cwd=path)
        if admin_dir.returncode != 0:
            return False
        try:
            created = (Path(admin_dir.stdout.strip()) / "gitdir").stat().st_mtime
        except OSError:
            return False
        return created <= self.min_age_cutoff

    # A status that fails, or a config that hides untracked files, must not make a worktree look clean.
    def has_uncommitted_changes(self, path: str) -> bool:
        status = self.git("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none", cwd=path)
        return status.returncode != 0 or bool(status.stdout.strip())

    # Git status skips a worktree inside an ignored folder, such as `.claude/worktrees/`.
    def has_worktree_inside(self, path: str) -> bool:
        return any(line.startswith(f"worktree {path}/") for line in self.worktree_lines())

    # Deleting node_modules takes seconds per worktree, so the delete runs detached: a backlog of them never delays
    # the unlock of the session's own worktree.
    def remove_worktree(self, worktree: Worktree) -> None:
        path = Path(worktree.path)
        try:
            trash = Path(tempfile.mkdtemp(prefix=".prune-trash.", dir=path.parent))
        except OSError:
            return
        try:
            path.rename(trash / path.name)
        except OSError:
            # Another session's prune can move the same worktree first.
            trash.rmdir()
            return
        self.git("worktree", "prune")
        subprocess.Popen(
            ["rm", "-rf", str(trash)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        # A PR merged into another PR's branch is not in the default branch yet, so its branch stays.
        if self.is_integrated(worktree.branch):
            self.delete_branch(worktree.branch)
        else:
            print(f"pruned worktree, kept unmerged branch: {worktree.branch}")

    # Another session's prune, or a rebase in progress on the branch, can make the delete fail; that must not stop
    # the rest of the run.
    def delete_branch(self, branch: str) -> None:
        if self.git("branch", "--quiet", "-D", branch).returncode == 0:
            print(f"pruned: {branch}")

    # A merge driver such as weave leaves its temp files at the root; a day-old one belongs to no running merge.
    def remove_stale_merge_files(self) -> None:
        cutoff = time.time() - DAY_SECONDS
        for leftover in Path(self.main_checkout).glob(".merge_file_*"):
            if leftover.is_file() and leftover.stat().st_mtime < cutoff:
                leftover.unlink(missing_ok=True)


def _git(cwd: Path | str, *args: str) -> subprocess.CompletedProcess[str]:
    # Another session's prune can move a worktree away between listing it and running git in it.
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        return subprocess.CompletedProcess(["git", *args], 128, "", str(error))


def _gh(cwd: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return result.stdout if result.returncode == 0 else None


if __name__ == "__main__":
    main()
