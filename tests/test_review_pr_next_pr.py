import json
import os
import runpy
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.script_loader import load_script

np = load_script("skills/review/review-pr/scripts/next_pr.py")
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
QUIET, STALE = timedelta(minutes=15), timedelta(minutes=60)
ORCA = json.dumps({"result": {"repos": [{"path": "/src/app"}, {"path": "/src/notgit"}, {"path": "/src/gitlab"}]}})


def iso(minutes_ago: int) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).isoformat().replace("+00:00", "Z")


@pytest.fixture
def fake_run(monkeypatch):
    """Replace run(): `responses` maps a command prefix to (code, stdout); calls records (cmd, token)."""
    responses: dict[str, tuple[int, str]] = {}
    calls: list[tuple[list[str], str | None]] = []

    def run(cmd, token=None):
        calls.append((cmd, token))
        joined = " ".join(cmd)
        return next((v for k, v in sorted(responses.items(), key=lambda kv: -len(kv[0])) if joined.startswith(k)), (1, ""))

    monkeypatch.setattr(np, "run", run)
    return responses, calls


def stub_world(responses, prs, commit_age=30, statuses="[]"):
    responses["orca repo list"] = (0, ORCA)
    responses["git -C /src/app remote get-url origin"] = (0, "git@github.com:Acme/App.git")
    responses["git -C /src/gitlab remote get-url origin"] = (0, "https://gitlab.com/acme/other.git")
    responses["gh auth status"] = (0, '["me"]')
    responses["gh auth token --user me"] = (0, "tok")
    responses["gh search prs"] = (0, json.dumps(prs))
    responses["gh pr view"] = (0, json.dumps({"commits": [{"oid": "old", "committedDate": iso(99)}, {"oid": "abc", "committedDate": iso(commit_age)}]}))
    responses["gh api repos/Acme/App/commits/abc/statuses"] = (0, statuses)


def pr(number: int, updated: str, repo: str = "Acme/App") -> dict:
    return {"number": number, "repository": {"nameWithOwner": repo}, "url": f"https://github.com/{repo}/pull/{number}", "updatedAt": updated}


def test_picks_least_recently_updated_pr_in_a_local_repo(fake_run):
    responses, calls = fake_run
    stub_world(responses, [pr(2, "2026-11-29T10:00:00Z"), pr(1, "2026-11-29T09:00:00Z"), pr(3, "2026-11-29T08:00:00Z", "acme/elsewhere")])
    assert np.next_pr(NOW, QUIET, STALE) == {"url": "https://github.com/Acme/App/pull/1", "repo": "Acme/App", "number": 1, "path": "/src/app", "account": "me"}
    assert all(token == "tok" for cmd, token in calls if cmd[:2] in (["gh", "search"], ["gh", "pr"], ["gh", "api"]))


@pytest.mark.parametrize(
    ("commit_age", "statuses", "picked"),
    [
        (5, "[]", False),
        (30, json.dumps([{"context": "agent-review", "state": "success", "updated_at": iso(20)}]), False),
        (30, json.dumps([{"context": "agent-review", "state": "failure", "updated_at": iso(20)}]), False),
        (90, json.dumps([{"context": "agent-review", "state": "pending", "updated_at": iso(20)}]), False),
        (90, json.dumps([{"context": "agent-review", "state": "pending", "updated_at": iso(80)}]), True),
        (30, json.dumps([{"context": "ci", "state": "success", "updated_at": iso(20)}]), True),
    ],
    ids=["still-pushing", "reviewed-clean", "reviewed-failed", "review-running", "crashed-run", "only-other-checks"],
)
def test_review_rules(fake_run, commit_age, statuses, picked):
    responses, _ = fake_run
    stub_world(responses, [pr(1, "2026-11-29T09:00:00Z")], commit_age, statuses)
    assert (np.next_pr(NOW, QUIET, STALE) is not None) is picked


def test_failed_gh_call_stops_loudly(fake_run):
    responses, _ = fake_run
    responses["orca repo list"] = (1, "")
    with pytest.raises(SystemExit, match="orca repo list --json failed"):
        np.next_pr(NOW, QUIET, STALE)


@pytest.mark.parametrize(("prs", "code"), [([pr(1, "2026-11-29T09:00:00Z")], 0), ([], 1)])
def test_main(fake_run, capsys, prs, code):
    stub_world(fake_run[0], prs, commit_age=60 * 24 * 365)
    assert np.main([]) == code
    out = capsys.readouterr().out
    assert (json.loads(out)["number"] == 1) if code == 0 else out == ""


def test_run_passes_token_only_when_given(tmp_path):
    assert np.run(["sh", "-c", "echo ${GH_TOKEN:-none}"], token="t") == (0, "t")
    assert np.run(["false"]) == (1, "")


def test_script_entrypoint(monkeypatch):
    script = Path(np.__file__)
    assert os.access(script, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["next_pr.py", "--help"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
