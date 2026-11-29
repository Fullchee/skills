#!/usr/bin/env bash
# A lefthook script, not a command: lefthook skips commands when HEAD matches its push target,
# even when another ref is pushed to main.
set -euo pipefail

# git passes "<local ref> <local sha> <remote ref> <remote sha>" per pushed ref on stdin
if grep -q ' refs/heads/main '; then
  echo "main changes only through merged PRs: push a branch, then gh pr create" >&2
  exit 1
fi
