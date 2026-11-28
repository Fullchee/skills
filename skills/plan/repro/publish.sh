#!/usr/bin/env bash
# Posts a repro run to its Jira ticket as one comment: attaches every image the write-up links as
# ./<scene key>.png (from <spec dir>/shots/plain/) and the spec bundle, appends a link to the bundle,
# then posts the write-up.
# Usage (from the repo root, after Look): publish.sh <TICKET> <WRITEUP.md>
# Prints JIRA= (the comment URL, or why it stopped) and ATTACHED=. Never edits or deletes anything on the
# ticket: every attachment gets this run's timestamp, so an earlier run's files are never reused or replaced.
# Checks the comment's length and the images before uploading anything.
# Jira auth, as jira.sh (see jira-api.sh): $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

usage="usage: publish.sh <TICKET> <WRITEUP.md>"
ticket="${1:?${usage}}"
writeup="$(realpath "${2:?${usage}}")"

# On exit, $step says what was running, so a failed command reports it.
jira="" attached=() step="failed: Jira setup"
report() {
    (($? == 0)) || jira="${jira:-${step}}"
    echo "JIRA=${jira}"
    echo "ATTACHED=${attached[*]:-none}"
}
trap report EXIT
stop() {
    jira="$1"
    exit 1
}

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(git rev-parse --show-toplevel)"
cd "${repo}"
# shellcheck source=../jira/scripts/jira-api.sh
source "$(dirname "${here}")/jira/scripts/jira-api.sh"

JIRA_COMMENT_LIMIT=32767
shots="app/frontend/app/tests/pr/${ticket}/shots/plain"
out="$(mktemp -d)"
stamp="$(date +%Y%m%d-%H%M%S)"

# shellcheck disable=SC2310 # jira_auth reports its own failure in $JIRA_AUTH_ERROR
jira_auth || stop "skipped: ${JIRA_AUTH_ERROR}"

images=()
links="$({ grep -oE '\]\(\./[^)]+\)' "${writeup}" || true; } | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u)"
while IFS= read -r f; do
    [[ -n "${f}" ]] || continue
    [[ -f "${shots}/${f}" ]] || stop "failed: the write-up links ./${f}, which isn't in ${shots}"
    images+=("${f}")
done <<<"${links}"

# The stamped names and the bundle line add under 1000 characters, hence the margin.
step="failed: pandoc"
to_wiki_comment "${writeup}" "${out}/check.wiki"
length="$(wc -m <"${out}/check.wiki" | tr -d ' ')"
((length < JIRA_COMMENT_LIMIT - 1000)) || stop "failed: write-up is ${length} characters, over Jira's ${JIRA_COMMENT_LIMIT}"

cp "${writeup}" "${out}/comment.md"
for f in ${images[@]+"${images[@]}"}; do
    name="${ticket}-repro-${stamp}-${f}"
    step="failed: upload of ${f}"
    attach_file "${ticket}" "${shots}/${f}" "${name}" >/dev/null
    attached+=("${name}")
    FROM="](./${f})" TO="](${name})" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "${out}/comment.md"
done

step="failed: bundle.sh"
"$(dirname "${here}")/playwright-harness/bundle.sh" "${ticket}" "${out}" >/dev/null
step="failed: zip upload"
name="${ticket}-repro-${stamp}.zip"
zip_id="$(attach_file "${ticket}" "${out}/${ticket}-playwright.zip" "${name}")"
attached+=("${name}")
# shellcheck disable=SC2016 # the backticks are markdown
printf '\nSpec and harness to rerun it (unzip into `app/frontend/app`, then `tests/pr/setup.sh %s && tests/pr/run.sh %s --ui`): [%s](%s/rest/api/2/attachment/content/%s)\n' \
    "${ticket}" "${ticket}" "${name}" "${SITE}" "${zip_id}" >>"${out}/comment.md"

step="failed: pandoc"
to_wiki_comment "${out}/comment.md" "${out}/comment.wiki"
step="failed: comment not posted"
id="$(jq -n --rawfile body "${out}/comment.wiki" '{body: $body}' |
    api POST "issue/${ticket}/comment" -H 'Content-Type: application/json' --data @- | jq -r .id)"
jira="${SITE}/browse/${ticket}?focusedCommentId=${id}"
