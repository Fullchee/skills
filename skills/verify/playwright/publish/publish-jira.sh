#!/usr/bin/env bash
# Publish's Jira half (publish.sh runs it): attaches the scene images and the spec zip to the ticket and
# posts one comment.
# Usage (from the repo root, after collect.sh filled OUT_DIR): publish-jira.sh <TICKET> <OUT_DIR> [--changed k1,k2]
# Prints JIRA= (the comment URL, or why it stopped), ATTACHED= and ZIP_ID=, and exits 1 when it stopped.
# Never deletes or edits anything on the ticket: a file whose name and size match an earlier attachment
# reuses it, and any other name an earlier run attached gets a timestamp. The comment's length is checked
# before any upload, so an over-long write-up attaches nothing.
set -euo pipefail

usage="usage: publish-jira.sh <TICKET> <OUT_DIR> [--changed k1,k2]"
ticket="${1:?${usage}}"
out="${2:?${usage}}"
shift 2
changed=("$@")
# On exit, $step says what was running, so a failed command reports it.
jira="" attached=() zip_id="" step="failed: Jira setup"
report() {
    (($? == 0)) || jira="${jira:-${step}}"
    echo "JIRA=${jira}"
    echo "ATTACHED=${attached[*]:-none}"
    echo "ZIP_ID=${zip_id}"
}
trap report EXIT

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill="$(dirname "${here}")"
# shellcheck source=../../../plan/jira/scripts/jira-api.sh
source "${skill}/../jira/scripts/jira-api.sh"

JIRA_COMMENT_LIMIT=32767
spec_dir="app/frontend/app/tests/pr/${ticket}"
zips="${spec_dir}/jira-zips.json"

fresh_name() {
    if grep -qxF "$1" <<<"${taken}"; then echo "${1%.*}-${stamp}.${1##*.}"; else echo "$1"; fi
}

# reusable <FILE> <NAME>: prints an earlier attachment's name for the same file (NAME, or NAME with a run
# stamp, at the same byte size), so a resumed run doesn't attach it twice.
reusable() {
    local size
    size="$(wc -c <"$1" | tr -d ' ')"
    jq -r --arg base "${2%.*}" --arg ext "${2##*.}" --argjson size "${size}" '
        .[] | select(.size == $size)
        | select(.filename == "\($base).\($ext)" or (.filename | test("^\($base | gsub("[.]"; "\\.") )-[0-9]{8}-[0-9]{6}[.]\($ext)$")))
        | .filename' <<<"${attachments}" | tail -1
}

# shellcheck disable=SC2310 # jira_auth reports its own failure in $JIRA_AUTH_ERROR
jira_auth || { jira="skipped: ${JIRA_AUTH_ERROR}" && exit 1; }
step="skipped: couldn't read ${ticket}"
attachments="$(api GET "issue/${ticket}?fields=attachment" | jq '[.fields.attachment[] | {filename, size}]')"
taken="$(jq -r '.[].filename' <<<"${attachments}")"
stamp="$(date +%Y%m%d-%H%M%S)"

# Fail before attaching anything: the stamped names below add a few characters, hence the margin.
step="failed: writeup.ts or pandoc"
node "${here}/writeup.ts" "${spec_dir}" --attachment-id 0 ${changed[@]+"${changed[@]}"} >"${out}/jira.md"
to_wiki_comment "${out}/jira.md" "${out}/jira.wiki"
length="$(wc -m <"${out}/jira.wiki" | tr -d ' ')"
if ((length >= JIRA_COMMENT_LIMIT - 1000)); then
    jira="failed: write-up is ${length} characters, over Jira's ${JIRA_COMMENT_LIMIT}; trim the scenes' saved responses (shots/*/*.json)"
    exit 1
fi

# The zip changes only with the spec or the harness: an unchanged one reuses its earlier attachment.
step="failed: zip upload"
[[ -f ${zips} ]] || echo '{}' >"${zips}"
hash="$(unzip -p "${out}/${ticket}-playwright.zip" | shasum -a 256 | cut -d' ' -f1)"
zip_id="$(jq -r --arg h "${hash}" '.[$h] // empty' "${zips}")"
if [[ -z ${zip_id} ]]; then
    name="$(fresh_name "${ticket}-playwright.zip")"
    zip_id="$(attach_file "${ticket}" "${out}/${ticket}-playwright.zip" "${name}")"
    attached+=("${name}")
    jq --arg h "${hash}" --arg id "${zip_id}" '.[$h] = $id' "${zips}" >"${out}/zips.json"
    mv "${out}/zips.json" "${zips}"
fi

step="failed: writeup.ts"
node "${here}/writeup.ts" "${spec_dir}" --attachment-id "${zip_id}" ${changed[@]+"${changed[@]}"} >"${out}/jira.md"
links="$({ grep -oE '\]\(\./[^)]+\)' "${out}/jira.md" || true; } | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u)"
while IFS= read -r f; do
    [[ -n "${f}" ]] || continue
    [[ -f "${out}/${f}" ]] || { echo "not in ${out}: ${f}" >&2 && continue; }
    step="failed: upload of ${f}"
    name="$(reusable "${out}/${f}" "${f}")"
    if [[ -z ${name} ]]; then
        name="$(fresh_name "${f}")"
        attach_file "${ticket}" "${out}/${f}" "${name}" >/dev/null
        attached+=("${name}")
    fi
    FROM="](./${f})" TO="](${name})" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "${out}/jira.md"
done <<<"${links}"

step="failed: pandoc"
to_wiki_comment "${out}/jira.md" "${out}/jira.wiki"
step="failed: comment not posted"
id="$(jq -n --rawfile body "${out}/jira.wiki" '{body: $body}' |
    api POST "issue/${ticket}/comment" -H 'Content-Type: application/json' --data @- | jq -r .id)"
jira="${SITE}/browse/${ticket}?focusedCommentId=${id}"
