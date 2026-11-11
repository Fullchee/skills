#!/usr/bin/env python3
"""Add a "replace <misheard> with <term>" rule to Hex's dictation vocabulary.

Usage: add_vocabulary.py <settings.json> replace <misheard> with <term>
Prints one line saying what changed: added, updated, or unchanged.
"""

import json
import re
import sys
from pathlib import Path

REPLACE = re.compile(r"replace\s+(?P<misheard>.+?)\s+with\s+(?P<term>.+)", re.IGNORECASE)


def parse_rule(text: str) -> tuple[str, str]:
    match = REPLACE.fullmatch(text.strip())
    if not match:
        raise ValueError(f'expected "replace <misheard> with <term>", got "{text}"')
    return match["misheard"], match["term"]


def add_rule(settings: dict, misheard: str, term: str) -> str:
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
        misheard, term = parse_rule(" ".join(argv[2:]))
    except ValueError as error:
        print(error, file=sys.stderr)
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[1])
    settings = json.loads(path.read_text())
    print(add_rule(settings, misheard, term))
    # Hex writes 2-space JSON with a trailing newline; matching it keeps chezmoi diffs to the new lines.
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
