#!/usr/bin/env bash
# Install the workflows' helper scripts into ~/.claude/workflows/scripts.
# The fz plugin ships the workflows themselves; a copy in ~/.claude/workflows lists each one twice.
set -euo pipefail

repo="$(dirname "$0")/.."
dest="${HOME}/.claude/workflows"
mkdir -p "${dest}"
# Archive HEAD, not the working tree, so uncommitted edits never reach other sessions.
git -C "${repo}" archive HEAD workflows/scripts | tar -x --strip-components=1 -C "${dest}"
