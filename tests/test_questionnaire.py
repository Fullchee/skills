from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from pathlib import Path

questionnaire = load_script("skills/plan/questionnaire/scripts/questionnaire.py")

SAMPLE = """\
---
title: Sleep tracker: what to build first
to: Sam
from: Alex
presets: [not-sure, discuss]
terms:
  widget: A small view on the phone's home screen.
---

These questions settle the first release.

- About 5 minutes.

## Scope

### Which part ships first? {#first}

Why: The widget needs a new screen.
Image: img/shot.png | phone | The two parts
Type: one

- The widget — Takes a week. (guess)
- The chart — Takes a day. (source: docs/plan.md)

## Today

### What do you use today? {#today}

Type: text
"""

TOKEN_ROW = {
    "token": "tok",
    "repo": "Someone/app",
    "slug": "sleep",
    "recipient": "Sam",
    "done_at": None,
    "collected_at": "",
    "new_answers": 0,
}


class FakeSite:
    """Answers the wrangler commands from memory."""

    def __init__(self) -> None:
        self.row: dict[str, str | int | None] | None = None
        self.answers: list[dict[str, str]] = []
        self.uploads: dict[str, str] = {}
        self.sql: list[str] = []

    def wrangler(self, *args: str) -> str:
        if args[:3] == ("kv", "bulk", "put"):
            with open(args[3]) as file:  # noqa: PTH123 - mirrors wrangler, which gets a path string
                self.uploads = {entry["key"]: entry["value"] for entry in json.load(file)}
            return ""
        if args[0] == "kv":
            return "[]"
        sql = args[-1]
        self.sql.append(sql)
        results: list[object] = []
        if sql.startswith("SELECT q."):
            results = [self.row] if self.row else []
        elif sql.startswith("SELECT question_id"):
            results = [*self.answers]
        return json.dumps([{"results": results}])


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> FakeSite:
    fake = FakeSite()
    monkeypatch.setattr(questionnaire, "wrangler", fake.wrangler)
    return fake


@pytest.fixture
def page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for args in (["init", "--quiet"], ["remote", "add", "origin", "git@github.com:Someone/app.git"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "docs/questionnaires/sleep.md"
    (path.parent / "img").mkdir(parents=True)
    (path.parent / "img/shot.png").write_bytes(b"png")
    path.write_text(SAMPLE)
    return path


def answer(question_id: str, value: object, note: str = "") -> dict[str, str]:
    return {"question_id": question_id, "value": json.dumps(value), "note": note, "at": "2026-01-02T03:04:05.000Z"}


def test_publish_uploads_the_page_and_prints_its_secret_link(
    page: Path, site: FakeSite, capsys: pytest.CaptureFixture[str]
) -> None:
    assert page.exists()
    assert questionnaire.main(["publish", "sleep"]) == 0
    token = capsys.readouterr().out.strip().rpartition("/")[2]
    assert len(token) == 32
    data = json.loads(site.uploads[f"{token}/questionnaire.json"])
    assert (data["title"], data["to"], data["from"]) == ("Sleep tracker: what to build first", "Sam", "Alex")
    assert data["terms"] == {"widget": "A small view on the phone's home screen."}
    assert [preset["label"] for preset in data["presets"]] == ["Not sure", "Let's discuss"]
    first = data["sections"][0]["questions"][0]
    assert first["image"] == {"src": "img/shot.png", "size": "phone", "caption": "The two parts"}
    assert first["options"] == [
        {"label": "The widget", "impact": "Takes a week.", "source": None},
        {"label": "The chart", "impact": "Takes a day.", "source": "docs/plan.md"},
    ]
    assert f"{token}/img/shot.png" in site.uploads


def test_publishing_again_keeps_the_link(page: Path, site: FakeSite, capsys: pytest.CaptureFixture[str]) -> None:
    assert page.exists()
    site.row = TOKEN_ROW
    assert questionnaire.main(["publish", "sleep"]) == 0
    assert capsys.readouterr().out.strip().endswith("/q/tok")


def test_a_quote_in_the_title_stays_inside_its_sql_string(page: Path, site: FakeSite) -> None:
    page.write_text(SAMPLE.replace("Sleep tracker", "Sam's tracker'); DROP TABLE answers; --"))
    assert questionnaire.main(["publish", "sleep"]) == 0
    assert "'Sam''s tracker''); DROP TABLE answers; --" in site.sql[-1]


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("to: Sam\n", "", "needs `to:`"),
        ("[not-sure, discuss]", "[maybe]", 'unknown preset "maybe"'),
        ("{#first}", "", "end the heading with an id"),
        ("{#first}", "{#review}", "reserved"),
        ("{#today}", "{#first}", "already used"),
        ("ships first?", "ships first? Why?", "more than one question"),
        ("(guess)", "", "an option must look like"),
        ("- The widget — Takes a week. (guess)\n", "", "at least 2 options"),
        ("The widget —", "The chart —", "share a label"),
        ("Type: one", "Type: pick", 'unknown type "pick"'),
        ("Type: one", "Typo: one", "unknown line"),
        ("img/shot.png", "img/other.png", "does not exist"),
        ("img/shot.png", "../secret.png", "an image must be"),
    ],
)
def test_lint_reports(page: Path, capsys: pytest.CaptureFixture[str], old: str, new: str, problem: str) -> None:
    page.write_text(SAMPLE.replace(old, new, 1))
    assert questionnaire.main(["lint", "sleep"]) == 1
    assert problem in capsys.readouterr().err


def test_collect_writes_answers_under_their_questions_once(
    page: Path, site: FakeSite, capsys: pytest.CaptureFixture[str]
) -> None:
    site.row = TOKEN_ROW
    site.answers = [answer("first", "The chart", "Before March"), answer("today", "A notebook")]
    assert questionnaire.main(["collect", "sleep"]) == 0
    text = page.read_text()
    chart = "- The chart — Takes a day. (source: docs/plan.md)\n"
    assert f"{chart}Answer: The chart (2026-01-02)\nAnswer note: Before March (2026-01-02)\n\n## Today" in text
    assert text.endswith("Type: text\nAnswer: A notebook (2026-01-02)\n")
    assert "collected_at = '2026-01-02T03:04:05.000Z'" in site.sql[-1]
    capsys.readouterr()

    assert questionnaire.main(["collect", "sleep"]) == 0
    assert page.read_text() == text
    assert "No new answers." in capsys.readouterr().out
    assert questionnaire.main(["lint", "sleep"]) == 0


def test_a_cleared_answer_leaves_the_markdown(page: Path, site: FakeSite) -> None:
    site.row = TOKEN_ROW
    site.answers = [answer("today", "A notebook")]
    questionnaire.main(["collect", "sleep"])
    site.answers = [answer("today", None)]
    questionnaire.main(["collect", "sleep"])
    assert page.read_text() == SAMPLE


def test_an_answer_cannot_add_markdown_lines(page: Path, site: FakeSite) -> None:
    site.row = TOKEN_ROW
    site.answers = [answer("today", "Paper\n### Fake? {#fake}")]
    questionnaire.main(["collect", "sleep"])
    assert "Answer: Paper / ### Fake? {#fake} (2026-01-02)\n" in page.read_text()


def test_an_answer_with_half_a_surrogate_pair_keeps_the_markdown(page: Path, site: FakeSite) -> None:
    site.row = TOKEN_ROW
    site.answers = [answer("today", "pen\ud800cil")]
    questionnaire.main(["collect", "sleep"])
    assert "Answer: pencil (2026-01-02)\n" in page.read_text()


def test_an_answer_cannot_control_the_terminal_or_hide_the_page() -> None:
    assert questionnaire.on_one_line("\x1b[2Jred\tblue 👩‍💻 <!-- gone") == "[2Jred blue 👩‍💻 &lt;!-- gone"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, "No new answers."),
        ({"new_answers": 1}, "Someone/app sleep: Sam, 1 new answer"),
        ({"new_answers": 2, "done_at": "2026-01-02"}, "Someone/app sleep: Sam, 2 new answers, marked done"),
        ({"done_at": "2026-01-02", "collected_at": "2026-01-03"}, "No new answers."),
    ],
)
def test_check_reports_only_what_is_not_collected(
    site: FakeSite, capsys: pytest.CaptureFixture[str], changes: dict[str, str | int], expected: str
) -> None:
    site.row = TOKEN_ROW | changes
    assert questionnaire.main(["check"]) == 0
    assert capsys.readouterr().out.strip() == expected


def test_delete_refuses_to_lose_answers(page: Path, site: FakeSite, capsys: pytest.CaptureFixture[str]) -> None:
    assert page.exists()
    site.row = TOKEN_ROW | {"new_answers": 1}
    assert questionnaire.main(["delete", "sleep"]) == 1
    assert "Collect first" in capsys.readouterr().err
    assert not any(sql.startswith("DELETE") for sql in site.sql)


def test_wrangler_never_runs_in_the_home_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folders: list[Path] = []
    monkeypatch.setattr(questionnaire, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(questionnaire, "run", lambda _cmd, *, cwd: folders.append(cwd) or "")
    questionnaire.wrangler("d1", "list")
    assert folders == [tmp_path / "cache"]


def test_the_scheduled_copy_pins_bun_and_wrangler(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[list[str]] = []
    monkeypatch.setattr(questionnaire, "INSTALLED", tmp_path / "installed")
    monkeypatch.setattr(questionnaire, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(questionnaire.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(questionnaire, "run", lambda cmd, **_: commands.append(cmd) or "")
    # The real one would unload the developer's own daily job.
    monkeypatch.setattr(questionnaire.subprocess, "run", lambda *_, **__: None)
    (tmp_path / "Library/LaunchAgents").mkdir(parents=True)
    questionnaire.schedule()
    monkeypatch.setattr(questionnaire, "LOCK", tmp_path / "installed/site/bun.lock")
    monkeypatch.setattr(questionnaire, "PACKAGE", tmp_path / "installed/site/package.json")
    questionnaire.wrangler("d1", "list")
    versions = [part for part in commands[-1] if part.startswith(("bun@", "wrangler@"))]
    assert [version.count(".") for version in versions] == [2, 2], versions
