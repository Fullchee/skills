#!/usr/bin/env python3
"""Deterministic helpers for the sync-pr skill: plan path, PR title check, Playwright demo.

Usage:
  pr_helpers.py plan-path [--branch B]      # TICKET=… and PLAN=.plans/<TICKET>-<slug>.md
                                            # (branch defaults to the current one; no ticket: exit 1)
  pr_helpers.py check-title "<title>" [--ticket T]
                                            # "[TICKET] type(scope): description", under 67 chars,
                                            # no trailing period; prints each problem, exit 1 if any
  pr_helpers.py extract-demo [--body-file F]
                                            # prints the Playwright demo section of a PR body
                                            # (stdin by default); prints nothing if there is none
  pr_helpers.py restore-demo --old OLD --new NEW --title "<title>"
                                            # prints NEW with OLD's demo section restored verbatim,
                                            # and first line "# <title>"

The demo section is the first heading containing "playwright" (any case) and everything
under it, up to the next heading of the same or higher level. restore-demo replaces a
rewritten demo with the saved one, re-inserts a dropped one after the same preceding
heading's section (else at the end), and removes one the old body never had.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import cast

TICKET_RE = re.compile(r"[A-Z]+-[0-9]+")
TYPES = ("feat", "fix", "refactor", "perf", "test", "docs", "ci", "build", "chore", "style")
TITLE_RE = re.compile(r"^\[(?P<ticket>[A-Z]+-[0-9]+)\] (?P<type>[a-z]+)(\((?P<scope>[^()]+)\))?: (?P<desc>\S.*)$")
MAX_TITLE = 67
HEADING_RE = re.compile(r"^(#{1,6})\s")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def ticket_from(text: str) -> str | None:
    match = TICKET_RE.search(text)
    return match.group(0) if match else None


def slugify(branch: str) -> str:
    slug = re.sub(r"[/\s]", "-", branch)
    slug = re.sub(r"[^A-Za-z0-9._-]", "", slug)
    return re.sub(r"-{2,}", "-", slug).strip("-")


def plan_path(branch: str) -> tuple[str, str] | None:
    ticket = ticket_from(branch)
    if ticket is None:
        return None
    # Branches already start with the ticket (DEV-1-x), so the slug drops it to avoid DEV-1-DEV-1-x.
    slug = slugify(branch.replace(ticket, "", 1))
    return ticket, f".plans/{ticket}-{slug}.md" if slug else f".plans/{ticket}.md"


def title_problems(title: str, ticket: str | None = None) -> list[str]:
    problems = []
    match = TITLE_RE.match(title)
    if not match:
        problems.append("must look like '[TICKET] type(scope): description'")
    else:
        if match["type"] not in TYPES:
            problems.append(f"type '{match['type']}' must be one of: {', '.join(TYPES)}")
        if ticket and match["ticket"] != ticket:
            problems.append(f"ticket is {match['ticket']}, expected {ticket}")
    if len(title) >= MAX_TITLE:
        problems.append(f"is {len(title)} chars, must be under {MAX_TITLE}")
    if title.endswith("."):
        problems.append("must not end with a period")
    return problems


def headings(lines: list[str]) -> list[tuple[int, int]]:
    """(line index, level) of each ATX heading outside code fences."""
    found: list[tuple[int, int]] = []
    fenced = False
    for i, line in enumerate(lines):
        if FENCE_RE.match(line):
            fenced = not fenced
        elif not fenced and (match := HEADING_RE.match(line)):
            found.append((i, len(match.group(1))))
    return found


def demo_span(lines: list[str]) -> tuple[int, int, str | None] | None:
    """(start, end, preceding heading line) of the demo section, or None."""
    marks = headings(lines)
    for pos, (start, level) in enumerate(marks):
        if "playwright" in lines[start].lower():
            end = next((i for i, lvl in marks[pos + 1 :] if lvl <= level), len(lines))
            before = lines[marks[pos - 1][0]] if pos else None
            return start, end, before
    return None


def extract_demo(body: str) -> str:
    lines = body.splitlines(keepends=True)
    span = demo_span(lines)
    return "".join(lines[span[0] : span[1]]) if span else ""


def _join(head: list[str], middle: str, tail: list[str]) -> str:
    text = "".join(head)
    if text and not text.endswith("\n"):
        text += "\n"
    if text and not text.endswith("\n\n"):
        text += "\n"
    if not middle.endswith("\n"):
        middle += "\n"
    if tail and not middle.endswith("\n\n"):
        middle += "\n"
    return text + middle + "".join(tail)


# The PR template opens with "### [DEV-000] Issue Title"; it must not stay under the new "# title".
TITLE_HEADING_RE = re.compile(r"#{1,6} \[[A-Z]+-\d+\]")


def set_title_line(body: str, title: str) -> str:
    lines = body.splitlines(keepends=True)
    first = f"# {title}\n"
    if lines and (lines[0].startswith("# ") or TITLE_HEADING_RE.match(lines[0])):
        return first + "".join(lines[1:])
    return first + "\n" + "".join(lines)


def restore_demo(old: str, new: str, title: str) -> str:
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    saved = demo_span(old_lines)
    current = demo_span(new_lines)
    if not saved:
        if current:
            new = "".join(new_lines[: current[0]] + new_lines[current[1] :])
        return set_title_line(new, title)
    demo = "".join(old_lines[saved[0] : saved[1]])
    if current:
        body = _join(new_lines[: current[0]], demo, new_lines[current[1] :])
        return set_title_line(body, title)
    at = len(new_lines)
    before = saved[2]
    marks = [i for i, _ in headings(new_lines)]
    if before is not None and before in (new_lines[i] for i in marks):
        anchor = next(i for i in marks if new_lines[i] == before)
        at = next((i for i in marks if i > anchor), len(new_lines))
    return set_title_line(_join(new_lines[:at], demo, new_lines[at:]), title)


def read(path: str | None) -> str:
    if path is None:
        return cast("str", sys.stdin.read())
    return Path(path).read_text()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan-path")
    p.add_argument("--branch")
    p = sub.add_parser("check-title")
    p.add_argument("title")
    p.add_argument("--ticket")
    p = sub.add_parser("extract-demo")
    p.add_argument("--body-file")
    p = sub.add_parser("restore-demo")
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--title", required=True)
    args = parser.parse_args(argv)

    if args.cmd == "plan-path":
        branch = args.branch or run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
        result = plan_path(branch)
        if not result:
            print(f"Error: no Jira ticket ID in branch '{branch}'.", file=sys.stderr)
            return 1
        print(f"TICKET={result[0]}\nPLAN={result[1]}")
    elif args.cmd == "check-title":
        problems = title_problems(args.title, args.ticket)
        for problem in problems:
            print(f"Title {problem}: '{args.title}'")
        return 1 if problems else 0
    elif args.cmd == "extract-demo":
        sys.stdout.write(extract_demo(read(args.body_file)))
    else:
        sys.stdout.write(restore_demo(read(args.old), read(args.new), args.title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
