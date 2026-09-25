#!/usr/bin/env bash
# Push the current branch and open a draft PR titled "[TICKET] <Jira summary>",
# with the repo's PR template as the body (placeholders left for the agent).
#
# Usage: create-pr.sh <base-branch>   # e.g. main or origin/main
#
# Adapted from the `create-pr` zsh function in chezmoi's shell-init/rc/git.sh,
# but standalone and non-interactive: the base branch is passed in instead of
# picked via fzf, nothing is stashed, and no browser is opened.
set -euo pipefail

base=${1:?usage: create-pr.sh <base-branch>}
base=${base#origin/}

branch=$(git rev-parse --abbrev-ref HEAD)
case "$branch" in
main | master | develop | HEAD)
    echo "Error: cannot create a PR from '$branch'." >&2
    exit 1
    ;;
esac

ticket=$(grep -oE '[A-Z]+-[0-9]+' <<<"$branch" | head -1) || {
    echo "Error: no Jira ticket ID in branch '$branch'." >&2
    exit 1
}

# gh can't open a PR with no commits ahead of the base.
if [[ $(git rev-list --count "origin/$base..HEAD") -eq 0 ]]; then
    git commit --allow-empty -m 'Empty commit: trigger GH actions'
fi

git push --set-upstream origin HEAD --no-verify

# Title: prefer the Jira summary; fall back to the branch slug after the ticket ID.
summary=$(acli jira workitem view "$ticket" --fields summary --json 2>/dev/null |
    jq -r '.fields.summary // empty' 2>/dev/null) || summary=""
if [[ -z "$summary" ]]; then
    slug=${branch#*"$ticket"}
    slug=${slug#-}
    slug=${slug//-/ }
    summary="$(tr '[:lower:]' '[:upper:]' <<<"${slug:0:1}")${slug:1}"
fi
title="[$ticket] $summary"

# Body: the repo's PR template with its first (title) line swapped for ours.
repo_root=$(git rev-parse --show-toplevel)
template=$(find "$repo_root/.github" -maxdepth 1 -iname 'pull_request_template.md' 2>/dev/null | head -1) || template=""
if [[ -n "$template" ]]; then
    template_rest=$(tail -n +2 "$template")
else
    template_rest="
{AI SUMMARY}

---

{AI APPROACH/REVIEW INSTRUCTIONS}

{AI CHECKS}"
fi

gh pr create \
    --base "$base" \
    --title "$title" \
    --body "# $title
$template_rest
" \
    --assignee "@me" \
    --draft
