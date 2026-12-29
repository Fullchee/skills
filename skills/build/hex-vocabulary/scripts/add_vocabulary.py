#!/usr/bin/env python3
"""Add "replace <misheard> with <term>" rules to Hex's dictation vocabulary.

Usage: add_vocabulary.py <vocabulary.json> replace <misheard> with <term> [and <misheard> with <term>]...
Prints one line per rule saying what changed: added, updated, or unchanged.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPLACE = re.compile(r"(?:replace\s+)?(?P<misheard>.+?)\s+with\s+(?P<term>.+)", re.IGNORECASE)
AND = re.compile(r"\s+and\s+", re.IGNORECASE)
WITH = re.compile(r"\swith\s", re.IGNORECASE)


def strip_wrapping_quotes(phrase: str) -> str:
    # Hex matches spoken words, and speech never contains the quotes typed around a phrase.
    return re.sub(r"""^(["'])(.+)\1$""", r"\2", phrase)


def parse_rules(text: str) -> list[tuple[str, str]]:
    if not re.match(r"replace\s", text.strip(), re.IGNORECASE):
        raise ValueError(f'expected "replace <misheard> with <term>", got "{text}"')
    rules: list[str] = []
    for piece in AND.split(text.strip()):
        # A piece without "with" belongs to its neighbour, as in "rock and roll with rock'n'roll".
        if rules and not (WITH.search(rules[-1]) and WITH.search(piece)):
            rules[-1] += " and " + piece
        else:
            rules.append(piece)
    pairs: list[tuple[str, str]] = []
    for rule in rules:
        match = REPLACE.fullmatch(rule)
        if match is None:
            raise ValueError(f'expected "replace <misheard> with <term>", got "{text}"')
        pairs.append((strip_wrapping_quotes(match["misheard"]), strip_wrapping_quotes(match["term"])))
    return pairs


def add_rule(settings: dict[str, Any], misheard: str, term: str) -> str:
    rule = f"{misheard} -> {term}"
    vocabulary = settings.setdefault("vocabulary", [])
    for i, entry in enumerate(vocabulary):
        # Hex also stores a term with no sounds-like list as a bare string.
        if isinstance(entry, str):
            if entry == term:
                vocabulary[i] = {"term": term, "sounds_like": [misheard]}
                return f"updated {rule}"
            continue
        if entry["term"] == term:
            if misheard in entry["sounds_like"]:
                return f"unchanged {rule}: already present"
            entry["sounds_like"].append(misheard)
            return f"updated {rule}"
    vocabulary.append({"term": term, "sounds_like": [misheard]})
    return f"added {rule}"


def main(argv: list[str]) -> int:
    try:
        rules = parse_rules(" ".join(argv[2:]))
    except ValueError as error:
        print(error, file=sys.stderr)
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[1])
    settings = json.loads(path.read_text())
    for misheard, term in rules:
        print(add_rule(settings, misheard, term))
    # Matches the 2-space JSON with a trailing newline that the chezmoi repo keeps.
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
