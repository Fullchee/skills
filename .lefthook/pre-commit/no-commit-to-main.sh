#!/usr/bin/env bash
# A lefthook script, not a command: lefthook skips commands when no files are staged.
set -euo pipefail

if [[ "$(git branch --show-current)" == main ]]; then
  echo "main changes only through merged PRs: commit on a branch, push it, then gh pr create" >&2
  exit 1
fi
