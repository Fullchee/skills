#!/usr/bin/env python3
"""Load the plugin's `rules/**/*.md` into Claude's context, since plugins cannot ship rules (claude-code#14200).

`plugin_rules.py <action>` reads the hook JSON on stdin:

  session-start  SessionStart: add every rule without `paths` frontmatter. Skipped on resume, where the
                 transcript already holds them; on /clear and compaction it also forgets the scoped rules shown.
  post-tool      PostToolUse on Read, Edit, MultiEdit and Write: add each rule whose `paths` globs match the
                 file, once per session.

Rules use the `.claude/rules/` format: optional `paths:` frontmatter, one glob or a list, relative to the
file's git root (a nested worktree counts as its own root), else to the project.
A rule whose file name the project already has under `.claude/rules/` is skipped, so a repo's own copy wins.
Design follows https://github.com/ericfhernandez/plugin-rules (MIT).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Generator

# A shown file outlives its session, because /clear starts a new session_id and no hook marks the old one done.
STALE_SECONDS = 7 * 24 * 60 * 60


@dataclass(frozen=True)
class Rule:
    name: str
    paths: tuple[str, ...]
    body: str

    def matches(self, relative_path: str) -> bool:
        return any(_glob_regex(glob).fullmatch(relative_path) for glob in self.paths)


def main(argv: list[str]) -> None:
    (action,) = argv
    hook = cast("dict[str, object]", json.load(sys.stdin))
    rules_dir = Path(os.environ["CLAUDE_PLUGIN_ROOT"]) / "hooks" / "rules"
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or str(hook["cwd"]))
    shown_dir = Path(os.environ["CLAUDE_PLUGIN_DATA"]) / "plugin-rules"
    if output := HANDLERS[action](hook, rules_dir, project, shown_dir):
        print(json.dumps(output))


def session_start(hook: dict[str, object], rules_dir: Path, project: Path, shown_dir: Path) -> dict[str, object] | None:
    if hook.get("source") == "resume":
        return None
    with _locked(shown_dir):
        _shown_file(hook, shown_dir).unlink(missing_ok=True)
        cutoff = time.time() - STALE_SECONDS
        for stale in shown_dir.glob("*.json"):
            if stale.stat().st_mtime < cutoff:
                stale.unlink(missing_ok=True)
    always_on = [rule for rule in load_rules(rules_dir, project) if not rule.paths]
    return _context("SessionStart", always_on)


def post_tool(hook: dict[str, object], rules_dir: Path, project: Path, shown_dir: Path) -> dict[str, object] | None:
    file_path = cast("dict[str, object]", hook.get("tool_input") or {}).get("file_path")
    if not isinstance(file_path, str):
        return None
    file = Path(file_path).resolve()
    root = _repo_root(file) or project.resolve()
    try:
        relative = file.relative_to(root).as_posix()
    except ValueError:
        return None
    with _locked(shown_dir):
        shown_file = _shown_file(hook, shown_dir)
        shown = set(json.loads(shown_file.read_text())) if shown_file.exists() else set()
        new = [r for r in load_rules(rules_dir, root) if r.paths and r.name not in shown and r.matches(relative)]
        if not new:
            return None
        tmp = shown_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(sorted(shown | {r.name for r in new})))
        tmp.replace(shown_file)
    return _context("PostToolUse", new)


def _repo_root(file: Path) -> Path | None:
    """Return the nearest folder with a `.git`, so a worktree nested in the project matches globs from its own root."""
    return next((folder for folder in file.parents if (folder / ".git").exists()), None)


def _shown_file(hook: dict[str, object], shown_dir: Path) -> Path:
    # A subagent's tool calls carry its parent's session_id, and its context never reaches the parent.
    agent = f"-{hook['agent_id']}" if hook.get("agent_id") else ""
    return shown_dir / f"{hook['session_id']}{agent}.json"


@contextmanager
def _locked(shown_dir: Path) -> Generator[None]:
    """Hold one lock over the shown files, so parallel tool calls never show a rule twice."""
    shown_dir.mkdir(parents=True, exist_ok=True)
    with (shown_dir / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def load_rules(rules_dir: Path, project: Path) -> list[Rule]:
    project_rules = {p.name for p in (project / ".claude" / "rules").rglob("*.md")}
    return [
        parse_rule(path.relative_to(rules_dir).with_suffix("").as_posix(), path.read_text())
        for path in sorted(rules_dir.rglob("*.md"))
        if path.name not in project_rules
    ]


def parse_rule(name: str, text: str) -> Rule:
    text = text.replace("\r\n", "\n")
    match = re.match(r"---\n(.*?)\n?---(?:\n|$)", text, re.DOTALL)
    if not match:
        return Rule(name, (), text.strip())
    return Rule(name, _paths(match.group(1)), text[match.end() :].strip())


def _paths(frontmatter: str) -> tuple[str, ...]:
    lines = frontmatter.splitlines()
    for i, line in enumerate(lines):
        key, _, value = line.partition(":")
        if key.strip() != "paths":
            continue
        value = value.strip()
        if value.startswith("["):
            items = [item for item in value[1:-1].split(",") if item.strip()]
        elif value:
            items = [value]
        else:
            items = []
            for item in lines[i + 1 :]:
                if not item.lstrip().startswith("- "):
                    break
                items.append(item.lstrip()[2:])
        return tuple(glob for item in items for glob in _expand_braces(_unquote(item)))
    return ()


def _expand_braces(glob: str) -> list[str]:
    match = re.search(r"\{([^{}]*)\}", glob)
    if not match:
        return [glob]
    return [
        expanded
        for option in match[1].split(",")
        for expanded in _expand_braces(glob[: match.start()] + option + glob[match.end() :])
    ]


def _unquote(value: str) -> str:
    return value.strip().strip("\"'")


def _glob_regex(glob: str) -> re.Pattern[str]:
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", glob)
    tokens = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(tokens.get(part, re.escape(part)) for part in parts))


def _context(event: str, rules: list[Rule]) -> dict[str, object] | None:
    if not rules:
        return None
    sections = [f"## Rule {rule.name} (from the hooks plugin)\n\n{rule.body}" for rule in rules]
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": "\n\n".join(sections)}}


HANDLERS = {"session-start": session_start, "post-tool": post_tool}


if __name__ == "__main__":
    main(sys.argv[1:])
