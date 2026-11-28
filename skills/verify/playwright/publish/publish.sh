#!/usr/bin/env bash
# Publishes a run in one go: attaches the scene images and the spec zip to the Jira ticket and posts one
# comment, puts the write-up in the PR description (pr-body.sh), posts the PR line comments
# (pr-comments.ts), and records the run (record.ts). Needs <spec dir>/scope.json (see writeup.ts).
# Usage (from the repo root, after Look): publish.sh <TICKET> [--before-after] [--changed k1,k2] [--jira-only]
#   --changed: a re-run's reshot and new scene keys. The Jira comment shows only those (the rest link the
#   comment that last showed them); the PR description shows every scene.
#   --jira-only: resume after JIRA=failed with no comment posted; skips the PR and the run record.
# Prints JIRA= (the comment URL, or why it was skipped), ATTACHED=, PR=, LINE_COMMENTS=; details on stderr.
# Never deletes or edits anything on the ticket: each run adds its attachments and one comment (see publish-jira.sh).
# Jira auth, as jira.sh (see jira-api.sh): $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

usage="usage: publish.sh <TICKET> [--before-after] [--changed k1,k2] [--jira-only]"
ticket="${1:?${usage}}"
shift
before_after=() changed=() jira_only=""
while (($#)); do
    case $1 in
    --before-after) before_after=(--before-after) && shift ;;
    --changed) changed=(--changed "${2:?${usage}}") && shift 2 ;;
    --jira-only) jira_only=1 && shift ;;
    *) echo "${usage}" >&2 && exit 2 ;;
    esac
done

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill="$(dirname "${here}")"
repo="$(git rev-parse --show-toplevel)"
cd "${repo}"
spec_dir="app/frontend/app/tests/pr/${ticket}"
base="$(gh pr view --json baseRefName -q .baseRefName)" || { echo "no PR for this branch" >&2 && exit 1; }
out="$(mktemp -d)"
"${here}/collect.sh" "${ticket}" "${out}" >/dev/null
node "${here}/writeup.ts" "${spec_dir}" >/dev/null # fails fast on a missing scope.json, before any upload

# A Jira failure still publishes the PR side; publish-jira.sh prints why it stopped.
jira_lines="$("${here}/publish-jira.sh" "${ticket}" "${out}" ${changed[@]+"${changed[@]}"})" || true
jira="$(sed -n 's/^JIRA=//p' <<<"${jira_lines}")"
attached="$(sed -n 's/^ATTACHED=//p' <<<"${jira_lines}")"
zip_id="$(sed -n 's/^ZIP_ID=//p' <<<"${jira_lines}")"
jira_url=""
if [[ ${jira} == https://* ]]; then jira_url="${jira}"; else echo "Jira ${jira}" >&2; fi

if [[ -n ${jira_only} ]]; then
    echo "JIRA=${jira:-skipped}"
    echo "ATTACHED=${attached:-none}"
    [[ -n ${jira_url} ]]
    exit
fi

{
    node "${here}/writeup.ts" "${spec_dir}" --html ${zip_id:+--attachment-id "${zip_id}"}
    if [[ -n ${jira_url} ]]; then printf '\n[Jira comment for this run](%s)\n' "${jira_url}"; fi
} >"${out}/pr-section.md"
status=0
pr="$("${here}/pr-body.sh" "${out}/pr-section.md" "${out}" "${spec_dir}/uploads.json" | tail -1)" || status=$?
comments="$(node "${here}/pr-comments.ts" "${spec_dir}")" || comments="failed (see stderr)"
node "${skill}/rerun/record.ts" "${spec_dir}" --base "${base}" ${before_after[@]+"${before_after[@]}"} \
    ${changed[@]+"${changed[@]}"} ${jira_url:+--jira "${jira_url}"} --section "${out}/pr-section.md" >&2

echo "JIRA=${jira:-skipped}"
echo "ATTACHED=${attached:-none}"
echo "PR=${pr:-failed}$( ((status == 3)) && echo " (some files not uploaded; see stderr)" || true)"
echo "LINE_COMMENTS=${comments}"
exit "${status}"
