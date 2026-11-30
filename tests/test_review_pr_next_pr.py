import json
import os
import runpy
import sys
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from tests.conftest import Calls
from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path
    from types import ModuleType

SCRIPT = "skills/review/review-pr/scripts/next_pr.py"
np = load_script(SCRIPT)
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
WINDOW = np.Window(now=NOW, quiet=timedelta(minutes=15), stale=timedelta(minutes=120))
ORCA = json.dumps({"result": {"repos": [{"path": "/src/app"}, {"path": "/src/notgit"}, {"path": "/src/gitlab"}]}})

type Responses = dict[str, tuple[int, str]]
type FakeRun = tuple[Responses, Calls]


def iso(minutes_ago: int) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).isoformat().replace("+00:00", "Z")


@pytest.fixture
def fake_run(
    make_fake_run: Callable[[ModuleType], FakeRun], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> FakeRun:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return make_fake_run(np.rh)


def pr(number: int, updated: str, repo: str = "Acme/App") -> dict[str, object]:
    return {
        "number": number,
        "repository": {"nameWithOwner": repo},
        "url": f"https://github.com/{repo}/pull/{number}",
        "updatedAt": updated,
    }


def stub_world(
    responses: Responses,
    prs: list[dict[str, object]],
    *,
    commit_age: int = 30,
    statuses: Sequence[dict[str, str]] = (),
    logins: Sequence[str] = ("me",),
) -> None:
    responses["orca repo list"] = (0, ORCA)
    responses["git -C /src/app remote get-url origin"] = (0, "git@github.com:Acme/App.git")
    responses["git -C /src/gitlab remote get-url origin"] = (0, "https://gitlab.com/acme/other.git")
    responses["gh auth status"] = (0, json.dumps(list(logins)))
    responses["gh auth token --user me"] = (0, "tok")
    responses["gh search prs"] = (0, json.dumps(prs))
    commits = [{"oid": "old", "committedDate": iso(999)}, {"oid": "abc", "committedDate": iso(commit_age)}]
    responses["gh pr view"] = (0, json.dumps({"headRefOid": "abc", "commits": commits}))
    responses["gh api repos/Acme/App/commits/abc/status"] = (0, json.dumps({"statuses": list(statuses)}))


def status(state: str, minutes_ago: int, context: str = "agent-review") -> dict[str, str]:
    return {"context": context, "state": state, "updated_at": iso(minutes_ago)}


def test_picks_least_recently_updated_pr_in_a_local_repo(fake_run: FakeRun) -> None:
    responses, calls = fake_run
    stub_world(
        responses,
        [pr(2, "2026-11-29T10:00:00Z"), pr(1, "2026-11-29T09:00:00Z"), pr(3, "2026-11-29T08:00:00Z", "acme/elsewhere")],
    )
    assert np.next_pr(WINDOW) == {
        "url": "https://github.com/Acme/App/pull/1",
        "repo": "Acme/App",
        "number": 1,
        "path": "/src/app",
        "account": "me",
        "updatedAt": "2026-11-29T09:00:00Z",
    }
    gh_reads = [
        token
        for cmd, token in zip(calls, calls.tokens, strict=False)
        if cmd[:2] in (["gh", "search"], ["gh", "pr"], ["gh", "api"])
    ]
    assert gh_reads == ["tok"] * 5


@pytest.mark.parametrize(
    ("commit_age", "statuses"),
    [(5, []), (30, [status("success", 20)]), (30, [status("failure", 20)]), (180, [status("pending", 20)])],
    ids=["still-pushing", "reviewed-clean", "reviewed-failed", "review-running"],
)
def test_skips_pr(fake_run: FakeRun, commit_age: int, statuses: list[dict[str, str]]) -> None:
    stub_world(fake_run[0], [pr(1, "2026-11-29T09:00:00Z")], commit_age=commit_age, statuses=statuses)
    assert np.next_pr(WINDOW) is None


@pytest.mark.parametrize(
    ("statuses", "commits"),
    [
        ([status("pending", 180)], None),
        ([status("success", 20, context="ci")], None),
        ([], [{"oid": "other", "committedDate": iso(1)}]),
    ],
    ids=["crashed-run", "only-other-checks", "head-beyond-100-commits"],
)
def test_picks_pr(fake_run: FakeRun, statuses: list[dict[str, str]], commits: list[dict[str, str]] | None) -> None:
    responses, _ = fake_run
    stub_world(responses, [pr(1, "2026-11-29T09:00:00Z")], statuses=statuses)
    if commits is not None:
        responses["gh pr view"] = (0, json.dumps({"headRefOid": "abc", "commits": commits}))
    assert np.next_pr(WINDOW)["number"] == 1


def test_skips_head_the_ledger_recorded(fake_run: FakeRun) -> None:
    stub_world(fake_run[0], [pr(1, "2026-11-29T09:00:00Z")])
    np.rh.record_ledger(repo="Acme/App", number=1, head="abc", findings=[])
    assert np.next_pr(WINDOW) is None


def test_failing_account_is_skipped_and_logins_deduped(fake_run: FakeRun, capsys: pytest.CaptureFixture[str]) -> None:
    responses, calls = fake_run
    stub_world(responses, [pr(1, "2026-11-29T09:00:00Z")], logins=("broken", "me", "me"))
    assert np.next_pr(WINDOW)["account"] == "me"
    assert "skipped broken: Error: no gh token for broken." in capsys.readouterr().err
    assert sum(cmd[:2] == ["gh", "search"] for cmd in calls) == 1


def test_missing_orca_stops_loudly(fake_run: FakeRun) -> None:
    with pytest.raises(SystemExit, match="orca repo list --json failed"):
        np.next_pr(WINDOW)


def test_main_prints_pr(fake_run: FakeRun, capsys: pytest.CaptureFixture[str]) -> None:
    stub_world(fake_run[0], [pr(1, "2026-11-29T09:00:00Z")], commit_age=60 * 24 * 365)
    assert np.main([]) == 0
    assert json.loads(capsys.readouterr().out)["number"] == 1


def test_main_exits_1_when_none(fake_run: FakeRun, capsys: pytest.CaptureFixture[str]) -> None:
    stub_world(fake_run[0], [])
    assert np.main([]) == 1
    assert capsys.readouterr().out == ""


def test_script_entrypoint(monkeypatch: pytest.MonkeyPatch) -> None:
    script = REPO / SCRIPT
    assert os.access(script, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["next_pr.py", "--help"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    assert exit_info.value.code == 0
