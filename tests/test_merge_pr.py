from __future__ import annotations

import json
from dataclasses import dataclass, field
from urllib.parse import quote

import pytest

from tests.script_loader import load_script

mp = load_script("skills/ship/merge-pr/scripts/merge_pr.py")
GH_REPO = "octo/widgets"
CHECK = "ci (build)"


def pull(**changes: object) -> object:
    fields: dict[str, object] = {
        "number": 7,
        "title": "fix(chat): keep the draft",
        "state": "open",
        "merged": False,
        "draft": False,
        "head_sha": "abc123",
        "mergeable_state": "clean",
        "base": "trunk",
        "approved": True,
    } | changes
    return mp.Pull(**fields)


PASSED = mp.Check(CHECK, "completed", "success")


@pytest.mark.parametrize(
    ("changes", "checks", "expected"),
    [
        pytest.param({"merged": True, "state": "closed"}, [PASSED], mp.Step("done", "merged"), id="merged"),
        pytest.param({"state": "closed"}, [PASSED], mp.Step("stop", "closed without merging"), id="closed"),
        pytest.param({"draft": True}, [PASSED], mp.Step("stop", "still a draft"), id="draft"),
        pytest.param(
            {"mergeable_state": "dirty"},
            [PASSED],
            mp.Step("stop", "conflicts with trunk; merge trunk in and resolve them"),
            id="conflicts_need_a_person",
        ),
        pytest.param(
            {"mergeable_state": "blocked", "approved": False},
            [mp.Check(CHECK, "in_progress", None)],
            mp.Step("stop", "needs an approving review"),
            id="unapproved_stops_before_ci_ends",
        ),
        pytest.param(
            {"mergeable_state": "behind"},
            [mp.Check(CHECK, "in_progress", None)],
            mp.Step("update", "behind trunk", head_sha="abc123"),
            id="behind_updates_before_ci_ends",
        ),
        pytest.param(
            {"mergeable_state": "unknown"},
            [PASSED],
            mp.Step("wait", "GitHub is still checking the branch against trunk"),
            id="unknown_waits_even_when_ci_passed",
        ),
        pytest.param({"mergeable_state": "blocked"}, [], mp.Step("wait", f"{CHECK} not started"), id="no_ci_run_yet"),
        pytest.param(
            {"mergeable_state": "blocked"},
            [mp.Check(CHECK, "queued", None)],
            mp.Step("wait", f"{CHECK} queued"),
            id="ci_running",
        ),
        pytest.param(
            {}, [mp.Check(CHECK, "completed", "failure")], mp.Step("stop", f"{CHECK} failure"), id="ci_failed"
        ),
        pytest.param({}, [mp.Check(CHECK, "completed", None)], mp.Step("stop", f"{CHECK} ended"), id="no_conclusion"),
        pytest.param(
            {},
            [PASSED],
            mp.Step("merge", "CI passed", head_sha="abc123", title="fix(chat): keep the draft (#7)"),
            id="passed_merges_with_the_number_in_the_title",
        ),
    ],
)
def test_next_step_required_check(changes: dict[str, object], checks: list[object], expected: object) -> None:
    assert mp.next_step(pull(**changes), (CHECK,), checks) == expected


def test_next_step_other_checks_are_ignored_when_one_is_required() -> None:
    checks = [mp.Check("lint", "completed", "failure"), PASSED]
    assert mp.next_step(pull(), (CHECK,), checks).action == "merge"


def test_next_step_newest_run_of_a_rerun_check_counts() -> None:
    checks = [PASSED, mp.Check(CHECK, "completed", "failure")]
    assert mp.next_step(pull(), (CHECK,), checks).action == "merge"


@pytest.mark.parametrize(
    ("checks", "expected"),
    [
        pytest.param([mp.Check("lint", "completed", "skipped"), PASSED], "merge", id="skipped_passes"),
        pytest.param([PASSED, mp.Check("lint", "in_progress", None)], "wait", id="any_running_waits"),
        pytest.param([PASSED, mp.Check("lint", "completed", "cancelled")], "stop", id="any_failed_stops"),
    ],
)
def test_next_step_no_required_checks_waits_for_every_check(checks: list[object], expected: str) -> None:
    assert mp.next_step(pull(), (), checks).action == expected


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (f'Required status check "{CHECK}" is expected.', "update"),
        ("Head branch is not up to date with the base branch", "update"),
        ("Head branch was modified. Review and try the merge again.", "retry"),
        ("Base branch was modified. Review and try the merge again.", "retry"),
        ("At least 1 approving review is required", "stop"),
    ],
)
def test_after_merge_error(message: str, expected: str) -> None:
    assert mp.after_merge_error(message) == expected


@pytest.mark.parametrize(
    ("arg", "number"), [("12", 12), ("#34", 34), (f"https://github.com/{GH_REPO}/pull/5/files", 5)]
)
def test_parse_pull_number(arg: str, number: int) -> None:
    assert mp.parse_pull_number(arg, GH_REPO) == number


@pytest.mark.parametrize(
    ("arg", "error"), [("seven", "Expected a PR number"), ("https://github.com/octo/other/pull/5", "pass --repo")]
)
def test_parse_pull_number_bad_arg_raises(arg: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        mp.parse_pull_number(arg, GH_REPO)


def test_main_no_args_prints_usage(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        mp.main(["--repo", GH_REPO])
    assert exited.value.code == 2
    assert "PR" in capsys.readouterr().err


Json = dict[str, object]

OPEN: Json = {
    "number": 7,
    "title": "t",
    "state": "open",
    "merged": False,
    "draft": False,
    "head": {"sha": "abc"},
    "base": {"ref": "trunk"},
}
PASSED_RUN: Json = {"name": CHECK, "status": "completed", "conclusion": "success"}
RULES: list[Json] = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": CHECK}]}}]


@dataclass
class FakeGh:
    pulls: list[dict[str, object]]
    runs: list[dict[str, object] | None]
    merges: list[str | None]
    update_error: str | None = None
    approved: bool = True
    rules: list[dict[str, object]] = field(default_factory=lambda: RULES)
    statuses: list[dict[str, object]] = field(default_factory=list)
    fail_all: str | None = None
    calls: list[str] = field(default_factory=list)
    sent: list[list[str]] = field(default_factory=list)

    def __call__(self, args: list[str]) -> str:
        path = next((arg for arg in args if arg.startswith("repos/")), "")
        self.calls.append(f"{args[1]} {path}" if args[0] == "-X" else f"GET {path}")
        self.sent.append(args)
        if self.fail_all is not None:
            raise mp.GhError(self.fail_all)
        return self._write(path) if args[0] == "-X" else self._read(path)

    def _write(self, path: str) -> str:
        error = self.update_error
        if path.endswith("/merge"):
            error = self.merges.pop(0) if self.merges else "unexpected merge"
        if error is not None:
            raise mp.GhError(error)
        return "{}"

    def _read(self, path: str) -> str:
        if "/protection/" in path:
            raise mp.GhError("HTTP 404: Branch not protected")
        if "/check-runs" in path:
            run = self.runs.pop(0) if self.runs else None
            return json.dumps({"check_runs": [] if run is None else [run]})
        state = "APPROVED" if self.approved else "CHANGES_REQUESTED"
        reviews = [{"state": state, "user": {"login": "ana"}}, {"state": "COMMENTED", "user": {"login": "ana"}}]
        replies = {"/rules/branches/": self.rules, "/reviews": reviews, "/status": {"statuses": self.statuses}}
        reply = next((value for part, value in replies.items() if part in path), None)
        return json.dumps(reply if reply is not None else (self.pulls.pop(0) if self.pulls else None))


def make_io(gh: FakeGh, *, max_polls: int = 5, logs: list[str] | None = None, checks: tuple[str, ...] = ()) -> object:
    log = (logs if logs is not None else []).append
    return mp.Io(gh, lambda _: None, log, GH_REPO, checks=checks, poll_seconds=1, max_polls=max_polls)


def puts(gh: FakeGh) -> list[str]:
    return [call for call in gh.calls if call.startswith("PUT")]


def test_merge_pr_behind_then_ci_passes_updates_then_merges() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "behind"}, OPEN | {"head": {"sha": "def"}, "mergeable_state": "clean"}],
        [None, PASSED_RUN],
        [None],
    )

    assert mp.merge_pr(make_io(gh), 7) is True
    assert puts(gh) == [f"PUT repos/{GH_REPO}/pulls/7/update-branch", f"PUT repos/{GH_REPO}/pulls/7/merge"]


def test_merge_pr_ci_passed_squashes_with_an_empty_commit_body() -> None:
    gh = FakeGh([OPEN | {"mergeable_state": "clean"}], [PASSED_RUN], [None])

    assert mp.merge_pr(make_io(gh), 7) is True
    merge = next(args for args in gh.sent if "PUT" in args)
    assert {"merge_method=squash", "commit_message=", "commit_title=t (#7)", "sha=abc"} <= set(merge)


def test_merge_pr_merge_refused_as_behind_updates_the_branch_and_polls_again() -> None:
    gh = FakeGh(
        [
            OPEN | {"mergeable_state": "blocked"},
            OPEN | {"merged": True, "state": "closed", "mergeable_state": "unknown"},
        ],
        [PASSED_RUN, PASSED_RUN],
        [f'Required status check "{CHECK}" is expected.'],
    )

    assert mp.merge_pr(make_io(gh), 7) is True
    assert f"PUT repos/{GH_REPO}/pulls/7/update-branch" in gh.calls


def test_merge_pr_merge_refused_as_behind_then_update_refused_stops_after_one_try() -> None:
    blocked: Json = OPEN | {"mergeable_state": "blocked"}
    expected = f'Required status check "{CHECK}" is expected.'
    gh = FakeGh(
        [blocked, blocked],
        [PASSED_RUN, PASSED_RUN],
        [expected, expected],
        update_error="There are no new commits on the base branch.",
    )

    assert mp.merge_pr(make_io(gh), 7) is False
    assert len([call for call in gh.calls if call.endswith("/merge")]) == 1


def test_merge_pr_merge_refused_for_another_reason_stops() -> None:
    gh = FakeGh([OPEN | {"mergeable_state": "blocked"}], [PASSED_RUN], ["At least 1 approving review is required"])

    assert mp.merge_pr(make_io(gh), 7) is False


def test_merge_pr_merge_raced_by_a_push_retries() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "clean"}, OPEN | {"mergeable_state": "clean"}],
        [PASSED_RUN, PASSED_RUN],
        ["Head branch was modified. Review and try the merge again.", None],
    )

    assert mp.merge_pr(make_io(gh), 7) is True
    assert len([call for call in gh.calls if call.endswith("/merge")]) == 2


def test_merge_pr_ci_never_ends_gives_up_after_max_polls_reads() -> None:
    running: Json = OPEN | {"mergeable_state": "blocked"}
    logs: list[str] = []
    gh = FakeGh(
        [running, running, running],
        [
            {"name": CHECK, "status": "in_progress", "conclusion": None},
            {"name": CHECK, "status": "queued"} | {"conclusion": None},
            None,
        ],
        [],
    )

    assert mp.merge_pr(make_io(gh, max_polls=3, logs=logs), 7) is False
    assert len([call for call in gh.calls if call.endswith("/pulls/7")]) == 3
    assert logs[-1].startswith("#7: gave up after")


def test_merge_pr_blocked_without_an_approval_stops_without_waiting_on_ci() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "blocked"}],
        [{"name": CHECK, "status": "in_progress", "conclusion": None}],
        [],
        approved=False,
    )

    assert mp.merge_pr(make_io(gh), 7) is False
    assert len([call for call in gh.calls if call.endswith("/pulls/7")]) == 1
    assert puts(gh) == []


def test_merge_pr_ci_failed_stops_without_a_merge() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "blocked"}], [{"name": CHECK, "status": "completed", "conclusion": "failure"}], []
    )

    assert mp.merge_pr(make_io(gh), 7) is False
    assert puts(gh) == []


def test_merge_pr_update_refused_logs_it_and_reads_the_pr_again() -> None:
    logs: list[str] = []
    gh = FakeGh(
        [OPEN | {"mergeable_state": "behind"}, OPEN | {"mergeable_state": "dirty"}],
        [None, None],
        [],
        update_error="merge conflict",
    )

    assert mp.merge_pr(make_io(gh, logs=logs), 7) is False
    assert "#7: update refused: merge conflict" in logs


def test_merge_pr_gh_read_fails_stops_this_pr_and_logs_the_error_text() -> None:
    logs: list[str] = []
    gh = FakeGh([], [], [], fail_all="HTTP 502: Bad Gateway")

    assert mp.merge_pr(make_io(gh, logs=logs), 7) is False
    assert logs == ["#7: stop (could not read the PR: HTTP 502: Bad Gateway)"]


def test_merge_pr_reads_required_checks_from_the_base_branch_rules_once() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "blocked"}, OPEN | {"mergeable_state": "clean"}],
        [{"name": CHECK, "status": "queued", "conclusion": None}, PASSED_RUN],
        [None],
    )

    assert mp.merge_pr(make_io(gh), 7) is True
    assert gh.calls.count(f"GET repos/{GH_REPO}/rules/branches/trunk") == 1


def test_merge_pr_check_flag_overrides_the_rules() -> None:
    logs: list[str] = []
    gh = FakeGh([OPEN | {"mergeable_state": "clean"}], [PASSED_RUN], [], rules=[])

    assert mp.merge_pr(make_io(gh, max_polls=1, logs=logs, checks=("deploy",)), 7) is False
    assert logs[0] == "#7: wait (deploy not started)"
    assert not any("/rules/" in call for call in gh.calls)


def test_merge_pr_failed_commit_status_stops() -> None:
    gh = FakeGh(
        [OPEN | {"mergeable_state": "clean"}],
        [None],
        [],
        rules=[],
        statuses=[{"context": "cloud-build", "state": "error"}],
    )

    assert mp.merge_pr(make_io(gh), 7) is False
    assert puts(gh) == []


def test_merge_pr_base_branch_is_url_encoded_in_the_rules_path() -> None:
    gh = FakeGh([OPEN | {"base": {"ref": "release/1"}, "merged": True, "mergeable_state": "clean"}], [], [])

    mp.merge_pr(make_io(gh), 7)
    assert f"GET repos/{GH_REPO}/rules/branches/{quote('release/1', safe='')}" in gh.calls
