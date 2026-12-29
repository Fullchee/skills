#!/usr/bin/env python3
"""GitHub I/O for the address-review skill: find the target, fetch what to triage, reply, resolve.

Usage:
  threads.py target [URL]     # → JSON {owner, repo, number, kind, id, whole_pr}
  threads.py fetch [URL]      # → JSON {target, threads, pending_resolve, general_comments, review_body}
  threads.py reply OWNER/REPO NUMBER --body TEXT --to DATABASE_ID [--resolve THREAD_ID]
                              # thread reply → URL=<reply url>, plus STATUS=… with --resolve
  threads.py reply OWNER/REPO NUMBER --body TEXT --general --re URL [--re URL …]
                              # general reply answering the comments or review at each URL
                              # → URL=<reply url>
  threads.py resolve THREAD_ID
                              # → STATUS=resolved, or STATUS=forbidden (no write access; exit 0)

URL is https://github.com/OWNER/REPO/pull/N, optionally with #pullrequestreview-ID (kind
"review") or #discussion_rID (kind "comment"). No URL: this branch's PR. No fragment and no
URL are "whole PR" targets; only they get general_comments.

Every reply gets the "🤖 " prefix, so later runs skip it.

fetch keeps a review thread only if it is unresolved, belongs to the review/comment (if any),
has an actionable comment (not starting with "[no-bot]" or "🤖"), and its last comment is not
a "🤖" reply. Each thread: {threadId, comments: [{databaseId, author, path, line, body, diffHunk}]}.

pending_resolve lists the threadIds of any review's unresolved threads that end in a
`reply --resolve` reply: a run that stopped between replying and resolving.

General comments: "[no-bot]" and "🤖" ones are dropped, and so is each comment whose URL a
"🤖" comment names on a "re: URL" line: [{author, body, url}].
review_body is {body, url} for a review link whose body no "🤖" comment answers, else null.

Exit codes: 0 ok, 1 gh failed, 2 bad target (message on stderr).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from typing import Any

BOT = "🤖"
NO_BOT = "[no-bot]"
DELETED = "(deleted user)"
# Hidden in a thread reply that will resolve its thread; GitHub keeps HTML comments in the body.
RESOLVE_MARK = "<!-- address-review: resolve -->"
ANSWERS_RE = re.compile(r"^re: (\S+)$", re.MULTILINE)

URL_RE = re.compile(
    r"^https://github\.com/(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+)/pull/(?P<number>\d+)"
    r"(?:[/?][^#]*)?"
    r"(?:#(?:pullrequestreview-(?P<review>\d+)|discussion_r(?P<comment>\d+)))?$"
)

THREADS_QUERY = """
query($owner:String!, $repo:String!, $number:Int!, $cursor:String) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$number) {
      reviewThreads(first:100, after:$cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          isResolved
          comments(first:100) {
            nodes { databaseId body author { login } path line diffHunk }
          }
        }
      }
    }
  }
}"""

RESOLVE_MUTATION = """
mutation($threadId:ID!) {
  resolveReviewThread(input:{threadId:$threadId}) { thread { isResolved } }
}"""


class GhError(Exception):
    """A gh call exited non-zero; the message holds its stdout and stderr."""


class TargetError(Exception):
    """The argument is not a PR, review or comment link, or there is no PR."""


def run(args: list[str]) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise GhError((proc.stdout + proc.stderr).strip())
    return proc.stdout


# --- pure functions ---------------------------------------------------------


def parse_url(url: str) -> dict[str, Any]:
    m = URL_RE.match(url.strip())
    if not m:
        raise TargetError(
            f"not a PR link: {url!r}. Need https://github.com/OWNER/REPO/pull/N, "
            "optionally with #pullrequestreview-ID or #discussion_rID."
        )
    if m["review"]:
        kind, ident = "review", int(m["review"])
    elif m["comment"]:
        kind, ident = "comment", int(m["comment"])
    else:
        kind, ident = "pr", None
    return {
        "owner": m["owner"],
        "repo": m["repo"],
        "number": int(m["number"]),
        "kind": kind,
        "id": ident,
        "whole_pr": kind == "pr",
    }


def actionable(body: str) -> bool:
    return not body.startswith((NO_BOT, BOT))


def filter_threads(nodes: list[dict[str, Any]], ids: list[int] | None) -> list[dict[str, Any]]:
    """Keep threads from any review when `ids` is None, else threads holding one of those ids."""
    keep = []
    for node in nodes:
        comments = node["comments"]["nodes"]
        if node["isResolved"] or not comments:
            continue
        if ids is not None and not any(c["databaseId"] in ids for c in comments):
            continue
        if not any(actionable(c["body"]) for c in comments):
            continue
        if comments[-1]["body"].startswith(BOT):
            continue
        keep.append(
            {
                "threadId": node["id"],
                "comments": [
                    {
                        "databaseId": c["databaseId"],
                        "author": (c.get("author") or {}).get("login") or DELETED,
                        "path": c["path"],
                        "line": c["line"],
                        "body": c["body"],
                        "diffHunk": c["diffHunk"],
                    }
                    for c in comments
                ],
            }
        )
    return keep


def pending_resolve(nodes: list[dict[str, Any]]) -> list[str]:
    return [
        node["id"]
        for node in nodes
        if not node["isResolved"]
        and (comments := node["comments"]["nodes"])
        and comments[-1]["body"].startswith(BOT)
        and RESOLVE_MARK in comments[-1]["body"]
    ]


def answered_urls(comments: list[dict[str, Any]]) -> set[str]:
    return {url for c in comments if c["body"].startswith(BOT) for url in ANSWERS_RE.findall(c["body"])}


def filter_general(comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    answered = answered_urls(comments)
    return [
        {
            "author": (c.get("author") or {}).get("login") or DELETED,
            "body": c["body"],
            "url": c["url"],
        }
        for c in comments
        if actionable(c["body"]) and c["url"] not in answered
    ]


def with_prefix(body: str) -> str:
    return body if body.startswith(BOT + " ") else f"{BOT} {body.removeprefix(BOT).lstrip()}"


def is_forbidden(text: str) -> bool:
    return "FORBIDDEN" in text


# --- gh I/O -----------------------------------------------------------------


def resolve_target(url: str | None) -> dict[str, Any]:
    if url:
        return parse_url(url)
    try:
        pr = json.loads(run(["pr", "view", "--json", "number,url"]))
    except GhError as e:
        raise TargetError(f"no PR found for this branch: {e}") from e
    # The PR's own URL names the base repo, which `gh repo view` gets wrong on forks.
    return parse_url(pr["url"])


def review_comment_ids(t: dict[str, Any]) -> list[int]:
    out = run(
        [
            "api",
            f"repos/{t['owner']}/{t['repo']}/pulls/{t['number']}/reviews/{t['id']}/comments",
            "--paginate",
            "--jq",
            ".[].id",
        ]
    )
    return [int(line) for line in out.split()]


def thread_nodes(t: dict[str, Any]) -> list[dict[str, Any]]:
    nodes, cursor = [], None
    while True:
        args = [
            "api", "graphql",
            "-f", f"query={THREADS_QUERY}",
            "-f", f"owner={t['owner']}",
            "-f", f"repo={t['repo']}",
            "-F", f"number={t['number']}",
        ]  # fmt: skip
        if cursor:
            args += ["-f", f"cursor={cursor}"]
        page = json.loads(run(args))["data"]["repository"]["pullRequest"]["reviewThreads"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        cursor = page["pageInfo"]["endCursor"]


def fetch(t: dict[str, Any]) -> dict[str, Any]:
    if t["kind"] == "review":
        ids = review_comment_ids(t)
    elif t["kind"] == "comment":
        ids = [t["id"]]
    else:
        ids = None
    nodes = thread_nodes(t)
    result = {
        "target": t,
        "threads": filter_threads(nodes, ids),
        "pending_resolve": pending_resolve(nodes),
        "general_comments": [],
        "review_body": None,
    }
    if t["kind"] == "comment":
        return result
    repo = f"{t['owner']}/{t['repo']}"
    general = json.loads(run(["pr", "view", str(t["number"]), "-R", repo, "--json", "comments"]))["comments"]
    if t["whole_pr"]:
        result["general_comments"] = filter_general(general)
    else:
        review = json.loads(run(["api", f"repos/{repo}/pulls/{t['number']}/reviews/{t['id']}"]))
        body = review["body"].strip()
        if body and actionable(body) and review["html_url"] not in answered_urls(general):
            result["review_body"] = {"body": body, "url": review["html_url"]}
    return result


def reply_general(repo: str, number: int, body: str, *, answers: list[str]) -> str:
    body = with_prefix(body) + "\n\n" + "\n".join(f"re: {url}" for url in answers)
    return run(["pr", "comment", str(number), "-R", repo, "--body", body]).strip()


def reply_thread(repo: str, number: int, body: str, *, to: int, marks_resolve: bool) -> str:
    body = with_prefix(body) + (f"\n\n{RESOLVE_MARK}" if marks_resolve else "")
    path = f"repos/{repo}/pulls/{number}/comments/{to}/replies"
    return run(["api", path, "-f", f"body={body}", "--jq", ".html_url"]).strip()


def resolve(thread_id: str) -> str:
    try:
        out = run(
            [
                "api",
                "graphql",
                "-f",
                f"query={RESOLVE_MUTATION}",
                "-f",
                f"threadId={thread_id}",
            ]
        )
    except GhError as e:
        if is_forbidden(str(e)):
            return "forbidden"
        raise
    return "forbidden" if is_forbidden(out) else "resolved"


# --- CLI --------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("target", "fetch"):
        sub.add_parser(name).add_argument("url", nargs="?")
    r = sub.add_parser("reply")
    r.add_argument("repo", help="OWNER/REPO")
    r.add_argument("number", type=int)
    r.add_argument("--body", required=True)
    to = r.add_mutually_exclusive_group(required=True)
    to.add_argument("--to", type=int, help="databaseId of the review comment to reply to")
    to.add_argument("--general", action="store_true", help="post a general PR comment")
    r.add_argument("--re", action="append", default=[], help="with --general: URL of a comment or review it answers")
    r.add_argument("--resolve", metavar="THREAD_ID", help="with --to: then resolve this thread")
    sub.add_parser("resolve").add_argument("thread_id")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "reply" and args.general and (not args.re or args.resolve):
        parser.error("--general needs --re and takes no --resolve")
    if args.cmd == "reply" and not args.general and args.re:
        parser.error("--re goes with --general")
    try:
        if args.cmd == "target":
            print(json.dumps(resolve_target(args.url)))
        elif args.cmd == "fetch":
            print(json.dumps(fetch(resolve_target(args.url)), ensure_ascii=False, indent=1))
        elif args.cmd == "reply" and args.general:
            print(f"URL={reply_general(args.repo, args.number, args.body, answers=args.re)}")
        elif args.cmd == "reply":
            marks_resolve = args.resolve is not None
            print(f"URL={reply_thread(args.repo, args.number, args.body, to=args.to, marks_resolve=marks_resolve)}")
            if marks_resolve:
                print(f"STATUS={resolve(args.resolve)}")
        else:
            print(f"STATUS={resolve(args.thread_id)}")
    except TargetError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except GhError as e:
        print(f"gh failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
