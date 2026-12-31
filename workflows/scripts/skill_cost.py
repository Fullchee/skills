#!/usr/bin/env python3
"""Sum what each tagged Workflow agent cost, from Claude Code's transcripts.

Usage:
  skill_cost.py --marker TEXT [--home DIR]   # DIR: the folder holding .claude/ (default: ~)

Reads every Workflow agent transcript under `<home>/.claude/projects/*/<session>/subagents/workflows/wf_*/`.
An agent counts when its opening prompt holds TEXT and a name; it is grouped by the rest of that word, so the
evaluate-skills workflow's `EVAL-RUN <tag>/research/with` groups as `research/with`. Prints a JSON list of rows:
  {"name", "runs", "median_tokens", "median_dollars", "total_dollars"}
Dollars use API list prices, so on a subscription they show relative cost, not a bill.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from collections.abc import Iterable

# $ per million tokens: input, 5-minute cache write, 1-hour cache write, cache read, output.
PRICES = {
    "claude-fable-5-2": (8.0, 10.0, 16.0, 0.20, 40.0),
    "claude-opus-5-6": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-opus-5-5": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-sonnet-5-6": (2.0, 2.5, 4.0, 0.10, 10.0),
    "claude-sonnet-5-5": (2.0, 2.5, 4.0, 0.10, 10.0),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),
}
# Claude Code's default model prices a message whose model it did not record.
DEFAULT_MODEL = "claude-opus-5-6"
# A transcript line, as Claude Code writes it; its shape varies by entry type.
Entry = dict[str, Any]


@dataclass
class Usage:
    """Token counts by model: input, 5-minute cache write, 1-hour cache write, cache read, output."""

    counts: dict[str, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0] * 5))

    def add_message(self, message: Entry) -> None:
        usage = message.get("usage") or {}
        write = usage.get("cache_creation_input_tokens", 0)
        hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens", 0)
        row = self.counts[message.get("model") or DEFAULT_MODEL]
        kinds = (
            usage.get("input_tokens", 0),
            write - hour,
            hour,
            usage.get("cache_read_input_tokens", 0),
            usage.get("output_tokens", 0),
        )
        for i, n in enumerate(kinds):
            row[i] += n

    def add(self, other: Usage) -> None:
        for model, row in other.counts.items():
            mine = self.counts[model]
            for i, n in enumerate(row):
                mine[i] += n

    @property
    def tokens(self) -> int:
        """Input, cache writes and output: the sum Claude Code's Tokens field counts."""
        return sum(r[0] + r[1] + r[2] + r[4] for r in self.counts.values())

    @property
    def dollars(self) -> float:
        return (
            sum(
                sum(n * p for n, p in zip(row, PRICES.get(model, PRICES[DEFAULT_MODEL])))
                for model, row in self.counts.items()
            )
            / 1e6
        )


class Row(TypedDict):
    name: str
    runs: int
    median_tokens: int
    median_dollars: float
    total_dollars: float


def _entries(path: Path) -> list[Entry]:
    with path.open(errors="replace") as f:
        return [json.loads(line) for line in f if line.startswith("{")]


def read_usage(entries: Iterable[Entry]) -> Usage:
    # Claude Code writes one line per content block of a message, each with the message's whole usage.
    usage, seen = Usage(), set()
    for e in entries:
        message = e.get("message") or {}
        if e.get("type") == "assistant" and message.get("id") not in seen:
            seen.add(message.get("id"))
            usage.add_message(message)
    return usage


def workflow_agents(home: Path) -> list[Path]:
    return sorted((home / ".claude" / "projects").glob("*/*/subagents/workflows/wf_*/agent-*.jsonl"))


def marked_runs(paths: Iterable[Path], marker: str) -> dict[str, list[Usage]]:
    groups: dict[str, list[Usage]] = defaultdict(list)
    for path in paths:
        entries = _entries(path)
        # Claude Code can put the user's own request in an entry before the agent's prompt.
        opening = itertools.takewhile(lambda e: e.get("type") != "assistant", entries)
        text = json.dumps([(e.get("message") or {}).get("content", "") for e in opening if e.get("type") == "user"])
        # The agent that runs this script holds the bare marker in its prompt, so a name must follow.
        if match := re.search(re.escape(marker) + r"([^\s\"\\]+)", text):
            groups[match.group(1).strip("/")].append(read_usage(entries))
    return groups


def summarize(groups: dict[str, list[Usage]]) -> list[Row]:
    rows = [
        Row(
            name=name,
            runs=len(usages),
            median_tokens=int(statistics.median(u.tokens for u in usages)),
            median_dollars=round(statistics.median(u.dollars for u in usages), 2),
            total_dollars=round(sum(u.dollars for u in usages), 2),
        )
        for name, usages in sorted(groups.items())
        if any(u.tokens for u in usages)
    ]
    return sorted(rows, key=lambda r: -r["total_dollars"])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--marker", required=True, help="the text that tags this run's agents, such as an eval tag")
    parser.add_argument("--home", type=Path, default=Path.home(), help="the folder holding .claude/ (default: ~)")
    args = parser.parse_args(argv)
    print(json.dumps(summarize(marked_runs(workflow_agents(args.home), args.marker)), indent=2))


if __name__ == "__main__":
    main()
