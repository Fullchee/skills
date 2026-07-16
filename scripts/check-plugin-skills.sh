#!/usr/bin/env bash
# Verify .claude-plugin/plugin.json lists every skill (dir with a SKILL.md).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

PLUGIN=".claude-plugin/plugin.json"

# Actual skills on disk: every dir containing a SKILL.md, as "./path".
actual="$(find skills -name SKILL.md -print0 \
  | xargs -0 -n1 dirname \
  | sed 's|^|./|' \
  | sort)"

# Declared skills in plugin.json.
declared="$(jq -r '.skills[]' "$PLUGIN" | sort)"

missing="$(comm -23 <(echo "$actual") <(echo "$declared"))"
extra="$(comm -13 <(echo "$actual") <(echo "$declared"))"

status=0
if [ -n "$missing" ]; then
  echo "❌ Skills on disk but missing from $PLUGIN:"
  echo "$missing" | sed 's/^/   /'
  status=1
fi
if [ -n "$extra" ]; then
  echo "❌ Listed in $PLUGIN but no SKILL.md on disk:"
  echo "$extra" | sed 's/^/   /'
  status=1
fi

[ $status -eq 0 ] && echo "✅ plugin.json skills in sync"
exit $status
