#!/usr/bin/env bash
# Set up a fresh clone or worktree for development. Safe to rerun.
set -euo pipefail

cd "$(dirname "$0")/.."

missing=()
for tool in mise lefthook shellcheck shfmt node; do
    command -v "${tool}" >/dev/null || missing+=("${tool}")
done
if ((${#missing[@]})); then
    if ! command -v brew >/dev/null; then
        echo "setup: install these tools, then rerun: ${missing[*]}" >&2
        exit 1
    fi
    brew install "${missing[@]}"
fi

mise trust --quiet mise.toml
mise install
mise exec -- uv sync --frozen
mise exec -- bun install --cwd site --frozen-lockfile
mise exec -- bun install --cwd skills/plan/questionnaire/site --frozen-lockfile
lefthook install

echo "Setup done. Run the tests with: mise run test"
