#!/usr/bin/env bash
# Puts mise.toml's tools on PATH for Claude's Bash commands, which never read the shell profile's `mise activate`.
set -euo pipefail

cd "${CLAUDE_PROJECT_DIR:?}"
if [[ ! -f mise.toml ]] || ! command -v mise >/dev/null 2>&1; then
	exit 0
fi

# Installs first: mise env leaves a tool off PATH, with no warning, until its bumped version is installed.
# Only when a tool is missing: mise install adds platforms to mise.lock even when every tool is installed.
# No proxy: mise honours the macOS system proxy, which can refuse CONNECT.
missing=$(mise ls --current --missing --no-header)
if [[ -n ${missing} ]] && ! NO_PROXY='*' no_proxy='*' mise install --quiet >&2; then
	echo "mise install failed, so Bash uses the tools already on PATH: see the error above." >&2
	exit 1
fi
mise env --shell bash >>"${CLAUDE_ENV_FILE:?}"
