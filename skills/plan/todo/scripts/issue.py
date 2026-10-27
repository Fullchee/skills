#!/usr/bin/env python3
"""GitHub lookups and writes for the todo skill, through the gh CLI.

Usage:
  issue.py labels                   # NEEDS_TRIAGE=yes | no: whether the repo defines a needs-triage label
  issue.py block <NEW> <BLOCKER>    # records <NEW> as blocked by <BLOCKER> (native issue dependency)

Runs against the current directory's repo (gh repo view).
block prints BLOCKED_BY=#<BLOCKER>; any gh failure prints its error to stderr and exits 1.
"""

import argparse
import json
import subprocess
import sys

TRIAGE_LABEL = "needs-triage"


def run(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout.strip()


def has_label(labels_json: str, name: str) -> bool:
    return any(label["name"] == name for label in json.loads(labels_json))


def labels() -> str:
    # gh label list defaults to 30 labels, so ask for all of them.
    found = has_label(run("label", "list", "--limit", "1000", "--json", "name"), TRIAGE_LABEL)
    return f"NEEDS_TRIAGE={'yes' if found else 'no'}"


def block(new: int, blocker: int) -> str:
    repo = run("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    # The dependencies API takes the blocker's database id, not its issue number.
    blocker_id = run("api", f"repos/{repo}/issues/{blocker}", "--jq", ".id")
    run(
        "api",
        "--method",
        "POST",
        f"repos/{repo}/issues/{new}/dependencies/blocked_by",
        "-F",
        f"issue_id={blocker_id}",
    )
    return f"BLOCKED_BY=#{blocker}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GitHub lookups and writes for the todo skill.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("labels", help="whether the repo defines needs-triage")
    block_parser = sub.add_parser("block", help="record NEW as blocked by BLOCKER")
    block_parser.add_argument("new", type=int)
    block_parser.add_argument("blocker", type=int)
    args = parser.parse_args(argv)
    try:
        print(labels() if args.command == "labels" else block(args.new, args.blocker))
    except subprocess.CalledProcessError as err:
        print(f"issue.py: {' '.join(err.cmd)} failed: {err.stderr.strip()}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
