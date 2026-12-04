"""Tests for the jira skill's bash scripts.

Covers the pure text functions, plus api/curl and CLI checks that never reach the network.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.script_loader import REPO, run_bash

JIRA = "skills/plan/jira/scripts/jira.sh"
API = "skills/plan/jira/scripts/jira-api.sh"
FIXTURES = Path(__file__).parent / "fixtures" / "jira"
SITE = "https://citylitics.atlassian.net"
PLAN = "<details><summary>🤖 Implementation plan (for agents)</summary>\n\n1. Do it.\n\n</details>\n"

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


@pytest.fixture(autouse=True)
def auth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # jira.sh runs jira_auth when sourced; these keep it from dying or calling acli.
    monkeypatch.setenv("ATLASSIAN_API_TOKEN", "token")
    monkeypatch.setenv("ATLASSIAN_EMAIL", "me@example.com")


def jira(snippet: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Source jira.sh and run `snippet`; `args` become $1.. via a `set --`."""
    quoted = " ".join(f"'{a}'" for a in args)
    return run_bash(JIRA, f"set -- {quoted}\n{snippet}" if args else snippet)


def draft(tmp_path: Path, text: str) -> str:
    path = tmp_path / "draft.md"
    path.write_text(text)
    return str(path)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


# --- check_draft ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "kind", "points"),
    [
        ("story.md", "story", "1.75"),  # counts ✅ lines and "pt", ignores the fenced scenario
        ("bug.md", "bug", ""),
        ("debt.md", "debt", ""),
    ],
)
def test_check_draft_accepts_each_template(name: str, kind: str, points: str) -> None:
    result = jira('check_draft "$1" "$2"', str(FIXTURES / name), kind)
    assert result.returncode == 0, result.stderr
    assert result.stdout == points


def test_check_draft_bug_with_scenarios_prints_their_sum(tmp_path: Path) -> None:
    text = fixture("bug.md").replace("## References", "### [2] Scenario 1: fix\n\n## References")
    result = jira('check_draft "$1" bug', draft(tmp_path, text))
    assert (result.returncode, result.stdout) == (0, "2")


STORY_BREAKS = {
    "missing section": (("## Background\n", "## Backstory\n"), ["no '## Background' section"]),
    "missing SO THAT": (("**SO THAT**", "SO THAT"), ["no **SO THAT** line"]),
    "wrong total": (
        ("**Total: 1.75 pts**", "**Total: 3 pts**"),
        ["**Total: 3 pts** doesn't match the scenarios' sum (1.75)"],
    ),
    "missing total": (("**Total: 1.75 pts**", "Total"), ["no '**Total: N pts**' line"]),
    "bad estimate": (
        ("### [1] Scenario", "### [1.5] Scenario"),
        ["scenario estimate 1.5 isn't one of: 0.25 0.5 0.75 1 2 3 4 5"],
    ),
    "expand macro": (("## Background\n", "## Background\n\n{expand:Logs}x{expand}\n"), ["replace {expand} macros"]),
    "plan not last": (
        ("</details>\n", "</details>\n\nTrailing note.\n"),
        ["end with the <details><summary>🤖 Implementation plan"],
    ),
    "last details not the plan": (
        ("🤖 Implementation plan (for agents)", "Notes"),
        ["end with the <details><summary>🤖 Implementation plan"],
    ),
    "multi-line details": (
        (
            "<details><summary>🤖 Implementation plan (for agents)</summary>",
            "<details>\n<summary>🤖 Implementation plan (for agents)</summary>",
        ),
        ["write each <details> as one line"],
    ),
    "unclosed details": (("</details>\n", "\n"), ["1 <details> lines but 0 </details> lines", "end with the"]),
}


@pytest.mark.parametrize(("change", "errors"), STORY_BREAKS.values(), ids=STORY_BREAKS.keys())
def test_check_draft_rejects_broken_story(tmp_path: Path, change: tuple[str, str], errors: list[str]) -> None:
    old, new = change
    text = fixture("story.md")
    assert old in text
    result = jira('check_draft "$1" story', draft(tmp_path, text.replace(old, new, 1)))
    assert result.returncode == 1
    assert "doesn't match the ticket template:" in result.stderr
    for error in errors:
        assert error in result.stderr
    assert result.stdout == ""


def test_check_draft_story_without_scenarios(tmp_path: Path) -> None:
    text = "\n".join(line for line in fixture("story.md").split("\n") if "Scenario" not in line or "[9]" in line)
    result = jira('check_draft "$1" story', draft(tmp_path, text))
    assert result.returncode == 1
    assert "no '### [N] Scenario N' headings" in result.stderr


@pytest.mark.parametrize(
    ("name", "kind", "missing"),
    [
        ("bug.md", "bug", ["What project/product", "3) Test Names", "1) Symptoms", "References"]),
        ("debt.md", "debt", ["Where/What is the Debt", "Complexity Rationale", "References"]),
    ],
)
def test_check_draft_lists_each_missing_section(tmp_path: Path, name: str, kind: str, missing: list[str]) -> None:
    text = fixture(name)
    for section in missing:
        text = text.replace(f"## {section}", section)
    result = jira('check_draft "$1" "$2"', draft(tmp_path, text), kind)
    assert result.returncode == 1
    for section in missing:
        assert f"no '## {section}' section" in result.stderr
    assert "SO THAT" not in result.stderr  # story-only checks stay off


def test_check_draft_rejects_story_sections_in_bug_template() -> None:
    result = jira('check_draft "$1" bug', str(FIXTURES / "story.md"))
    assert result.returncode == 1
    assert "no '## What project/product' section" in result.stderr


def test_check_draft_unknown_kind() -> None:
    result = jira('check_draft "$1" epic', str(FIXTURES / "story.md"))
    assert (result.returncode, result.stderr.strip()) == (1, "Error: check_draft: unknown kind epic")


# --- ticket_kind, count_details, title_prefix ----------------------------------------------------


@pytest.mark.parametrize(
    ("args", "kind"),
    [
        (["Story"], "story"),
        (["Story", "P3"], "story"),
        (["Improvement"], "debt"),
        (["Bug"], "bug"),
        (["Bug", "P1"], "bug"),
        (["Bug", "ux", "P3"], "debt"),
        (["Bug", "P30"], "bug"),
        (["Task", "P3"], "debt"),
    ],
)
def test_ticket_kind(args: list[str], kind: str) -> None:
    assert jira('ticket_kind "$@"', *args).stdout == f"{kind}\n"


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("plain\n", "0"),
        (PLAN, "1"),
        ("  <details><summary>A</summary>\n</details>\n" + PLAN, "2"),
        ("```\n<details><summary>fenced</summary>\n```\n" + PLAN, "1"),
    ],
)
def test_count_details(tmp_path: Path, text: str, count: str) -> None:
    assert jira('count_details "$1"', draft(tmp_path, text)).stdout == f"{count}\n"


@pytest.mark.parametrize(
    ("title", "prefix"),
    [
        ("[B1] Export CSV", "[B1] "),
        ("[P] - Export CSV", "[P] - "),
        ("[I3C2][] Export CSV", "[I3C2][] "),
        ("[I3C2][Reports] - Export", "[I3C2][Reports] - "),
        ("Export CSV", ""),
        ("Export [B1] CSV", ""),
    ],
)
def test_title_prefix(title: str, prefix: str) -> None:
    assert jira('title_prefix "$1"', title).stdout == prefix


# --- epic_tags, check_title_tag ---------------------------------------------------------------

EPIC = (
    f"h3. [B1]* Scenario one\n[[B2]|{SITE}/browse/DEV-12] the export\n"
    f"[[B3]|{SITE}/browse/DEV-13] and [[B3]|{SITE}/browse/DEV-14]\n[F4] [X9] [b5] [B2]\n"
)


@pytest.mark.parametrize(
    ("description", "tags"),
    [
        (EPIC, "B1 → (no ticket)\nB2 → (no ticket)\nB2 → DEV-12\nB3 → DEV-13\nB3 → DEV-14\nF4 → (no ticket)\n"),
        ("no tags here", ""),
    ],
)
def test_epic_tags(description: str, tags: str) -> None:
    assert jira('epic_tags "$1"', description).stdout == tags


def stub_epic(description: str | None) -> str:
    """Define `api` to return an epic with this description."""
    body = '{"fields": {"description": %s}}' % ("null" if description is None else repr(description).replace("'", '"'))
    return f"api() {{ [[ $1 == GET && $2 == 'issue/DEV-1?fields=description' ]] && printf '%s' '{body}'; }}\n"


@pytest.mark.parametrize(
    ("title", "code", "stderr"),
    [
        ("[B1] Export", 0, ""),
        ("[F4] Export", 0, ""),
        ("[B2] Export", 0, "Warning: [B2] in DEV-1 already links to DEV-12"),
        ("[B3] Export", 0, "Warning: [B3] in DEV-1 already links to DEV-13,DEV-14"),
        ("[B7] Export", 1, "Error: [B7] isn't in DEV-1; run jira.sh epic DEV-1 to list its tags"),
        ("Export", 1, "Error: title needs a sequence tag like [B1]: Export"),
        ("[X9] Export", 1, "Error: title needs a sequence tag like [B1]: [X9] Export"),
    ],
)
def test_check_title_tag(title: str, code: int, stderr: str) -> None:
    result = jira(
        stub_epic("h3. [B1] [F4] [[B2]|/browse/DEV-12] [[B3]|/browse/DEV-13] [[B3]|/browse/DEV-14]")
        + 'check_title_tag DEV-1 "$1"',
        title,
    )
    assert (result.returncode, result.stderr.strip()) == (code, stderr)


def test_check_title_tag_epic_without_description() -> None:
    result = jira(stub_epic(None) + 'check_title_tag DEV-1 "[B1] x"')
    assert result.returncode == 1
    assert "[B1] isn't in DEV-1" in result.stderr


# --- unfenced, draft_work_items, draft_confluence_pages ------------------------------------------


def test_unfenced_drops_backtick_and_tilde_fences(tmp_path: Path) -> None:
    text = "a\n```py\nb\n```\nc\n  ~~~\nd\n  ~~~\ne\n"
    assert jira('unfenced "$1"', draft(tmp_path, text)).stdout == "a\nc\ne\n"


@pytest.mark.parametrize(
    ("skip", "items"),
    [
        ([], "DEV-12\nDEV-99\nOPS-7\n"),
        (["DEV-12"], "DEV-99\nOPS-7\n"),
        (["DEV-12", "OPS-7", "DEV-99"], ""),
    ],
)
def test_draft_work_items(tmp_path: Path, skip: list[str], items: str) -> None:
    text = f"See DEV-12, DEV-12 again and XDEV-5 and DEV-99.\nAlso {SITE}/browse/OPS-7.\n```\nDEV-1000 fenced\n```\n"
    result = jira('draft_work_items "$@"', draft(tmp_path, text), *skip)
    assert (result.returncode, result.stdout) == (0, items)


def test_draft_work_items_none(tmp_path: Path) -> None:
    result = jira('draft_work_items "$1"', draft(tmp_path, "nothing\n"))
    assert (result.returncode, result.stdout) == (0, "")


def test_draft_confluence_pages() -> None:
    result = jira('draft_confluence_pages "$1"', str(FIXTURES / "story.md"))
    assert result.stdout == f"{SITE}/wiki/spaces/ENG/pages/123/Export\n{SITE}/wiki/spaces/ENG/pages/456\n"


@pytest.mark.parametrize(
    ("text", "pages"),
    [
        ("none\n", ""),
        (f"```\n{SITE}/wiki/x\n```\n", ""),
        (
            f'<{SITE}/wiki/a>, "{SITE}/wiki/b" |{SITE}/wiki/c| [{SITE}/wiki/d]\n',
            "".join(f"{SITE}/wiki/{p}\n" for p in "abcd"),
        ),
        ("https://other.atlassian.net/wiki/x\n", ""),
    ],
)
def test_draft_confluence_pages_edges(tmp_path: Path, text: str, pages: str) -> None:
    result = jira('draft_confluence_pages "$1"', draft(tmp_path, text))
    assert (result.returncode, result.stdout) == (0, pages)


# --- label_changes ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "out"),
    [
        ([], "[]"),
        (["+ready-for-agent", "-needs-triage"], '[{"add":"ready-for-agent"},{"remove":"needs-triage"}]'),
    ],
)
def test_label_changes(args: list[str], out: str) -> None:
    result = jira('label_changes "$@"', *args) if args else jira("label_changes")
    assert (result.returncode, result.stdout) == (0, out + "\n")


def test_cmd_update_sends_label_changes(tmp_path: Path) -> None:
    stubs = (
        """api() { printf '%s' '{"fields":{"summary":"[B1] T","issuetype":{"name":"Bug"},"labels":[]}}'; }\n"""
        'json_api() { jq -c .update <<<"$3" >&2; }\n'
        "check_draft() { :; }\nto_wiki_description() { echo wiki; }\napply_expands() { :; }\n"
        "count_details() { echo 1; }\nverify_expands() { :; }\nattach() { :; }\nadd_links() { :; }\n"
    )
    result = jira(
        stubs + 'cmd_update DEV-5 --description-file "$1" --label ready-for-agent --remove-label needs-triage',
        draft(tmp_path, "x\n"),
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == '{"labels":[{"add":"ready-for-agent"},{"remove":"needs-triage"}]}\n'
    assert "Labels: +ready-for-agent -needs-triage\n" in result.stdout


# --- add_links, link_work_items (api stubbed) ----------------------------------------------------

LINK_STUBS = 'link_work_items() { echo "items $*"; }\nlink_confluence_pages() { echo "pages $*"; }\n'


@pytest.mark.parametrize(
    ("args", "out"),
    [
        # draft cites DEV-12, DEV-99, OPS-7 and two pages; key DEV-99 and parent DEV-12 drop out
        (
            ["DEV-99", "DEV-12", "--"],
            (
                f"items DEV-99 OPS-7\npages DEV-99 {SITE}/wiki/spaces/ENG/pages/123/Export "
                f"{SITE}/wiki/spaces/ENG/pages/456\n"
            ),
        ),
        # explicit links merge with the draft's, deduped and sorted; the key itself never links
        (
            ["DEV-5", "DEV-1", "DEV-5", "DEV-7", "DEV-99", "--", f"{SITE}/wiki/z", f"{SITE}/wiki/z"],
            (
                f"items DEV-5 DEV-12 DEV-7 DEV-99 OPS-7\npages DEV-5 {SITE}/wiki/spaces/ENG/pages/123/Export "
                f"{SITE}/wiki/spaces/ENG/pages/456 {SITE}/wiki/z\n"
            ),
        ),
        # no parent (an update of a ticket without one)
        (
            ["DEV-5", "", "--"],
            (
                f"items DEV-5 DEV-12 OPS-7\npages DEV-5 {SITE}/wiki/spaces/ENG/pages/123/Export "
                f"{SITE}/wiki/spaces/ENG/pages/456\n"
            ),
        ),
    ],
)
def test_add_links(args: list[str], out: str) -> None:
    key, parent, *rest = args
    snippet = LINK_STUBS + f'add_links {key} "$1" "{parent}" ' + " ".join(f"'{a}'" for a in rest)
    result = jira(snippet, str(FIXTURES / "story.md"))
    assert result.returncode == 0, result.stderr
    assert result.stdout == out


def test_add_links_nothing_to_link(tmp_path: Path) -> None:
    result = jira(LINK_STUBS + 'add_links DEV-5 "$1" DEV-1 --', draft(tmp_path, "plain\n"))
    assert (result.returncode, result.stdout) == (0, "items DEV-5\npages DEV-5\n")


def test_link_work_items_skips_existing_and_reports_failures() -> None:
    snippet = (
        """api() { printf '%s' '{"fields":{"issuelinks":"""
        """[{"inwardIssue":{"key":"DEV-2"}},{"outwardIssue":{"key":"DEV-3"}}]}}'; }\n"""
        "json_api() { [[ $3 != *DEV-5* ]]; }\n"
        "link_work_items DEV-1 DEV-2 DEV-3 DEV-4 DEV-5"
    )
    result = jira(snippet)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Already linked to DEV-2\nAlready linked to DEV-3\nLinked DEV-1 to DEV-4\n"
    assert result.stderr == "Warning: couldn't link DEV-1 to DEV-5\n"


# --- details_to_markers, smart_links ------------------------------------------------------------


def test_details_to_markers(tmp_path: Path) -> None:
    text = (
        "<details><summary>Logs</summary>\nbody\n</details>\n"
        "  <details><summary>Indented</summary>  \n  </details>  \n"
        "```\n<details><summary>fenced</summary>\n</details>\n```\n"
        "<details>\n<summary>split</summary>\n"
    )
    out = run_bash(API, f'details_to_markers "{draft(tmp_path, text)}"').stdout
    assert out == (
        "\nJIRA-EXPAND-START: Logs\n\nbody\n\nJIRA-EXPAND-END\n\n"
        "\nJIRA-EXPAND-START: Indented\n\n\nJIRA-EXPAND-END\n\n"
        "```\n<details><summary>fenced</summary>\n</details>\n```\n"
        "<details>\n<summary>split</summary>\n"
    )


@pytest.mark.parametrize(
    ("wiki", "out"),
    [
        (
            "see [https://a.io/x] and [http://b.io]",
            "see [https://a.io/x|https://a.io/x|smart-link] and [http://b.io|http://b.io|smart-link]",
        ),
        ("[label|https://b.io] and [ftp://c.io]", "[label|https://b.io] and [ftp://c.io]"),
        (
            "{code}[https://c.io]{code} [https://d.io]",
            "{code}[https://c.io]{code} [https://d.io|https://d.io|smart-link]",
        ),
        ("{code:java}x{code}[https://f.io]", "{code:java}x{code}[https://f.io|https://f.io|smart-link]"),
        (
            "{noformat}\n[https://e.io]\n{noformat}\n[https://g.io]",
            "{noformat}\n[https://e.io]\n{noformat}\n[https://g.io|https://g.io|smart-link]",
        ),
    ],
)
def test_smart_links(wiki: str, out: str) -> None:
    assert run_bash(API, "smart_links", stdin=wiki + "\n").stdout == out + "\n"


# --- pandoc conversions ---------------------------------------------------------------------------


@needs_pandoc
def test_to_wiki_description() -> None:
    out = run_bash(API, f'to_wiki_description "{FIXTURES / "story.md"}"').stdout
    assert "{anchor" not in out
    assert "h2. Scenarios" in out
    assert "JIRA-EXPAND-START: 🤖 Implementation plan" in out
    assert out.rstrip().endswith("JIRA-EXPAND-END")
    assert f"[{SITE}/browse/OPS-7|{SITE}/browse/OPS-7|smart-link]" in out
    assert f"[design|{SITE}/wiki/spaces/ENG/pages/456]" in out
    assert "{code:markdown}\n### [9] Scenario 9" in out  # fenced code stays verbatim


@needs_pandoc
def test_to_wiki_comment(tmp_path: Path) -> None:
    md = (
        "## Shots\n\n![alt text](a.png)\n\n| shot |\n|---|\n| ![t](b.png) |\n\n"
        "```text\nhi <id>\n```\n\n```diff\n-a\n```\n"
    )
    out_file = tmp_path / "out.wiki"
    result = run_bash(API, f'to_wiki_comment "{draft(tmp_path, md)}" "{out_file}"')
    assert result.returncode == 0, result.stderr
    out = out_file.read_text()
    assert "{anchor" not in out
    assert "!a.png!" in out
    assert "alt=" not in out
    assert "| !b.png|thumbnail! |" in out
    assert "{code}\nhi <id>\n{code}" in out
    assert "{code:text}" not in out
    assert "{code:diff}" not in out


# --- jira_auth, api, json_api, attach_file (curl stubbed) -----------------------------------------


@pytest.mark.parametrize(
    ("env", "acli", "code", "out"),
    [
        ({"ATLASSIAN_EMAIL": "a@b.c"}, "", 0, "email=a@b.c err="),
        ({"ATLASSIAN_EMAIL": None}, "  Email: acli@b.c", 0, "email=acli@b.c err="),
        ({"ATLASSIAN_EMAIL": None}, "", 1, "email= err=set ATLASSIAN_EMAIL (no acli login to fall back on)"),
        ({"ATLASSIAN_API_TOKEN": None}, "", 1, "email= err=ATLASSIAN_API_TOKEN is not set"),
    ],
)
def test_jira_auth(monkeypatch: pytest.MonkeyPatch, env: dict[str, str | None], acli: str, code: int, out: str) -> None:
    for name, value in env.items():
        if value is None:
            monkeypatch.delenv(name)
        else:
            monkeypatch.setenv(name, value)
    snippet = (
        f"acli() {{ echo '{acli}'; }}\njira_auth; rc=$?\necho \"email=${{email:-}} err=$JIRA_AUTH_ERROR\"; exit $rc"
    )
    result = run_bash(API, snippet)
    assert (result.returncode, result.stdout.strip()) == (code, out)


def curl_stub(status: int, body: str = '{"ok":true}') -> str:
    r"""Fake curl: log its args, one per line, to $CURL_LOG and answer like `-w '\\n%{http_code}'`."""
    return (
        f"curl() {{ printf '%s\\n' \"$@\" >\"$CURL_LOG\"; printf '%s\\n%s' '{body}' {status}; }}\n"
        "email=me@example.com\n"
    )


@pytest.mark.parametrize(
    ("snippet", "status", "code", "stdout", "stderr", "args"),
    [
        ("api GET 'issue/DEV-1'", 200, 0, '{"ok":true}', "", ["--retry", "3", "GET", f"{SITE}/rest/api/2/issue/DEV-1"]),
        (
            "JIRA_RETRIES=0 JIRA_API_VERSION=3 api PUT issue/DEV-1",
            204,
            0,
            '{"ok":true}',
            "",
            ["PUT", f"{SITE}/rest/api/3/issue/DEV-1"],
        ),
        (
            "api GET issue/DEV-404",
            404,
            1,
            "",
            'GET issue/DEV-404 → HTTP 404: {"ok":true}',
            [f"{SITE}/rest/api/2/issue/DEV-404"],
        ),
        (
            "json_api POST issue '{\"a\":1}'",
            201,
            0,
            '{"ok":true}',
            "",
            ["Content-Type: application/json", '{"a":1}', f"{SITE}/rest/api/2/issue"],
        ),
    ],
)
def test_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    snippet: str,
    status: int,
    code: int,
    stdout: str,
    stderr: str,
    args: list[str],
) -> None:
    log = tmp_path / "curl.log"
    monkeypatch.setenv("CURL_LOG", str(log))
    result = run_bash(API, curl_stub(status) + snippet)
    assert (result.returncode, result.stdout, result.stderr.strip()) == (code, stdout, stderr)
    sent = log.read_text().rstrip("\n").split("\n")
    assert {"--http1.1", "me@example.com:token", *args} <= set(sent)
    assert sent[-1] == args[-1]  # the URL comes last, after the caller's curl args
    assert ("--retry" in sent) == ("JIRA_RETRIES=0" not in snippet)


def test_api_curl_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CURL_LOG", str(tmp_path / "curl.log"))
    result = run_bash(API, "curl() { return 7; }\napi GET x")
    assert (result.returncode, result.stdout) == (1, "")


def test_attach_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    log = tmp_path / "curl.log"
    monkeypatch.setenv("CURL_LOG", str(log))
    result = run_bash(API, curl_stub(200, '[{"id":"10042"}]') + "attach_file DEV-1 shot.png renamed.png")
    assert (result.returncode, result.stdout) == (0, "10042\n")
    sent = log.read_text().split("\n")
    assert "file=@shot.png;filename=renamed.png" in sent
    assert f"{SITE}/rest/api/2/issue/DEV-1/attachments" in sent


# --- CLI: the dispatch still runs when executed, and validation fails before any network call ------


def cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(REPO / JIRA), *args], check=False, capture_output=True, text=True, cwd=cwd, env=os.environ
    )


def test_sourcing_skips_the_dispatch() -> None:
    result = run_bash(JIRA, "echo sourced")
    assert (result.returncode, result.stdout, result.stderr) == (0, "sourced\n", "")


@pytest.mark.parametrize("args", [[], ["bogus"]])
def test_cli_usage(args: list[str]) -> None:
    result = cli(*args)
    assert result.returncode == 1
    assert result.stderr.startswith("Error: usage: jira.sh {epic|view|create|update}")


def test_cli_needs_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ATLASSIAN_API_TOKEN")
    result = cli("view", "DEV-1")
    assert (result.returncode, result.stderr) == (1, "Error: ATLASSIAN_API_TOKEN is not set\n")


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (["--nope"], "unknown create argument: --nope"),
        (["--epic", "DEV-1"], "create needs --epic, --title and --description-file"),
        (["--epic", "DEV-1", "--title", "t", "--description-file", "missing.md"], "no such file: missing.md"),
        (
            ["--epic", "DEV-1", "--title", "t", "--description-file", "bug.md", "--file", "gone.png"],
            "no such file: gone.png",
        ),
        (
            [
                "--epic",
                "DEV-1",
                "--title",
                "t",
                "--description-file",
                "bug.md",
                "--bug",
                "--label",
                "P1",
                "--label",
                "P3",
            ],
            "a ticket can't carry both P1 and P3",
        ),
        (
            ["--epic", "DEV-1", "--title", "Fix it", "--description-file", "debt.md", "--improvement"],
            "a P3 or Improvement title starts with [I#C#] (impact, complexity 1-5): Fix it",
        ),
        (
            ["--epic", "DEV-1", "--title", "[I6C1] Fix it", "--description-file", "debt.md", "--bug", "--label", "P3"],
            "a P3 or Improvement title starts with [I#C#] (impact, complexity 1-5): [I6C1] Fix it",
        ),
        (
            ["--epic", "DEV-1", "--title", "[I2C3] Fix", "--description-file", "story.md", "--improvement"],
            "story.md doesn't match the ticket template:",
        ),
        (
            ["--epic", "DEV-1", "--title", "Crash", "--description-file", "bug.md", "--bug"],
            "no ### [N] Scenario headings in bug.md; pass --points",
        ),
        (
            ["--epic", "DEV-1", "--title", "Crash", "--description-file", "bug.md", "--bug", "--points", "two"],
            "--points must be a number: two",
        ),
        (
            ["--epic", "DEV-1", "--title", "[B1] x", "--description-file", "story.md", "--points", "2"],
            "points come from the scenario lines in story.md (1.75); drop --points",
        ),
    ],
)
def test_cli_create_validation(args: list[str], error: str) -> None:
    result = cli("create", *args, cwd=FIXTURES)
    assert result.returncode == 1
    assert result.stderr.startswith(f"Error: {error}")


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (["DEV-1", "--nope"], "unknown update argument: --nope"),
        (["DEV-1"], "update needs --description-file"),
        (["DEV-1", "--description-file", "missing.md"], "no such file: missing.md"),
    ],
)
def test_cli_update_validation(args: list[str], error: str) -> None:
    result = cli("update", *args, cwd=FIXTURES)
    assert (result.returncode, result.stderr) == (1, f"Error: {error}\n")
