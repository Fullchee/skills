#!/usr/bin/env python3
"""Deterministic helpers for the review-pr skill. Every subcommand prints one line or JSON.

Usage:
  review_helpers.py target [ARG...]         # JSON: {"kind": current|branch|pr|local|paths, ...}
                                            # pr: number, repo, url, source_comment (or null)
                                            # unknown argument: {"kind": "unknown"}, exit 1
  review_helpers.py ticket <branch> [<title>]
                                            # first Jira ID in the branch, else the title, else ""
  review_helpers.py changed-lines --findings F [--diff D | --base B [--head H]]
                                            # JSON: the findings ({"file", "line"}) that sit on
                                            # added lines of the diff (stdin when no --diff/--base)
  review_helpers.py verdict [--rows F]      # Not fixed rows JSON ({"severity"}), stdin by default:
                                            # "Changes needed" if any is High, else "Ready to merge"
  review_helpers.py link <path> <line> [--root R]
                                            # [path:line](zed://file/<abs repo root>/<path>:<line>)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

TICKET_RE = re.compile(r"[A-Z]+-[0-9]+")
PR_URL_RE = re.compile(
    r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<number>\d+)"
    r"(?:/[a-z]*)?/?(?:#(?P<frag>issuecomment-\d+|discussion_r\d+|pullrequestreview-\d+))?$"
)
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def run(cmd: list[str], cwd: str | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return proc.returncode, proc.stdout.strip()


def comment_endpoint(owner: str, repo: str, number: str, frag: str) -> str:
    prefix = frag.rstrip("0123456789")
    kind, cid = prefix.rstrip("-"), frag[len(prefix) :]
    base = f"repos/{owner}/{repo}"
    return {
        "issuecomment": f"{base}/issues/comments/{cid}",
        "discussion_r": f"{base}/pulls/comments/{cid}",
        "pullrequestreview": f"{base}/pulls/{number}/reviews/{cid}",
    }[kind]


def source_comment(owner: str, repo: str, number: str, frag: str) -> dict | None:
    """The comment behind a PR comment URL, or None if the fetch fails or it is on another PR."""
    code, out = run(["gh", "api", comment_endpoint(owner, repo, number, frag)])
    if code != 0:
        return None
    data = json.loads(out)
    expected = f"github.com/{owner}/{repo}/pull/{number}#".lower()
    if expected not in (data.get("html_url") or "").lower():
        return None
    return {"author": (data.get("user") or {}).get("login"), "body": data.get("body") or "", "url": data["html_url"]}


def pr_for_branch(branch: str | None) -> dict | None:
    cmd = ["gh", "pr", "view", *([branch] if branch else []), "--json", "number,state,url"]
    code, out = run(cmd)
    if code != 0:
        return None
    data = json.loads(out)
    return data if data.get("state") == "OPEN" else None


def pr_target(number: int, repo: str | None = None, url: str | None = None, comment: dict | None = None) -> dict:
    return {"kind": "pr", "number": number, "repo": repo, "url": url, "source_comment": comment}


def branch_or_pr(branch: str | None) -> dict:
    pr = pr_for_branch(branch)
    if pr:
        return pr_target(pr["number"], url=pr["url"])
    return {"kind": "current" if branch is None else "branch", "branch": branch}


def is_branch(name: str) -> bool:
    return any(run(["git", "rev-parse", "--verify", "--quiet", ref])[0] == 0 for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"))


def classify(args: list[str]) -> dict:
    if not args:
        return branch_or_pr(None)
    if len(args) == 1:
        arg = args[0]
        if arg == "local":
            return {"kind": "local"}
        if arg.isdigit():
            return pr_target(int(arg))
        if match := PR_URL_RE.match(arg):
            owner, repo, number, frag = match["owner"], match["repo"], match["number"], match["frag"]
            comment = source_comment(owner, repo, number, frag) if frag else None
            return pr_target(int(number), f"{owner}/{repo}", f"https://github.com/{owner}/{repo}/pull/{number}", comment)
        if not os.path.exists(arg) and is_branch(arg):
            return branch_or_pr(arg)
    if all(os.path.exists(a) for a in args):
        return {"kind": "paths", "paths": args}
    return {"kind": "unknown", "args": args}


def find_ticket(branch: str, title: str = "") -> str:
    match = TICKET_RE.search(branch) or TICKET_RE.search(title)
    return match.group(0) if match else ""


def added_lines(diff: str) -> dict[str, set[int]]:
    """New-file line numbers of every added line, per file."""
    added: dict[str, set[int]] = {}
    current, lineno = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[4:].split("\t")[0]
            current = None if path == "/dev/null" else path.removeprefix("b/")
        elif match := HUNK_RE.match(line):
            lineno = int(match.group(1))
        elif current is None or line.startswith(("--- ", "\\")):
            continue
        elif line.startswith("+"):
            added.setdefault(current, set()).add(lineno)
            lineno += 1
        elif not line.startswith("-"):
            lineno += 1
    return added


def on_changed_lines(findings: list[dict], diff: str) -> list[dict]:
    """Keep findings on added lines; a finding with no line is about the whole change, so it stays."""
    added = added_lines(diff)
    return [f for f in findings if f.get("line") is None or int(f["line"]) in added.get(f["file"], set())]


def verdict(rows: list[dict]) -> str:
    return "Changes needed" if any(str(r.get("severity", "")).lower() == "high" for r in rows) else "Ready to merge"


def link(path: str, line: int | str, root: str) -> str:
    return f"[{path}:{line}](zed://file/{root.strip('/')}/{path}:{line})"


def read(path: str | None) -> str:
    if path is None:
        return sys.stdin.read()
    with open(path) as f:
        return f.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("target")
    p.add_argument("args", nargs="*")
    p = sub.add_parser("ticket")
    p.add_argument("branch")
    p.add_argument("title", nargs="?", default="")
    p = sub.add_parser("changed-lines")
    p.add_argument("--findings", required=True)
    p.add_argument("--diff")
    p.add_argument("--base")
    p.add_argument("--head", default="HEAD")
    p = sub.add_parser("verdict")
    p.add_argument("--rows")
    p = sub.add_parser("link")
    p.add_argument("path")
    p.add_argument("line")
    p.add_argument("--root")
    args = parser.parse_args(argv)

    if args.cmd == "target":
        result = classify(args.args)
        print(json.dumps(result))
        return 1 if result["kind"] == "unknown" else 0
    if args.cmd == "ticket":
        print(find_ticket(args.branch, args.title))
    elif args.cmd == "changed-lines":
        if args.base:
            code, diff = run(["git", "diff", f"{args.base}...{args.head}"])
            if code != 0:
                print(f"Error: git diff {args.base}...{args.head} failed.", file=sys.stderr)
                return 1
        else:
            diff = read(args.diff)
        print(json.dumps(on_changed_lines(json.loads(read(args.findings)), diff)))
    elif args.cmd == "verdict":
        print(verdict(json.loads(read(args.rows))))
    else:
        root = args.root or run(["git", "rev-parse", "--show-toplevel"])[1]
        print(link(args.path, args.line, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
