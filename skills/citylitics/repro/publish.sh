#!/usr/bin/env bash
# Posts a repro run to its Jira ticket as one comment: attaches every image the write-up links as
# ./<scene key>.png (from <spec dir>/shots/plain/) and the spec bundle, appends a link to the bundle,
# then posts the write-up.
# Usage (from the repo root, after Look): publish.sh <TICKET> <WRITEUP.md>
# Prints JIRA= (the comment URL, or why it stopped) and ATTACHED=. Never edits or deletes anything on the
# ticket: every attachment gets this run's timestamp, so an earlier run's files are never reused or replaced.
# Checks the comment's length and the images before uploading anything.
# Jira auth: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

usage="usage: publish.sh <TICKET> <WRITEUP.md>"
ticket="${1:?$usage}"
writeup="$(cd "$(dirname "${2:?$usage}")" && pwd)/$(basename "$2")"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
playwright="$(dirname "$here")/playwright"
cd "$(git rev-parse --show-toplevel)"
# shellcheck source=../playwright/publish/jira-api.sh
source "$playwright/publish/jira-api.sh"

JIRA_COMMENT_LIMIT=32767
shots="app/frontend/app/tests/pr/$ticket/shots/plain"
out="$(mktemp -d)"
stamp="$(date +%Y%m%d-%H%M%S)"
attached=()

stop() {
    echo "JIRA=$1"
    echo "ATTACHED=${attached[*]:-none}"
    exit 1
}

[[ -n ${ATLASSIAN_API_TOKEN:-} ]] || stop "skipped: ATLASSIAN_API_TOKEN is not set"
email=${ATLASSIAN_EMAIL:-$(acli jira auth status 2>/dev/null | awk '/Email:/ { print $2 }')}
[[ -n $email ]] || stop "skipped: set ATLASSIAN_EMAIL (no acli login to fall back on)"

images=()
while IFS= read -r f; do
    [[ -f "$shots/$f" ]] || stop "failed: the write-up links ./$f, which isn't in $shots"
    images+=("$f")
done < <(grep -oE '\]\(\./[^)]+\)' "$writeup" | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u)

# The stamped names and the bundle line add under 1000 characters, hence the margin.
to_wiki "$writeup" "$out/check.wiki" || stop "failed: pandoc"
length="$(wc -m <"$out/check.wiki" | tr -d ' ')"
((length < JIRA_COMMENT_LIMIT - 1000)) || stop "failed: write-up is $length characters, over Jira's $JIRA_COMMENT_LIMIT"

# attach <FILE> <NAME>: prints the new attachment's id.
attach() {
    api POST "issue/$ticket/attachments" -H 'X-Atlassian-Token: no-check' -F "file=@$1;filename=$2" | jq -r '.[0].id'
}

cp "$writeup" "$out/comment.md"
for f in ${images[@]+"${images[@]}"}; do
    name="$ticket-repro-$stamp-$f"
    attach "$shots/$f" "$name" >/dev/null || stop "failed: upload of $f"
    attached+=("$name")
    FROM="](./$f)" TO="]($name)" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "$out/comment.md"
done

"$playwright/publish/bundle.sh" "$ticket" "$out" >/dev/null || stop "failed: bundle.sh"
name="$ticket-repro-$stamp.zip"
zip_id="$(attach "$out/$ticket-playwright.zip" "$name")" || stop "failed: zip upload"
attached+=("$name")
# shellcheck disable=SC2016 # the backticks are markdown
printf '\nSpec and harness to rerun it (unzip into `app/frontend/app`, then `tests/pr/setup.sh %s && tests/pr/run.sh %s --ui`): [%s](%s/rest/api/2/attachment/content/%s)\n' \
    "$ticket" "$ticket" "$name" "$SITE" "$zip_id" >>"$out/comment.md"

to_wiki "$out/comment.md" "$out/comment.wiki" || stop "failed: pandoc"
id="$(jq -n --rawfile body "$out/comment.wiki" '{body: $body}' |
    api POST "issue/$ticket/comment" -H 'Content-Type: application/json' --data @- | jq -r .id)" ||
    stop "failed: comment not posted"
echo "JIRA=$SITE/browse/$ticket?focusedCommentId=$id"
echo "ATTACHED=${attached[*]}"
