from __future__ import annotations

from pathlib import Path
from typing import TypedDict, cast

import pytest

from tests.workflow_harness import run_script

SCRIPT = Path(__file__).parent.parent / "workflows" / "implement-tickets.js"


class Call(TypedDict):
    label: str
    prompt: str


class Run(TypedDict):
    report: dict[str, object]
    calls: list[Call]


def task(task_id: str, skip_reason: str = "") -> dict[str, object]:
    return {"id": task_id, "title": f"Title of {task_id}", "acceptance": ["It works"], "skipReason": skip_reason}


def build(status: str = "committed", *, finishes: bool = True, worktree: str = "/work/wt") -> dict[str, object]:
    return {
        "status": status,
        "branch": "task-1-x" if worktree else "",
        "worktree": worktree,
        "finishesTask": finishes,
        "summary": "s",
        "questions": [],
    }


PUSHED = {"pushed": True, "mainSha": "abc", "reason": ""}
NOT_PUSHED = {"pushed": False, "mainSha": "", "reason": "conflict in a.py"}


def run(
    tmp_path: Path,
    tasks: list[dict[str, object]],
    answers: dict[str, object] | None = None,
    args: dict[str, object] | None = None,
) -> Run:
    canned: dict[str, object] = {
        "tasks:query": {"tasks": tasks, "problem": ""},
        "plan:overlaps": {"run": [], "deferred": []},
        "build:": build(),
        "review:": "no findings",
        "merge:": PUSHED,
        "hand-back:": PUSHED,
    }
    return cast("Run", run_script(SCRIPT, tmp_path, canned | (answers or {}), args or {}))


def labels(result: Run) -> list[str]:
    return [call["label"] for call in result["calls"]]


def prompt_to(result: Run, label: str) -> str:
    return next(call["prompt"] for call in result["calls"] if call["label"] == label)


def test_builds_only_tasks_without_a_skip_reason(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1"), task("TASK-2", "blocked by TASK-1")])

    assert labels(result) == ["tasks:query", "plan:overlaps", "build:TASK-1", "review:TASK-1", "merge:TASK-1"]
    assert result["report"]["skipped"] == ["TASK-2"]


def test_deferred_task_is_not_built(tmp_path: Path) -> None:
    plan = {"run": [], "deferred": [{"id": "TASK-2", "reason": "needs TASK-1"}]}

    result = run(tmp_path, [task("TASK-1"), task("TASK-2")], {"plan:overlaps": plan})

    assert "build:TASK-1" in labels(result)
    assert "build:TASK-2" not in labels(result)


@pytest.mark.parametrize("status", ["needs_human", "failed"])
def test_stopped_build_is_handed_back_without_a_merge(tmp_path: Path, status: str) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": build(status)})

    assert labels(result)[2:] == ["build:TASK-1", "hand-back:TASK-1"]


def test_failed_merge_is_handed_back_with_its_reason(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"merge:": NOT_PUSHED})

    assert "conflict in a.py" in prompt_to(result, "hand-back:TASK-1")


def test_task_another_session_holds_is_left_alone(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": build("failed", worktree="")})

    assert labels(result)[-1] == "build:TASK-1"


def test_partly_built_task_goes_back_to_the_queue(tmp_path: Path) -> None:
    prompt = prompt_to(run(tmp_path, [task("TASK-1")], {"build:": build(finishes=False)}), "merge:TASK-1")

    assert '-s "To Do" --clear-assignees' in prompt
    assert "-s Done" not in prompt


def test_query_keeps_the_build_order(tmp_path: Path) -> None:
    prompt = prompt_to(run(tmp_path, []), "tasks:query")

    assert "in the order that the command lists them" in prompt


def test_milestone_and_parent_narrow_the_query(tmp_path: Path) -> None:
    prompt = prompt_to(run(tmp_path, [], args={"milestone": "v2", "parent": "TASK-5"}), "tasks:query")

    assert '--json --milestone "v2" --parent TASK-5`' in prompt
