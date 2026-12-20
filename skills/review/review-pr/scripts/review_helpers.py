#!/usr/bin/env python3
"""Deterministic helpers for the review-pr skill. Every subcommand prints one line or JSON.

Usage:
  review_helpers.py target [ARG...]         # JSON: {"kind": current|branch|pr|local|paths, ...}
                                            # pr: number, repo, url, source_comment (or null)
                                            # unknown argument: {"kind": "unknown"}, exit 1
  review_helpers.py issue <repo> <branch> [--body-file F]
                                            # JSON: {"repo", "number"} of the linked GitHub issue,
                                            # {} when none. Order: an issue the PR body closes, any
                                            # issue it references, then #N or a leading N- in the branch
  review_helpers.py changed-lines --findings F [--diff D | --base B [--head H]]
                                            # JSON: the findings ({"file", "line"}) that sit on
                                            # added lines of the diff (stdin when no --diff/--base),
                                            # plus those marked "caused_by_change": true
  review_helpers.py verdict [--rows F]      # Not fixed rows JSON ({"severity"}), stdin by default:
                                            # "Changes needed" if any is High, else "Ready to merge"
  review_helpers.py link <path> <line> [--root R]
                                            # [path:line](zed://file/<abs repo root>/<path>:<line>)
  review_helpers.py pr-owner <number> [--repo R]
                                            # JSON: repo, mine, author, author_association, head,
                                            # branch, base, cross_repo, state
  review_helpers.py upsert-comment <repo> <number> --body-file F
                                            # edits the viewer's review-pr comment, else adds one;
                                            # prints its URL
  review_helpers.py ledger show <repo> <number>
                                            # JSON: the PR's past findings, {} when none
  review_helpers.py ledger record <repo> <number> --head SHA --findings F
                                            # merges findings ({"file", "line", "type", "summary",
                                            # "severity", "status"}) into the ledger; prints its path
  review_helpers.py risk-labels <repo> <number> <axis:level>...
                                            # one level per merge-risk axis: creates missing labels,
                                            # adds the levels, removes the axes' old levels;
                                            # prints the PR's labels
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, TypedDict, cast

# An issue reference: `#N`, `owner/repo#N` or a full issue URL.
ISSUE_REF = (
    r"(?:https://github\.com/(?P<url_repo>[\w.-]+/[\w.-]+)/issues/(?P<url_number>\d+)"
    r"|(?<![\w/#])(?P<ref_repo>[\w.-]+/[\w.-]+)?#(?P<ref_number>\d+))\b"
)
CLOSING_RE = re.compile(rf"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+{ISSUE_REF}", re.IGNORECASE)
ISSUE_RE = re.compile(ISSUE_REF)
BRANCH_ISSUE_RE = re.compile(r"#(\d+)|^(\d+)-")
PR_URL_RE = re.compile(
    r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<number>\d+)"
    r"(?:/[a-z]*)?/?(?:#(?P<frag>issuecomment-\d+|discussion_r\d+|pullrequestreview-\d+))?$"
)
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def run(cmd: list[str], *, cwd: str | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, cwd=cwd)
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


def source_comment(owner: str, repo: str, number: str, frag: str) -> dict[str, Any] | None:
    """Fetch the comment behind a PR comment URL, or None if the fetch fails or it is on another PR."""
    code, out = run(["gh", "api", comment_endpoint(owner, repo, number, frag)])
    if code != 0:
        return None
    data = json.loads(out)
    expected = f"github.com/{owner}/{repo}/pull/{number}#".lower()
    if expected not in (data.get("html_url") or "").lower():
        return None
    return {"author": (data.get("user") or {}).get("login"), "body": data.get("body") or "", "url": data["html_url"]}


def pr_for_branch(branch: str | None) -> dict[str, Any] | None:
    cmd = ["gh", "pr", "view", *([branch] if branch else []), "--json", "number,state,url"]
    code, out = run(cmd)
    if code != 0:
        return None
    data = json.loads(out)
    return data if data.get("state") == "OPEN" else None


def pr_target(
    number: int, repo: str | None = None, url: str | None = None, comment: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"kind": "pr", "number": number, "repo": repo, "url": url, "source_comment": comment}


def branch_or_pr(branch: str | None) -> dict[str, Any]:
    pr = pr_for_branch(branch)
    if pr is not None:
        return pr_target(pr["number"], url=pr["url"])
    return {"kind": "current" if branch is None else "branch", "branch": branch}


def is_branch(name: str) -> bool:
    return any(
        run(["git", "rev-parse", "--verify", "--quiet", ref])[0] == 0
        for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}")
    )


def classify_one(arg: str) -> dict[str, Any] | None:
    if arg == "local":
        return {"kind": "local"}
    if arg.isdigit():
        return pr_target(int(arg))
    if match := PR_URL_RE.match(arg):
        owner, repo, number, frag = match["owner"], match["repo"], match["number"], match["frag"]
        comment = source_comment(owner, repo, number, frag) if frag else None
        return pr_target(int(number), f"{owner}/{repo}", f"https://github.com/{owner}/{repo}/pull/{number}", comment)
    if not Path(arg).exists() and is_branch(arg):
        return branch_or_pr(arg)
    return None


def classify(args: list[str]) -> dict[str, Any]:
    if not args:
        return branch_or_pr(None)
    if len(args) == 1 and (single := classify_one(args[0])) is not None:
        return single
    if all(Path(a).exists() for a in args):
        return {"kind": "paths", "paths": args}
    return {"kind": "unknown", "args": args}


def issue_from_match(match: re.Match[str], repo: str) -> dict[str, object]:
    issue_repo = match["url_repo"] or match["ref_repo"] or repo
    return {"repo": issue_repo, "number": int(match["url_number"] or match["ref_number"])}


def linked_issue(*, repo: str, branch: str, body: str = "") -> dict[str, object]:
    """Find the issue a PR builds: one its body closes, else one it references, else one its branch names."""
    if match := CLOSING_RE.search(body) or ISSUE_RE.search(body):
        return issue_from_match(match, repo)
    if match := BRANCH_ISSUE_RE.search(branch):
        return {"repo": repo, "number": int(match[1] or match[2])}
    return {}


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


def on_changed_lines(findings: list[dict[str, Any]], diff: str) -> list[dict[str, Any]]:
    """Keep findings on added lines, about the whole change (no line), or in code the change breaks."""
    added = added_lines(diff)
    return [
        f
        for f in findings
        if f.get("line") is None or f.get("caused_by_change") is True or int(f["line"]) in added.get(f["file"], set())
    ]


def verdict(rows: list[dict[str, Any]]) -> str:
    return "Changes needed" if any(str(r.get("severity", "")).lower() == "high" for r in rows) else "Ready to merge"


def link(path: str, line: int | str, root: str) -> str:
    return f"[{path}:{line}](zed://file/{root.strip('/')}/{path}:{line})"


COMMENT_MARKER = "<!-- review-pr -->"


class Login(TypedDict):
    login: str


class RepoName(TypedDict):
    nameWithOwner: str


class Label(TypedDict):
    name: str


class Repo(TypedDict):
    full_name: str


class Branch(TypedDict):
    ref: str
    sha: str
    repo: Repo | None


class PullRequest(TypedDict):
    user: Login
    author_association: str
    state: str
    merged: bool
    head: Branch
    base: Branch


class Comment(TypedDict):
    id: int
    user: Login
    body: str
    html_url: str


class Ledger(TypedDict):
    repo: str
    number: int
    reviews: list[str]
    findings: dict[str, dict[str, object]]


def gh_json(args: list[str]) -> object:
    code, out = run(["gh", *args])
    if code != 0:
        raise SystemExit(f"Error: gh {' '.join(args)} failed.")
    return json.loads(out)


def viewer() -> str:
    return cast("Login", gh_json(["api", "user"]))["login"]


def pr_owner(*, number: int, repo: str | None) -> dict[str, object]:
    # REST, not `gh pr view`: some cloud sessions get 403 from GraphQL.
    repo = repo or cast("RepoName", gh_json(["repo", "view", "--json", "nameWithOwner"]))["nameWithOwner"]
    pr = cast("PullRequest", gh_json(["api", f"repos/{repo}/pulls/{number}"]))
    head_repo = pr["head"]["repo"]
    author = pr["user"]["login"]
    return {
        "repo": repo,
        "mine": author.lower() == viewer().lower(),
        "author": author,
        "author_association": pr["author_association"],
        "head": pr["head"]["sha"],
        "branch": pr["head"]["ref"],
        "base": pr["base"]["ref"],
        # A deleted fork has no head repo; nobody can push to it either.
        "cross_repo": head_repo is None or head_repo["full_name"] != repo,
        "state": "merged" if pr["merged"] else pr["state"],
    }


def upsert_comment(*, repo: str, number: int, body: str) -> str:
    """One review-pr comment per PR: later runs edit it instead of piling up new ones."""
    body = body if COMMENT_MARKER in body else f"{body.rstrip()}\n\n{COMMENT_MARKER}\n"
    login = viewer()
    comments = cast("list[Comment]", gh_json(["api", "--paginate", f"repos/{repo}/issues/{number}/comments"]))
    ours = [c for c in comments if c["user"]["login"] == login and COMMENT_MARKER in c["body"]]
    endpoint = f"repos/{repo}/issues/comments/{ours[-1]['id']}" if ours else f"repos/{repo}/issues/{number}/comments"
    method = "PATCH" if ours else "POST"
    return cast("Comment", gh_json(["api", "-X", method, endpoint, "-f", f"body={body}"]))["html_url"]


RISK_LABELS = {
    "reach:devs": ("C2E0C6", "A failure reaches only developers: docs, dev tooling, CI, or a build nobody started"),
    "reach:users": ("B60205", "A failure reaches users, or a contract that other services or clients read"),
    "door:two-way": ("C2E0C6", "Reverting the PR undoes every effect"),
    "door:one-way": ("5319E7", "Something survives a revert. The review names it."),
    "complexity:skim": ("C5DEF5", "Mechanical, generated or small. Reviewers can skim."),
    "complexity:read": ("1D76DB", "One or two concepts. Read it line by line."),
    "complexity:deep": ("0B3D91", "Auth, storage, state, async or many concepts. Trace callers."),
    "damage:low": ("FEF2C0", "Cosmetic or dev only. A revert fixes it in minutes."),
    "damage:medium": ("F9A825", "One feature down. Rollback and revert within the hour."),
    "damage:high": ("B60205", "Sign-in, crash, data or secret. Repair takes hours to days."),
    "evidence:verified": ("0E8A16", "Every claim has evidence that runs the real code"),
    "evidence:unverified": ("E4E669", "At least one claim rests on reading alone"),
}
RISK_AXES = ("reach", "door", "complexity", "damage", "evidence")


def risk_levels(labels: list[str]) -> dict[str, str]:
    """Map each axis to its one level; raise on an unknown label, a doubled axis or a missing axis."""
    levels: dict[str, str] = {}
    for label in labels:
        if label not in RISK_LABELS:
            raise SystemExit(f"Error: unknown risk label {label}. Known: {', '.join(RISK_LABELS)}")
        axis = label.partition(":")[0]
        if axis in levels:
            raise SystemExit(f"Error: two levels for {axis}: {levels[axis]} and {label}")
        levels[axis] = label
    if missing := [axis for axis in RISK_AXES if axis not in levels]:
        raise SystemExit(f"Error: no level for {', '.join(missing)}")
    return levels


def set_risk_labels(*, repo: str, number: int, labels: list[str]) -> list[str]:
    levels = risk_levels(labels)
    for label in labels:
        color, description = RISK_LABELS[label]
        fields = ["-f", f"color={color}", "-f", f"description={description}"]
        code, out = run(["gh", "api", "-X", "POST", f"repos/{repo}/labels", "-f", f"name={label}", *fields])
        if code != 0 and "already_exists" not in out:
            raise SystemExit(f"Error: could not create label {label}: {out}")
        if code != 0:
            # Keep an existing label's colour and text in step with this table.
            gh_json(["api", "-X", "PATCH", f"repos/{repo}/labels/{label}", *fields])
    # POST adds labels; PUT would replace them all and drop labels other tools set.
    # Adding before removing leaves the old levels in place when the add fails.
    adds = [arg for label in labels for arg in ("-f", f"labels[]={label}")]
    applied = cast("list[Label]", gh_json(["api", "-X", "POST", f"repos/{repo}/issues/{number}/labels", *adds]))
    kept = []
    for name in (label["name"] for label in applied):
        axis = name.partition(":")[0]
        if axis in levels and name != levels[axis]:
            gh_json(["api", "-X", "DELETE", f"repos/{repo}/issues/{number}/labels/{name}"])
        else:
            kept.append(name)
    return kept


def ledger_path(*, repo: str, number: int) -> Path:
    base = os.environ.get("XDG_DATA_HOME") or Path("~/.local/share").expanduser()
    return Path(base, "review-pr", repo, f"pr-{number}.json")


def finding_key(finding: dict[str, object]) -> str:
    return "|".join(str(finding.get(k, "")).strip().lower() for k in ("file", "type", "summary"))


def load_ledger(*, repo: str, number: int) -> Ledger | None:
    path = ledger_path(repo=repo, number=number)
    if not path.exists():
        return None
    return cast("Ledger", json.loads(path.read_text()))


def record_ledger(*, repo: str, number: int, head: str, findings: list[dict[str, object]]) -> str:
    ledger = load_ledger(repo=repo, number=number) or Ledger(repo=repo, number=number, reviews=[], findings={})
    if head not in ledger["reviews"]:
        ledger["reviews"].append(head)
    for finding in findings:
        key = finding_key(finding)
        first_seen = ledger["findings"].get(key, {}).get("first_seen", head)
        ledger["findings"][key] = {**finding, "first_seen": first_seen, "last_seen": head}
    path = ledger_path(repo=repo, number=number)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A crash mid-write must not leave invalid JSON that breaks every later review of this PR.
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(json.dumps(ledger, indent=2))
    tmp.replace(path)
    return str(path)


def read(path: str | None) -> str:
    if path is None:
        return cast("str", sys.stdin.read())
    return Path(path).read_text()


def cmd_target(args: argparse.Namespace) -> int:
    result = classify(args.args)
    print(json.dumps(result))
    return 1 if result["kind"] == "unknown" else 0


def cmd_issue(args: argparse.Namespace) -> int:
    body = read(args.body_file) if args.body_file else ""
    print(json.dumps(linked_issue(repo=args.repo, branch=args.branch, body=body)))
    return 0


def cmd_changed_lines(args: argparse.Namespace) -> int:
    if args.base:
        code, diff = run(["git", "diff", f"{args.base}...{args.head}"])
        if code != 0:
            print(f"Error: git diff {args.base}...{args.head} failed.", file=sys.stderr)
            return 1
    else:
        diff = read(args.diff)
    print(json.dumps(on_changed_lines(json.loads(read(args.findings)), diff)))
    return 0


def cmd_verdict(args: argparse.Namespace) -> int:
    print(verdict(json.loads(read(args.rows))))
    return 0


def cmd_link(args: argparse.Namespace) -> int:
    root = args.root or run(["git", "rev-parse", "--show-toplevel"])[1]
    print(link(args.path, args.line, root))
    return 0


def cmd_pr_owner(args: argparse.Namespace) -> int:
    print(json.dumps(pr_owner(number=args.number, repo=args.repo)))
    return 0


def cmd_upsert_comment(args: argparse.Namespace) -> int:
    print(upsert_comment(repo=args.repo, number=args.number, body=read(args.body_file)))
    return 0


def cmd_risk_labels(args: argparse.Namespace) -> int:
    print("\n".join(set_risk_labels(repo=args.repo, number=args.number, labels=args.labels)))
    return 0


def cmd_ledger_show(args: argparse.Namespace) -> int:
    print(json.dumps(load_ledger(repo=args.repo, number=args.number) or {}))
    return 0


def cmd_ledger_record(args: argparse.Namespace) -> int:
    print(record_ledger(repo=args.repo, number=args.number, head=args.head, findings=json.loads(read(args.findings))))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("target")
    p.add_argument("args", nargs="*")
    p.set_defaults(func=cmd_target)
    p = sub.add_parser("issue")
    p.add_argument("repo")
    p.add_argument("branch")
    p.add_argument("--body-file")
    p.set_defaults(func=cmd_issue)
    p = sub.add_parser("changed-lines")
    p.add_argument("--findings", required=True)
    p.add_argument("--diff")
    p.add_argument("--base")
    p.add_argument("--head", default="HEAD")
    p.set_defaults(func=cmd_changed_lines)
    p = sub.add_parser("verdict")
    p.add_argument("--rows")
    p.set_defaults(func=cmd_verdict)
    p = sub.add_parser("link")
    p.add_argument("path")
    p.add_argument("line")
    p.add_argument("--root")
    p.set_defaults(func=cmd_link)
    p = sub.add_parser("pr-owner")
    p.add_argument("number", type=int)
    p.add_argument("--repo")
    p.set_defaults(func=cmd_pr_owner)
    p = sub.add_parser("upsert-comment")
    p.add_argument("repo")
    p.add_argument("number", type=int)
    p.add_argument("--body-file", required=True)
    p.set_defaults(func=cmd_upsert_comment)
    p = sub.add_parser("risk-labels")
    p.add_argument("repo")
    p.add_argument("number", type=int)
    p.add_argument("labels", nargs="+")
    p.set_defaults(func=cmd_risk_labels)
    ledger = sub.add_parser("ledger").add_subparsers(dest="action", required=True)
    for action, func in (("show", cmd_ledger_show), ("record", cmd_ledger_record)):
        p = ledger.add_parser(action)
        p.add_argument("repo")
        p.add_argument("number", type=int)
        p.set_defaults(func=func)
    p.add_argument("--head", required=True)
    p.add_argument("--findings", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return cast("int", args.func(args))


if __name__ == "__main__":
    sys.exit(main())
