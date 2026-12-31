from __future__ import annotations

import json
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
REVIEWED = {"ready": True, "reason": "", "fixed": [], "unfixed": ["slow query in b.py"], "dismissed": []}
API_ERROR = {"throws": "API Error: Connection refused"}
ON_MAIN = {"onMain": True, "mainSha": "abc", "gaps": []}
NOT_ON_MAIN = {"onMain": False, "mainSha": "", "gaps": []}


def rounds(*tasks: list[dict[str, object]]) -> dict[str, object]:
    return {"rounds": [{"tasks": found, "problem": ""} for found in tasks]}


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
        "review:": REVIEWED,
        "merge:": PUSHED,
        "verify:": ON_MAIN,
        "hand-back:": PUSHED,
    }
    return cast("Run", run_script(SCRIPT, tmp_path, canned | (answers or {}), args or {}))


def labels(result: Run) -> list[str]:
    return [call["label"] for call in result["calls"]]


def prompt_to(result: Run, label: str) -> str:
    return next(call["prompt"] for call in result["calls"] if call["label"] == label)


def test_builds_only_tasks_without_a_skip_reason(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1"), task("TASK-2", "blocked by TASK-1")])

    assert labels(result) == [
        "tasks:query",
        "plan:overlaps",
        "build:TASK-1",
        "review:TASK-1",
        "merge:TASK-1",
        "verify:TASK-1",
        "tasks:query",
    ]
    assert result["report"]["skipped"] == ["TASK-2"]


def test_deferred_task_waits_for_the_next_round(tmp_path: Path) -> None:
    defer = {"run": [], "deferred": [{"id": "TASK-2", "reason": "needs TASK-1"}]}
    plans = {"rounds": [defer, {"run": [], "deferred": []}]}

    called = labels(run(tmp_path, [task("TASK-1"), task("TASK-2")], {"plan:overlaps": plans}))

    assert called.index("verify:TASK-1") < called.index("build:TASK-2")


def test_plan_that_defers_everything_ends_the_run(tmp_path: Path) -> None:
    plan = {"run": [], "deferred": [{"id": "TASK-1", "reason": "unclear"}]}

    result = run(tmp_path, [task("TASK-1")], {"plan:overlaps": plan})

    assert labels(result) == ["tasks:query", "plan:overlaps"]
    assert result["report"]["notReached"] == ["TASK-1"]


def test_task_unblocked_by_a_landing_is_built_in_the_same_run(tmp_path: Path) -> None:
    found = rounds([task("TASK-1"), task("TASK-2", "blocked by TASK-1")], [task("TASK-2")])

    result = run(tmp_path, [], {"tasks:query": found})

    assert "merge:TASK-2" in labels(result)
    assert result["report"]["skipped"] == []


def test_max_caps_builds_across_rounds(tmp_path: Path) -> None:
    result = run(tmp_path, [task(f"TASK-{n}") for n in range(1, 5)], args={"max": 3, "parallel": 2})

    assert [name for name in labels(result) if name.startswith("build:")] == [f"build:TASK-{n}" for n in (1, 2, 3)]
    assert result["report"]["notReached"] == ["TASK-4"]


def test_failed_later_pick_keeps_the_report(tmp_path: Path) -> None:
    found = {"rounds": [{"tasks": [task("TASK-1")], "problem": ""}, {"tasks": [], "problem": "CLI broke"}]}

    result = run(tmp_path, [], {"tasks:query": found})

    assert len(cast("list[object]", result["report"]["built"])) == 1


def test_named_tasks_are_not_queried_again_once_built(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], args={"tasks": ["TASK-1"]})

    assert labels(result).count("tasks:query") == 1


@pytest.mark.parametrize("review", [None, API_ERROR, REVIEWED | {"ready": False, "reason": "data loss in c.py"}])
def test_branch_that_did_not_pass_review_is_handed_back(tmp_path: Path, review: object) -> None:
    result = run(tmp_path, [task("TASK-1")], {"review:": review})

    assert labels(result)[3:] == ["review:TASK-1", "hand-back:TASK-1", "tasks:query"]


def test_merge_agent_gets_the_build_summary_and_review_findings(tmp_path: Path) -> None:
    built = build() | {"summary": "Added the screen"}

    prompt = prompt_to(run(tmp_path, [task("TASK-1")], {"build:": built}), "merge:TASK-1")

    assert "Added the screen" in prompt
    assert "slow query in b.py" in prompt


@pytest.mark.parametrize("dead", [None, API_ERROR])
def test_dead_build_agent_has_its_claim_released(tmp_path: Path, dead: object) -> None:
    released = {"released": True, "worktree": "/work/dead", "note": "two commits"}

    result = run(tmp_path, [task("TASK-1")], {"build:": dead, "release:": released})

    assert labels(result)[2:] == ["build:TASK-1", "release:TASK-1"] * 2 + ["tasks:query"]
    assert "/work/dead" in json.dumps(result["report"])


def test_second_builder_finishes_the_work_of_a_dead_one(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": {"rounds": [API_ERROR, build()]}})

    assert "merge:TASK-1" in labels(result)


@pytest.mark.parametrize("merged", [PUSHED, None, API_ERROR])
def test_work_missing_from_main_is_handed_back(tmp_path: Path, merged: object) -> None:
    result = run(tmp_path, [task("TASK-1")], {"merge:": merged, "verify:": NOT_ON_MAIN})

    assert "hand-back:TASK-1" in labels(result)


def test_merge_agent_that_died_after_its_push_counts_as_landed(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"merge:": None})

    assert "hand-back:TASK-1" not in labels(result)


def test_build_review_and_merge_read_the_definition_of_done(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")])

    for label in ("build:TASK-1", "review:TASK-1", "merge:TASK-1"):
        assert "docs/agents/definition-of-done.md" in prompt_to(result, label)


@pytest.mark.parametrize("status", ["needs_human", "failed"])
def test_stopped_build_is_handed_back_without_a_merge(tmp_path: Path, status: str) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": build(status)})

    assert labels(result)[2:] == ["build:TASK-1", "hand-back:TASK-1", "tasks:query"]


def test_failed_merge_is_handed_back_with_its_reason(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"merge:": NOT_PUSHED})

    assert "conflict in a.py" in prompt_to(result, "hand-back:TASK-1")


def test_task_another_session_holds_is_left_alone(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": build("failed", worktree="")})

    assert labels(result)[2:] == ["build:TASK-1", "tasks:query"]


def test_partly_built_task_goes_back_to_the_queue(tmp_path: Path) -> None:
    result = run(tmp_path, [task("TASK-1")], {"build:": {"rounds": [build(finishes=False), build()]}})

    prompt = prompt_to(result, "merge:TASK-1")
    assert labels(result).count("build:TASK-1") == 2

    assert '-s "To Do" --clear-assignees' in prompt
    assert "-s Done" not in prompt


def test_partly_built_task_with_an_unmarked_heading_is_not_rebuilt(tmp_path: Path) -> None:
    gap = ON_MAIN | {"gaps": ["PR 1 has no check mark"]}

    result = run(tmp_path, [task("TASK-1")], {"build:": build(finishes=False), "verify:": gap})

    assert labels(result).count("build:TASK-1") == 1


def test_query_keeps_the_build_order(tmp_path: Path) -> None:
    prompt = prompt_to(run(tmp_path, []), "tasks:query")

    assert "in the order that the command lists them" in prompt


def test_milestone_and_parent_narrow_the_query(tmp_path: Path) -> None:
    prompt = prompt_to(run(tmp_path, [], args={"milestone": "v2", "parent": "TASK-5"}), "tasks:query")

    assert '--json --milestone "v2" --parent TASK-5`' in prompt
