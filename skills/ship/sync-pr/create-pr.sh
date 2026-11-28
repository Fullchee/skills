#!/usr/bin/env bash
# Push the current branch and open a draft PR titled "[TICKET] <conventional commit>",
# with the repo's PR template as the body (placeholders left for the agent).
#
# Usage: create-pr.sh <base-branch> <title>
#   e.g. create-pr.sh main "[DEV-4903] ci(update-changelog): Don't post changelog to Slack"
#
# Adapted from the `create-pr` zsh function in chezmoi's shell-init/rc/git.sh,
# but standalone and non-interactive: the base branch is passed in instead of
# picked via fzf, nothing is stashed, and no browser is opened.
set -euo pipefail

base=${1:?usage: create-pr.sh <base-branch> <title>}
base=${base#origin/}
title=${2:?usage: create-pr.sh <base-branch> <title>}

branch=$(git rev-parse --abbrev-ref HEAD)
case "${branch}" in
main | master | develop | HEAD)
    echo "Error: cannot create a PR from '${branch}'." >&2
    exit 1
    ;;
*) ;;
esac

ticket=$(grep -oE '[A-Z]+-[0-9]+' <<<"${branch}" | head -1) || {
    echo "Error: no Jira ticket ID in branch '${branch}'." >&2
    exit 1
}

# Title: "[TICKET] type(scope): description", under 65 chars.
if [[ ! "${title}" =~ ^\[${ticket}\]\ [a-z]+(\([^\)]+\))?!?:\ .+ ]]; then
    echo "Error: title must look like '[${ticket}] type(scope): description', got '${title}'." >&2
    exit 1
fi
if ((${#title} >= 65)); then
    echo "Error: title is ${#title} chars; must be under 65: '${title}'." >&2
    exit 1
fi

# gh can't open a PR with no commits ahead of the base.
ahead=$(git rev-list --count "origin/${base}..HEAD")
if ((ahead == 0)); then
    git commit --allow-empty -m 'Empty commit: trigger GH actions'
fi

git push --set-upstream origin HEAD --no-verify

# Body: the repo's PR template with its first (title) line swapped for ours.
repo_root=$(git rev-parse --show-toplevel)
template=$(find "${repo_root}/.github" -maxdepth 1 -iname 'pull_request_template.md' 2>/dev/null | head -1) || template=""
if [[ -n "${template}" ]]; then
    template_rest=$(tail -n +2 "${template}")
else
    template_rest="
{AI SUMMARY}

---

{AI APPROACH/REVIEW INSTRUCTIONS}

{AI CHECKS}"
fi

gh pr create \
    --base "${base}" \
    --title "${title}" \
    --body "# ${title}
${template_rest}
" \
    --assignee "@me" \
    --draft
