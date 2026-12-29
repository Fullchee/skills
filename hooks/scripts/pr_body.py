#!/usr/bin/env python3
"""Keep a PR's title and body in step with its pushes.

`pr_body.py <action>`:

  post-push      PostToolUse on Bash: after Claude pushes to the open PR it authored, block with a prompt to
                 compare the PR's title and body with the new commits.
  stamp PR SHA   Mark the PR body as current up to commit SHA, so the next post-push skips the commits before it.
                 PR is a number (in the current repo) or a PR URL.

The body ends with `<!-- body-sha: <sha> -->`, which `stamp` writes or replaces.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import cast

BODY_SHA = "<!-- body-sha: {} -->"
_BODY_SHA_RE = re.compile(r"<!-- body-sha: ([0-9a-f]+) -->")
_TRAILING_BODY_SHA_RE = re.compile(r"\s*<!-- body-sha: [0-9a-f]+ -->\s*\Z")

_SEP = r"(?:^|[;&|(\n])\s*"
# A push from a script never shows up in a Bash command, so the prompt's fix can't loop.
_PUSH_RE = re.compile(_SEP + r"git(?: -C \S+)? push(?![\w-])", re.MULTILINE)
_DIR_RE = re.compile(_SEP + r"(?:cd|git -C)\s+([^\s;&|)]+)", re.MULTILINE)
# Merges, tests and plans never make a title or body wrong.
_IGNORED_FILE_RE = re.compile(
    r"^\.plans/|(^|/)(__tests__|tests?)/|(^|/)test_[^/]*\.py$|_test\.py$|[-.](test|spec)\.[cm]?[jt]sx?$"
)
_PR_URL_RE = re.compile(r"github\.com/([^/]+/[^/]+)/pull/(\d+)")
# REST, not `gh repo view`: cloud sessions get 403 on GraphQL. gh fills {owner}/{repo} from the git remote.
_REPO_PATH = "repos/{owner}/{repo}"
_REPO_JQ = '"\\(.full_name) \\(.default_branch)"'


def main(argv: list[str]) -> None:
    action, *args = argv
    if action == "stamp":
        pr, sha = args
        repo, number = _parse_pr(pr)
        stamp(repo, number, sha)
        return
    hook = cast("dict[str, object]", json.load(sys.stdin))
    if output := post_push(hook):
        print(json.dumps(output))


def post_push(hook: dict[str, object]) -> dict[str, object] | None:
    command = str(cast("dict[str, object]", hook.get("tool_input") or {}).get("command", ""))
    push = _PUSH_RE.search(command)
    if push is None:
        return None
    cwd = pushed_dir(command[: push.end()], str(hook["cwd"]))
    branch = _git(cwd, "branch", "--show-current")
    head = _git(cwd, "rev-parse", "HEAD")
    # A rejected push leaves origin's copy of the branch behind HEAD.
    if not branch or not head or head != _git(cwd, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}"):
        return None
    repo_and_default = _gh(cwd, "api", _REPO_PATH, "--jq", _REPO_JQ)
    if repo_and_default is None:
        return None
    repo, default_branch = repo_and_default.split()
    pull = None if branch == default_branch else _my_open_pull(cwd, repo, branch)
    if pull is None:
        return None
    changes = _changes_command(cwd, str(pull.get("body") or ""), default_branch)
    if changes is None:
        return None
    return {"decision": "block", "reason": _prompt(repo, pull, cwd, changes, head)}


def pushed_dir(command: str, cwd: str) -> str:
    """Follow each `cd <dir>` and `git -C <dir>` before the push, so a push into another worktree checks that one."""
    folder = Path(cwd)
    for match in _DIR_RE.finditer(command):
        folder /= Path(re.sub(r"[\"']", "", match.group(1))).expanduser()
    return str(folder)


def stamp_body(body: str, sha: str) -> str:
    return f"{_TRAILING_BODY_SHA_RE.sub('', body).rstrip()}\n\n{BODY_SHA.format(sha)}\n"


def stamp(repo: str, number: int, sha: str) -> None:
    path = f"repos/{repo}/pulls/{number}"
    body = _gh(None, "api", path, "--jq", '.body // ""')
    if (
        body is None
        or _gh(None, "api", "-X", "PATCH", path, "--input", "-", stdin=json.dumps({"body": stamp_body(body, sha)}))
        is None
    ):
        sys.exit(f"pr-body stamp: could not update {repo}#{number}")


def _changes_command(cwd: str, body: str, default_branch: str) -> str | None:
    """Name the git command that shows what the body hasn't seen, or None when nothing it describes changed."""
    stamped = _BODY_SHA_RE.search(body)
    # An unstamped body, or one written before a rebase, needs the whole diff.
    if stamped is None or not _is_ancestor(cwd, stamped.group(1), "HEAD"):
        return f"git diff origin/{default_branch}...HEAD"
    sha = stamped.group(1)
    # --first-parent skips the commits a merge from the default branch brings in.
    # --no-renames keeps the old path of a source file moved into a test folder.
    files = _git(
        cwd, "log", "--first-parent", "--no-merges", "--no-renames", "--format=", "--name-only", f"{sha}..HEAD"
    )
    if not any(f and not _IGNORED_FILE_RE.search(f) for f in files.splitlines()):
        return None
    return f"git log --first-parent --no-merges --stat {sha}..HEAD"


def _prompt(repo: str, pull: dict[str, object], cwd: str, changes: str, head: str) -> str:
    rewrite = (
        "run /create-pr to rewrite them"
        if _has_create_pr_skill(cwd)
        else f"rewrite them with `gh api -X PATCH repos/{repo}/pulls/{pull['number']} -F body=@<file>`, "
        "keeping the stamp line"
    )
    return (
        f'You pushed to PR #{pull["number"]} ({pull["html_url"]}), titled "{pull["title"]}". '
        f"In `{cwd}`, compare its title and body with `{changes}`. "
        f"If the title or any Summary, Evidence or Review Instructions line no longer matches the diff, {rewrite}. "
        f"If they all match, run `{_stamp_command(str(pull['html_url']), head)}` so the next push skips these commits."
    )


def _stamp_command(pr_url: str, head: str) -> str:
    # The same interpreter hooks.json runs this script with, so the command works from any repo.
    script = shlex.quote(os.environ["CLAUDE_PLUGIN_ROOT"] + "/hooks/scripts/pr_body.py")
    return f"python3 {script} stamp {pr_url} {head}"


def _has_create_pr_skill(cwd: str) -> bool:
    return any(
        (folder / ".claude" / "skills" / "create-pr" / "SKILL.md").exists() for folder in (Path(cwd), Path.home())
    )


def _my_open_pull(cwd: str, repo: str, branch: str) -> dict[str, object] | None:
    owner = repo.split("/", maxsplit=1)[0]
    pulls = _gh(cwd, "api", "-X", "GET", f"repos/{repo}/pulls", "-f", "state=open", "-f", f"head={owner}:{branch}")
    me = _gh(cwd, "api", "user", "--jq", ".login")
    if not pulls or not me:
        return None
    # Only a PR's author rewrites its description.
    mine = (
        p
        for p in cast("list[dict[str, object]]", json.loads(pulls))
        if cast("dict[str, str]", p["user"])["login"] == me
    )
    return next(mine, None)


def _parse_pr(pr: str) -> tuple[str, int]:
    if match := _PR_URL_RE.search(pr):
        return str(match.group(1)), int(match.group(2))
    repo = _gh(None, "api", _REPO_PATH, "--jq", ".full_name")
    if repo is None:
        sys.exit(f"pr-body stamp: no GitHub repo here for PR {pr}; pass the PR URL instead")
    return repo, int(pr)


def _gh(cwd: str | None, *args: str, stdin: str | None = None) -> str | None:
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=False, cwd=cwd, input=stdin)
    return None if result.returncode else result.stdout.strip()


def _git(cwd: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def _is_ancestor(cwd: str, old: str, new: str) -> bool:
    return (
        subprocess.run(
            ["git", "-C", cwd, "merge-base", "--is-ancestor", old, new], capture_output=True, check=False
        ).returncode
        == 0
    )


if __name__ == "__main__":
    main(sys.argv[1:])
