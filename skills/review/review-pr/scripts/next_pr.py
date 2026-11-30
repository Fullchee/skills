#!/usr/bin/env python3
"""Pick the next PR for the scheduled agent review.

A candidate is an open PR you wrote, in a repo Orca has a checkout of, whose head commit the ledger
has not recorded, has no `agent-review` status (or only a `pending` one a crashed run left behind)
and has been quiet for --quiet-minutes. Every account `gh auth status` lists is searched with its
own token; an account that fails is skipped with a note on stderr.

Usage:
  next_pr.py [--quiet-minutes N] [--stale-minutes N]
      # JSON: {"url", "repo", "number", "path", "account", "updatedAt"} for the least recently
      # updated candidate; exit 1 when there is none, so it doubles as an Orca precheck
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TypedDict, cast

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_helpers as rh

REMOTE_RE = re.compile(r"github\.com[:/](?P<repo>[^/]+/[^/]+?)(?:\.git)?/?$")


class Repository(TypedDict):
    nameWithOwner: str


class SearchResult(TypedDict):
    number: int
    repository: Repository
    url: str
    updatedAt: str


class Commit(TypedDict):
    oid: str
    committedDate: str


class PullRequestView(TypedDict):
    headRefOid: str
    commits: list[Commit]


class OrcaRepo(TypedDict):
    path: str


class Candidate(TypedDict):
    url: str
    repo: str
    number: int
    path: str
    account: str
    updatedAt: str


@dataclass(frozen=True)
class Window:
    now: datetime
    quiet: timedelta
    stale: timedelta


def accounts() -> list[str]:
    logins = cast(
        "list[str]", rh.gh_json(["auth", "status", "--json", "hosts", "--jq", '[.hosts["github.com"][].login]'])
    )
    # With GH_TOKEN set, gh lists that login twice.
    return list(dict.fromkeys(logins))


def checkout_paths_by_repo() -> dict[str, str]:
    code, out = rh.run(["orca", "repo", "list", "--json"])
    if code != 0:
        raise SystemExit("Error: orca repo list --json failed.")
    paths: dict[str, str] = {}
    for repo in cast("list[OrcaRepo]", json.loads(out)["result"]["repos"]):
        code, remote = rh.run(["git", "-C", repo["path"], "remote", "get-url", "origin"])
        if code == 0 and (match := REMOTE_RE.search(remote)):
            paths[match["repo"].lower()] = repo["path"]
    return paths


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def needs_review(status: rh.CommitStatus | None, *, window: Window) -> bool:
    return status is None or (
        status["state"] == "pending" and window.now - parse_time(status["updated_at"]) > window.stale
    )


def is_quiet(view: PullRequestView, *, window: Window) -> bool:
    # gh returns at most 100 commits; a head beyond them is from a long-lived PR, so treat it as quiet.
    committed = next((c["committedDate"] for c in view["commits"] if c["oid"] == view["headRefOid"]), None)
    return committed is None or window.now - parse_time(committed) >= window.quiet


def candidates(*, account: str, paths: dict[str, str], window: Window) -> list[Candidate]:
    code, token = rh.run(["gh", "auth", "token", "--user", account])
    if code != 0:
        raise SystemExit(f"Error: no gh token for {account}.")
    search = [
        "search",
        "prs",
        "--author",
        "@me",
        "--state",
        "open",
        "--limit",
        "100",
        "--json",
        "number,repository,url,updatedAt",
    ]
    found: list[Candidate] = []
    for pr in cast("list[SearchResult]", rh.gh_json(search, token=token)):
        repo = pr["repository"]["nameWithOwner"]
        if repo.lower() not in paths:
            continue
        view = cast(
            "PullRequestView", rh.gh_json(["pr", "view", pr["url"], "--json", "headRefOid,commits"], token=token)
        )
        head = view["headRefOid"]
        # A run that reviewed this head but could not post its status must not be repeated forever.
        if not is_quiet(view, window=window) or rh.is_reviewed(repo=repo, number=pr["number"], head=head):
            continue
        if needs_review(rh.latest_status(repo=repo, sha=head, token=token), window=window):
            found.append(
                Candidate(
                    url=pr["url"],
                    repo=repo,
                    number=pr["number"],
                    path=paths[repo.lower()],
                    account=account,
                    updatedAt=pr["updatedAt"],
                )
            )
    return found


def next_pr(window: Window) -> Candidate | None:
    paths = checkout_paths_by_repo()
    found: list[Candidate] = []
    for account in accounts():
        try:
            found += candidates(account=account, paths=paths, window=window)
        except SystemExit as error:
            print(f"next_pr: skipped {account}: {error}", file=sys.stderr)
    return min(found, key=lambda pr: pr["updatedAt"], default=None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quiet-minutes", type=int, default=15)
    parser.add_argument("--stale-minutes", type=int, default=120)
    args = parser.parse_args(argv)
    window = Window(
        now=datetime.now(UTC), quiet=timedelta(minutes=args.quiet_minutes), stale=timedelta(minutes=args.stale_minutes)
    )
    pr = next_pr(window)
    if pr is None:
        return 1
    print(json.dumps(pr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
