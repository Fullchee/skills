#!/usr/bin/env bash
# Install this repo's workflows and their helper scripts into ~/.claude/workflows.
set -euo pipefail

repo="$(dirname "$0")/.."
dest="${HOME}/.claude/workflows"
mkdir -p "${dest}"
# Archive HEAD, not the working tree, so uncommitted edits never reach other sessions.
git -C "${repo}" archive HEAD workflows | tar -x --strip-components=1 -C "${dest}"
