#!/usr/bin/env python3
"""Pick which of my open PRs in the current repo need a review-and-fix-pr run.

Usage:
  review_queue.py [--quiet-minutes N] [PR_NUMBER ...]   # no numbers: all my open PRs

Prints one JSON object to stdout:
  {"review": [{"number", "branch", "title", "reason"}, ...], "skipped": [{"number", "reason"}, ...]}

The repo is the one `gh repo view` finds from the current directory. A PR needs review when it was never
reviewed, or has non-merge commits since the last `Reviewed <sha> at <time>` line in one of my comments. A PR whose
head was pushed within the quiet window is skipped: its author may still be pushing.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

# The sha is the head after the review's own fix pushes. Older comments say "Reviewed at <sha>".
REVIEWED_AT = re.compile(r"Reviewed (?:at )?`?([0-9a-f]{7,40})\b")
# The verdict of a review in which a pass did not run.
INCOMPLETE = "**Incomplete**"


@dataclass(frozen=True)
class OpenPullRequest:
    number: int
    branch: str
    title: str
    author: str


@dataclass(frozen=True)
class Commit:
    sha: str
    parent_count: int
    committed_at: str


@dataclass(frozen=True)
class Comment:
    author: str
    body: str


@dataclass(frozen=True)
class Decision:
    status: Literal["review", "skip"]
    reason: str


def gh_lines(path: str, jq: str) -> list[dict[str, Any]]:
    out = subprocess.run(
        ["gh", "api", "--paginate", "-X", "GET", path, "--jq", jq],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def gh_text(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout.strip()


def parse_quiet_minutes(value: str) -> float:
    try:
        minutes = float(value)
    except ValueError:
        minutes = -1
    if not 0 <= minutes < float("inf"):
        raise argparse.ArgumentTypeError(f'--quiet-minutes must be a number of minutes, got "{value}"')
    return minutes


def _reviewed_shas(comments: list[Comment], login: str) -> list[str]:
    return [
        sha for c in comments if c.author == login and INCOMPLETE not in c.body for sha in REVIEWED_AT.findall(c.body)
    ]


def decide(
    commits: list[Commit], comments: list[Comment], *, login: str, now: datetime, quiet_minutes: float
) -> Decision:
    if not commits:
        return Decision("skip", "no commits")
    head = commits[-1]
    # fromisoformat reads GitHub's Z suffix only since Python 3.11.
    committed_at = datetime.fromisoformat(head.committed_at.replace("Z", "+00:00"))
    minutes_since_head = (now - committed_at).total_seconds() / 60
    if minutes_since_head < quiet_minutes:
        return Decision("skip", f"pushed {int(minutes_since_head)} min ago; may still be in progress")

    shas = _reviewed_shas(comments, login)
    if not shas:
        return Decision("review", "never reviewed")

    # A review can edit its comment in place, so trust commit order, not comment order.
    reviewed_index = next(
        (i for i in reversed(range(len(commits))) if any(commits[i].sha.startswith(s) for s in shas)),
        None,
    )
    if reviewed_index is None:
        return Decision("review", f"reviewed commit {', '.join(shas)} is no longer on the branch")

    reviewed = commits[reviewed_index].sha[:7]
    # A merge of main adds none of the PR's own code.
    new_commits = [c for c in commits[reviewed_index + 1 :] if c.parent_count == 1]
    if new_commits:
        return Decision("review", f"{len(new_commits)} new commit(s) since review at {reviewed}")
    return Decision("skip", f"reviewed at {reviewed}")


def is_mine(pr: OpenPullRequest, *, login: str, numbers: list[int]) -> bool:
    return pr.author == login and (not numbers or pr.number in numbers)


def to_queue(decided: list[tuple[OpenPullRequest, Decision]]) -> dict[str, list[dict[str, object]]]:
    return {
        "review": [
            {"number": pr.number, "branch": pr.branch, "title": pr.title, "reason": d.reason}
            for pr, d in decided
            if d.status == "review"
        ],
        "skipped": [{"number": pr.number, "reason": d.reason} for pr, d in decided if d.status == "skip"],
    }


def build_queue(*, quiet_minutes: float, numbers: list[int], now: datetime) -> dict[str, list[dict[str, object]]]:
    repo = "repos/" + gh_text("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    login = gh_text("api", "user", "--jq", ".login")
    open_prs = [
        OpenPullRequest(**row)
        for row in gh_lines(
            f"{repo}/pulls?state=open&per_page=100",
            ".[] | {number, branch: .head.ref, title, author: .user.login}",
        )
    ]
    decided = []
    for pr in (p for p in open_prs if is_mine(p, login=login, numbers=numbers)):
        commits = [
            Commit(**row)
            for row in gh_lines(
                f"{repo}/pulls/{pr.number}/commits?per_page=100",
                ".[] | {sha, parent_count: (.parents | length), committed_at: .commit.committer.date}",
            )
        ]
        comments = [
            Comment(**row)
            for row in gh_lines(f"{repo}/issues/{pr.number}/comments?per_page=100", ".[] | {author: .user.login, body}")
        ]
        decided.append((pr, decide(commits, comments, login=login, now=now, quiet_minutes=quiet_minutes)))
    return to_queue(decided)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quiet-minutes", type=parse_quiet_minutes, default=15.0)
    parser.add_argument("numbers", nargs="*", type=int, help="only these PRs (default: all my open PRs)")
    args = parser.parse_args(argv)
    queue = build_queue(quiet_minutes=args.quiet_minutes, numbers=args.numbers, now=datetime.now(timezone.utc))
    print(json.dumps(queue))


if __name__ == "__main__":
    main()
