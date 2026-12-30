from __future__ import annotations

import argparse
from datetime import datetime, timezone

import pytest

from tests.script_loader import load_script

rq = load_script("plugins/work/workflows/scripts/review_queue.py")

LOGIN = "me"
NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


def commit(sha: str, parent_count: int = 1, committed_at: str = "2026-12-03T10:00:00Z") -> object:
    return rq.Commit(sha, parent_count, committed_at)


def reviewed_at(sha: str, author: str = LOGIN) -> object:
    return rq.Comment(author, f"Looks fine.\n\n_Reviewed {sha} at Mon, Dec 21, 2026 at 5:30 PM EST._")


TWO_COMMITS = [commit("aaaaaaa1"), commit("bbbbbbb2")]


@pytest.mark.parametrize(
    ("commits", "comments", "expected"),
    [
        pytest.param([], [], ("skip", "no commits"), id="no commits -> skip"),
        pytest.param(
            [commit("aaaaaaa1", committed_at="2026-12-03T11:50:00Z")],
            [],
            ("skip", "pushed 10 min ago; may still be in progress"),
            id="head inside the quiet window -> skip, since its author may still be pushing",
        ),
        pytest.param(TWO_COMMITS, [], ("review", "never reviewed"), id="no review comment -> review"),
        pytest.param(
            TWO_COMMITS,
            [reviewed_at("bbbbbbb", "other")],
            ("review", "never reviewed"),
            id="someone else's review comment -> review",
        ),
        pytest.param(
            TWO_COMMITS, [reviewed_at("bbbbbbb")], ("skip", "reviewed at bbbbbbb"), id="reviewed at the head -> skip"
        ),
        pytest.param(
            TWO_COMMITS,
            [rq.Comment(LOGIN, "**Incomplete**: 0 fixed, 0 open.\n\n_Reviewed bbbbbbb at Mon, Dec 21, 2026._")],
            ("review", "never reviewed"),
            id="a pass did not run -> review again",
        ),
        pytest.param(
            TWO_COMMITS,
            [rq.Comment(LOGIN, "Reviewed at `bbbbbbb`")],
            ("skip", "reviewed at bbbbbbb"),
            id="older comment format -> skip",
        ),
        pytest.param(
            TWO_COMMITS,
            [reviewed_at("aaaaaaa")],
            ("review", "1 new commit(s) since review at aaaaaaa"),
            id="commits after the review -> review",
        ),
        pytest.param(
            [commit("aaaaaaa1"), commit("ccccccc3", parent_count=2)],
            [reviewed_at("aaaaaaa")],
            ("skip", "reviewed at aaaaaaa"),
            id="only a merge of main after the review -> skip",
        ),
        pytest.param(
            TWO_COMMITS,
            [reviewed_at("aaaaaaa"), reviewed_at("bbbbbbb")],
            ("skip", "reviewed at bbbbbbb"),
            id="reviewed at the head after an older review -> skip",
        ),
        pytest.param(
            TWO_COMMITS,
            [reviewed_at("bbbbbbb"), reviewed_at("aaaaaaa")],
            ("skip", "reviewed at bbbbbbb"),
            id="an older review comment edited after a newer one -> skip, since the newest reviewed commit wins",
        ),
        pytest.param(
            TWO_COMMITS,
            [reviewed_at("ddddddd")],
            ("review", "reviewed commit ddddddd is no longer on the branch"),
            id="reviewed commit gone after a force push -> review",
        ),
    ],
)
def test_decide(commits: list[object], comments: list[object], expected: tuple[str, str]) -> None:
    decision = rq.decide(commits, comments, login=LOGIN, now=NOW, quiet_minutes=15)

    assert (decision.status, decision.reason) == expected


PR = rq.OpenPullRequest(7, "b", "t", LOGIN)


@pytest.mark.parametrize(
    ("pr", "numbers", "expected"),
    [
        pytest.param(PR, [], True, id="my PR, no numbers given"),
        pytest.param(rq.OpenPullRequest(7, "b", "t", "other"), [], False, id="someone else's PR"),
        pytest.param(PR, [3, 7], True, id="my PR among the numbers given"),
        pytest.param(PR, [3], False, id="my PR not among the numbers given"),
    ],
)
def test_is_mine(pr: object, numbers: list[int], expected: bool) -> None:
    assert rq.is_mine(pr, login=LOGIN, numbers=numbers) is expected


def test_to_queue_keeps_review_details_and_only_number_and_reason_for_skips() -> None:
    review = (rq.OpenPullRequest(1, "a", "A", LOGIN), rq.Decision("review", "never reviewed"))
    skip = (rq.OpenPullRequest(2, "b", "B", LOGIN), rq.Decision("skip", "no commits"))

    assert rq.to_queue([review, skip]) == {
        "review": [{"number": 1, "branch": "a", "title": "A", "reason": "never reviewed"}],
        "skipped": [{"number": 2, "reason": "no commits"}],
    }


def test_parse_quiet_minutes_reads_a_number_of_minutes() -> None:
    assert rq.parse_quiet_minutes("15") == 15


@pytest.mark.parametrize("value", ["15m", "abc", "-1", "inf", "nan"])
def test_parse_quiet_minutes_rejects_anything_else_so_the_window_never_turns_off_silently(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="--quiet-minutes"):
        rq.parse_quiet_minutes(value)


def test_build_queue_reads_the_current_repo_and_only_my_prs(monkeypatch: pytest.MonkeyPatch) -> None:
    texts = {
        ("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"): "o/r",
        ("api", "user", "--jq", ".login"): LOGIN,
    }
    lines = {
        "repos/o/r/pulls?state=open&per_page=100": [
            {"number": 1, "branch": "a", "title": "A", "author": LOGIN},
            {"number": 2, "branch": "b", "title": "B", "author": "other"},
        ],
        "repos/o/r/pulls/1/commits?per_page=100": [
            {"sha": "aaaaaaa1", "parent_count": 1, "committed_at": "2026-12-03T10:00:00Z"}
        ],
        "repos/o/r/issues/1/comments?per_page=100": [],
    }
    monkeypatch.setattr(rq, "gh_text", lambda *args: texts[args])
    monkeypatch.setattr(rq, "gh_lines", lambda path, jq: lines[path])

    queue = rq.build_queue(quiet_minutes=15, numbers=[], now=NOW)

    assert queue == {"review": [{"number": 1, "branch": "a", "title": "A", "reason": "never reviewed"}], "skipped": []}
