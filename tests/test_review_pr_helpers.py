import json
import os
import runpy
import sys
from pathlib import Path

import pytest

from tests.script_loader import load_script

rh = load_script("skills/review/review-pr/scripts/review_helpers.py")
FIXTURES = Path(__file__).parent / "fixtures" / "review-pr"
PR_URL = "https://github.com/acme/app/pull/7"
OPEN_PR = json.dumps({"number": 7, "state": "OPEN", "url": PR_URL})


@pytest.fixture
def fake_run(monkeypatch):
    """Replace run(): `responses` maps a command prefix (joined by spaces) to (code, stdout)."""
    responses: dict[str, tuple[int, str]] = {}
    calls: list[list[str]] = []

    def run(cmd, cwd=None):
        calls.append(cmd)
        joined = " ".join(cmd)
        return next((v for k, v in responses.items() if joined.startswith(k)), (1, ""))

    monkeypatch.setattr(rh, "run", run)
    return responses, calls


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
def test_target_comment_url(fake_run, frag, endpoint):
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
def test_target_invalid_comment_url_reviews_pr_alone(fake_run, response):
    responses, _ = fake_run
    responses["gh api"] = response
    result = rh.classify([f"{PR_URL}#issuecomment-11"])
    assert result["kind"] == "pr" and result["number"] == 7 and result["source_comment"] is None


def test_target_plain_pr_url_fetches_nothing(fake_run):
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
        (["feat/x"], {"git rev-parse --verify --quiet refs/heads/feat/x": (0, "")}, {"kind": "branch", "branch": "feat/x"}),
        (
            ["feat/x"],
            {"git rev-parse --verify --quiet refs/remotes/origin/feat/x": (0, ""), "gh pr view feat/x": (0, OPEN_PR)},
            {"kind": "pr", "number": 7},
        ),
        (["nope"], {}, {"kind": "unknown", "args": ["nope"]}),
        (["tests", "nope"], {}, {"kind": "unknown"}),
    ],
)
def test_classify(fake_run, args, responses, expected):
    fake_run[0].update(responses)
    result = rh.classify(args)
    assert expected.items() <= result.items()


def test_classify_paths(tmp_path):
    paths = [str(tmp_path), str(Path(__file__))]
    assert rh.classify(paths) == {"kind": "paths", "paths": paths}


@pytest.mark.parametrize(
    ("branch", "title", "ticket"),
    [("me/DEV-12-x", "[DEV-99] fix: y", "DEV-12"), ("main", "[DEV-99] fix: y", "DEV-99"), ("main", "", "")],
)
def test_find_ticket(branch, title, ticket):
    assert rh.find_ticket(branch, title) == ticket


def test_on_changed_lines_keeps_findings_on_added_lines():
    findings = json.loads((FIXTURES / "findings.json").read_text())
    kept = rh.on_changed_lines(findings, (FIXTURES / "change.diff").read_text())
    assert [f["id"] for f in kept] == ["B1", "S1", "S4", "S5"]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [([{"severity": "Low"}, {"severity": "HIGH"}], "Changes needed"), ([{"severity": "Medium"}, {}], "Ready to merge"), ([], "Ready to merge")],
)
def test_verdict(rows, expected):
    assert rh.verdict(rows) == expected


def test_link():
    assert rh.link("app/x.py", 42, "/repo/") == "[app/x.py:42](zed://file/repo/app/x.py:42)"


@pytest.mark.parametrize(("args", "code"), [(["local"], 0), (["nope"], 1)])
def test_main_target(fake_run, capsys, args, code):
    assert rh.main(["target", *args]) == code
    assert json.loads(capsys.readouterr().out)["kind"] == ("local" if code == 0 else "unknown")


def test_main_ticket(capsys):
    assert rh.main(["ticket", "main", "[DEV-5] fix: x"]) == 0
    assert capsys.readouterr().out == "DEV-5\n"


@pytest.mark.parametrize("source", ["file", "stdin", "git"])
def test_main_changed_lines(fake_run, monkeypatch, capsys, source):
    diff = FIXTURES / "change.diff"
    args = ["changed-lines", "--findings", str(FIXTURES / "findings.json")]
    if source == "file":
        args += ["--diff", str(diff)]
    elif source == "stdin":
        monkeypatch.setattr("sys.stdin", open(diff))
    else:
        fake_run[0]["git diff main...HEAD"] = (0, diff.read_text())
        args += ["--base", "main"]
    assert rh.main(args) == 0
    assert [f["id"] for f in json.loads(capsys.readouterr().out)] == ["B1", "S1", "S4", "S5"]


def test_main_changed_lines_git_fails(fake_run, capsys):
    assert rh.main(["changed-lines", "--findings", "x.json", "--base", "main"]) == 1
    assert "git diff main...HEAD failed" in capsys.readouterr().err


def test_main_verdict(tmp_path, capsys):
    rows = tmp_path / "rows.json"
    rows.write_text('[{"severity": "High"}]')
    assert rh.main(["verdict", "--rows", str(rows)]) == 0
    assert capsys.readouterr().out == "Changes needed\n"


@pytest.mark.parametrize(("extra", "root"), [(["--root", "/r"], "/r"), ([], "/top")])
def test_main_link(fake_run, capsys, extra, root):
    fake_run[0]["git rev-parse --show-toplevel"] = (0, "/top")
    assert rh.main(["link", "a.py", "3", *extra]) == 0
    assert capsys.readouterr().out == f"[a.py:3](zed://file{root}/a.py:3)\n"


def test_run_returns_code_and_stripped_stdout(tmp_path):
    assert rh.run(["pwd"], cwd=str(tmp_path))[0] == 0
    assert rh.run(["false"]) == (1, "")


def test_script_entrypoint(monkeypatch, capsys):
    script = Path(rh.__file__)
    assert os.access(script, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["review_helpers.py", "ticket", "DEV-1"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0 and capsys.readouterr().out == "DEV-1\n"
