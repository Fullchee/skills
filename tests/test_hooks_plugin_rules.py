from __future__ import annotations

import io
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, cast

import pytest

from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from pathlib import Path

plugin_rules = load_script("hooks/scripts/plugin_rules.py")
STALE_SECONDS = plugin_rules.STALE_SECONDS
load_rules = plugin_rules.load_rules
parse_rule = plugin_rules.parse_rule
post_tool = plugin_rules.post_tool
session_start = plugin_rules.session_start

SCOPED = '---\npaths:\n  - "**/*.html"\n  - ".plans/*.md"\n---\n\nScoped body.\n'
ALWAYS = "# Always\n\nAlways body.\n"


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path, Path]:
    rules, project, shown = tmp_path / "hooks" / "rules", tmp_path / "project", tmp_path / "shown"
    (rules / "html").mkdir(parents=True)
    project.mkdir()
    (rules / "html" / "scoped.md").write_text(SCOPED)
    (rules / "always.md").write_text(ALWAYS)
    return rules, project, shown


def _context(output: dict[str, object] | None) -> str:
    assert output is not None
    return str(cast("dict[str, object]", output["hookSpecificOutput"])["additionalContext"])


def _touch(project: Path, relative: str, session: str = "s1") -> dict[str, object]:
    return {"session_id": session, "tool_input": {"file_path": str(project / relative)}}


@pytest.mark.parametrize(
    ("text", "paths"),
    [
        pytest.param(SCOPED, ("**/*.html", ".plans/*.md"), id="list"),
        pytest.param('---\npaths: ".plans/*.html"\n---\nBody', (".plans/*.html",), id="string"),
        pytest.param(ALWAYS, (), id="no_frontmatter"),
        pytest.param(SCOPED.replace("\n", "\r\n"), ("**/*.html", ".plans/*.md"), id="crlf"),
        pytest.param('---\npaths: ["a/*.ts", "b/*.ts"]\n---\nBody', ("a/*.ts", "b/*.ts"), id="inline_list"),
        pytest.param('---\npaths: "**/*.{ts,tsx}"\n---\nBody', ("**/*.ts", "**/*.tsx"), id="braces"),
    ],
)
def test_parse_rule_reads_paths(text: str, paths: tuple[str, ...]) -> None:
    assert parse_rule("r", text).paths == paths


@pytest.mark.parametrize(
    ("path", "matches"),
    [
        pytest.param("index.html", True, id="root_file"),
        pytest.param("docs/a/b.html", True, id="nested_file"),
        pytest.param(".plans/x.md", True, id="plan"),
        pytest.param(".plans/sub/x.md", False, id="star_stops_at_slash"),
        pytest.param("README.md", False, id="other_file"),
    ],
)
def test_rule_matches_globs(path: str, *, matches: bool) -> None:
    assert parse_rule("r", SCOPED).matches(path) is matches


def test_session_start_adds_only_always_on_rules(dirs: tuple[Path, Path, Path]) -> None:
    context = _context(session_start({"session_id": "s1", "source": "startup"}, *dirs))
    assert "Always body." in context
    assert "Scoped body." not in context


def test_session_start_skips_resume(dirs: tuple[Path, Path, Path]) -> None:
    assert session_start({"session_id": "s1", "source": "resume"}, *dirs) is None


def test_post_tool_adds_a_scoped_rule_once_per_session(dirs: tuple[Path, Path, Path]) -> None:
    _, project, _ = dirs
    assert "Scoped body." in _context(post_tool(_touch(project, "a.html"), *dirs))
    assert post_tool(_touch(project, "b.html"), *dirs) is None
    assert post_tool(_touch(project, "a.html", session="s2"), *dirs) is not None


def test_clear_lets_a_scoped_rule_load_again(dirs: tuple[Path, Path, Path]) -> None:
    _, project, _ = dirs
    post_tool(_touch(project, "a.html"), *dirs)
    session_start({"session_id": "s1", "source": "clear"}, *dirs)
    assert post_tool(_touch(project, "a.html"), *dirs) is not None


@pytest.mark.parametrize(
    "file_path",
    [
        pytest.param("README.md", id="no_match"),
        pytest.param("/elsewhere/a.html", id="outside_project"),
    ],
)
def test_post_tool_ignores_unmatched_files(dirs: tuple[Path, Path, Path], file_path: str) -> None:
    _, project, _ = dirs
    assert post_tool(_touch(project, file_path), *dirs) is None


def test_project_copy_of_a_rule_wins(dirs: tuple[Path, Path, Path]) -> None:
    rules, project, _ = dirs
    (project / ".claude" / "rules" / "x").mkdir(parents=True)
    (project / ".claude" / "rules" / "x" / "scoped.md").write_text("repo copy")
    assert [rule.name for rule in load_rules(rules, project)] == ["always"]


def test_empty_frontmatter_is_not_part_of_the_body() -> None:
    assert parse_rule("r", "---\n---\nBody").body == "Body"


def test_post_tool_matches_from_a_nested_worktree_root(dirs: tuple[Path, Path, Path]) -> None:
    _, project, _ = dirs
    (project / "project.worktrees" / "b1-x" / ".git").mkdir(parents=True)
    assert post_tool(_touch(project, "project.worktrees/b1-x/.plans/b1-x.md"), *dirs) is not None


def test_a_subagent_does_not_use_up_its_parents_rule(dirs: tuple[Path, Path, Path]) -> None:
    _, project, _ = dirs
    assert post_tool({**_touch(project, "a.html"), "agent_id": "sub"}, *dirs) is not None
    assert post_tool(_touch(project, "a.html"), *dirs) is not None


def test_parallel_tool_calls_show_a_rule_once(dirs: tuple[Path, Path, Path]) -> None:
    _, project, _ = dirs
    with ThreadPoolExecutor(8) as pool:
        outputs = list(pool.map(lambda i: post_tool(_touch(project, f"{i}.html"), *dirs), range(8)))
    assert sum(output is not None for output in outputs) == 1


def test_session_start_deletes_stale_shown_files(dirs: tuple[Path, Path, Path]) -> None:
    _, _, shown = dirs
    shown.mkdir()
    old, fresh = shown / "old.json", shown / "fresh.json"
    old.write_text("[]")
    fresh.write_text("[]")
    long_ago = time.time() - STALE_SECONDS - 60
    os.utime(old, (long_ago, long_ago))
    session_start({"session_id": "s1", "source": "startup"}, *dirs)
    assert not old.exists()
    assert fresh.exists()


def test_main_prints_session_start_context(
    dirs: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rules, project, _ = dirs
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(rules.parent.parent))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(project.parent / "data"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s1", "source": "startup"})))

    plugin_rules.main(["session-start"])

    output = json.loads(capsys.readouterr().out)
    assert "Always body." in output["hookSpecificOutput"]["additionalContext"]


def test_shipped_shell_rules_load_for_a_shell_script(tmp_path: Path) -> None:
    rules = load_rules(REPO / "hooks" / "rules", tmp_path)
    assert [rule.name for rule in rules if rule.matches("scripts/setup.sh")] == ["shell/shell.instructions"]
