import io
import os
import runpy
import sys
from pathlib import Path

import pytest

from tests.script_loader import REPO, load_script

SCRIPT = "skills/ship/sync-pr/scripts/pr_helpers.py"
prh = load_script(SCRIPT)
FIXTURES = Path(__file__).parent / "fixtures" / "sync-pr"
TITLE = "[DEV-1] feat(x): New title"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("DEV-123-add-thing", ("DEV-123", ".plans/DEV-123-add-thing.md")),
        ("fullchee/DEV-9 my  branch!", ("DEV-9", ".plans/DEV-9-fullchee-my-branch.md")),
        ("/feat//DEV-4_x.y/", ("DEV-4", ".plans/DEV-4-feat-_x.y.md")),
        ("DEV-5", ("DEV-5", ".plans/DEV-5.md")),
        ("no-ticket-here", None),
    ],
)
def test_plan_path(branch: str, expected: tuple[str, str] | None) -> None:
    assert prh.plan_path(branch) == expected


@pytest.mark.parametrize(
    ("title", "ticket", "problems"),
    [
        ("[DEV-4903] ci(update-changelog): Don't post changelog to Slack", None, []),
        ("[DEV-1] fix: Handle empty input", "DEV-1", []),
        ("[DEV-1] fix: Handle empty input", "", []),
        ("[DEV-1] fix: Handle empty input", "DEV-2", ["ticket is DEV-1, expected DEV-2"]),
        ("[DEV-1] feature(x): Add it", None, ["type 'feature' must be one of"]),
        ("DEV-1 fix: Add it.", None, ["must look like", "must not end with a period"]),
        ("[DEV-1] fix: " + "a" * 54, None, ["is 67 chars, must be under 67"]),
    ],
)
def test_title_problems(title: str, ticket: str | None, problems: list[str]) -> None:
    found = prh.title_problems(title, ticket)
    assert len(found) == len(problems)
    assert all(found[i].startswith(p) for i, p in enumerate(problems))


def test_extract_demo_stops_at_same_level_and_skips_fenced_hashes() -> None:
    demo = prh.extract_demo(fixture("old_body.md"))
    assert demo.startswith("## Playwright demo\n")
    assert "### Steps" in demo
    assert "# not a heading" in demo
    assert "## Checks" not in demo


def test_extract_demo_none() -> None:
    assert prh.extract_demo(fixture("new_dropped.md")) == ""


@pytest.mark.parametrize("new", ["new_dropped.md", "new_rewritten.md"])
def test_restore_demo_from_fixture(new: str) -> None:
    assert prh.restore_demo(fixture("old_body.md"), fixture(new), TITLE) == fixture("restored.md")


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        # No demo before: an added one is removed, otherwise only the title changes.
        ("## A\n", "# Old\n\n## A\n\n## Playwright\n\nx\n", f"# {TITLE}\n\n## A\n\n"),
        ("## A\n", "## A\n", f"# {TITLE}\n\n## A\n"),
        # A ticket heading from the PR template is replaced, not kept under the new title.
        ("## A\n", "### [DEV-1] Old\n\n## A\n", f"# {TITLE}\n\n## A\n"),
        # Demo is the first heading: appended at the end.
        ("## Playwright\n\nx", "## A\n\nnew", f"# {TITLE}\n\n## A\n\nnew\n\n## Playwright\n\nx\n"),
        # Preceding heading missing from the new body: appended at the end.
        ("## Gone\n\n## Playwright\nx\n", "## A\n", f"# {TITLE}\n\n## A\n\n## Playwright\nx\n"),
        # Preceding heading is the new body's last heading: appended at the end.
        ("## A\n\n## Playwright\nx\n", "## B\n\n## A\n\na\n", f"# {TITLE}\n\n## B\n\n## A\n\na\n\n## Playwright\nx\n"),
        # Rewritten demo at the top of the new body.
        ("## Playwright\nx\n", "## Playwright\ny\n## A\n", f"# {TITLE}\n\n## Playwright\nx\n\n## A\n"),
    ],
)
def test_restore_demo_cases(old: str, new: str, expected: str) -> None:
    assert prh.restore_demo(old, new, TITLE) == expected


def test_main_plan_path_uses_current_branch(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(prh, "run", lambda cmd: "me/DEV-7-x")
    assert prh.main(["plan-path"]) == 0
    assert capsys.readouterr().out == "TICKET=DEV-7\nPLAN=.plans/DEV-7-me-x.md\n"


def test_main_plan_path_without_ticket(capsys: pytest.CaptureFixture[str]) -> None:
    assert prh.main(["plan-path", "--branch", "main"]) == 1
    assert "no Jira ticket ID" in capsys.readouterr().err


@pytest.mark.parametrize(("title", "code"), [("[DEV-1] fix: Ok", 0), ("bad.", 1)])
def test_main_check_title(capsys: pytest.CaptureFixture[str], title: str, code: int) -> None:
    assert prh.main(["check-title", title, "--ticket", "DEV-1"]) == code
    assert bool(capsys.readouterr().out) == bool(code)


def test_main_extract_demo_reads_stdin(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(fixture("old_body.md")))
    assert prh.main(["extract-demo"]) == 0
    assert capsys.readouterr().out == prh.extract_demo(fixture("old_body.md"))


def test_main_restore_demo(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["restore-demo", "--old", str(FIXTURES / "old_body.md"), "--new", str(FIXTURES / "new_dropped.md")]
    assert prh.main([*args, "--title", TITLE]) == 0
    assert capsys.readouterr().out == fixture("restored.md")


def test_run_returns_stripped_stdout() -> None:
    assert prh.run(["echo", " hi "]) == "hi"


def test_script_entrypoint(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    script = REPO / SCRIPT
    assert os.access(script, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["pr_helpers.py", "check-title", "[DEV-1] fix: Ok"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
