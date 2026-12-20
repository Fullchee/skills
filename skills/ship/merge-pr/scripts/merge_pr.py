#!/usr/bin/env python3
"""Wait for CI, update a branch that falls behind its base, then squash-merge, one PR at a time.

Usage:
  merge_pr.py PR... [--repo OWNER/NAME] [--check NAME]...

PR is a number, `#number` or a PR URL. The repo is --repo, else `gh repo view`. The checks to wait for are each
--check, else the base branch's required status checks (rulesets and branch protection), else every check on the
head commit. Prints one line per poll and exits 1 with `Not merged: #a, #b` when any PR stops.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from urllib.parse import quote

if TYPE_CHECKING:
    from collections.abc import Callable

# One CI run takes about 10 minutes; an hour allows a few re-runs when the base keeps moving.
POLL_SECONDS = 20
MAX_POLLS = 180

# A skipped or neutral check does not block a merge on GitHub.
PASSED = frozenset({"success", "neutral", "skipped"})

# GitHub says "required check is expected" when the branch is behind its base, even if CI passed.
BEHIND_BASE = re.compile(r"is expected|not up to date")
# A push or merge landed between reading the PR and merging it.
RACED = re.compile(r"(?:Head|Base) branch was modified")

PR_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)\b.*")


class GhError(Exception):
    """A gh call that exited non-zero; the message is GitHub's error text."""


@dataclass(frozen=True)
class Pull:
    number: int
    title: str
    state: str
    merged: bool
    draft: bool
    head_sha: str
    mergeable_state: str
    base: str
    approved: bool


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    conclusion: str | None


type Action = Literal["done", "stop", "wait", "update", "merge"]


@dataclass(frozen=True)
class Step:
    action: Action
    reason: str
    head_sha: str = ""
    title: str = ""


@dataclass(frozen=True)
class Io:
    gh: Callable[[list[str]], str]
    sleep: Callable[[float], None]
    log: Callable[[str], None]
    repo: str
    # Empty means the base branch's required checks, else every check on the head.
    checks: tuple[str, ...] = ()
    poll_seconds: float = POLL_SECONDS
    max_polls: int = MAX_POLLS


def _blocker(pr: Pull) -> str | None:
    # Each of these needs a person, so polling cannot end in a merge.
    if pr.state == "closed":
        return "closed without merging"
    if pr.draft:
        return "still a draft"
    if pr.mergeable_state == "dirty":
        return f"conflicts with {pr.base}; merge {pr.base} in and resolve them"
    # GitHub blocks an unapproved PR whatever CI says.
    if pr.mergeable_state == "blocked" and not pr.approved:
        return "needs an approving review"
    return None


def _check_step(required: tuple[str, ...], checks: list[Check]) -> Step | None:
    # The API lists the newest run of a re-run check first, so the first one per name is current.
    by_name: dict[str, Check] = {}
    for check in checks:
        by_name.setdefault(check.name, check)
    expected = (
        [by_name.get(name, Check(name, "not started", None)) for name in required] if required else by_name.values()
    )
    for check in expected:
        if check.status != "completed":
            return Step("wait", f"{check.name} {check.status}")
    for check in expected:
        if check.conclusion not in PASSED:
            return Step("stop", f"{check.name} {check.conclusion or 'ended'}")
    return None


def next_step(pr: Pull, required: tuple[str, ...], checks: list[Check]) -> Step:
    if pr.merged:
        return Step("done", "merged")
    if (reason := _blocker(pr)) is not None:
        return Step("stop", reason)
    # Updating first starts the one CI run that can count, instead of waiting on a stale one.
    if pr.mergeable_state == "behind":
        return Step("update", f"behind {pr.base}", head_sha=pr.head_sha)
    # Right after the base moves, GitHub has not yet worked out if the branch is behind, and admins bypass checks.
    if pr.mergeable_state == "unknown":
        return Step("wait", f"GitHub is still checking the branch against {pr.base}")
    if (step := _check_step(required, checks)) is not None:
        return step
    return Step("merge", "CI passed", head_sha=pr.head_sha, title=f"{pr.title} (#{pr.number})")


def after_merge_error(message: str) -> Literal["update", "retry", "stop"]:
    if BEHIND_BASE.search(message):
        return "update"
    return "retry" if RACED.search(message) else "stop"


def parse_pull_number(arg: str, repo: str) -> int:
    if (match := re.fullmatch(r"#?(\d+)", arg)) is not None:
        return int(match[1])
    if (match := PR_URL.fullmatch(arg)) is None:
        raise ValueError(f'Expected a PR number or URL, got "{arg}"')
    if match[1] != repo:
        raise ValueError(f"{arg} is in {match[1]}, not {repo}; pass --repo {match[1]}")
    return int(match[2])


def _gh_json(io: Io, path: str) -> object:
    stdout = io.gh([path])
    return json.loads(stdout) if stdout.strip() else None


def _required_checks(io: Io, base: str) -> tuple[str, ...]:
    if io.checks:
        return io.checks
    names: list[str] = []
    # Reading branch protection needs admin rights and rulesets may be off, so a failed read adds nothing.
    try:
        rules = _gh_json(io, f"repos/{io.repo}/rules/branches/{quote(base, safe='')}")
        for rule in rules if isinstance(rules, list) else []:
            if rule.get("type") == "required_status_checks":
                names += [check["context"] for check in rule["parameters"]["required_status_checks"]]
    except GhError:
        pass
    try:
        protection = _gh_json(io, f"repos/{io.repo}/branches/{quote(base, safe='')}/protection/required_status_checks")
        if isinstance(protection, dict):
            names += protection.get("contexts", [])
    except GhError:
        pass
    return tuple(dict.fromkeys(names))


def _read_pull(io: Io, number: int) -> Pull:
    data = _gh_json(io, f"repos/{io.repo}/pulls/{number}")
    if not isinstance(data, dict):
        raise GhError(f"no PR #{number} in {io.repo}")
    reviews = _gh_json(io, f"repos/{io.repo}/pulls/{number}/reviews?per_page=100")
    # A comment or a pending review keeps an approval, so only each reviewer's last verdict counts.
    verdicts: dict[str, str] = {}
    for review in reviews if isinstance(reviews, list) else []:
        if review["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            verdicts[review["user"]["login"]] = review["state"]
    return Pull(
        number=data["number"],
        title=data["title"],
        state=data["state"],
        merged=data["merged"],
        draft=data["draft"],
        head_sha=data["head"]["sha"],
        mergeable_state=data["mergeable_state"],
        base=data["base"]["ref"],
        approved="APPROVED" in verdicts.values(),
    )


def _read_checks(io: Io, sha: str) -> list[Check]:
    runs = _gh_json(io, f"repos/{io.repo}/commits/{sha}/check-runs?per_page=100")
    checks = [
        Check(run["name"], run["status"], run["conclusion"])
        for run in (runs["check_runs"] if isinstance(runs, dict) else [])
    ]
    # Some CI services (Cloud Build, older apps) report commit statuses, not check runs.
    status = _gh_json(io, f"repos/{io.repo}/commits/{sha}/status")
    for item in status["statuses"] if isinstance(status, dict) else []:
        state = item["state"]
        conclusion = {"success": "success", "pending": None}.get(state, "failure")
        checks.append(Check(item["context"], "pending" if state == "pending" else "completed", conclusion))
    return checks


def _read_step(io: Io, number: int, required: tuple[str, ...] | None) -> tuple[Step, tuple[str, ...]]:
    pr = _read_pull(io, number)
    required = _required_checks(io, pr.base) if required is None else required
    return next_step(pr, required, _read_checks(io, pr.head_sha)), required


def _update_branch(io: Io, number: int, head_sha: str) -> bool:
    # A refused update (a conflict, or a push since the read) shows up on the next read of the PR.
    try:
        io.gh(["-X", "PUT", f"repos/{io.repo}/pulls/{number}/update-branch", "-f", f"expected_head_sha={head_sha}"])
    except GhError as error:
        io.log(f"#{number}: update refused: {error}")
        return False
    return True


def _squash(io: Io, number: int, step: Step) -> Literal["merged", "stop", "poll"]:
    try:
        io.gh(
            [
                "-X",
                "PUT",
                f"repos/{io.repo}/pulls/{number}/merge",
                "-f",
                "merge_method=squash",
                "-f",
                f"sha={step.head_sha}",
                "-f",
                f"commit_title={step.title}",
                # GitHub fills an omitted body with each commit's message and Co-authored-by trailers.
                "-f",
                "commit_message=",
            ]
        )
    except GhError as error:
        next_move = after_merge_error(str(error))
        io.log(f"#{number}: merge refused, {next_move}: {error}")
        # A refused update leaves the branch as it was, so the same merge would be refused again.
        if next_move == "update" and not _update_branch(io, number, step.head_sha):
            return "stop"
        return "stop" if next_move == "stop" else "poll"
    io.log(f"#{number}: merged")
    return "merged"


def merge_pr(io: Io, number: int) -> bool:
    required: tuple[str, ...] | None = None
    for _ in range(io.max_polls):
        # One failed read (a 502 or a rate limit) must stop only this PR, not the PRs after it.
        try:
            step, required = _read_step(io, number, required)
        except (GhError, KeyError, TypeError, json.JSONDecodeError) as error:
            step = Step("stop", f"could not read the PR: {error}")
        io.log(f"#{number}: {step.action} ({step.reason})")
        match step.action:
            case "done":
                return True
            case "stop":
                return False
            case "update":
                _update_branch(io, number, step.head_sha)
            case "merge":
                outcome = _squash(io, number, step)
                if outcome != "poll":
                    return outcome == "merged"
            case "wait":
                pass
        io.sleep(io.poll_seconds)
    io.log(f"#{number}: gave up after {io.max_polls * io.poll_seconds / 60:g} minutes")
    return False


def run_gh(args: list[str]) -> str:
    try:
        done = subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=False)
    except OSError as error:
        raise GhError(str(error)) from error
    if done.returncode != 0:
        # gh prints GitHub's JSON error body on stdout and exits non-zero.
        raise GhError(f"{done.stdout}\n{done.stderr}".strip())
    return done.stdout


def default_repo() -> str:
    done = subprocess.run(
        ["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        sys.exit(f"gh repo view failed; run from the repo or pass --repo: {done.stderr.strip()}")
    return done.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="merge_pr.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("prs", nargs="+", metavar="PR")
    parser.add_argument("--repo", help="owner/name (default: gh repo view)")
    parser.add_argument("--check", action="append", default=[], help="a check to wait for (repeatable)")
    args = parser.parse_args(argv)
    io = Io(run_gh, time.sleep, print, args.repo or default_repo(), checks=tuple(args.check))
    try:
        numbers = [parse_pull_number(arg, io.repo) for arg in args.prs]
    except ValueError as error:
        parser.error(str(error))
    # Each merge moves the base, so the next PR must update after it.
    stopped = [number for number in numbers if not merge_pr(io, number)]
    if stopped:
        io.log(f"Not merged: {', '.join(f'#{number}' for number in stopped)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
