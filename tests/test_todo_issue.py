import subprocess
import sys

import pytest

from tests.script_loader import REPO, load_script

SCRIPT = "skills/plan/todo/scripts/issue.py"
issue = load_script(SCRIPT)

GhFake = tuple[list[tuple[str, ...]], dict[tuple[str, ...], str]]


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> GhFake:
    """Replace gh: answers maps an argv prefix to its output; every call is logged."""
    calls: list[tuple[str, ...]] = []
    answers: dict[tuple[str, ...], str] = {}

    def fake_run(*args: str) -> str:
        calls.append(args)
        for prefix, output in answers.items():
            if args[: len(prefix)] == prefix:
                return output
        return ""

    monkeypatch.setattr(issue, "run", fake_run)
    return calls, answers


@pytest.mark.parametrize(
    ("labels_json", "expected"),
    [
        ('[{"name": "bug"}, {"name": "needs-triage"}]', "NEEDS_TRIAGE=yes\n"),
        ('[{"name": "bug"}]', "NEEDS_TRIAGE=no\n"),
        ("[]", "NEEDS_TRIAGE=no\n"),
    ],
)
def test_labels(gh: GhFake, capsys: pytest.CaptureFixture[str], labels_json: str, expected: str) -> None:
    calls, answers = gh
    answers[("label", "list")] = labels_json

    assert issue.main(["labels"]) == 0
    assert capsys.readouterr().out == expected
    assert calls == [("label", "list", "--limit", "1000", "--json", "name")]


def test_block_posts_blocker_database_id(gh: GhFake, capsys: pytest.CaptureFixture[str]) -> None:
    calls, answers = gh
    answers[("repo", "view")] = "Fullchee/skills"
    answers[("api", "repos/Fullchee/skills/issues/7")] = "123456"

    assert issue.main(["block", "12", "7"]) == 0
    assert capsys.readouterr().out == "BLOCKED_BY=#7\n"
    assert calls[-1] == (
        "api",
        "--method",
        "POST",
        "repos/Fullchee/skills/issues/12/dependencies/blocked_by",
        "-F",
        "issue_id=123456",
    )


def test_gh_failure_exits_1(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def failing_run(*args: str) -> str:
        raise subprocess.CalledProcessError(1, ["gh", *args], stderr="HTTP 404: Not Found\n")

    monkeypatch.setattr(issue, "run", failing_run)

    assert issue.main(["block", "12", "7"]) == 1
    assert capsys.readouterr().err == (
        "issue.py: gh repo view --json nameWithOwner --jq .nameWithOwner failed: HTTP 404: Not Found\n"
    )


def test_run_calls_gh(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, list[str]] = {}

    def fake_subprocess_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, stdout="out\n")

    monkeypatch.setattr(issue.subprocess, "run", fake_subprocess_run)

    assert issue.run("label", "list") == "out"
    assert seen["cmd"] == ["gh", "label", "list"]


def test_requires_a_command() -> None:
    result = subprocess.run([sys.executable, str(REPO / SCRIPT)], check=False, capture_output=True, text=True)

    assert result.returncode == 2
    assert "required" in result.stderr
