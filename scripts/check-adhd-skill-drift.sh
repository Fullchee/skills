#!/usr/bin/env bash
# Compare skills/personal/i-have-adhd/SKILL.md (body only, frontmatter excluded)
# against the upstream ayghri/i-have-adhd source.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

LOCAL="skills/personal/i-have-adhd/SKILL.md"
UPSTREAM_URL="https://raw.githubusercontent.com/ayghri/i-have-adhd/main/skills/i-have-adhd/SKILL.md"

strip_frontmatter() {
  awk '/^---$/{c++; next} c>=2'
}

upstream="$(curl -sf --max-time 5 "$UPSTREAM_URL" | strip_frontmatter)" || {
  echo "⚠️  Could not fetch upstream SKILL.md (offline?) — skipping drift check."
  exit 0
}

local_body="$(strip_frontmatter < "$LOCAL")"

if [ "$local_body" != "$upstream" ]; then
  echo "❌ $LOCAL has drifted from upstream ($UPSTREAM_URL)."
  echo "   Run: diff <(awk '/^---\$/{c++;next} c>=2' $LOCAL) <(curl -s $UPSTREAM_URL | awk '/^---\$/{c++;next} c>=2')"
  exit 1
fi

echo "✅ i-have-adhd SKILL.md matches upstream"
