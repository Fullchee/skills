#!/usr/bin/env bash
# Update global skills and record the lock file in the chezmoi source repo.
set -euo pipefail

src="$(chezmoi source-path)"

# `skills update` pulls from the remote, so unpushed commits would be missed.
if [ -n "$(git -C "$(dirname "$0")" rev-list '@{u}..HEAD' 2>/dev/null)" ]; then
    echo "update-skills: unpushed commits, skipping" >&2
    exit 0
fi

# `add` installs skills created since the last run; `update` only refreshes installed ones.
pnpx skills add Fullchee/skills --global --skill '*' --agent '*' --yes
pnpx skills update --global
# chezmoi auto-commits on `add`, and the end-of-file hook rejects a lock without a final newline.
home_lock="$HOME/.agents/.skill-lock.json"
[ -z "$(tail -c1 "$home_lock")" ] || echo >> "$home_lock"
chezmoi add "$home_lock"
git -C "$src" add dot_agents/dot_skill-lock.json
git -C "$src" diff --cached --quiet -- dot_agents/dot_skill-lock.json \
    || git -C "$src" commit -m "chore(skills): update global skills" -- dot_agents/dot_skill-lock.json
