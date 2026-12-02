#!/usr/bin/env python3
"""Group changed files into Style review buckets, one sub-agent per bucket.

  git diff --name-only main... | python3 scripts/route-rules.py

Reads rule files from rules/ (relative to this skill) and from the target repo's
.claude/rules/ (the current git repo, or --repo-root). Each rule file's
frontmatter sets `paths` (globs it applies to), optional `exclude` globs and an
optional `domain`. A file's bucket is the domains of the rules it matches: none
means `general`, several are joined with `+`. Skill rules print relative to the
skill, repo rules as absolute paths. Prints JSON:

  {"backend": {"files": ["app/x.py"], "rules": {"rules/python.md": ["app/x.py"]}}}
"""

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

SKILL_DIR = Path(__file__).resolve().parent.parent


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


def parse_value(value: str) -> str | list[str]:
    return cast("str | list[str]", json.loads(value)) if value and value[0] in '["' else value


def parse_frontmatter(text: str) -> dict[str, str | list[str]]:
    lines = text.splitlines()
    if not lines or lines[0] != "---":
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


def load_rules(skill_dir: Path, repo_root: Path | None) -> list[Rule]:
    rules = []
    for file in sorted((skill_dir / "rules").glob("*.md")):
        rule = read_rule(file, path=file.relative_to(skill_dir).as_posix())
        if rule is None:
            raise ValueError(f"{file}: frontmatter needs `paths`")
        rules.append(rule)
    if repo_root is not None:
        # Claude Code loads a repo rule without `paths` into every session, so the review skips it.
        repo_files = sorted((repo_root / ".claude" / "rules").rglob("*.md"))
        rules += [rule for file in repo_files if (rule := read_rule(file, path=str(file))) is not None]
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
        "--repo-root", type=Path, help="target repo checkout whose .claude/rules/ apply (default: the current git repo)"
    )
    args = parser.parse_args()
    files = [line.strip() for line in sys.stdin if line.strip()]
    json.dump(route(files, load_rules(SKILL_DIR, args.repo_root or git_toplevel())), sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
