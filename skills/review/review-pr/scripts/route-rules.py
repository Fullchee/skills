#!/usr/bin/env python3
"""Group changed files into Style review buckets, one sub-agent per bucket.

  git diff --name-only origin/main... | python3 scripts/route-rules.py --base origin/main

Reads the skill's own rules/ and the target repo's rules (the current git repo,
or --repo-root). With --base, repo rules come from that ref, so a PR cannot
loosen the rules that review it; without it, from the working tree. Repo rules:

  - .claude/rules/**/*.md: its `paths` globs, or every file when it has none
  - .github/instructions/**/*.instructions.md: its `applyTo` globs, unless
    `excludeAgent` is code-review
  - AGENTS.md, CLAUDE.md and REVIEW.md: every file in their folder and below

Each skill rule's frontmatter sets `paths`, optional `exclude` globs and an
optional `domain`. A file's bucket is the domains of the rules it matches: none
means `general`, several are joined with `+`. Skill rules print relative to the
skill; repo rules print as absolute paths, or as `<base>:<path>` for `git show`.
Prints JSON:

  {"backend": {"files": ["app/x.py"], "rules": {"rules/python.md": ["app/x.py"]}}}
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

SKILL_DIR = Path(__file__).resolve().parent.parent
FOLDER_RULE_FILES = ("AGENTS.md", "CLAUDE.md", "REVIEW.md")


class Bucket(TypedDict):
    files: list[str]
    rules: dict[str, list[str]]


@dataclass(frozen=True)
class Rule:
    path: str
    paths: tuple[str, ...]
    exclude: tuple[str, ...]
    domain: str | None

    def matches(self, file: str) -> bool:
        return any(glob_match(p, file) for p in self.paths) and not any(glob_match(p, file) for p in self.exclude)


def expand_braces(pattern: str) -> list[str]:
    """Expand the first (outermost) `{a,b}` group, recursing for nested ones."""
    start = pattern.find("{")
    if start == -1:
        return [pattern]
    depth, parts, last = 0, [], start + 1
    for i in range(start, len(pattern)):
        char = pattern[i]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                parts.append(pattern[last:i])
                head, tail = pattern[:start], pattern[i + 1 :]
                return [x for part in parts for x in expand_braces(head + part + tail)]
        elif char == "," and depth == 1:
            parts.append(pattern[last:i])
            last = i + 1
    raise ValueError(f"unbalanced braces in glob: {pattern}")


def glob_regex(pattern: str) -> str:
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return out


def glob_match(pattern: str, file: str) -> bool:
    return any(re.fullmatch(glob_regex(p), file) for p in expand_braces(pattern))


def split_globs(value: str) -> list[str]:
    """Split a comma-separated `applyTo` on the commas outside `{a,b}` groups."""
    globs, depth, last = [], 0, 0
    for i, char in enumerate(value):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if char == "," and depth == 0:
            globs.append(value[last:i])
            last = i + 1
    globs.append(value[last:])
    return [g.strip() for g in globs if g.strip()]


def parse_value(value: str) -> str | list[str]:
    return cast("str | list[str]", json.loads(value)) if value and value[0] in '["' else value.strip("'")


def parse_frontmatter(text: str) -> dict[str, str | list[str]]:
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return {}
    fields: dict[str, str | list[str]] = {}
    key = ""
    for line in lines[1 : lines.index("---", 1)]:
        stripped = line.strip()
        # A YAML block list item (`  - "glob"`) belongs to the key above it.
        if stripped.startswith("- ") and key:
            items = fields[key]
            fields[key] = [*(items if isinstance(items, list) else []), str(parse_value(stripped[2:].strip()))]
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        fields[key] = parse_value(value.strip())
    return fields


def as_tuple(value: str | list[str] | None) -> tuple[str, ...]:
    if value is None:
        return ()
    return (value,) if isinstance(value, str) else tuple(value)


def read_rule(file: Path, *, path: str) -> Rule | None:
    fields = parse_frontmatter(file.read_text())
    if "paths" not in fields:
        return None
    domain = fields.get("domain")
    return Rule(
        path=path,
        paths=as_tuple(fields["paths"]),
        exclude=as_tuple(fields.get("exclude")),
        domain=domain if isinstance(domain, str) else None,
    )


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False, cwd=root)
    if result.returncode != 0:
        raise SystemExit(f"Error: git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


@dataclass(frozen=True)
class RepoTree:
    """The target repo's files, at `base` or in the working tree."""

    root: Path
    base: str | None

    def files(self) -> list[str]:
        if self.base is None:
            return git(self.root, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
        # A missing base ref is an error, not a repo with no rules.
        return git(self.root, "ls-tree", "-r", "--name-only", self.base).splitlines()

    def read(self, path: str) -> str:
        if self.base is None:
            return (self.root / path).read_text()
        return git(self.root, "show", f"{self.base}:{path}")

    def label(self, path: str) -> str:
        return str(self.root / path) if self.base is None else f"{self.base}:{path}"


def repo_rule(tree: RepoTree, path: str) -> Rule | None:
    folder, _, name = path.rpartition("/")
    if name in FOLDER_RULE_FILES:
        return Rule(path=tree.label(path), paths=(f"{folder}/**" if folder else "**",), exclude=(), domain=None)
    if path.startswith(".claude/rules/") and name.endswith(".md"):
        fields = parse_frontmatter(tree.read(path))
        return Rule(path=tree.label(path), paths=as_tuple(fields.get("paths", "**")), exclude=(), domain=None)
    if path.startswith(".github/instructions/") and name.endswith(".instructions.md"):
        fields = parse_frontmatter(tree.read(path))
        apply_to = fields.get("applyTo")
        if not isinstance(apply_to, str) or "code-review" in as_tuple(fields.get("excludeAgent")):
            return None
        return Rule(path=tree.label(path), paths=tuple(split_globs(apply_to)), exclude=(), domain=None)
    return None


def load_rules(skill_dir: Path, tree: RepoTree | None) -> list[Rule]:
    rules = []
    for file in sorted((skill_dir / "rules").glob("*.md")):
        rule = read_rule(file, path=file.relative_to(skill_dir).as_posix())
        if rule is None:
            raise ValueError(f"{file}: frontmatter needs `paths`")
        rules.append(rule)
    if tree is not None:
        rules += [rule for path in sorted(tree.files()) if (rule := repo_rule(tree, path)) is not None]
    return rules


def git_toplevel() -> Path | None:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def route(files: list[str], rules: list[Rule]) -> dict[str, Bucket]:
    buckets: dict[str, Bucket] = {}
    for file in files:
        matched = [r for r in rules if r.matches(file)]
        domains = sorted({r.domain for r in matched if r.domain})
        bucket = buckets.setdefault("+".join(domains) or "general", {"files": [], "rules": {}})
        bucket["files"].append(file)
        for rule in matched:
            bucket["rules"].setdefault(rule.path, []).append(file)
    return buckets


def main() -> None:
    parser = argparse.ArgumentParser(description="Group changed files into Style review buckets.")
    parser.add_argument(
        "--repo-root", type=Path, help="target repo checkout whose rules apply (default: the current git repo)"
    )
    parser.add_argument("--base", help="read repo rules from this ref (e.g. origin/main), not the working tree")
    args = parser.parse_args()
    files = [line.strip() for line in sys.stdin if line.strip()]
    root = args.repo_root or git_toplevel()
    tree = None if root is None else RepoTree(root=root, base=args.base)
    json.dump(route(files, load_rules(SKILL_DIR, tree)), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
