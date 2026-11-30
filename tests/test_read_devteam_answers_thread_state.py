import io
import json
import runpy
import shutil
from typing import TYPE_CHECKING, cast

import pytest

from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from pathlib import Path

ts = load_script("skills/plan/read-devteam-answers/scripts/thread_state.py")
FIXTURE = REPO / "tests/fixtures/read-devteam-answers/state.json"
LINK = "https://acme.slack.com/archives/C0DEV/p1712345678123456"

# (slackcli commands run, queued JSON replies)
type Slack = tuple[list[list[str]], list[dict[str, object]]]


@pytest.fixture
def state() -> dict[str, object]:
    return cast("dict[str, object]", json.loads(FIXTURE.read_text()))


@pytest.fixture
def state_file(tmp_path: Path) -> Path:
    path = tmp_path / "C0DEV-1712345678.123456.json"
    shutil.copy(FIXTURE, path)
    return path


@pytest.fixture
def slack(monkeypatch: pytest.MonkeyPatch) -> Slack:
    """Replace run(): answer each slackcli call with the next queued JSON reply."""
    calls: list[list[str]] = []
    replies: list[dict[str, object]] = []

    def fake(cmd: list[str]) -> str:
        calls.append(cmd)
        return json.dumps(replies.pop(0))

    monkeypatch.setattr(ts, "run", fake)
    return calls, replies


def cli(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    *argv: str | Path,
    stdin: dict[str, object] | None = None,
) -> tuple[int, str, str]:
    if stdin is not None:
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(stdin)))
    code = cast("int", ts.main([str(a) for a in argv]))
    out = capsys.readouterr()
    return code, out.out, out.err


def draft_file(tmp_path: Path, draft_id: str, question: str) -> Path:
    path = tmp_path / f"C0DEV-draft-{draft_id}.json"
    ts.dump(path, ts.new_state(channel_id="C0DEV", question=question, links={}, draft_id=draft_id))
    return path


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        (LINK, ("C0DEV", "1712345678.123456")),
        (LINK + "?thread_ts=1712345000.000001&cid=C0DEV", ("C0DEV", "1712345000.000001")),
        ("https://acme.slack.com/archives/C0DEV?thread_ts=1.2", ("C0DEV", "1.2")),
    ],
)
def test_parse_permalink(link: str, expected: tuple[str, str]) -> None:
    assert ts.parse_permalink(link) == expected


@pytest.mark.parametrize(
    "link",
    ["https://acme.slack.com/team/U1", "https://acme.slack.com/archives/C0DEV/p123"],
)
def test_parse_bad_link_exits_2(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, link: str) -> None:
    code, _, err = cli(capsys, monkeypatch, "parse", link)
    assert code == ts.EXIT_BAD_LINK
    assert "error:" in err


def test_parse_prints_key_values(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    assert cli(capsys, monkeypatch, "parse", LINK)[:2] == (
        0,
        "CHANNEL_ID=C0DEV\nTHREAD_TS=1712345678.123456\n",
    )


@pytest.mark.parametrize(
    ("question", "line", "hit"),
    [
        ("Should exports use option B?", "*Should exports use option B?* context", True),
        ("Should exports use option B? More", "should exports use option b?", True),
        ("Something else", "Should exports use option B?", False),
        ("", "anything", False),
    ],
)
def test_question_matches(question: str, line: str, hit: bool) -> None:
    assert ts.question_matches(question, line) is hit


@pytest.mark.parametrize(
    ("ts_value", "text"),
    [("", "the question was sent"), ("1712345678.1", "2024-")],
)
def test_format_ts(ts_value: str, text: str) -> None:
    assert ts.format_ts(ts_value).startswith(text)


def test_create_draft_from_slackcli_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out, _ = cli(
        capsys,
        monkeypatch,
        "create",
        "--state-dir",
        tmp_path,
        "--question",
        "Q?",
        "--draft-json",
        "-",
        "--ticket",
        "DEV-1",
        "--prd",
        "https://wiki/1",
        stdin={"channel_id": "C0DEV", "draft_id": "Dr1"},
    )
    path = tmp_path / "C0DEV-draft-Dr1.json"
    assert code == 0
    assert out == f"STATE_FILE={path}\n"
    saved = ts.load(path)
    assert saved["links"] == {"tickets": ["DEV-1"], "epics": [], "prds": ["https://wiki/1"]}
    assert (saved["thread_ts"], saved["draft_id"]) == ("", "Dr1")
    assert next(iter(saved)) == "channel_id"


def test_create_from_permalink_then_exists_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    argv = ("create", "--state-dir", tmp_path, "--question", "Q?", "--permalink", LINK)
    assert cli(capsys, monkeypatch, *argv)[0] == 0
    assert ts.load(tmp_path / "C0DEV-1712345678.123456.json")["permalink"] == LINK
    code, _, err = cli(capsys, monkeypatch, *argv)
    assert code == 1
    assert "exists" in err


@pytest.mark.parametrize(
    "extra",
    [["--channel", "C0DEV", "--draft-id", "Dr2"], ["--channel", "C0DEV"]],
)
def test_create_with_flags(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, extra: list[str]
) -> None:
    code = cli(capsys, monkeypatch, "create", "--state-dir", tmp_path, "--question", "Q", *extra)[0]
    assert code == (0 if "--draft-id" in extra else 1)


def test_find_no_argument(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, state_file: Path
) -> None:
    assert cli(capsys, monkeypatch, "find", "--state-dir", tmp_path)[:2] == (0, f"STATE_FILE={state_file}\n")
    draft_file(tmp_path, "Dr1", "Other question")
    code, out, _ = cli(capsys, monkeypatch, "find", "--state-dir", tmp_path)
    assert code == ts.EXIT_SEVERAL
    assert [q["question"] for q in json.loads(out)] == ["Should exports use option B?", "Other question"]


@pytest.mark.parametrize("permalink", [[], [LINK]])
def test_find_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, permalink: list[str]
) -> None:
    code, out, _ = cli(capsys, monkeypatch, "find", "--state-dir", tmp_path / "missing", *permalink)
    assert code == ts.EXIT_NONE
    assert out.startswith("NO_STATE_FILE")


def test_find_exact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, state_file: Path
) -> None:
    assert cli(capsys, monkeypatch, "find", "--state-dir", tmp_path, LINK)[:2] == (0, f"STATE_FILE={state_file}\n")


def test_find_adopts_matching_draft(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    draft = draft_file(tmp_path, "Dr1", "Should exports use option B?")
    draft_file(tmp_path, "Dr2", "Unrelated")
    code, out, _ = cli(
        capsys, monkeypatch, "find", "--state-dir", tmp_path, LINK, "--first-line", "Should exports use option B?"
    )
    renamed = tmp_path / "C0DEV-1712345678.123456.json"
    assert (code, out) == (0, f"STATE_FILE={renamed}\n")
    assert not draft.exists()
    assert ts.load(renamed)["thread_ts"] == "1712345678.123456"
    assert ts.load(renamed)["permalink"] == LINK


@pytest.mark.parametrize(
    ("questions", "code"),
    [(["Unrelated"], ts.EXIT_NONE), (["Should B?", "should b? again"], ts.EXIT_SEVERAL)],
)
def test_find_draft_no_or_many_matches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, questions: list[str], code: int
) -> None:
    for i, question in enumerate(questions):
        draft_file(tmp_path, f"Dr{i}", question)
    assert cli(capsys, monkeypatch, "find", "--state-dir", tmp_path, LINK, "--first-line", "Should B?")[0] == code


@pytest.mark.parametrize(
    ("messages", "line"),
    [
        ([{"ts": "1", "text": "Should B?\nmore"}], "Should B?"),
        ([{"ts": "1"}], ""),
        ([{"ts": "1", "text": None}], ""),
        ([], ""),
    ],
)
def test_thread_first_line_fetches_parent(slack: Slack, messages: list[dict[str, str | None]], line: str) -> None:
    calls, replies = slack
    replies.append({"messages": messages})
    assert ts.thread_first_line("C0DEV", "1712345678.123456") == line
    assert "--limit=1" in calls[0]


def test_find_fetches_first_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, slack: Slack
) -> None:
    slack[1].append({"messages": [{"ts": "1", "text": "Should B?"}]})
    draft_file(tmp_path, "Dr1", "Should B?")
    assert cli(capsys, monkeypatch, "find", "--state-dir", tmp_path, LINK)[0] == 0


def test_read_pages_until_done(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, slack: Slack, state_file: Path
) -> None:
    calls, replies = slack
    replies.extend(
        [
            {
                "has_more": True,
                "next_oldest": "1712350001.0",
                "messages": [{"ts": "1712350001.0", "user": "U2", "text": "B"}],
                "users": [{"id": "U2", "name": "bob", "real_name": "Bob"}],
            },
            {
                "has_more": True,
                "next_oldest": "1712350001.0",
                "messages": [
                    {"ts": "1712350000.5", "user": "U1", "text": "ok"},
                    {"ts": "1712350001.0", "user": "U2", "text": "B"},
                ],
                "users": [{"id": "U3", "name": "carol"}, {"id": "U4"}],
            },
        ]
    )
    code, out, _ = cli(capsys, monkeypatch, "read", state_file)
    result = json.loads(out)
    assert code == 0
    assert [m["ts"] for m in result["messages"]] == ["1712350000.5", "1712350001.0"]
    assert result["users"] == {"U2": "Bob", "U3": "carol", "U4": "U4"}
    assert result["newest_ts"] == "1712350001.0"
    assert "--oldest=1712349999.000100" in calls[0]
    assert "--oldest=1712350001.0" in calls[1]
    assert "--exclude-self" in calls[0]
    assert f"--fields={ts.READ_FIELDS}" in calls[0]


@pytest.mark.parametrize(("last_ts", "since"), [("1712349999.000100", "2024-"), ("", "the question")])
def test_read_no_new_replies(slack: Slack, state: dict[str, object], last_ts: str, since: str) -> None:
    calls, replies = slack
    replies.append({"has_more": False, "messages": []})
    state["last_ts"] = last_ts
    result = ts.read_new(state)
    assert result["messages"] == []
    assert result["status"].startswith(f"no new replies since {since}")
    assert any(a.startswith("--oldest") for a in calls[0]) is bool(last_ts)


def test_apply_update_merges(state: dict[str, object]) -> None:
    new, replaced = ts.apply_update(
        state,
        {
            "newest_ts": "1712350001.0",
            "digest": "Bob: B ships in v2",
            "users": {"U2": "Bob"},
            "decisions": [
                {"text": "Use option B", "written_to": ["PRD", "DEV-1"]},
                {"text": "Ship in v2", "by": "Bob", "ts": "1712350001.0"},
            ],
            "open": [],
            "draft_id": "DrNEW",
        },
    )
    assert new["last_ts"] == "1712350001.0"
    assert new["digest"] == ["Alice: leaning B", "Bob: B ships in v2"]
    assert new["users"] == {"U1": "Alice", "U2": "Bob"}
    assert new["decisions"][0]["written_to"] == ["PRD", "DEV-1"]
    assert new["decisions"][0]["by"] == "Alice"
    assert new["decisions"][1]["written_to"] == []
    assert (new["open"], new["draft_id"], replaced) == ([], "DrNEW", "DrOLD")
    assert state["draft_id"] == "DrOLD"


@pytest.mark.parametrize(
    ("update", "last_ts", "digest", "replaced"),
    [
        ({}, "1712349999.000100", ["Alice: leaning B"], ""),
        ({"newest_ts": "1.0", "digest": ["merged"]}, "1712349999.000100", ["merged"], ""),
        ({"draft_id": "DrOLD"}, "1712349999.000100", ["Alice: leaning B"], ""),
    ],
)
def test_apply_update_keeps(
    state: dict[str, object], update: dict[str, object], last_ts: str, digest: list[str], replaced: str
) -> None:
    new, got = ts.apply_update(state, update)
    assert (new["last_ts"], new["digest"], got) == (last_ts, digest, replaced)
    assert new["open"] == state["open"]


def test_apply_update_first_run(state: dict[str, object]) -> None:
    state.update(last_ts="", draft_id="")
    new, replaced = ts.apply_update(state, {"newest_ts": "1.0", "draft_id": "Dr1"})
    assert (new["last_ts"], replaced) == ("1.0", "")


@pytest.mark.parametrize(("drafts", "unsent"), [(["DrOLD", "DrX"], True), (["DrX"], False)])
def test_save_reports_unsent_draft(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    slack: Slack,
    state_file: Path,
    drafts: list[str],
    unsent: bool,
) -> None:
    calls, replies = slack
    replies.append({"drafts": [{"draft_id": d} for d in drafts]})
    code, out, _ = cli(
        capsys, monkeypatch, "save", state_file, stdin={"newest_ts": "1712350001.0", "draft_id": "DrNEW", "digest": "x"}
    )
    assert code == 0
    assert "DIGEST_LINES=2" in out
    assert ("UNSENT_DRAFT_ID=DrOLD" in out) is unsent
    assert ts.load(state_file)["draft_id"] == "DrNEW"
    assert calls[0][:3] == ["slackcli", "messages", "list-drafts"]


def test_save_warns_long_digest(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, state_file: Path
) -> None:
    lines = [f"line {i}" for i in range(ts.DIGEST_LIMIT + 1)]
    code, out, _ = cli(capsys, monkeypatch, "save", state_file, stdin={"digest": lines})
    assert code == 0
    assert "DIGEST_OVER_LIMIT" in out


def test_run_returns_stdout() -> None:
    assert ts.run(["echo", "hi"]) == "hi\n"


def test_script_runs_as_main(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    script = REPO / "skills/plan/read-devteam-answers/scripts/thread_state.py"
    monkeypatch.setattr("sys.argv", [str(script), "parse", LINK])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
    assert capsys.readouterr().out == "CHANNEL_ID=C0DEV\nTHREAD_TS=1712345678.123456\n"
