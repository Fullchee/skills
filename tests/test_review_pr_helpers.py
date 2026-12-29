from __future__ import annotations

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
    ("branch", "body", "expected"),
    [
        ("main", "Refs #3.\n\nCloses #12", {"repo": "acme/app", "number": 12}),
        ("main", "fixed: other/lib#4", {"repo": "other/lib", "number": 4}),
        ("main", "Resolves https://github.com/other/lib/issues/9", {"repo": "other/lib", "number": 9}),
        ("main", "Part of #3, see pull/5#issuecomment-6", {"repo": "acme/app", "number": 3}),
        ("7-fix-x", "", {"repo": "acme/app", "number": 7}),
        ("me/fix-#8", "No issue here.", {"repo": "acme/app", "number": 8}),
        ("me/v2-fix", "", {}),
    ],
)
def test_linked_issue(branch: str, body: str, expected: dict[str, object]) -> None:
    assert rh.linked_issue(repo="acme/app", branch=branch, body=body) == expected


def test_on_changed_lines_keeps_findings_on_added_lines() -> None:
    findings = json.loads((FIXTURES / "findings.json").read_text())
    kept = rh.on_changed_lines(findings, (FIXTURES / "change.diff").read_text())
    assert [f["id"] for f in kept] == ["B1", "S1", "S4", "S5"]


def test_on_changed_lines_keeps_breaks_the_change_causes() -> None:
    findings = [{"file": "old.py", "line": 1, "caused_by_change": True}, {"file": "old.py", "line": 1}]
    kept = rh.on_changed_lines(findings, (FIXTURES / "change.diff").read_text())
    assert kept == findings[:1]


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


def test_main_issue(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = tmp_path / "body.md"
    body.write_text("Fixes #5")
    assert rh.main(["issue", "acme/app", "main", "--body-file", str(body)]) == 0
    assert json.loads(capsys.readouterr().out) == {"repo": "acme/app", "number": 5}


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
    monkeypatch.setattr(sys, "argv", ["review_helpers.py", "issue", "acme/app", "1-x"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
    assert json.loads(capsys.readouterr().out) == {"repo": "acme/app", "number": 1}


def owner_pr(*, head_repo: str | None = "Fullchee/app", merged: bool = False) -> str:
    return json.dumps(
        {
            "user": {"login": "Fullchee"},
            "author_association": "OWNER",
            "state": "closed" if merged else "open",
            "merged": merged,
            "head": {"ref": "feat/x", "sha": "abc123", "repo": head_repo and {"full_name": head_repo}},
            "base": {"ref": "main", "sha": "def456", "repo": {"full_name": "Fullchee/app"}},
        }
    )


OWNER_FIXED = {
    "repo": "Fullchee/app",
    "author": "Fullchee",
    "author_association": "OWNER",
    "head": "abc123",
    "branch": "feat/x",
    "base": "main",
}


def stub_gh(responses: Responses, *, login: str = "me", comments: str = "[]") -> None:
    responses["gh api user"] = (0, json.dumps({"login": login}))
    responses["gh api --paginate"] = (0, comments)
    responses["gh api -X"] = (0, json.dumps({"html_url": "https://x/c"}))


@pytest.mark.parametrize(
    ("repo", "login", "mine"),
    [(None, "Fullchee", True), ("Fullchee/app", "fullchee-work", False)],
    ids=["own", "teammate"],
)
def test_pr_owner(fake_run: FakeRunState, repo: str | None, login: str, mine: bool) -> None:
    responses, calls = fake_run
    responses["gh repo view"] = (0, json.dumps({"nameWithOwner": "Fullchee/app"}))
    responses["gh api repos/Fullchee/app/pulls/7"] = (0, owner_pr())
    stub_gh(responses, login=login)
    expected = OWNER_FIXED | {"mine": mine, "cross_repo": False, "state": "open"}
    assert rh.pr_owner(number=7, repo=repo) == expected
    assert (calls[0][:2] == ["gh", "repo"]) is (repo is None)


@pytest.mark.parametrize(
    ("head_repo", "merged", "cross_repo", "state"),
    [("fork/app", False, True, "open"), (None, False, True, "open"), ("Fullchee/app", True, False, "merged")],
    ids=["fork", "deleted-fork", "merged"],
)
def test_pr_owner_fork_and_state(
    fake_run: FakeRunState, head_repo: str | None, merged: bool, cross_repo: bool, state: str
) -> None:
    responses, _ = fake_run
    responses["gh api repos/Fullchee/app/pulls/7"] = (0, owner_pr(head_repo=head_repo, merged=merged))
    stub_gh(responses)
    result = rh.pr_owner(number=7, repo="Fullchee/app")
    assert (result["cross_repo"], result["state"]) == (cross_repo, state)


def test_gh_json_fails_loudly(fake_run: FakeRunState) -> None:
    with pytest.raises(SystemExit, match="gh api user failed"):
        rh.gh_json(["api", "user"])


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


def test_main_pr_owner(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str]) -> None:
    responses, _ = fake_run
    responses["gh api repos/o/r/pulls/7"] = (0, owner_pr())
    stub_gh(responses, login="Fullchee")
    assert rh.main(["pr-owner", "7", "--repo", "o/r"]) == 0
    assert json.loads(capsys.readouterr().out)["mine"] is True


def test_main_upsert_comment(fake_run: FakeRunState, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    stub_gh(fake_run[0])
    body = tmp_path / "b.md"
    body.write_text("Summary")
    assert rh.main(["upsert-comment", "o/r", "7", "--body-file", str(body)]) == 0
    assert capsys.readouterr().out == "https://x/c\n"


RISK = ["reach:users", "door:two-way", "complexity:read", "damage:low", "evidence:verified"]


@pytest.mark.parametrize(
    ("labels", "error"),
    [
        (["reach:everyone", *RISK[1:]], "unknown risk label reach:everyone"),
        ([*RISK, "reach:devs"], "two levels for reach: reach:users and reach:devs"),
        (RISK[:3], "no level for damage, evidence"),
    ],
    ids=["unknown", "doubled-axis", "missing-axes"],
)
def test_risk_levels_rejects_bad_sets(labels: list[str], error: str) -> None:
    with pytest.raises(SystemExit, match=error):
        rh.risk_levels(labels)


def test_set_risk_labels_swaps_old_levels_and_keeps_other_labels(fake_run: FakeRunState) -> None:
    responses, calls = fake_run
    responses["gh api -X POST repos/o/r/labels -f name=reach:users"] = (0, "{}")
    responses["gh api -X POST repos/o/r/labels"] = (1, '{"errors": [{"code": "already_exists"}]}')
    responses["gh api -X PATCH"] = (0, "{}")
    applied = [{"name": n} for n in [*RISK, "bug", "reach:devs", "damage:high"]]
    responses["gh api -X POST repos/o/r/issues/7/labels"] = (0, json.dumps(applied))
    responses["gh api -X DELETE"] = (0, "[]")

    assert rh.set_risk_labels(repo="o/r", number=7, labels=RISK) == [*RISK, "bug"]
    patched = [c[4] for c in calls if c[3] == "PATCH"]
    deleted = [c[4] for c in calls if c[3] == "DELETE"]
    assert patched == [f"repos/o/r/labels/{label}" for label in RISK[1:]]
    assert deleted == ["repos/o/r/issues/7/labels/reach:devs", "repos/o/r/issues/7/labels/damage:high"]


def test_set_risk_labels_stops_on_other_create_errors(fake_run: FakeRunState) -> None:
    fake_run[0]["gh api -X POST repos/o/r/labels"] = (1, '{"message": "Forbidden"}')
    with pytest.raises(SystemExit, match="could not create label reach:users"):
        rh.set_risk_labels(repo="o/r", number=7, labels=RISK)
    assert not [c for c in fake_run[1] if "issues/7/labels" in c[4]]


def test_main_risk_labels(fake_run: FakeRunState, capsys: pytest.CaptureFixture[str]) -> None:
    responses, _ = fake_run
    responses["gh api -X POST repos/o/r/labels"] = (0, "{}")
    responses["gh api -X POST repos/o/r/issues/7/labels"] = (0, json.dumps([{"name": n} for n in RISK]))
    assert rh.main(["risk-labels", "o/r", "7", *RISK]) == 0
    assert capsys.readouterr().out.splitlines() == RISK
