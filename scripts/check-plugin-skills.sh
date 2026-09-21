#!/usr/bin/env bash
# Verify .claude-plugin/marketplace.json and README.md both list every skill
# (a skill = any directory containing a SKILL.md).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

PLUGIN=".claude-plugin/marketplace.json"
status=0

# Compare two sorted "./path" lists. $1=label $2=expected(disk) $3=actual
compare() {
  local label="$1" diffout missing extra
  diffout="$(diff -u <(echo "$2") <(echo "$3") || true)"
  missing="$(echo "$diffout" | grep '^-[^-]' | cut -c2- || true)"
  extra="$(echo "$diffout" | grep '^+[^+]' | cut -c2- || true)"
  if [ -n "$missing" ]; then
    echo "❌ Skills on disk but missing from $label:"
    echo "$missing" | sed 's/^/   /'
    status=1
  fi
  if [ -n "$extra" ]; then
    echo "❌ Listed in $label but no SKILL.md on disk:"
    echo "$extra" | sed 's/^/   /'
    status=1
  fi
}

# Skills on disk, excluding any git-ignored (e.g. via .git/info/exclude).
actual="$(find skills -name SKILL.md -print0 \
  | xargs -0 -n1 dirname \
  | while IFS= read -r dir; do
      git check-ignore -q "$dir" || echo "$dir"
    done \
  | sed 's|^|./|' \
  | sort)"

declared="$(jq -r '.plugins[].skills[]' "$PLUGIN" | sort)"

# README rows link to ./skills/<group>/<skill>/SKILL.md.
documented="$(grep -o '](\./skills/[^)]*/SKILL\.md)' README.md \
  | sed 's|^](\.|.|; s|/SKILL\.md)$||' \
  | sort -u || true)"

compare "$PLUGIN" "$actual" "$declared"
compare "README.md" "$actual" "$documented"

[ $status -eq 0 ] && echo "✅ marketplace.json and README.md skills in sync"
exit $status
