#!/usr/bin/env python3
"""GitHub I/O for the address-review skill: find the target, fetch what to triage, reply, resolve.

Usage:
  threads.py target [URL]     # → JSON {owner, repo, number, kind, id, whole_pr}
  threads.py fetch [URL]      # → JSON {target, threads, general_comments, review_body}
  threads.py reply OWNER/REPO NUMBER --body TEXT (--to DATABASE_ID | --general)
                              # posts a reply; adds the "🤖 " prefix if missing → URL=<reply url>
  threads.py resolve THREAD_ID
                              # → STATUS=resolved, or STATUS=forbidden (no write access; exit 0)

URL is https://github.com/OWNER/REPO/pull/N, optionally with #pullrequestreview-ID (kind
"review") or #discussion_rID (kind "comment"). No URL: this branch's PR. No fragment and no
URL are "whole PR" targets; only they get general_comments.

fetch keeps a review thread only if it is unresolved, belongs to the review/comment (if any),
has an actionable comment (not starting with "[no-bot]" or "🤖"), and its last comment is not
a "🤖" reply. Each thread: {threadId, comments: [{databaseId, author, path, line, body, diffHunk}]}.

General comments: "[no-bot]" and "🤖" ones are dropped, and a "🤖" comment answers every
comment before it, so only comments after the last "🤖" one are kept: [{author, body, url}].
review_body is the review's top-level body for a review link, else null.

Exit codes: 0 ok, 1 gh failed, 2 bad target (message on stderr).
"""

import argparse
import json
import re
import subprocess
import sys

BOT = "🤖"
NO_BOT = "[no-bot]"
DELETED = "(deleted user)"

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


def parse_url(url: str) -> dict:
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


def filter_threads(nodes: list[dict], ids: list[int] | None) -> list[dict]:
    """ids None keeps threads from any review; a list keeps threads holding one of them."""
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


def filter_general(comments: list[dict]) -> list[dict]:
    last_bot = max(
        (i for i, c in enumerate(comments) if c["body"].startswith(BOT)), default=-1
    )
    return [
        {
            "author": (c.get("author") or {}).get("login") or DELETED,
            "body": c["body"],
            "url": c.get("url"),
        }
        for c in comments[last_bot + 1 :]
        if actionable(c["body"])
    ]


def with_prefix(body: str) -> str:
    return (
        body
        if body.startswith(BOT + " ")
        else f"{BOT} {body.removeprefix(BOT).lstrip()}"
    )


def is_forbidden(text: str) -> bool:
    return "FORBIDDEN" in text


# --- gh I/O -----------------------------------------------------------------


def resolve_target(url: str | None) -> dict:
    if url:
        return parse_url(url)
    try:
        pr = json.loads(run(["pr", "view", "--json", "number,url"]))
    except GhError as e:
        raise TargetError(f"no PR found for this branch: {e}") from e
    # The PR's own URL names the base repo, which `gh repo view` gets wrong on forks.
    return parse_url(pr["url"])


def review_comment_ids(t: dict) -> list[int]:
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


def thread_nodes(t: dict) -> list[dict]:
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
        page = json.loads(run(args))["data"]["repository"]["pullRequest"][
            "reviewThreads"
        ]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        cursor = page["pageInfo"]["endCursor"]


def fetch(t: dict) -> dict:
    if t["kind"] == "review":
        ids = review_comment_ids(t)
    elif t["kind"] == "comment":
        ids = [t["id"]]
    else:
        ids = None
    result = {
        "target": t,
        "threads": filter_threads(thread_nodes(t), ids),
        "general_comments": [],
        "review_body": None,
    }
    repo = f"{t['owner']}/{t['repo']}"
    if t["whole_pr"]:
        raw = json.loads(
            run(["pr", "view", str(t["number"]), "-R", repo, "--json", "comments"])
        )
        result["general_comments"] = filter_general(raw["comments"])
    if t["kind"] == "review":
        body = run(
            [
                "api",
                f"repos/{repo}/pulls/{t['number']}/reviews/{t['id']}",
                "--jq",
                ".body",
            ]
        )
        body = body.strip()
        result["review_body"] = body if body and actionable(body) else None
    return result


def reply(repo: str, number: int, body: str, to: int | None) -> str:
    body = with_prefix(body)
    if to is None:
        return run(["pr", "comment", str(number), "-R", repo, "--body", body]).strip()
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
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("target", "fetch"):
        sub.add_parser(name).add_argument("url", nargs="?")
    r = sub.add_parser("reply")
    r.add_argument("repo", help="OWNER/REPO")
    r.add_argument("number", type=int)
    r.add_argument("--body", required=True)
    to = r.add_mutually_exclusive_group(required=True)
    to.add_argument(
        "--to", type=int, help="databaseId of the review comment to reply to"
    )
    to.add_argument("--general", action="store_true", help="post a general PR comment")
    sub.add_parser("resolve").add_argument("thread_id")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "target":
            print(json.dumps(resolve_target(args.url)))
        elif args.cmd == "fetch":
            print(
                json.dumps(
                    fetch(resolve_target(args.url)), ensure_ascii=False, indent=1
                )
            )
        elif args.cmd == "reply":
            print(f"URL={reply(args.repo, args.number, args.body, args.to)}")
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
