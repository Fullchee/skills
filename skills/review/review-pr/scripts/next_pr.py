#!/usr/bin/env python3
"""Pick the next PR for the scheduled agent review.

A candidate is an open PR you wrote, in a repo Orca has a checkout of, whose head commit has no
`agent-review` status (or only a `pending` one a crashed run left behind) and has been quiet for
--quiet-minutes. Every account `gh auth status` lists is searched with its own token.

Usage:
  next_pr.py [--quiet-minutes N] [--stale-minutes N]
      # JSON: {"url", "repo", "number", "path", "account"} for the least recently updated
      # candidate; exit 1 when there is none, so it doubles as an Orca precheck
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

STATUS_CONTEXT = "agent-review"
REMOTE_RE = re.compile(r"github\.com[:/](?P<repo>[^/]+/[^/]+?)(?:\.git)?/?$")


def run(cmd: list[str], token: str | None = None) -> tuple[int, str]:
    env = {**os.environ, "GH_TOKEN": token} if token else None
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout.strip()


def run_json(cmd: list[str], token: str | None = None) -> Any:
    code, out = run(cmd, token)
    if code != 0:
        raise SystemExit(f"Error: {' '.join(cmd)} failed.")
    return json.loads(out)


def accounts() -> list[str]:
    return run_json(["gh", "auth", "status", "--json", "hosts", "--jq", '[.hosts["github.com"][].login]'])


def local_repos() -> dict[str, str]:
    """owner/repo (lowercase) -> the Orca checkout's path."""
    repos = run_json(["orca", "repo", "list", "--json"])["result"]["repos"]
    paths: dict[str, str] = {}
    for repo in repos:
        code, remote = run(["git", "-C", repo["path"], "remote", "get-url", "origin"])
        if code == 0 and (match := REMOTE_RE.search(remote)):
            paths[match["repo"].lower()] = repo["path"]
    return paths


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def needs_review(statuses: list[dict], now: datetime, stale: timedelta) -> bool:
    # GitHub lists a commit's statuses newest first.
    latest = next((s for s in statuses if s["context"] == STATUS_CONTEXT), None)
    return latest is None or (latest["state"] == "pending" and now - parse_time(latest["updated_at"]) > stale)


def candidates(account: str, paths: dict[str, str], now: datetime, quiet: timedelta, stale: timedelta) -> list[dict]:
    token = run(["gh", "auth", "token", "--user", account])[1]
    search = ["gh", "search", "prs", "--author", "@me", "--state", "open", "--limit", "100", "--json", "number,repository,url,updatedAt"]
    found = []
    for pr in run_json(search, token):
        repo = pr["repository"]["nameWithOwner"]
        if repo.lower() not in paths:
            continue
        commits = run_json(["gh", "pr", "view", pr["url"], "--json", "commits"], token)["commits"]
        head = commits[-1]
        if now - parse_time(head["committedDate"]) < quiet:
            continue
        statuses = run_json(["gh", "api", f"repos/{repo}/commits/{head['oid']}/statuses"], token)
        if needs_review(statuses, now, stale):
            found.append({"url": pr["url"], "repo": repo, "number": pr["number"], "path": paths[repo.lower()], "account": account, "updatedAt": pr["updatedAt"]})
    return found


def next_pr(now: datetime, quiet: timedelta, stale: timedelta) -> dict | None:
    paths = local_repos()
    found = [pr for account in accounts() for pr in candidates(account, paths, now, quiet, stale)]
    if not found:
        return None
    oldest = min(found, key=lambda pr: pr["updatedAt"])
    return {k: v for k, v in oldest.items() if k != "updatedAt"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quiet-minutes", type=int, default=15)
    parser.add_argument("--stale-minutes", type=int, default=60)
    args = parser.parse_args(argv)
    pr = next_pr(datetime.now(timezone.utc), timedelta(minutes=args.quiet_minutes), timedelta(minutes=args.stale_minutes))
    if pr is None:
        return 1
    print(json.dumps(pr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
