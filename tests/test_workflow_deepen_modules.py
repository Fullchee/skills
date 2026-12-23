import json
import subprocess
from pathlib import Path
from typing import TypedDict, cast

import pytest

SCRIPT = Path(__file__).parent.parent / "workflows" / "deepen-modules.js"

DEFAULT_ARGS: dict[str, object] = {"issue": 1, "maxRounds": 2}

# Replays canned agent answers by the longest matching label prefix, then prints the workflow's return value.
HARNESS = """
const answers = __ANSWERS__;
const calls = [];
const agent = async (prompt, { label }) => {
  calls.push({ label, prompt });
  const key = Object.keys(answers).sort((a, b) => b.length - a.length).find((k) => label.startsWith(k));
  return answers[key];
};
const phase = () => {};
const log = () => {};
const args = __ARGS__;
(async () => {
__BODY__
})().then((report) => console.log(JSON.stringify({ report, calls })));
"""


class Call(TypedDict):
    label: str
    prompt: str


class Titled(TypedDict):
    title: str


class Report(TypedDict):
    strong: list[Titled]
    leftOver: list[Titled]
    stoppedBecause: str
    notStrong: list[Titled]
    dropped: list[Titled]
    implemented: list[Titled]


class Run(TypedDict):
    report: Report
    calls: list[Call]


def run_workflow(tmp_path: Path, answers: dict[str, object], args: dict[str, object]) -> Run:
    body = SCRIPT.read_text().replace("export const meta", "const meta", 1)
    harness = tmp_path / "harness.js"
    harness.write_text(
        HARNESS.replace("__ANSWERS__", json.dumps(answers))
        .replace("__ARGS__", json.dumps(args))
        .replace("__BODY__", body)
    )

    result = subprocess.run(["node", harness], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    return cast("Run", json.loads(result.stdout))


def calls_to(run: Run, label: str) -> list[Call]:
    return [call for call in run["calls"] if call["label"].startswith(label)]


def prompts_to(run: Run, label: str) -> list[str]:
    return [call["prompt"] for call in calls_to(run, label)]


def titles(items: list[Titled]) -> list[str]:
    return [item["title"] for item in items]


def candidate(title: str, strength: str, evidence: str = "fea7001") -> dict[str, object]:
    return {
        "title": title,
        "files": [],
        "problem": "",
        "solution": "",
        "benefits": "",
        "strength": strength,
        "adrConflict": "",
        "evidence": [{"commit": evidence, "pain": "p"}] if evidence else [],
        "ratingReason": f"why {title} is {strength}",
    }


EVIDENCE = {"error": "", "since": "", "commits": [{"sha": "fea7001", "subject": "feat: add a parser"}]}
IMPLEMENTED = {"status": "implemented", "commit": "abc", "summary": "s", "reason": ""}
REJECTED = {"status": "rejected", "commit": "", "summary": "", "reason": "needs a person"}

STACKED_PRS = {
    "stacked": True,
    "prs": [
        {"url": "https://example.test/pr/1", "branch": "1-deepen-1-merge"},
        {"url": "https://example.test/pr/2", "branch": "1-deepen-2-split"},
    ],
}


def answers_for(
    round1: list[dict[str, object]], round2: list[dict[str, object]], outcome: dict[str, str]
) -> dict[str, object]:
    return {
        "setup:evidence": EVIDENCE,
        "setup:worktree": {"worktree": "/work/wt", "branch": "1-deepen-modules", "head": "base"},
        "explore:round-1": {"candidates": round1},
        "explore:round-2": {"candidates": round2},
        "implement:": outcome,
        "restore:": "",
        "issue:": "",
        "pr:": STACKED_PRS,
        "review:": "tables",
    }


def test_strong_candidate_without_a_listed_commit_is_not_implemented(tmp_path: Path) -> None:
    answers = answers_for(
        [candidate("Merge parsers", "Strong", evidence=""), candidate("Split cli", "Strong", evidence="0ld0000")],
        [],
        IMPLEMENTED,
    )

    run = run_workflow(tmp_path, answers, DEFAULT_ARGS)

    assert calls_to(run, "implement:") == []
    assert titles(run["report"]["notStrong"]) == ["Merge parsers", "Split cli"]


def test_full_sha_matches_its_listed_short_sha(tmp_path: Path) -> None:
    answers = answers_for([candidate("Merge parsers", "Strong", evidence="fea7001" + "0" * 33)], [], IMPLEMENTED)

    assert titles(run_workflow(tmp_path, answers, DEFAULT_ARGS)["report"]["implemented"]) == ["Merge parsers"]


def test_no_new_feat_or_fix_commits_stops_before_the_worktree(tmp_path: Path) -> None:
    answers = {
        **answers_for([candidate("Merge parsers", "Strong")], [], IMPLEMENTED),
        "setup:evidence": {"error": "", "since": "abc1234", "commits": []},
    }

    run = run_workflow(tmp_path, answers, DEFAULT_ARGS)

    assert [call["label"] for call in run["calls"]] == ["setup:evidence"]
    assert run["report"]["stoppedBecause"] == "no feat or fix commits since abc1234"


def test_failed_evidence_lookup_is_an_error_not_an_empty_run(tmp_path: Path) -> None:
    answers = {**answers_for([], [], IMPLEMENTED), "setup:evidence": {**EVIDENCE, "error": "no network", "commits": []}}

    with pytest.raises(AssertionError, match="no network"):
        run_workflow(tmp_path, answers, DEFAULT_ARGS)


def test_fourth_strong_candidate_is_left_over(tmp_path: Path) -> None:
    answers = answers_for([candidate(name, "Strong") for name in ("A", "B", "C", "D")], [], IMPLEMENTED)

    run = run_workflow(tmp_path, answers, {**DEFAULT_ARGS, "maxRounds": 1})

    assert titles(run["report"]["implemented"]) == ["A", "B", "C"]
    assert titles(run["report"]["leftOver"]) == ["D"]
    assert "- Strong, not started: D (why D is Strong)" in prompts_to(run, "issue:")[0]


def test_weaker_candidate_cannot_become_strong_in_a_later_round(tmp_path: Path) -> None:
    answers = answers_for(
        [candidate("Merge parsers", "Strong"), candidate("Split cli", "Speculative")],
        [candidate("Split cli", "Strong")],
        IMPLEMENTED,
    )

    run = run_workflow(tmp_path, answers, DEFAULT_ARGS)

    assert titles(run["report"]["implemented"]) == ["Merge parsers"]
    assert "- judged Speculative: Split cli" in prompts_to(run, "explore:round-2")[0]


def test_default_run_explores_once(tmp_path: Path) -> None:
    answers = answers_for([candidate("Merge parsers", "Strong")], [candidate("Split cli", "Strong")], IMPLEMENTED)

    run = run_workflow(tmp_path, answers, {})

    assert len(calls_to(run, "explore:")) == 1


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        pytest.param({}, "Find the last", id="default -> after the last run"),
        pytest.param({"focus": "parsers"}, "older commits count too", id="focus -> older commits too"),
        pytest.param({"focus": "parsers", "since": "abc1234"}, "<since> is abc1234", id="since wins over focus"),
    ],
)
def test_evidence_window_start(tmp_path: Path, args: dict[str, object], expected: str) -> None:
    run = run_workflow(tmp_path, answers_for([], [], IMPLEMENTED), {**DEFAULT_ARGS, **args})

    assert expected in prompts_to(run, "setup:evidence")[0]


def test_ship_main_marks_commits_so_the_next_run_starts_after_them(tmp_path: Path) -> None:
    answers = {
        **answers_for([candidate("Merge parsers", "Strong")], [], IMPLEMENTED),
        "merge:": {"pushed": True, "mainSha": "abc", "reason": ""},
    }

    run = run_workflow(tmp_path, answers, {"ship": "main"})

    assert "Deepen-Modules: " in prompts_to(run, "implement:")[0]
    assert "Deepen-Modules: " in prompts_to(run, "review:")[0]
    assert "--grep='^Deepen-Modules: '" in prompts_to(run, "setup:evidence")[0]


def test_since_must_be_a_commit_sha(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="since must be a commit SHA"):
        run_workflow(tmp_path, answers_for([], [], IMPLEMENTED), {**DEFAULT_ARGS, "since": "last week"})


def test_last_run_search_reads_every_page(tmp_path: Path) -> None:
    run = run_workflow(tmp_path, answers_for([], [], IMPLEMENTED), DEFAULT_ARGS)

    assert "gh api --paginate" in prompts_to(run, "setup:evidence")[0]


def test_evidence_command_lists_only_feat_and_fix_commits(tmp_path: Path) -> None:
    prompt = prompts_to(run_workflow(tmp_path, answers_for([], [], IMPLEMENTED), DEFAULT_ARGS), "setup:evidence")[0]
    command = next(line for line in prompt.splitlines() if line.startswith("`git log")).strip("`")
    log_filter = command.partition(" | ")[2]
    listed = [
        "abc1234 feat: add a parser",
        "abc1234 [DEV-1] fix(cli)!: stop the crash",
        "abc1234 [DEV-1] Fix crashes in feature flags",
    ]
    skipped = ["abc1234 [DEV-1] docs: fix a typo", "abc1234 refactor: fix the seams", "abc1234 Fixtures for the cli"]

    result = subprocess.run(
        ["bash", "-c", log_filter], input="\n".join(listed + skipped), capture_output=True, text=True, check=True
    )

    assert result.stdout.splitlines() == listed


def test_full_evidence_list_names_its_limit(tmp_path: Path) -> None:
    commits = [{"sha": f"{n:07x}", "subject": "fix: a crash"} for n in range(100)]
    answers = {
        **answers_for([candidate("Merge parsers", "Strong", evidence="")], [], IMPLEMENTED),
        "setup:evidence": {**EVIDENCE, "commits": commits},
    }

    run = run_workflow(tmp_path, answers, DEFAULT_ARGS)

    assert "cites no feat or fix commit among the newest 100 in the history" in prompts_to(run, "issue:")[0]


def test_left_over_candidate_is_offered_to_the_next_round(tmp_path: Path) -> None:
    round1 = [candidate(name, "Strong") for name in ("A", "B", "C", "D")]
    answers = answers_for(round1, [candidate("D", "Strong")], IMPLEMENTED)

    run = run_workflow(tmp_path, answers, DEFAULT_ARGS)

    assert "exactly the same title:\n- D\n" in prompts_to(run, "explore:round-2")[0]
    assert titles(run["report"]["implemented"]) == ["A", "B", "C", "D"]
    assert run["report"]["leftOver"] == []


def test_left_over_candidate_rerated_weaker_is_listed_once(tmp_path: Path) -> None:
    round1 = [candidate(name, "Strong") for name in ("A", "B", "C", "D")]
    answers = answers_for(round1, [candidate("D", "Speculative")], IMPLEMENTED)

    report = run_workflow(tmp_path, answers, DEFAULT_ARGS)["report"]

    assert titles(report["notStrong"]) == ["D"]
    assert report["leftOver"] == []
