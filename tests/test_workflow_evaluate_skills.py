from __future__ import annotations

import subprocess
from pathlib import Path
from typing import TypedDict, cast

import pytest

from tests.workflow_harness import run_script

WORKFLOWS = Path(__file__).parent.parent / "workflows"
SCRIPT = WORKFLOWS / "evaluate-skills.js"
SNAPSHOT = WORKFLOWS / "scripts" / "skill_snapshot.sh"

ARGS: dict[str, object] = {"tag": "t1", "skills": ["grilling"]}
CHECKS = 5


class Call(TypedDict, total=False):
    label: str
    prompt: str
    isolation: str


class Excluded(TypedDict):
    excluded: str


class Uninformative(TypedDict):
    check: str
    bothArmsAlways: str


class Summary(TypedDict):
    name: str
    verdict: str
    passRate: dict[str, dict[str, float]]
    wins: dict[str, int]
    uninformativeChecks: list[Uninformative]


class Report(TypedDict):
    summary: list[Summary]
    excluded: list[Excluded]
    runs: list[object]
    cost: list[object]


class Run(TypedDict):
    report: Report
    calls: list[Call]


def answer(text: str, *, read_skill: bool, **changes: object) -> dict[str, object]:
    return {"output": text, "loadedSkill": read_skill, "status": "done", "blockedBy": "", **changes}


def verdict(a: list[int], b: list[int], winner: str = "A", **changes: object) -> dict[str, object]:
    """Mark the numbered checks in `a` and `b` as passed, and the others as failed."""
    marks = [
        {"number": n, "a": {"pass": n in a, "evidence": "q"}, "b": {"pass": n in b, "evidence": "q"}}
        for n in range(1, CHECKS + 1)
    ]
    return {"checks": marks, "notAttempted": "neither", "winner": winner, "why": "w", **changes}


ANSWERS: dict[str, object] = {
    "setup:inputs": {"plan": "Add a cache."},
    "setup:versions": {"dir": "/tmp/versions", "error": ""},
    "with:": answer("WITH", read_skill=True),
    "without:": answer("WITHOUT", read_skill=False),
    "new:": answer("NEW", read_skill=True),
    "old:": answer("OLD", read_skill=True),
    "judge:": verdict([1, 2], [1]),
    "cost": {"rows": []},
}


def run(tmp_path: Path, answers: dict[str, object] | None = None, **args: object) -> Run:
    return cast("Run", run_script(SCRIPT, tmp_path, ANSWERS | (answers or {}), ARGS | args))


def prompt_to(result: Run, label: str) -> str:
    return next(call["prompt"] for call in result["calls"] if call["label"] == label)


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ({"with:": answer("", read_skill=True, status="blocked", blockedBy="no Read tool")}, "with: blocked: no Read"),
        ({"with:": answer("  ", read_skill=True)}, "with: returned an empty output"),
        ({"with:": answer("x", read_skill=False)}, "with: did not read the skill"),
        ({"without:": answer("x", read_skill=True)}, "without: read the skill it must do without"),
        ({"without:": {"throws": "API error"}}, "without: API error"),
        ({"without:": None}, "without: returned nothing"),
        ({"judge:": {"throws": "API error"}}, "judge: API error"),
        ({"judge:": verdict([1], [1], notAttempted="B")}, "without: did not attempt the task"),
        ({"judge:": verdict([1], [1], checks=[])}, "judge: skipped a check"),
    ],
)
def test_a_broken_run_is_listed_and_not_scored(tmp_path: Path, answers: dict[str, object], reason: str) -> None:
    report = run(tmp_path, answers)["report"]

    assert report["runs"] == []
    assert report["excluded"][0]["excluded"].startswith(reason)
    assert report["summary"] == [{"name": "grilling", "runs": 0, "verdict": "every run was excluded"}]


def test_marks_go_to_the_arm_that_earned_them_when_the_answers_swap_places(tmp_path: Path) -> None:
    # In rep 2 the skill's answer is B, so the judge's marks swap too.
    judge: dict[str, object] = {
        "judge:grilling#1": verdict([1, 2], [1], "A"),
        "judge:grilling#2": verdict([1], [1, 2], "B"),
    }
    result = run(tmp_path, judge, reps=2)

    assert "## Answer A\nWITHOUT" in prompt_to(result, "judge:grilling#2")
    summary = result["report"]["summary"][0]
    assert summary["passRate"] == {
        "with": {"mean": 0.4, "min": 0.4, "max": 0.4},
        "without": {"mean": 0.2, "min": 0.2, "max": 0.2},
    }
    assert summary["wins"] == {"with": 2, "without": 0, "tie": 0}


@pytest.mark.parametrize(
    ("reps", "rep_2", "expected"),
    [
        (1, verdict([1], [1, 2]), "too few runs to tell (1 of 3)"),
        (3, verdict([1], [1, 2]), "with is better"),
        (3, verdict([1, 2], [1]), "no clear difference"),
    ],
)
def test_the_verdict_needs_three_runs_whose_ranges_do_not_overlap(
    tmp_path: Path, reps: int, rep_2: dict[str, object], expected: str
) -> None:
    report = run(tmp_path, {"judge:grilling#2": rep_2}, reps=reps)["report"]

    assert report["summary"][0]["verdict"] == expected


def test_checks_that_never_tell_the_arms_apart_are_flagged(tmp_path: Path) -> None:
    flagged = run(tmp_path)["report"]["summary"][0]["uninformativeChecks"]

    # Check 1 passes for both, check 2 only for the skill, and 3 to 5 fail for both.
    assert [f["bothArmsAlways"] for f in flagged] == ["pass", "fail", "fail", "fail"]


def test_a_baseline_compares_the_two_versions_of_the_skill(tmp_path: Path) -> None:
    result = run(tmp_path, baseline="HEAD~1")

    assert "'HEAD~1' grilling" in prompt_to(result, "setup:versions")
    assert "/tmp/versions/new/grilling/SKILL.md" in prompt_to(result, "new:grilling#1")
    assert "/tmp/versions/old/grilling/SKILL.md" in prompt_to(result, "old:grilling#1")
    assert set(result["report"]["summary"][0]["passRate"]) == {"new", "old"}


@pytest.mark.parametrize(
    ("skills", "names"),
    [
        (["writing-for-agents"], ["writing-for-agents", "writing-for-agents/draft-skill"]),
        (["writing-for-agents/draft-skill"], ["writing-for-agents/draft-skill"]),
    ],
)
def test_each_case_of_a_skill_reports_on_its_own(tmp_path: Path, skills: list[str], names: list[str]) -> None:
    every_check = {"number": 0, "a": {"pass": True, "evidence": "q"}, "b": {"pass": True, "evidence": "q"}}
    judge = verdict([], [], checks=[every_check | {"number": n} for n in range(1, 10)])
    result = run(tmp_path, {"judge:": judge}, skills=skills, baseline="HEAD~1")

    assert [(s["name"], s["verdict"]) for s in result["report"]["summary"]] == [
        (name, "too few runs to tell (1 of 3)") for name in names
    ]
    assert prompt_to(result, "setup:versions").count("writing-for-agents") == 1


def test_agents_that_run_code_work_outside_the_owners_checkout(tmp_path: Path) -> None:
    calls = run(tmp_path)["calls"]

    isolated = [call["label"] for call in calls if call.get("isolation") == "worktree"]
    assert isolated == ["with:grilling#1", "without:grilling#1", "judge:grilling#1"]


def test_a_failed_cost_step_keeps_the_verdicts(tmp_path: Path) -> None:
    report = run(tmp_path, {"cost": {"throws": "API error"}})["report"]

    assert report["cost"] == []
    assert len(report["runs"]) == 1


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True)


@pytest.fixture
def skills_repo(tmp_path: Path) -> Path:
    skill = tmp_path / "skills" / "plan" / "grilling" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("old")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "--no-verify", "-m", "a")
    return tmp_path


def snapshot(repo: Path, ref: str, skill: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([SNAPSHOT, repo, ref, skill], capture_output=True, text=True, check=False)


def test_snapshot_copies_the_committed_and_the_edited_version(skills_repo: Path) -> None:
    (skills_repo / "skills" / "plan").rename(skills_repo / "skills" / "meta")
    (skills_repo / "skills" / "meta" / "grilling" / "SKILL.md").write_text("new")

    dest = Path(snapshot(skills_repo, "HEAD", "grilling").stdout.strip())

    assert (dest / "old" / "grilling" / "SKILL.md").read_text() == "old"
    assert (dest / "new" / "grilling" / "SKILL.md").read_text() == "new"


@pytest.mark.parametrize(
    ("ref", "skill", "error"),
    [
        ("HEAD", "grilling", "is the same now as at HEAD"),
        ("HEAD", "nope", "No skill nope at HEAD"),
        ("nope", "grilling", "No commit nope"),
    ],
)
def test_snapshot_refuses_when_there_is_nothing_to_compare(skills_repo: Path, ref: str, skill: str, error: str) -> None:
    result = snapshot(skills_repo, ref, skill)

    assert result.returncode == 1
    assert error in result.stderr
