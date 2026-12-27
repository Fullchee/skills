#!/usr/bin/env bash
# Update third-party global skills and record the lock file in the chezmoi source repo.
set -euo pipefail

src="$(chezmoi source-path)"
here="$(dirname "$0")"

"${here}/install-workflows.sh"

# This repo's skills reach Claude Code through the auto-updating fz plugin, so only third-party ones are updated here.
# `claude plugin update` fires this repo's SessionEnd hook, which runs this script: calling it here loops forever.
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
