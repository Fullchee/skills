#!/usr/bin/env bash
# Update the fz plugin and third-party global skills, and record the lock file in the chezmoi source repo.
set -euo pipefail

src="$(chezmoi source-path)"
here="$(dirname "$0")"

"${here}/install-workflows.sh"

# `plugin update` pulls from the remote, so unpushed commits would be missed.
unpushed="$(git -C "${here}" rev-list '@{u}..HEAD' 2>/dev/null || true)"
if [[ -n "${unpushed}" ]]; then
    echo "update-skills: unpushed commits, skipping" >&2
    exit 0
fi

# The plugin ships this repo's skills; a global copy would list each one twice in Claude Code.
claude plugin marketplace update fz
claude plugin update fz@fz
bunx skills update --global

# Every machine shares this lock file, so a machine with fewer skills must not overwrite it.
missing="$(jq -r --slurpfile here "${HOME}/.agents/.skill-lock.json" \
    '.skills | with_entries(select(.value.source != "Fullchee/skills")) | keys - ($here[0].skills | keys) | join(" ")' \
    "${src}/dot_agents/dot_skill-lock.json")"
if [[ -n "${missing}" ]]; then
    echo "update-skills: not saving the lock file, this machine lacks: ${missing}" >&2
    exit 0
fi
chezmoi add "${HOME}/.agents/.skill-lock.json"
git -C "${src}" add dot_agents/dot_skill-lock.json
git -C "${src}" diff --cached --quiet -- dot_agents/dot_skill-lock.json \
    || git -C "${src}" commit -m "chore(skills): update global skills" -- dot_agents/dot_skill-lock.json
