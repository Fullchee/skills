#!/usr/bin/env python3
"""Add a term and its sounds-like spellings to Hex's dictation vocabulary.

Usage: add_vocabulary.py <settings.json> <term> [sounds_like ...]
Prints one line saying what changed: added, updated, or unchanged.
"""

import json
import sys
from pathlib import Path


def add_term(settings: dict, term: str, sounds_like: list[str]) -> str:
    vocabulary = settings.setdefault("vocabulary", [])
    for i, entry in enumerate(vocabulary):
        # Hex also stores a term with no sounds-like list as a bare string.
        if isinstance(entry, str):
            if entry != term:
                continue
            if not sounds_like:
                return f"unchanged {term}: already present"
            vocabulary[i] = {"term": term, "sounds_like": list(dict.fromkeys(sounds_like))}
            return f"updated {term}: sounds like {', '.join(sounds_like)}"
        if entry["term"] == term:
            new = [s for s in sounds_like if s not in entry["sounds_like"]]
            entry["sounds_like"].extend(new)
            if new:
                return f"updated {term}: sounds like {', '.join(new)}"
            return f"unchanged {term}: already present"
    vocabulary.append({"term": term, "sounds_like": list(dict.fromkeys(sounds_like))})
    hint = f": sounds like {', '.join(sounds_like)}" if sounds_like else ""
    return f"added {term}{hint}"


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[1])
    settings = json.loads(path.read_text())
    print(add_term(settings, argv[2], argv[3:]))
    # Hex writes 2-space JSON with a trailing newline; matching it keeps chezmoi diffs to the new lines.
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
