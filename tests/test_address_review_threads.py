from __future__ import annotations

import json
import os
import runpy
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Union

import pytest

from tests.script_loader import REPO, load_script

SCRIPT = "skills/review/address-review/scripts/threads.py"
FIXTURES = Path(__file__).parent / "fixtures" / "address-review"
threads = load_script(SCRIPT)

PR_URL = "https://github.com/acme/app/pull/7"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


GhRules = dict[str, Union[str, Exception]]


class FakeGh:
    """Answers gh calls from (args -> stdout | GhError) rules, matched by substring of the joined args."""

    def __init__(self, rules: GhRules) -> None:
        self.rules = rules
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> str:
        self.calls.append(args)
        joined = " ".join(args)
        for key, out in self.rules.items():
            if key in joined:
                if isinstance(out, Exception):
                    raise out
                return out
        raise AssertionError(f"unexpected gh call: {args}")


InstallGh = Callable[[GhRules], FakeGh]


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> InstallGh:
    def install(rules: GhRules) -> FakeGh:
        fake = FakeGh(rules)
        monkeypatch.setattr(threads, "run", fake)
        return fake

    return install


def graphql_rules(**extra: str | Exception) -> GhRules:
    # Page 2 rule first: it is the only call carrying a cursor.
    return {
        "cursor=CUR1": fixture("threads_page2.json"),
        "api graphql": fixture("threads_page1.json"),
        **extra,
    }


# --- target parsing ---------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "kind", "ident"),
    [
        (PR_URL, "pr", None),
        (PR_URL + "/", "pr", None),
        (PR_URL + "#pullrequestreview-456", "review", 456),
        (PR_URL + "/files#discussion_r789", "comment", 789),
        (PR_URL + "?tab=x#discussion_r789", "comment", 789),
    ],
)
def test_parse_url(url: str, kind: str, ident: int | None) -> None:
    t = threads.parse_url(url)
    assert t == {
        "owner": "acme",
        "repo": "app",
        "number": 7,
        "kind": kind,
        "id": ident,
        "whole_pr": kind == "pr",
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/acme/app/issues/7",
        "acme/app#7",
        PR_URL + "#issuecomment-1",
        "not a url",
    ],
)
def test_parse_url_rejects(url: str) -> None:
    with pytest.raises(threads.TargetError, match="not a PR link"):
        threads.parse_url(url)


@pytest.mark.parametrize("url", [None, ""])
def test_resolve_target_from_branch(gh: InstallGh, url: str | None) -> None:
    gh({"pr view": json.dumps({"number": 7, "url": PR_URL})})
    assert threads.resolve_target(url)["number"] == 7


def test_resolve_target_no_pr(gh: InstallGh) -> None:
    gh({"pr view": threads.GhError("no pull requests found")})
    with pytest.raises(threads.TargetError, match="no PR found"):
        threads.resolve_target(None)


def test_resolve_target_url_skips_gh(gh: InstallGh) -> None:
    fake = gh({})
    assert threads.resolve_target(PR_URL)["kind"] == "pr"
    assert fake.calls == []


# --- pure filters -----------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Fix this", True),
        ("[no-bot] for me", False),
        ("🤖 done", False),
        ("a 🤖 inside", True),
    ],
)
def test_actionable(body: str, expected: bool) -> None:
    assert threads.actionable(body) is expected


def all_nodes() -> list[dict[str, object]]:
    pages = [json.loads(fixture(f"threads_page{i}.json")) for i in (1, 2)]
    return [n for p in pages for n in p["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"]]


@pytest.mark.parametrize(
    ("ids", "kept"),
    [
        (None, ["T_open", "T_followup"]),
        ([51], ["T_followup"]),
        ([41, 21], []),  # answered and resolved threads stay dropped
        ([999], []),
    ],
)
def test_filter_threads(ids: list[int] | None, kept: list[str]) -> None:
    assert [t["threadId"] for t in threads.filter_threads(all_nodes(), ids)] == kept


def test_filter_threads_shape() -> None:
    first = threads.filter_threads(all_nodes(), None)[0]
    assert first["comments"][0] == {
        "databaseId": 11,
        "author": "alice",
        "path": "a.py",
        "line": 3,
        "body": "Rename this",
        "diffHunk": "@@ a",
    }
    assert first["comments"][1]["author"] == "(deleted user)"


@pytest.mark.parametrize(
    ("bodies", "kept"),
    [
        (["a", "🤖 r\n\nre: a", "[no-bot] x", "b", "c"], ["b", "c"]),
        (["a", "b"], ["a", "b"]),
        (["a", "b", "🤖 r\n\nre: a\nre: b"], []),
        (["a", "b", "🤖 r\n\nre: b"], ["a"]),  # a reply answers only the comments it names
        (["a", "🤖 r"], ["a"]),
        (["a", "🤖 see re: a"], ["a"]),  # only whole "re: URL" lines count
        (["a", "re: a"], ["a", "re: a"]),  # only our own replies answer comments
        ([], []),
    ],
)
def test_filter_general(bodies: list[str], kept: list[str]) -> None:
    # Each comment's URL is its body, so a "re: <body>" line names it.
    comments = [{"author": {"login": "u"}, "body": b, "url": b} for b in bodies]
    assert [c["body"] for c in threads.filter_general(comments)] == kept


def thread_node(bodies: list[str], *, resolved: bool = False) -> dict[str, object]:
    return {"id": "T", "isResolved": resolved, "comments": {"nodes": [{"body": b} for b in bodies]}}


@pytest.mark.parametrize(
    ("node", "pending"),
    [
        (thread_node(["Fix", f"🤖 Fixed\n\n{threads.RESOLVE_MARK}"]), ["T"]),
        (thread_node(["Fix", f"🤖 Fixed\n\n{threads.RESOLVE_MARK}"], resolved=True), []),
        (thread_node(["Fix", "🤖 Not fixing: out of scope"]), []),
        (thread_node(["Fix", f"🤖 Fixed\n\n{threads.RESOLVE_MARK}", "Not quite"]), []),
        (thread_node([]), []),
    ],
)
def test_pending_resolve(node: dict[str, object], pending: list[str]) -> None:
    assert threads.pending_resolve([node]) == pending


def test_filter_general_fixture() -> None:
    got = threads.filter_general(json.loads(fixture("general_comments.json"))["comments"])
    assert got == [
        {"author": "(deleted user)", "body": "Typo in title", "url": "u4"},
        {"author": "alice", "body": "Also add docs", "url": "u5"},
    ]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Fixed in abc", "🤖 Fixed in abc"),
        ("🤖 Fixed", "🤖 Fixed"),
        ("🤖Fixed", "🤖 Fixed"),
        ("🤖  x", "🤖  x"),
    ],
)
def test_with_prefix(body: str, expected: str) -> None:
    assert threads.with_prefix(body) == expected


# --- fetch ------------------------------------------------------------------


def test_fetch_whole_pr_paginates(gh: InstallGh) -> None:
    fake = gh(graphql_rules(**{"pr view 7": fixture("general_comments.json")}))
    result = threads.fetch(threads.parse_url(PR_URL))
    assert [t["threadId"] for t in result["threads"]] == ["T_open", "T_followup"]
    assert [c["url"] for c in result["general_comments"]] == ["u4", "u5"]
    assert result["pending_resolve"] == []
    assert result["review_body"] is None
    graphql = [c for c in fake.calls if c[:2] == ["api", "graphql"]]
    assert len(graphql) == 2
    assert "cursor=CUR1" in graphql[1]


REVIEW_URL = PR_URL + "#pullrequestreview-456"


@pytest.mark.parametrize(
    ("body", "replies", "expected"),
    [
        ("Please also check X\n", [], {"body": "Please also check X", "url": REVIEW_URL}),
        ("Please also check X", [f"🤖 Checked\n\nre: {REVIEW_URL}"], None),  # answered on an earlier run
        (
            "Please also check X",
            [f"🤖 Checked\n\nre: {REVIEW_URL}0"],
            {"body": "Please also check X", "url": REVIEW_URL},
        ),
        ("\n", [], None),
        ("🤖 summary", [], None),
        ("[no-bot] hi", [], None),
    ],
)
def test_fetch_review(gh: InstallGh, body: str, replies: list[str], expected: dict[str, str] | None) -> None:
    general = {"comments": [{"author": None, "body": r, "url": "g"} for r in replies]}
    fake = gh(
        graphql_rules(
            **{
                "reviews/456/comments": "51\n52\n",
                "reviews/456": json.dumps({"body": body, "html_url": REVIEW_URL}),
                "pr view 7": json.dumps(general),
            }
        )
    )
    result = threads.fetch(threads.parse_url(REVIEW_URL))
    assert [t["threadId"] for t in result["threads"]] == ["T_followup"]
    assert result["general_comments"] == []
    assert result["review_body"] == expected
    assert "--paginate" in fake.calls[0]


def test_fetch_comment(gh: InstallGh) -> None:
    gh(graphql_rules())
    result = threads.fetch(threads.parse_url(PR_URL + "#discussion_r11"))
    assert [t["threadId"] for t in result["threads"]] == ["T_open"]
    assert result["general_comments"] == []
    assert result["review_body"] is None


# --- reply / resolve --------------------------------------------------------


@pytest.mark.parametrize(
    ("marks_resolve", "body"),
    [
        (False, "body=🤖 Fixed in abc"),
        (True, f"body=🤖 Fixed in abc\n\n{threads.RESOLVE_MARK}"),
    ],
)
def test_reply_thread(gh: InstallGh, marks_resolve: bool, body: str) -> None:
    fake = gh({"replies": "https://github.com/acme/app/pull/7#discussion_r99\n"})
    url = threads.reply_thread("acme/app", 7, "Fixed in abc", to=11, marks_resolve=marks_resolve)
    assert url.endswith("discussion_r99")
    assert fake.calls[0][1] == "repos/acme/app/pulls/7/comments/11/replies"
    assert body in fake.calls[0]


def test_reply_general(gh: InstallGh) -> None:
    fake = gh({"pr comment": "https://github.com/acme/app/pull/7#issuecomment-1\n"})
    threads.reply_general("acme/app", 7, "🤖 Thanks", answers=["u1", "u2"])
    assert fake.calls[0] == ["pr", "comment", "7", "-R", "acme/app", "--body", "🤖 Thanks\n\nre: u1\nre: u2"]


@pytest.mark.parametrize(
    ("out", "expected"),
    [
        ('{"data":{"resolveReviewThread":{"thread":{"isResolved":true}}}}', "resolved"),
        ('{"errors":[{"type":"FORBIDDEN"}]}', "forbidden"),
        (
            threads.GhError('{"errors":[{"type":"FORBIDDEN"}]} gh: Resource not accessible'),
            "forbidden",
        ),
    ],
)
def test_resolve(gh: InstallGh, out: str | Exception, expected: str) -> None:
    gh({"api graphql": out})
    assert threads.resolve("T_open") == expected


def test_resolve_other_error(gh: InstallGh) -> None:
    gh({"api graphql": threads.GhError("HTTP 502")})
    with pytest.raises(threads.GhError, match="502"):
        threads.resolve("T_open")


# --- run / CLI --------------------------------------------------------------


@pytest.fixture
def fake_gh_bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    def install(script: str) -> None:
        exe = tmp_path / "gh"
        exe.write_text("#!/bin/sh\n" + script)
        exe.chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")

    return install


def test_run_ok(fake_gh_bin: Callable[[str], None]) -> None:
    fake_gh_bin('echo "args: $*"\n')
    assert threads.run(["pr", "view"]) == "args: pr view\n"


def test_run_fails(fake_gh_bin: Callable[[str], None]) -> None:
    fake_gh_bin("echo out; echo err >&2; exit 1\n")
    with pytest.raises(threads.GhError, match="out\nerr"):
        threads.run(["x"])


@pytest.mark.parametrize(
    ("argv", "rules", "code", "stdout"),
    [
        (["target", PR_URL], {}, 0, '"kind": "pr"'),
        (["target", "bad"], {}, 2, ""),
        (
            ["fetch", PR_URL + "#discussion_r11"],
            graphql_rules(),
            0,
            '"threadId": "T_open"',
        ),
        (["fetch", PR_URL], {"api graphql": threads.GhError("HTTP 500")}, 1, ""),
        (
            ["reply", "acme/app", "7", "--body", "ok", "--to", "11"],
            {"replies": "U\n"},
            0,
            "URL=U",
        ),
        (
            ["reply", "acme/app", "7", "--body", "ok", "--general", "--re", "u1"],
            {"pr comment": "G\n"},
            0,
            "URL=G",
        ),
        (
            ["reply", "acme/app", "7", "--body", "ok", "--to", "11", "--resolve", "T1"],
            {"replies": "U\n", "api graphql": "{}"},
            0,
            "URL=U\nSTATUS=resolved",
        ),
        (["resolve", "T1"], {"api graphql": "{}"}, 0, "STATUS=resolved"),
        (
            ["resolve", "T1"],
            {"api graphql": threads.GhError("FORBIDDEN")},
            0,
            "STATUS=forbidden",
        ),
    ],
)
def test_main(
    gh: InstallGh, capsys: pytest.CaptureFixture[str], argv: list[str], rules: GhRules, code: int, stdout: str
) -> None:
    gh(rules)
    assert threads.main(argv) == code
    out, err = capsys.readouterr()
    assert stdout in out
    assert bool(err) == (code != 0)


@pytest.mark.parametrize(
    "flags",
    [
        [],
        ["--general"],
        ["--general", "--re", "u1", "--resolve", "T1"],
        ["--to", "11", "--re", "u1"],
    ],
)
def test_reply_rejects_bad_flags(flags: list[str]) -> None:
    with pytest.raises(SystemExit):
        threads.main(["reply", "acme/app", "7", "--body", "x", *flags])


def test_script_entrypoint(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    assert os.access(REPO / SCRIPT, os.X_OK)
    monkeypatch.setattr(sys, "argv", ["threads.py", "target", "bad"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(REPO / SCRIPT), run_name="__main__")
    assert exit_info.value.code == 2
    assert "not a PR link" in capsys.readouterr().err
