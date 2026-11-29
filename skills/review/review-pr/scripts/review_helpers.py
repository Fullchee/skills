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
  review_helpers.py pr-gate <number> [--repo R]
                                            # JSON: repo, author, viewer, mine, personal, draft, head,
                                            # branch, status (latest agent-review state on head or null)
  review_helpers.py upsert-comment <repo> <number> --body-file F
                                            # edits the viewer's review-pr comment, else adds one;
                                            # prints its URL
  review_helpers.py ledger show <repo> <number>
                                            # JSON: the PR's past findings, {} when none
  review_helpers.py ledger record <repo> <number> --head SHA --findings F
                                            # merges findings ({"file", "type", "summary", "status"})
                                            # into the ledger outside the repo
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any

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


STATUS_CONTEXT = "agent-review"
COMMENT_MARKER = "<!-- review-pr -->"


def gh_json(args: list[str]) -> Any:
    code, out = run(["gh", *args])
    if code != 0:
        raise SystemExit(f"Error: gh {' '.join(args)} failed.")
    return json.loads(out)


def pr_gate(number: int, repo: str | None) -> dict:
    """What the PR gate needs: whose PR it is, whose repo, its draft state and its head's agent-review status."""
    pr = gh_json(["pr", "view", str(number), *(["-R", repo] if repo else []), "--json", "author,isDraft,headRefOid,headRefName,url"])
    repo = repo or "/".join(pr["url"].split("/")[3:5])
    viewer = gh_json(["api", "user"])["login"]
    # GitHub lists a commit's statuses newest first.
    statuses = gh_json(["api", f"repos/{repo}/commits/{pr['headRefOid']}/statuses"])
    status = next((s["state"] for s in statuses if s["context"] == STATUS_CONTEXT), None)
    author = pr["author"]["login"]
    return {
        "repo": repo,
        "author": author,
        "viewer": viewer,
        "mine": author.lower() == viewer.lower(),
        "personal": repo.split("/")[0].lower() == viewer.lower(),
        "draft": pr["isDraft"],
        "head": pr["headRefOid"],
        "branch": pr["headRefName"],
        "status": status,
    }


def upsert_comment(repo: str, number: int, body: str) -> str:
    """One review-pr comment per PR: later runs edit it instead of piling up new ones."""
    body = body if COMMENT_MARKER in body else f"{body.rstrip()}\n\n{COMMENT_MARKER}\n"
    viewer = gh_json(["api", "user"])["login"]
    comments = gh_json(["api", "--paginate", f"repos/{repo}/issues/{number}/comments"])
    mine = [c for c in comments if c["user"]["login"] == viewer and COMMENT_MARKER in (c.get("body") or "")]
    endpoint = f"repos/{repo}/issues/comments/{mine[-1]['id']}" if mine else f"repos/{repo}/issues/{number}/comments"
    method = "PATCH" if mine else "POST"
    return gh_json(["api", "-X", method, endpoint, "-f", f"body={body}"])["html_url"]


def ledger_path(repo: str, number: int) -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "review-pr", repo, f"pr-{number}.json")


def finding_key(finding: dict) -> str:
    return "|".join(str(finding.get(k, "")).strip().lower() for k in ("file", "type", "summary"))


def load_ledger(repo: str, number: int) -> dict:
    path = ledger_path(repo, number)
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def record_ledger(repo: str, number: int, head: str, findings: list[dict]) -> dict:
    ledger = load_ledger(repo, number) or {"repo": repo, "number": number, "reviews": [], "findings": {}}
    ledger["reviews"].append(head)
    for finding in findings:
        key = finding_key(finding)
        first_seen = ledger["findings"].get(key, {}).get("first_seen", head)
        ledger["findings"][key] = {**finding, "first_seen": first_seen, "last_seen": head}
    path = ledger_path(repo, number)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(ledger, f, indent=2)
    return ledger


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
    p = sub.add_parser("pr-gate")
    p.add_argument("number", type=int)
    p.add_argument("--repo")
    p = sub.add_parser("upsert-comment")
    p.add_argument("repo")
    p.add_argument("number", type=int)
    p.add_argument("--body-file", required=True)
    p = sub.add_parser("ledger")
    p.add_argument("action", choices=["show", "record"])
    p.add_argument("repo")
    p.add_argument("number", type=int)
    p.add_argument("--head")
    p.add_argument("--findings")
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
    elif args.cmd == "pr-gate":
        print(json.dumps(pr_gate(args.number, args.repo)))
    elif args.cmd == "upsert-comment":
        print(upsert_comment(args.repo, args.number, read(args.body_file)))
    elif args.cmd == "ledger" and args.action == "show":
        print(json.dumps(load_ledger(args.repo, args.number)))
    elif args.cmd == "ledger":
        if not (args.head and args.findings):
            parser.error("ledger record needs --head and --findings")
        record_ledger(args.repo, args.number, args.head, json.loads(read(args.findings)))
    else:
        root = args.root or run(["git", "rev-parse", "--show-toplevel"])[1]
        print(link(args.path, args.line, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
