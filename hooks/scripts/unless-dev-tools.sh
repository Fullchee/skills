#!/usr/bin/env bash
# Runs a hook command and passes it the hook JSON on stdin, unless the project enables the team dev-tools plugin:
# it ships the same hooks, and a hook must never run twice.
# Usage: unless-dev-tools.sh <command> [args...]
set -euo pipefail

# Claude Code passes a socket as stdin, and Linux cannot open a socket through /dev/stdin.
input=$(cat)
project=${CLAUDE_PROJECT_DIR:-$(jq -r '.cwd // empty' <<<"${input}" || true)}
settings="${project}/.claude/settings.json"
# Starting jq takes seconds on a loaded machine, so start it only for settings that name the plugin.
if [[ -f ${settings} && $(<"${settings}") == *dev-tools@dev-tools* ]]; then
	enabled=$(jq -r '.enabledPlugins["dev-tools@dev-tools"] // false' "${settings}" 2>/dev/null || true)
	if [[ ${enabled} == true ]]; then
		exit 0
	fi
fi
exec "$@" <<<"${input}"
