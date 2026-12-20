#!/usr/bin/env bash
# Update global skills and record the lock file in the chezmoi source repo.
set -euo pipefail

src="$(chezmoi source-path)"
here="$(dirname "$0")"

"${here}/install-workflows.sh"

# `skills update` pulls from the remote, so unpushed commits would be missed.
unpushed="$(git -C "${here}" rev-list '@{u}..HEAD' 2>/dev/null || true)"
if [[ -n "${unpushed}" ]]; then
    echo "update-skills: unpushed commits, skipping" >&2
    exit 0
fi

# `add` installs skills created since the last run; `update` only refreshes installed ones.
pnpx skills add Fullchee/skills --global --skill '*' --agent '*' --yes
# rex-mobile ships its own jira skill, and a global copy would hide it there.
pnpx skills remove jira --global --yes
# review-pr's maintained copy, with the scheduled-review scripts, lives in the home plugin.
pnpx skills add WatrHub/home --global --skill review-pr --agent '*' --yes
pnpx skills update --global
chezmoi add "${HOME}/.agents/.skill-lock.json"
git -C "${src}" add dot_agents/dot_skill-lock.json
git -C "${src}" diff --cached --quiet -- dot_agents/dot_skill-lock.json \
    || git -C "${src}" commit -m "chore(skills): update global skills" -- dot_agents/dot_skill-lock.json
