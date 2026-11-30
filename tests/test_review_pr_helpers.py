import io
import json
import os
import runpy
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from tests.conftest import FakeRunState, MakeFakeRun, Responses

SCRIPT = "skills/review/review-pr/scripts/review_helpers.py"
rh = load_script(SCRIPT)
FIXTURES = Path(__file__).parent / "fixtures" / "review-pr"
PR_URL = "https://github.com/acme/app/pull/7"
OPEN_PR = json.dumps({"number": 7, "state": "OPEN", "url": PR_URL})


@pytest.fixture
def fake_run(make_fake_run: MakeFakeRun) -> FakeRunState:
    return make_fake_run(rh)


def comment(url: str) -> str:
    return json.dumps({"user": {"login": "rev"}, "body": "Why?", "html_url": url})


@pytest.mark.parametrize(
    ("frag", "endpoint"),
    [
        ("issuecomment-11", "repos/acme/app/issues/comments/11"),
        ("discussion_r22", "repos/acme/app/pulls/comments/22"),
        ("pullrequestreview-33", "repos/acme/app/pulls/7/reviews/33"),
    ],
)
def test_target_comment_url(fake_run: FakeRunState, frag: str, endpoint: str) -> None:
    responses, _ = fake_run
    url = f"{PR_URL}#{frag}"
    responses[f"gh api {endpoint}"] = (0, comment(url.replace("acme", "Acme")))
    result = rh.classify([url])
    assert result == {
        "kind": "pr",
        "number": 7,
        "repo": "acme/app",
        "url": PR_URL,
        "source_comment": {"author": "rev", "body": "Why?", "url": url.replace("acme", "Acme")},
    }


@pytest.mark.parametrize(
    "response",
    [(1, ""), (0, comment("https://github.com/other/app/pull/7#issuecomment-11")), (0, json.dumps({"body": None}))],
    ids=["fetch-fails", "other-repo", "no-url"],
)
def test_target_invalid_comment_url_reviews_pr_alone(fake_run: FakeRunState, response: tuple[int, str]) -> None:
    responses, _ = fake_run
    responses["gh api"] = response
    result = rh.classify([f"{PR_URL}#issuecomment-11"])
    assert result["kind"] == "pr"
    assert result["number"] == 7
    assert result["source_comment"] is None


def test_target_plain_pr_url_fetches_nothing(fake_run: FakeRunState) -> None:
    _, calls = fake_run
    assert rh.classify([f"{PR_URL}/files"])["source_comment"] is None
    assert calls == []


@pytest.mark.parametrize(
    ("args", "responses", "expected"),
    [
        ([], {"gh pr view --json": (0, OPEN_PR)}, {"kind": "pr", "number": 7, "url": PR_URL}),
        ([], {"gh pr view --json": (0, json.dumps({"state": "MERGED"}))}, {"kind": "current", "branch": None}),
        ([], {}, {"kind": "current", "branch": None}),
        (["local"], {}, {"kind": "local"}),
        (["42"], {}, {"kind": "pr", "number": 42, "url": None}),
        (
            ["feat/x"],
            {"git rev-parse --verify --quiet refs/heads/feat/x": (0, "")},
            {"kind": "branch", "branch": "feat/x"},
        ),
        (
            ["feat/x"],
            {"git rev-parse --verify --quiet refs/remotes/origin/feat/x": (0, ""), "gh pr view feat/x": (0, OPEN_PR)},
            {"kind": "pr", "number": 7},
        ),
        (["nope"], {}, {"kind": "unknown", "args": ["nope"]}),
        (["tests", "nope"], {}, {"kind": "unknown"}),
    ],
)
def test_classify(fake_run: FakeRunState, args: list[str], responses: Responses, expected: dict[str, object]) -> None:
    fake_run[0].update(responses)
    result = rh.classify(args)
    assert expected.items() <= result.items()


def test_classify_paths(tmp_path: Path) -> None:
    paths = [str(tmp_path), str(Path(__file__))]
    assert rh.classify(paths) == {"kind": "paths", "paths": paths}


@pytest.mark.parametrize(
    ("branch", "title", "ticket"),
    [("me/DEV-12-x", "[DEV-99] fix: y", "DEV-12"), ("main", "[DEV-99] fix: y", "DEV-99"), ("main", "", "")],
)
def test_find_ticket(branch: str, title: str, ticket: str) -> None:
    assert rh.find_ticket(branch, title) == ticket


def test_on_changed_lines_keeps_findings_on_added_lines() -> None:
    findings = json.loads((FIXTURES / "findings.json").read_text())
    kept = rh.on_changed_lines(findings, (FIXTURES / "change.diff").read_text())
    assert [f["id"] for f in kept] == ["B1", "S1", "S4", "S5"]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([{"severity": "Low"}, {"severity": "HIGH"}], "Changes needed"),
        ([{"severity": "Medium"}, {}], "Ready to merge"),
        ([], "Ready to merge"),
    ],
)
def test_verdict(rows: list[dict[str, str]], expected: str) -> None:
    assert rh.verdict(rows) == expected


def test_link() -> None:
    assert rh.link("app/x.py", 42, "/repo/") == "[app/x.py:42](zed://file/repo/app/x.py:42)"


@pytest.mark.parametrize(("args", "code"), [(["local"], 0), (["nope"], 1)])
def test_main_target(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str], args: list[str], code: int) -> None:
    assert rh.main(["target", *args]) == code
    assert json.loads(capsys.readouterr().out)["kind"] == ("local" if code == 0 else "unknown")


def test_main_ticket(capsys: pytest.CaptureFixture[str]) -> None:
    assert rh.main(["ticket", "main", "[DEV-5] fix: x"]) == 0
    assert capsys.readouterr().out == "DEV-5\n"


@pytest.mark.parametrize("source", ["file", "stdin", "git"])
def test_main_changed_lines(
    fake_run: FakeRunState, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], source: str
) -> None:
    diff = FIXTURES / "change.diff"
    args = ["changed-lines", "--findings", str(FIXTURES / "findings.json")]
    if source == "file":
        args += ["--diff", str(diff)]
    elif source == "stdin":
        monkeypatch.setattr("sys.stdin", io.StringIO(diff.read_text()))
    else:
        fake_run[0]["git diff main...HEAD"] = (0, diff.read_text())
        args += ["--base", "main"]
    assert rh.main(args) == 0
    assert [f["id"] for f in json.loads(capsys.readouterr().out)] == ["B1", "S1", "S4", "S5"]


def test_main_changed_lines_git_fails(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str]) -> None:
    assert rh.main(["changed-lines", "--findings", "x.json", "--base", "main"]) == 1
    assert "git diff main...HEAD failed" in capsys.readouterr().err


def test_main_verdict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rows = tmp_path / "rows.json"
    rows.write_text('[{"severity": "High"}]')
    assert rh.main(["verdict", "--rows", str(rows)]) == 0
    assert capsys.readouterr().out == "Changes needed\n"


@pytest.mark.parametrize(("extra", "root"), [(["--root", "/r"], "/r"), ([], "/top")])
def test_main_link(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str], extra: list[str], root: str) -> None:
    fake_run[0]["git rev-parse --show-toplevel"] = (0, "/top")
    assert rh.main(["link", "a.py", "3", *extra]) == 0
    assert capsys.readouterr().out == f"[a.py:3](zed://file{root}/a.py:3)\n"


def test_run_returns_code_and_stripped_stdout(tmp_path: Path) -> None:
    assert rh.run(["pwd"], cwd=str(tmp_path))[0] == 0
    assert rh.run(["false"]) == (1, "")


def test_script_entrypoint(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    script = REPO / SCRIPT
    assert os.access(script, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["review_helpers.py", "ticket", "DEV-1"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
    assert capsys.readouterr().out == "DEV-1\n"


GATE_PR = json.dumps(
    {
        "author": {"login": "Fullchee"},
        "isDraft": True,
        "headRefOid": "abc123",
        "headRefName": "feat/x",
        "url": "https://github.com/Fullchee/app/pull/7",
    }
)
GATE_FIXED = {"repo": "Fullchee/app", "draft": True, "head": "abc123", "branch": "feat/x"}


def stub_gh(responses: Responses, *, login: str = "me", comments: str = "[]") -> None:
    responses["gh api user"] = (0, json.dumps({"login": login}))
    responses["gh api --paginate"] = (0, comments)
    responses["gh api -X"] = (0, json.dumps({"html_url": "https://x/c"}))


@pytest.mark.parametrize(
    ("repo", "login", "statuses", "expected"),
    [
        (None, "Fullchee", [{"context": "ci", "state": "success"}], {"mine": True, "personal": True, "status": None}),
        (
            "Fullchee/app",
            "fullchee-work",
            [{"context": "agent-review", "state": "pending"}],
            {"mine": False, "personal": False, "status": "pending"},
        ),
    ],
    ids=["own-personal-unreviewed", "teammate-org-pending"],
)
def test_pr_gate(
    fake_run: FakeRunState, repo: str | None, login: str, statuses: list[dict[str, str]], expected: dict[str, object]
) -> None:
    responses, calls = fake_run
    responses["gh pr view 7"] = (0, GATE_PR)
    stub_gh(responses, login=login)
    responses["gh api repos/Fullchee/app/commits/abc123/status"] = (0, json.dumps({"statuses": statuses}))
    assert rh.pr_gate(number=7, repo=repo) == GATE_FIXED | expected
    assert ("-R" in calls[0]) is (repo is not None)


def test_gh_json_fails_loudly(fake_run: FakeRunState) -> None:
    with pytest.raises(SystemExit, match="gh api user failed"):
        rh.gh_json(["api", "user"])


@pytest.mark.parametrize(
    ("target_url", "fields"),
    [
        (None, ["state=success", "context=agent-review", "description=Clean"]),
        ("", ["state=success", "context=agent-review", "description=Clean"]),
        ("https://x/c", ["state=success", "context=agent-review", "description=Clean", "target_url=https://x/c"]),
    ],
    ids=["no-link", "empty-link", "links-comment"],
)
def test_set_status(fake_run: FakeRunState, target_url: str | None, fields: list[str]) -> None:
    responses, calls = fake_run
    responses["gh api repos/o/r/statuses/abc"] = (0, "{}")
    rh.set_status(repo="o/r", sha="abc", state="success", description="Clean", target_url=target_url)
    assert calls[-1][4::2] == fields


@pytest.mark.parametrize(
    ("comments", "body", "method", "endpoint", "sent"),
    [
        ([], "Summary", "POST", "repos/o/r/issues/7/comments", f"Summary\n\n{rh.COMMENT_MARKER}\n"),
        (
            [
                {"id": 1, "user": {"login": "me"}, "body": "plain"},
                {"id": 2, "user": {"login": "other"}, "body": rh.COMMENT_MARKER},
                {"id": 3, "user": {"login": "me"}, "body": f"old\n{rh.COMMENT_MARKER}"},
            ],
            "Summary",
            "PATCH",
            "repos/o/r/issues/comments/3",
            f"Summary\n\n{rh.COMMENT_MARKER}\n",
        ),
        ([], f"Hi {rh.COMMENT_MARKER}", "POST", "repos/o/r/issues/7/comments", f"Hi {rh.COMMENT_MARKER}"),
    ],
    ids=["first-run-adds", "later-run-edits-own-marked-comment", "marker-already-present"],
)
def test_upsert_comment(
    fake_run: FakeRunState, comments: list[dict[str, object]], body: str, method: str, endpoint: str, sent: str
) -> None:
    responses, calls = fake_run
    stub_gh(responses, comments=json.dumps(comments))
    assert rh.upsert_comment(repo="o/r", number=7, body=body) == "https://x/c"
    assert calls[-1][3:5] == [method, endpoint]
    assert calls[-1][-1] == f"body={sent}"


@pytest.fixture
def data_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path


def test_ledger_merges_findings_by_key(data_home: Path) -> None:
    first = {"file": "a.py", "line": 3, "type": "Naming", "summary": "Vague name", "status": "dismissed"}
    rh.record_ledger(repo="o/r", number=7, head="sha1", findings=[first])
    rh.record_ledger(
        repo="o/r", number=7, head="sha2", findings=[{**first, "summary": " vague NAME ", "status": "fixed"}]
    )
    [entry] = rh.load_ledger(repo="o/r", number=7)["findings"].values()
    assert (entry["status"], entry["first_seen"], entry["last_seen"]) == ("fixed", "sha1", "sha2")


def test_ledger_records_each_head_once(data_home: Path) -> None:
    for _ in range(2):
        path = rh.record_ledger(repo="o/r", number=7, head="sha1", findings=[])
    assert rh.load_ledger(repo="o/r", number=7)["reviews"] == ["sha1"]
    assert path == str(data_home / "review-pr" / "o" / "r" / "pr-7.json")
    assert not Path(f"{path}.tmp").exists()


@pytest.mark.parametrize(("head", "expected"), [("sha1", True), ("sha2", False)])
def test_is_reviewed(data_home: Path, head: str, expected: bool) -> None:
    assert rh.is_reviewed(repo="o/r", number=7, head="sha1") is False
    rh.record_ledger(repo="o/r", number=7, head="sha1", findings=[])
    assert rh.is_reviewed(repo="o/r", number=7, head=head) is expected


def test_ledger_defaults_to_local_share(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert rh.ledger_path(repo="o/r", number=7) == Path("~/.local/share/review-pr/o/r/pr-7.json").expanduser()


def test_main_ledger_record_then_show(data_home: Path, capsys: pytest.CaptureFixture[str]) -> None:
    findings = data_home / "f.json"
    findings.write_text(json.dumps([{"file": "a.py", "type": "Bug", "summary": "x", "status": "fixed"}]))
    assert rh.main(["ledger", "show", "o/r", "7"]) == 0
    assert rh.main(["ledger", "record", "o/r", "7", "--head", "sha1", "--findings", str(findings)]) == 0
    assert rh.main(["ledger", "show", "o/r", "7"]) == 0
    empty, path, ledger = capsys.readouterr().out.splitlines()
    assert (empty, path, json.loads(ledger)["reviews"]) == ("{}", str(data_home / "review-pr/o/r/pr-7.json"), ["sha1"])


def test_main_ledger_record_needs_head(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        rh.main(["ledger", "record", "o/r", "7"])
    assert exit_info.value.code == 2
    assert "--head" in capsys.readouterr().err


def test_main_pr_gate(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str]) -> None:
    responses, _ = fake_run
    responses["gh pr view 7"] = (0, GATE_PR)
    stub_gh(responses, login="Fullchee")
    responses["gh api repos/Fullchee/app/commits/abc123/status"] = (0, json.dumps({"statuses": []}))
    assert rh.main(["pr-gate", "7"]) == 0
    assert json.loads(capsys.readouterr().out)["mine"] is True


def test_main_set_status(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str]) -> None:
    fake_run[0]["gh api repos/o/r/statuses/abc"] = (0, "{}")
    assert rh.main(["set-status", "o/r", "abc", "pending", "Review running"]) == 0
    assert capsys.readouterr().out == "agent-review: pending\n"


def test_main_upsert_comment(fake_run: FakeRunState, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    stub_gh(fake_run[0])
    body = tmp_path / "b.md"
    body.write_text("Summary")
    assert rh.main(["upsert-comment", "o/r", "7", "--body-file", str(body)]) == 0
    assert capsys.readouterr().out == "https://x/c\n"
