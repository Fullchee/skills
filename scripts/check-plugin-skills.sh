#!/usr/bin/env bash
# Verify .claude-plugin/plugin.json and README.md both list every skill
# (a skill = any directory containing a SKILL.md).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

PLUGIN=".claude-plugin/plugin.json"
status=0

# Compare two sorted "./path" lists. $1=label $2=expected(disk) $3=actual
compare() {
  local label="$1" missing extra
  missing="$(comm -23 <(echo "$2") <(echo "$3"))"
  extra="$(comm -13 <(echo "$2") <(echo "$3"))"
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

# Skills on disk.
actual="$(find skills -name SKILL.md -print0 \
  | xargs -0 -n1 dirname \
  | sed 's|^|./|' \
  | sort)"

declared="$(jq -r '.skills[]' "$PLUGIN" | sort)"

# README rows link to ./skills/<group>/<skill>/SKILL.md.
documented="$(grep -o '](\./skills/[^)]*/SKILL\.md)' README.md \
  | sed 's|^](\.|.|; s|/SKILL\.md)$||' \
  | sort -u || true)"

compare "$PLUGIN" "$actual" "$declared"
compare "README.md" "$actual" "$documented"

[ $status -eq 0 ] && echo "✅ plugin.json and README.md skills in sync"
exit $status
