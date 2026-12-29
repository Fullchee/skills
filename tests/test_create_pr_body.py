from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pytest

from tests.script_loader import REPO, load_script

SCRIPT = "skills/ship/create-pr/scripts/pr_body.py"
pr_body = load_script(SCRIPT)
PrError = pr_body.PrError
Sections = pr_body.Sections
Io = pr_body.Io
GH_REPO = "octo/widgets"


@pytest.mark.parametrize(
    ("branch", "issue"),
    [
        ("123-pr-body-script", 123),
        ("45", 45),
        ("fix/#67-thing", 67),
        ("v2-fix", None),
        ("fix-123", None),
        ("", None),
    ],
)
def test_issue_from_branch(branch: str, issue: int | None) -> None:
    assert pr_body.issue_from_branch(branch) == issue


@pytest.mark.parametrize(
    ("body", "issue"), [("x\n\nCloses #12\n", 12), ("Fixes #3 and more", 3), ("See #4", None), ("", None)]
)
def test_issue_from_body(body: str, issue: int | None) -> None:
    assert pr_body.issue_from_body(body) == issue


def test_close_issue_adds_a_closes_line() -> None:
    assert pr_body.close_issue("## Summary\n\nx\n\n", 12) == "## Summary\n\nx\n\nCloses #12\n"


@pytest.mark.parametrize("body", ["resolves #12 already", "x\n"])
def test_close_issue_existing_line_or_no_issue_keeps_the_body(body: str) -> None:
    issue = 12 if "#12" in body else None
    assert pr_body.close_issue(body, issue) == body


def test_check_title_over_66_characters_raises_so_the_squash_subject_fits() -> None:
    with pytest.raises(PrError, match="shorten it to 66"):
        pr_body.check_title("x" * 67)


def test_parse_sections_missing_title_raises() -> None:
    with pytest.raises(PrError, match="title"):
        pr_body.parse_sections({"summary": "x"})


def test_parse_sections_non_string_body_raises() -> None:
    with pytest.raises(PrError, match='"body"'):
        pr_body.parse_sections({"title": "t", "body": 3})


BEFORE = "```mermaid\nflowchart LR\n  A --> B[Old]:::removed\n  classDef removed fill:#ffebe9\n```"
AFTER = "```mermaid\nflowchart LR\n  A --> B[New]:::added\n  classDef added fill:#dafbe1\n```"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(BEFORE, AFTER, id="both_marked"),
        pytest.param("", AFTER.replace(":::added", ""), id="new_flow_has_no_before"),
        pytest.param("```diff\n-a\n+b\n```", "", id="diff_block"),
        pytest.param(BEFORE.replace(":::removed", ""), AFTER, id="add_only_marks_no_before_box"),
        pytest.param(BEFORE, AFTER.replace(":::added", ""), id="remove_only_marks_no_after_box"),
        pytest.param(BEFORE.replace(":::removed", "\n  class B removed"), AFTER, id="class_statement"),
    ],
)
def test_parse_sections_accepts_marked_or_unpaired_sketches(before: str, after: str) -> None:
    pr_body.parse_sections({"title": "t", "sketchBefore": before, "sketchAfter": after})


@pytest.mark.parametrize(
    ("before", "after", "key"),
    [
        pytest.param(
            BEFORE.replace(":::removed", ""), AFTER.replace(":::added", ""), "sketchBefore", id="no_box_marked"
        ),
        pytest.param(BEFORE, AFTER.replace("classDef added fill:#dafbe1", ""), "sketchAfter", id="after_no_classdef"),
        pytest.param(
            BEFORE.replace("```mermaid", "~~~mermaid").replace(":::removed", ""),
            AFTER.replace(":::added", ""),
            "sketchBefore",
            id="tilde_fence_no_box_marked",
        ),
        pytest.param(
            BEFORE.replace(":::removed", ":::removedX"),
            AFTER.replace(":::added", ""),
            "sketchBefore",
            id="misspelt_class",
        ),
    ],
)
def test_parse_sections_mermaid_pair_without_marks_raises(before: str, after: str, key: str) -> None:
    with pytest.raises(PrError, match=key):
        pr_body.parse_sections({"title": "t", "sketchBefore": before, "sketchAfter": after})


def _sections(**texts: str) -> Sections:
    return Sections("t", {pr_body.PLACEHOLDERS[key]: text for key, text in texts.items()})


def test_fill_template_some_sections_given_fills_them_and_leaves_the_rest() -> None:
    template = "### Issue Title\n\n{AI SUMMARY}\n\n{AI MERGE RISK}\n\n{AI QUIZ}\n"
    assert pr_body.fill_template(template, "t", _sections(summary=" - a\n"), "risk") == (
        "### t\n\n- a\n\nrisk\n\n{AI QUIZ}\n"
    )


def test_fill_template_first_heading_that_is_a_section_stays() -> None:
    template = "## Summary\n\n{AI SUMMARY}\n"
    assert pr_body.fill_template(template, "t", _sections(summary="s"), "r") == "## Summary\n\ns\n"


def test_fill_template_strips_writer_comments_and_keeps_comments_in_the_prose() -> None:
    template = "# Title\n\n<!--\nWrite bullets.\n-->\n\n{AI SUMMARY}\n\n**Before**\n\n{AI SKETCH BEFORE}\n"
    sections = _sections(summary="<!-- kept -->", sketchBefore="flowchart LR")
    assert pr_body.fill_template(template, "t", sections, "risk") == (
        "# t\n\n<!-- kept -->\n\n**Before**\n\nflowchart LR\n"
    )


def test_fill_template_backreferences_and_placeholder_names_in_the_prose_stay_literal() -> None:
    template = "### Issue Title\n\n{AI SUMMARY}\n\n{AI EVIDENCE}\n"
    sections = _sections(summary="Keeps `{AI EVIDENCE}`", evidence=r"printf \1 \g<0> $&")
    assert pr_body.fill_template(template, r"costs \1 now", sections, "risk") == (
        "### costs \\1 now\n\nKeeps `{AI EVIDENCE}`\n\nprintf \\1 \\g<0> $&\n"
    )


def test_fill_template_empty_sketches_drop_their_labels() -> None:
    template = "### t\n\n**Before**\n\n{AI SKETCH BEFORE}\n\n**After**\n\n{AI SKETCH AFTER}\n\n## Merge Risk\n"
    assert pr_body.fill_template(template, "t", _sections(sketchBefore="", sketchAfter="x"), "r") == (
        "### t\n\n**After**\n\nx\n\n## Merge Risk\n"
    )
    assert pr_body.fill_template(template, "t", _sections(sketchBefore="", sketchAfter=""), "r") == (
        "### t\n\n## Merge Risk\n"
    )


def test_fill_template_body_given_replaces_the_template() -> None:
    sections = Sections("t", {}, "## What\n\nwritten whole\n\n")
    assert pr_body.fill_template("## What\n\n<!-- say what -->\n", "t", sections, "r") == "## What\n\nwritten whole\n"


def test_fill_template_no_placeholders_and_no_body_raises() -> None:
    with pytest.raises(PrError, match='"body"'):
        pr_body.fill_template("## What\n\n<!-- say what -->\n", "t", _sections(summary="s"), "r")


def test_default_template_has_every_placeholder() -> None:
    template = pr_body.DEFAULT_TEMPLATE.read_text()
    assert all(placeholder in template for placeholder in pr_body.PLACEHOLDERS.values())


@pytest.mark.parametrize("relative", [".github/pull_request_template.md", "docs/PULL_REQUEST_TEMPLATE.md"])
def test_find_template_reads_the_repo_template(tmp_path: Path, relative: str) -> None:
    (tmp_path / relative).parent.mkdir(parents=True)
    (tmp_path / relative).write_text("mine")
    assert pr_body.find_template(tmp_path) == "mine"


def test_find_template_no_repo_template_uses_the_default(tmp_path: Path) -> None:
    assert pr_body.find_template(tmp_path) == pr_body.DEFAULT_TEMPLATE.read_text()


SECTIONS_BODY = "## Summary\n\nold\n\n## Merge Risk\n\nold risk\n\n## Quiz\n\nq\n"
FENCED_BODY = "## Summary\n\n```md\n## Merge Risk\n\nexample\n```\n\n## Merge Risk\n\nreal\n"


@pytest.mark.parametrize(("heading", "text"), [("Merge Risk", "old risk"), ("Quiz", "q"), ("Evidence", None)])
def test_read_section(heading: str, text: str | None) -> None:
    assert pr_body.read_section(SECTIONS_BODY, heading) == text


def test_read_section_fenced_copy_first_reads_the_real_section() -> None:
    assert pr_body.read_section(FENCED_BODY, "Merge Risk") == "real"


def test_read_section_tilde_line_inside_a_backtick_fence_stays_fenced() -> None:
    body = "## Evidence\n\n```\n~~~\n## Merge Risk\n```\n\n## Merge Risk\n\nreal\n"
    assert pr_body.read_section(body, "Merge Risk") == "real"


def test_read_section_crlf_line_endings_finds_the_section() -> None:
    assert pr_body.read_section(SECTIONS_BODY.replace("\n", "\r\n"), "Merge Risk") == "old risk"


IMAGES_MD = "![before](/a/before.png) ![after](https://x/after.png) ![b](./b.png)"


def test_local_images_only_local_paths_once_each() -> None:
    assert pr_body.local_images(f"{IMAGES_MD} ![again](./b.png)") == ["/a/before.png", "./b.png"]


def test_size_images_escapes_quotes_in_the_alt_text() -> None:
    assert pr_body.size_images('![say "hi"](/a.png)', {"/a.png": "https://u/1"}) == (
        '<img src="https://u/1" width="320" alt="say &quot;hi&quot;">'
    )


def test_size_images_an_uploaded_path_becomes_a_320_px_image() -> None:
    assert pr_body.size_images(IMAGES_MD, {"/a/before.png": "https://u/1"}) == (
        '<img src="https://u/1" width="320" alt="before"> ![after](https://x/after.png) ![b](./b.png)'
    )


def test_run_command_success_returns_stdout() -> None:
    assert pr_body.run_command("echo", ["hi"]) == "hi"


def test_run_command_exit_1_raises_with_its_output() -> None:
    with pytest.raises(PrError, match="boom"):
        pr_body.run_command("sh", ["-c", "echo boom >&2; exit 1"])


def test_run_command_missing_command_raises() -> None:
    with pytest.raises(PrError, match="no-such-command-xyz"):
        pr_body.run_command("no-such-command-xyz", [])


Call = tuple[str, list[str]]
Reply = Callable[[Call], Optional[str]]


@dataclass
class FakeIo:
    replies: list[Reply]
    tmp_dir: Path
    calls: list[Call] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)

    def run(self, command: str, args: list[str]) -> str:
        self.calls.append((command, args))
        for reply in self.replies:
            stdout = reply((command, args))
            if stdout is not None:
                return stdout.strip()
        return ""

    @property
    def io(self) -> Io:
        return Io(self.run, self.logs.append, self.tmp_dir, GH_REPO)

    def body_file(self, method: str) -> str:
        args = next(args for command, args in self.calls if command == "gh" and method in args)
        file = next(arg for arg in args if arg.startswith("body=@"))
        return Path(file.removeprefix("body=@")).read_text()


def when(matches: Callable[[Call], bool], stdout: str) -> Reply:
    return lambda call: stdout if matches(call) else None


def fails(matches: Callable[[Call], bool], text: str) -> Reply:
    def reply(call: Call) -> str | None:
        if matches(call):
            raise PrError(text)
        return None

    return reply


def is_git(*sub: str) -> Callable[[Call], bool]:
    return lambda call: call[0] == "git" and call[1][: len(sub)] == list(sub)


def is_gh_api(method: str | None, path_part: str) -> Callable[[Call], bool]:
    def matches(call: Call) -> bool:
        command, args = call
        method_ok = "-X" not in args if method is None else method in args
        return command == "gh" and args[0] == "api" and method_ok and any(path_part in arg for arg in args)

    return matches


def is_gh_pr(call: Call) -> bool:
    return call[0] == "gh" and call[1][0] == "pr"


def branch_replies(root: Path, branch: str = "9-thing") -> list[Reply]:
    return [
        when(is_git("branch"), f"{branch}\n"),
        when(is_git("rev-list"), "2\n"),
        when(is_git("rev-parse", "--show-toplevel"), f"{root}\n"),
    ]


NO_PR = when(is_gh_api(None, "pulls?state=open"), "\n")
DEFAULT_BRANCH = when(is_gh_api(None, "--jq"), "trunk\n")
NEW_PR = when(
    is_gh_api("POST", "/pulls"),
    json.dumps({"number": 41, "url": "https://github.com/pr/41", "body": "", "base": "trunk"}),
)


def issue_reply(number: int, is_issue: str) -> Reply:
    return when(is_gh_api(None, f"/issues/{number}"), is_issue)


def sections_file(tmp_path: Path, **extra: object) -> Path:
    file = tmp_path / "sections.json"
    file.write_text(json.dumps({"title": "feat(x): add y", "summary": "- adds y"} | extra))
    return file


def test_open_pr_no_open_pr_creates_one_against_the_default_branch(tmp_path: Path) -> None:
    fake = FakeIo([*branch_replies(tmp_path), NO_PR, NEW_PR, issue_reply(9, "true"), DEFAULT_BRANCH], tmp_path)

    pull = pr_body.open_pr(fake.io, sections_file(tmp_path), None, draft=True)

    assert pull.number == 41
    assert ("git", ["push", "-u", "origin", "9-thing"]) in fake.calls
    assert ("git", ["fetch", "origin", "trunk"]) in fake.calls
    post = next(args for _, args in fake.calls if "POST" in args)
    assert {"title=feat(x): add y", "draft=true", "base=trunk"} <= set(post)
    body = fake.body_file("POST")
    assert body.startswith("# feat(x): add y\n")
    assert "- adds y" in body
    assert "{AI QUIZ}" in body
    assert body.endswith("\n\nCloses #9\n")


@pytest.mark.parametrize(
    ("reply", "log"),
    [
        pytest.param(fails(is_gh_api(None, "/issues/9"), "HTTP 404"), "No issue #9", id="missing"),
        pytest.param(when(is_gh_api(None, "/issues/9"), "false"), "is a PR, not an issue", id="a_pr"),
    ],
)
def test_open_pr_branch_number_that_is_no_issue_closes_nothing(tmp_path: Path, reply: Reply, log: str) -> None:
    fake = FakeIo([*branch_replies(tmp_path), NO_PR, NEW_PR, reply], tmp_path)

    pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False)

    assert "Closes" not in fake.body_file("POST")
    assert log in fake.logs[-1]


def test_open_pr_issue_flag_overrides_the_branch(tmp_path: Path) -> None:
    fake = FakeIo([*branch_replies(tmp_path), NO_PR, NEW_PR, issue_reply(30, "true")], tmp_path)

    pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False, issue=30)

    assert fake.body_file("POST").endswith("Closes #30\n")


def test_open_pr_rewrite_keeps_the_issue_the_old_body_closes(tmp_path: Path) -> None:
    existing = {"number": 7, "url": "u", "body": "## Summary\n\nold\n\nCloses #5\n", "base": "main"}
    fake = FakeIo(
        [
            *branch_replies(tmp_path, "tidy-up"),
            when(is_gh_api(None, "pulls?state=open"), json.dumps(existing)),
            issue_reply(5, "true"),
        ],
        tmp_path,
    )

    pr_body.open_pr(fake.io, sections_file(tmp_path), None, draft=False)

    assert fake.body_file("PATCH").endswith("Closes #5\n")


def test_open_pr_branch_with_no_issue_keeps_the_title(tmp_path: Path) -> None:
    fake = FakeIo([*branch_replies(tmp_path, "tidy-up"), NO_PR, NEW_PR, DEFAULT_BRANCH], tmp_path)

    pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False)

    post = next(args for _, args in fake.calls if "POST" in args)
    assert "title=feat(x): add y" in post


def test_open_pr_uses_the_repo_template(tmp_path: Path) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/PULL_REQUEST_TEMPLATE.md").write_text("## Why\n\n{AI SUMMARY}\n")
    fake = FakeIo([*branch_replies(tmp_path), NO_PR, NEW_PR], tmp_path)

    pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False)

    assert fake.body_file("POST") == "## Why\n\n- adds y\n"


def test_open_pr_open_pr_rewrites_it_against_its_base_and_keeps_the_merge_risk(tmp_path: Path) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/PULL_REQUEST_TEMPLATE.md").write_text("## Merge Risk\n\n{AI MERGE RISK}\n")
    existing = {
        "number": 7,
        "url": "https://github.com/pr/7",
        "body": "## Merge Risk\n\n- **Reach:** `devs`. Kept.\n\n## Evidence\n\nold\n",
        "base": "release",
    }
    fake = FakeIo(
        [*branch_replies(tmp_path), when(is_gh_api(None, "pulls?state=open"), json.dumps(existing))], tmp_path
    )

    pr_body.open_pr(fake.io, sections_file(tmp_path), None, draft=False)

    assert not any("POST" in args for _, args in fake.calls)
    assert ("git", ["fetch", "origin", "release"]) in fake.calls
    assert pr_body.read_section(fake.body_file("PATCH"), "Merge Risk") == "- **Reach:** `devs`. Kept."


def test_open_pr_bad_json_raises_a_pr_error_that_names_the_file(tmp_path: Path) -> None:
    file = tmp_path / "pr.json"
    file.write_text("{")

    with pytest.raises(PrError, match=r"Cannot read .*pr\.json"):
        pr_body.open_pr(FakeIo([], tmp_path).io, file, "main", draft=False)


def test_open_pr_no_commits_ahead_of_the_base_stops_before_the_push(tmp_path: Path) -> None:
    fake = FakeIo([when(is_git("branch"), "9-thing\n"), when(is_git("rev-list"), "0\n"), NO_PR], tmp_path)

    with pytest.raises(PrError, match="No changes to open a PR for"):
        pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False)
    assert not any(args[0] == "push" for _, args in fake.calls)


def test_open_pr_on_the_base_branch_raises(tmp_path: Path) -> None:
    fake = FakeIo([when(is_git("branch"), "main\n"), NO_PR], tmp_path)

    with pytest.raises(PrError, match="is the base main"):
        pr_body.open_pr(fake.io, sections_file(tmp_path), "main", draft=False)


def test_open_pr_detached_head_raises(tmp_path: Path) -> None:
    with pytest.raises(PrError, match="detached"):
        pr_body.open_pr(FakeIo([], tmp_path).io, sections_file(tmp_path), "main", draft=False)


def test_open_pr_local_images_uploads_them_through_a_pr_comment_and_sizes_them(tmp_path: Path) -> None:
    fake = FakeIo(
        [
            *branch_replies(tmp_path),
            NO_PR,
            NEW_PR,
            when(is_gh_pr, "https://github.com/pr/41#issuecomment-55\n"),
            when(is_gh_api(None, "issues/comments/55"), "![](https://u/shot)\n"),
        ],
        tmp_path,
    )

    pr_body.open_pr(fake.io, sections_file(tmp_path, evidence="![after](/abs/shot.png)"), "main", draft=False)

    comment = next(args for _, args in fake.calls if args[0] == "pr")
    assert comment[-2:] == ["--attach", "/abs/shot.png"]
    assert '<img src="https://u/shot" width="320" alt="after">' in fake.body_file("PATCH")


def test_open_pr_upload_returns_fewer_urls_keeps_the_rest_local(tmp_path: Path) -> None:
    fake = FakeIo(
        [
            *branch_replies(tmp_path),
            NO_PR,
            NEW_PR,
            when(is_gh_pr, "https://github.com/pr/41#issuecomment-55\n"),
            when(is_gh_api(None, "issues/comments/55"), "![](https://u/shot)\n"),
        ],
        tmp_path,
    )
    evidence = "![after](/abs/shot.png) ![extra](/abs/extra.png)"

    pr_body.open_pr(fake.io, sections_file(tmp_path, evidence=evidence), "main", draft=False)

    body = fake.body_file("PATCH")
    assert '<img src="https://u/shot" width="320" alt="after">' in body
    assert "![extra](/abs/extra.png)" in body
    assert "drag them into the PR: /abs/extra.png" in fake.logs[-1]


def test_open_pr_upload_fails_keeps_local_paths_and_logs_them(tmp_path: Path) -> None:
    fake = FakeIo([*branch_replies(tmp_path), NO_PR, NEW_PR, fails(is_gh_pr, "HTTP 403")], tmp_path)

    pr_body.open_pr(fake.io, sections_file(tmp_path, evidence="![after](/abs/shot.png)"), "main", draft=False)

    assert not any("PATCH" in args for _, args in fake.calls)
    assert "drag these into the PR: /abs/shot.png" in fake.logs[-1]


def test_script_prints_usage_without_arguments() -> None:
    done = subprocess.run([REPO / SCRIPT], capture_output=True, text=True, check=False)
    assert done.returncode == 2
    assert "sections" in done.stderr
