from __future__ import annotations

from pathlib import Path
from typing import TypedDict, cast

from tests.workflow_harness import run_script

SCRIPT = Path(__file__).parent.parent / "workflows" / "wayfinder-build.js"


class Call(TypedDict):
    label: str
    prompt: str


class Run(TypedDict):
    report: dict[str, object]
    calls: list[Call]


def ticket(task_id: str, **changes: object) -> dict[str, object]:
    return {
        "id": task_id,
        "title": f"Title of {task_id}",
        "claimed": False,
        "codeDone": False,
        "openBlockers": [],
        "exclusive": False,
        "owner": "none",
    } | changes


BUILT: dict[str, object] = {"status": "built", "branch": "b", "worktree": "/w", "summary": "s"}
SHIPPED: dict[str, object] = {"status": "closed", "commit": "abc", "gist": "g"}


def run(tmp_path: Path, tickets: list[dict[str, object]], answers: dict[str, object] | None = None) -> Run:
    canned: dict[str, object] = {
        "load map": {"tickets": tickets},
        "build ": BUILT,
        "ship ": SHIPPED,
        "wrap up": "done",
    }
    return cast("Run", run_script(SCRIPT, tmp_path, canned | (answers or {}), {"map": 149}))


def labels(result: Run) -> list[str]:
    return [call["label"] for call in result["calls"]]


def test_builds_a_blocked_ticket_after_its_blocker_ships(tmp_path: Path) -> None:
    result = run(tmp_path, [ticket("TASK-2", openBlockers=["TASK-1"]), ticket("TASK-1")])

    assert labels(result) == ["load map", "build TASK-1", "ship TASK-1", "build TASK-2", "ship TASK-2", "wrap up"]


def test_failed_blocker_keeps_its_dependents_waiting(tmp_path: Path) -> None:
    failed = SHIPPED | {"status": "failed"}

    result = run(tmp_path, [ticket("TASK-1"), ticket("TASK-2", openBlockers=["TASK-1"])], {"ship TASK-1": failed})

    assert "build TASK-2" not in labels(result)
    assert result["report"]["notStarted"] == [{"id": "TASK-2", "title": "Title of TASK-2", "waitsFor": ["TASK-1"]}]


def test_exclusive_tickets_build_one_at_a_time(tmp_path: Path) -> None:
    result = run(tmp_path, [ticket("TASK-1", exclusive=True), ticket("TASK-2", exclusive=True)])

    assert labels(result)[1:5] == ["build TASK-1", "ship TASK-1", "build TASK-2", "ship TASK-2"]


def test_leaves_claimed_and_owner_tickets_alone(tmp_path: Path) -> None:
    result = run(tmp_path, [ticket("TASK-1", claimed=True), ticket("TASK-2", owner="all")])

    assert labels(result) == ["load map", "wrap up"]
    assert result["report"]["skippedAsClaimed"] == ["TASK-1"]
