#!/usr/bin/env python3
"""Overall repro verdict from the per-scenario verdicts.

Usage:
  verdict.py <VERDICT>...     # each one of: 🐞 ✅ ⚠️ ⏭️ (or reproduced, not-reproduced, inconclusive, skipped)
  verdict.py -                # JSON on stdin: a list of verdicts, or of objects with a "verdict" key

Prints:
  VERDICT=🐞 | ✅ | ⚠️ | ⏭️
  LABEL=Reproduced | Not reproduced | Inconclusive | Skipped
  PUBLISH=yes | no            # no when every scenario is ⏭️

🐞 if any scenario is 🐞; ✅ if every in-scope (not ⏭️) one is ✅; ⚠️ otherwise.
"""

import argparse
import json
import sys

REPRODUCED, NOT_REPRODUCED, INCONCLUSIVE, SKIPPED = "🐞", "✅", "⚠️", "⏭️"
LABELS = {
    REPRODUCED: "Reproduced",
    NOT_REPRODUCED: "Not reproduced",
    INCONCLUSIVE: "Inconclusive",
    SKIPPED: "Skipped",
}
ALIASES = {
    "reproduced": REPRODUCED,
    "not-reproduced": NOT_REPRODUCED,
    "inconclusive": INCONCLUSIVE,
    "skipped": SKIPPED,
}


def normalize(raw: str) -> str:
    # Agents may drop the emoji variation selector (U+FE0F) from ⚠️ and ⏭️.
    token = raw.strip().replace("️", "")
    for emoji in LABELS:
        if token == emoji.replace("️", ""):
            return emoji
    if token.lower() in ALIASES:
        return ALIASES[token.lower()]
    raise ValueError(f"unknown verdict: {raw!r}")


def overall(verdicts: list[str]) -> str:
    if not verdicts:
        raise ValueError("no verdicts given")
    if REPRODUCED in verdicts:
        return REPRODUCED
    in_scope = [v for v in verdicts if v != SKIPPED]
    if not in_scope:
        return SKIPPED
    if all(v == NOT_REPRODUCED for v in in_scope):
        return NOT_REPRODUCED
    return INCONCLUSIVE


def parse_json(text: str) -> list[str]:
    items = json.loads(text)
    if not isinstance(items, list):
        raise TypeError("JSON input must be a list")
    return [item["verdict"] if isinstance(item, dict) else item for item in items]


def report(verdict: str) -> str:
    publish = "no" if verdict == SKIPPED else "yes"
    return f"VERDICT={verdict}\nLABEL={LABELS[verdict]}\nPUBLISH={publish}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Overall repro verdict from per-scenario verdicts.")
    parser.add_argument("verdicts", nargs="+", help="per-scenario verdicts, or - for JSON on stdin")
    args = parser.parse_args(argv)
    try:
        raw = parse_json(sys.stdin.read()) if args.verdicts == ["-"] else args.verdicts
        print(report(overall([normalize(v) for v in raw])))
    except (ValueError, TypeError, KeyError, AttributeError) as err:
        print(f"verdict.py: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
