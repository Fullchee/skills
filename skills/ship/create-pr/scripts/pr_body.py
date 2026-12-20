#!/usr/bin/env python3
"""Open or rewrite this branch's PR from the prose an agent writes.

Usage:
  pr_body.py SECTIONS_JSON [--base BRANCH] [--draft] [--repo OWNER/NAME] [--issue N]

Push the branch, fill the repo's PR template and create the branch's PR, or rewrite the open one.
Upload local images in the body. Print the PR number and URL.

SECTIONS_JSON holds `title` and either `body` (the whole body, for a template with no `{AI …}` placeholders)
or any of `summary`, `sketchBefore`, `sketchAfter`, `evidence`, `review` and `quiz`. An empty sketch drops its
Before or After label. A pair of Mermaid sketches must mark the boxes that change with the `removed` and `added`
classes.

The template is the repo's `PULL_REQUEST_TEMPLATE.md` (in `.github/`, the root or `docs/`), else this skill's
`references/default-template.md`. The base is --base, else the open PR's base, else the default branch. The repo
is --repo, else `gh repo view`. The issue is --issue, else the branch name (`123-slug` or `#123`), else a
`Closes #N` line in the open PR's body. An issue that `gh api` finds gets a `Closes #N` line at the body's end.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

if TYPE_CHECKING:
    from collections.abc import Callable

# GitHub reads a PR template from these places, in this order.
TEMPLATE_PATHS = (
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    "pull_request_template.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md",
)
DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "references" / "default-template.md"

# A longer title wraps in GitHub's PR list and in the squash commit subject.
MAX_TITLE = 66

PENDING_RISK = "Pending review."

PLACEHOLDERS = {
    "summary": "{AI SUMMARY}",
    "sketchBefore": "{AI SKETCH BEFORE}",
    "sketchAfter": "{AI SKETCH AFTER}",
    "evidence": "{AI EVIDENCE}",
    "review": "{AI REVIEW INSTRUCTIONS}",
    "quiz": "{AI QUIZ}",
}

# Same-label sketches look alike at a glance, so each Mermaid pair must colour the boxes that change.
SKETCH_MARKS = {"sketchBefore": "removed", "sketchAfter": "added"}
MERMAID_FENCE = re.compile(r"^\s*(?:```|~~~)\s*mermaid\b", re.MULTILINE | re.IGNORECASE)

BRANCH_ISSUE = re.compile(r"^(\d+)(?:-|$)|#(\d+)")
# GitHub closes the issue on merge for any of these keywords.
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?) #(\d+)\b", re.IGNORECASE)
FENCE = re.compile(r"\s*(?:```|~~~)")
COMMENT = re.compile(r"<!--.*?-->\n*", re.DOTALL)
PLACEHOLDER = re.compile(r"\{AI [A-Z ]+\}")
# Only a first-line heading that names the title is the template's title line, not its first section.
TITLE_LINE = re.compile(r"\A(#+ )(?=.*[Tt]itle).*$", re.MULTILINE)
EMPTY_SKETCH_LABEL = re.compile(r"^\*\*(?:Before|After)\*\*\n+(?=\*\*After\*\*|## |\Z)", re.MULTILINE)
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
COMMENT_ID = re.compile(r"#issuecomment-(\d+)")


class PrError(Exception):
    """A failed command or bad input; main prints it and exits 1."""


@dataclass(frozen=True)
class Sections:
    title: str
    # Placeholder to prose. A missing key keeps its `{AI …}` placeholder, so a draft can leave sections empty.
    texts: dict[str, str]
    body: str | None = None


@dataclass(frozen=True)
class Pull:
    number: int
    url: str
    body: str | None
    base: str


@dataclass(frozen=True)
class Io:
    run: Callable[[str, list[str]], str]
    log: Callable[[str], None]
    tmp_dir: Path
    repo: str


def run_command(command: str, args: list[str]) -> str:
    try:
        done = subprocess.run([command, *args], capture_output=True, text=True, check=False)
    except OSError as error:
        raise PrError(f"{command} {' '.join(args)} failed: {error}") from error
    if done.returncode != 0:
        # gh prints GitHub's JSON error body on stdout and exits non-zero.
        raise PrError(f"{command} {' '.join(args)} failed: {done.stdout}\n{done.stderr}".strip())
    return done.stdout.strip()


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise PrError(f"Cannot read {path}: {error}") from error


def parse_sections(data: object) -> Sections:
    if not isinstance(data, dict) or not isinstance(title := data.get("title"), str) or not title:
        raise PrError('The sections need a non-empty "title"')
    body = data.get("body")
    if body is not None and not isinstance(body, str):
        raise PrError('"body" is not a string')
    texts: dict[str, str] = {}
    for key, placeholder in PLACEHOLDERS.items():
        match data.get(key):
            case None:
                pass
            case str(text):
                texts[placeholder] = text
            case _:
                raise PrError(f'"{key}" is not a string')
    _check_sketch_marks({key: texts.get(PLACEHOLDERS[key], "") for key in SKETCH_MARKS})
    return Sections(title, texts, body)


def _check_sketch_marks(sketches: dict[str, str]) -> None:
    # A new flow has no Before, so every box would be new and colour shows nothing.
    if not all(MERMAID_FENCE.search(sketch) for sketch in sketches.values()):
        return
    marked = False
    for key, mark in SKETCH_MARKS.items():
        sketch = sketches[key]
        if not re.search(rf":::{mark}\b|^\s*class\s+\S+\s+{mark}\b", sketch, re.MULTILINE):
            continue
        if not re.search(rf"^\s*classDef\s+{mark}\b", sketch, re.MULTILINE):
            raise PrError(f'"{key}" uses `{mark}` with no `classDef {mark}`: add the template\'s line')
        marked = True
    # An add-only change has nothing to mark in Before, and a remove-only change has nothing in After.
    if not marked:
        raise PrError('"sketchBefore" and "sketchAfter" mark no changed box: add `:::removed` or `:::added`')


def issue_from_branch(branch: str) -> int | None:
    # Only a leading number counts: `v2-fix` or `fix-123` hold a number that is not an issue.
    match = BRANCH_ISSUE.search(branch)
    return int(match[1] or match[2]) if match else None


def issue_from_body(body: str) -> int | None:
    match = CLOSES.search(body)
    return int(match[1]) if match else None


def check_title(title: str) -> str:
    if len(title) > MAX_TITLE:
        raise PrError(f"Title is {len(title)} characters; shorten it to {MAX_TITLE}: {title}")
    return title


def close_issue(body: str, issue: int | None) -> str:
    if issue is None or any(int(number) == issue for number in CLOSES.findall(body)):
        return body
    return f"{body.rstrip()}\n\nCloses #{issue}\n"


def find_template(root: Path) -> str:
    for relative in TEMPLATE_PATHS:
        if (root / relative).is_file():
            return (root / relative).read_text()
    return DEFAULT_TEMPLATE.read_text()


@dataclass(frozen=True)
class _Heading:
    title: str
    start: int
    end: int


def _headings(body: str) -> list[_Heading]:
    # A `## Merge Risk` line inside a code fence is example text in the sketch or evidence, not the section.
    found: list[_Heading] = []
    # A fence closes only on the marker that opened it, so a `~~~` line inside a ``` block is text.
    fence: str | None = None
    start = 0
    for line in body.split("\n"):
        end = min(start + len(line) + 1, len(body))
        text = line.rstrip()
        if FENCE.match(text):
            marker = text.lstrip()[:3]
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
        elif fence is None and text.startswith("## "):
            found.append(_Heading(text.removeprefix("## "), start, end))
        start = end
    return found


def read_section(body: str, heading: str) -> str | None:
    found = _headings(body)
    for index, candidate in enumerate(found):
        if candidate.title == heading:
            following = found[index + 1 :]
            return body[candidate.end : following[0].start if following else len(body)].strip()
    return None


def fill_template(template: str, title: str, sections: Sections, risk_text: str) -> str:
    if sections.body is not None:
        body = sections.body.strip() + "\n"
    elif PLACEHOLDER.search(template) is None:
        raise PrError('The PR template has no {AI …} placeholders: write the whole body, as it says, in "body"')
    else:
        texts = {"{AI MERGE RISK}": risk_text} | {key: text.strip() for key, text in sections.texts.items()}
        # The template's comments guide the writer, not the reader; strip them before the prose goes in.
        # One pass with function replacements, so a `\1` or a `{AI …}` name in the prose stays literal.
        body = COMMENT.sub("", template)
        body = PLACEHOLDER.sub(lambda match: texts.get(match[0], match[0]), body)
        body = EMPTY_SKETCH_LABEL.sub("", body)
    return TITLE_LINE.sub(lambda match: f"{match[1]}{title}", body, count=1)


def _image_paths(markdown: str) -> list[str]:
    return [match[2] for match in IMAGE.finditer(markdown)]


def local_images(markdown: str) -> list[str]:
    # One upload per file: GitHub names an upload by its file name.
    return list(dict.fromkeys(path for path in _image_paths(markdown) if not path.startswith(("http:", "https:"))))


def size_images(markdown: str, urls: dict[str, str]) -> str:
    # Markdown images fill the PR's width; 320 px keeps a phone screenshot readable beside the text.
    def sized(match: re.Match[str]) -> str:
        url = urls.get(match[2])
        return match[0] if url is None else f'<img src="{url}" width="320" alt="{html.escape(match[1])}">'

    return IMAGE.sub(sized, markdown)


def default_repo() -> str:
    return run_command("gh", ["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"])


def _find_pull(io: Io, branch: str) -> Pull | None:
    owner = io.repo.split("/", maxsplit=1)[0]
    path = f"repos/{io.repo}/pulls?state=open&head={quote(f'{owner}:{branch}', safe='')}"
    # gh's --jq prints nothing, not `null`, when there is no open PR.
    stdout = io.run("gh", ["api", path, "--jq", "[.[] | {number, url: .html_url, body, base: .base.ref}] | first"])
    return Pull(**json.loads(stdout)) if stdout else None


def _real_issue(io: Io, number: int | None) -> int | None:
    # A number in a branch name may not be an issue, and a PR number would close nothing.
    if number is None:
        return None
    try:
        found = io.run("gh", ["api", f"repos/{io.repo}/issues/{number}", "--jq", 'has("pull_request") | not'])
    except PrError as error:
        io.log(f"No issue #{number} in {io.repo}; the body closes no issue. {error}")
        return None
    if found != "true":
        io.log(f"#{number} in {io.repo} is a PR, not an issue; the body closes no issue.")
        return None
    return number


def _default_branch(io: Io) -> str:
    return io.run("gh", ["api", f"repos/{io.repo}", "--jq", ".default_branch"])


def _patch_body(io: Io, *, pull: int, body: str, title: str | None = None) -> None:
    file = io.tmp_dir / f"pr-{pull}-body.md"
    file.write_text(body)
    title_args = [] if title is None else ["-f", f"title={title}"]
    io.run("gh", ["api", "-X", "PATCH", f"repos/{io.repo}/pulls/{pull}", *title_args, "-F", f"body=@{file}"])


def _upload_by_comment(io: Io, pull: int, paths: list[str]) -> list[str]:
    # REST has no image upload; a PR comment with `--attach` uploads and rewrites each path.
    file = io.tmp_dir / f"pr-{pull}-images.md"
    file.write_text("\n".join(f"![]({path})" for path in paths))
    attach = [arg for path in paths for arg in ("--attach", path)]
    comment_url = io.run("gh", ["pr", "comment", str(pull), "-R", io.repo, "-F", str(file), *attach])
    match = COMMENT_ID.search(comment_url)
    if match is None:
        raise PrError(f"gh pr comment printed no comment URL: {comment_url}")
    return _image_paths(io.run("gh", ["api", f"repos/{io.repo}/issues/comments/{match[1]}", "--jq", ".body"]))


def _attach_images(io: Io, pull: int, body: str) -> None:
    paths = local_images(body)
    if not paths:
        return
    try:
        urls = _upload_by_comment(io, pull, paths)
    except PrError as error:
        io.log(f"Images not uploaded; drag these into the PR: {', '.join(paths)}. {error}")
        return
    # The upload prints one URL per image, in order; a missing URL leaves that image local.
    uploaded = dict(zip(paths, urls, strict=False))
    if missing := [path for path in paths if path not in uploaded]:
        io.log(f"No URL came back for these images; drag them into the PR: {', '.join(missing)}")
    _patch_body(io, pull=pull, body=size_images(body, uploaded))


def _create_pull(io: Io, *, fields: dict[str, str], body: str, draft: bool) -> Pull:
    file = io.tmp_dir / "pr-new-body.md"
    file.write_text(body)
    form = [arg for key, value in fields.items() for arg in ("-f", f"{key}={value}")]
    stdout = io.run(
        "gh",
        [
            "api",
            "-X",
            "POST",
            f"repos/{io.repo}/pulls",
            *form,
            "-F",
            f"draft={str(draft).lower()}",
            "-F",
            f"body=@{file}",
            "--jq",
            "{number, url: .html_url, body, base: .base.ref}",
        ],
    )
    return Pull(**json.loads(stdout))


def open_pr(io: Io, sections_file: Path, base: str | None, *, draft: bool, issue: int | None = None) -> Pull:
    sections = parse_sections(read_json(sections_file))
    branch = io.run("git", ["branch", "--show-current"])
    if not branch:
        raise PrError("HEAD is detached: check out a branch first")
    title = check_title(sections.title)

    existing = _find_pull(io, branch)
    base = base or (existing.base if existing is not None else _default_branch(io))
    if branch == base:
        raise PrError(f"The branch is the base {base}: create a branch first")

    io.run("git", ["fetch", "origin", base])
    if io.run("git", ["rev-list", "--count", "FETCH_HEAD..HEAD"]) == "0":
        raise PrError(f"No changes to open a PR for: {branch} has no commits ahead of {base}")
    io.run("git", ["push", "-u", "origin", branch])

    # A reviewer may own a Merge Risk section, so a rewrite keeps the text it wrote.
    old_body = existing.body if existing is not None and existing.body is not None else ""
    risk_text = read_section(old_body, "Merge Risk") or PENDING_RISK
    template = find_template(Path(io.run("git", ["rev-parse", "--show-toplevel"])))
    body = fill_template(template, title, sections, risk_text)
    body = close_issue(body, _real_issue(io, issue or issue_from_branch(branch) or issue_from_body(old_body)))

    if existing is None:
        pull = _create_pull(io, fields={"title": title, "head": branch, "base": base}, body=body, draft=draft)
    else:
        _patch_body(io, pull=existing.number, body=body, title=title)
        pull = Pull(existing.number, existing.url, body, existing.base)

    _attach_images(io, pull.number, body)
    return pull


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="pr_body.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("sections", type=Path)
    parser.add_argument("--base", help="base branch (default: the open PR's base, else the default branch)")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--repo", help="owner/name (default: gh repo view)")
    parser.add_argument("--issue", type=int, help="GitHub issue to close (default: from the branch or PR body)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="pr-") as tmp:
        try:
            io = Io(run_command, print, Path(tmp), args.repo or default_repo())
            pull = open_pr(io, args.sections, args.base, draft=args.draft, issue=args.issue)
        except PrError as error:
            sys.exit(str(error))
        print(pull.number, pull.url)


if __name__ == "__main__":
    main()
