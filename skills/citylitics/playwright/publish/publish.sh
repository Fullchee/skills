#!/usr/bin/env bash
# Publishes a run in one go: attaches the scene images and the spec zip to the Jira ticket and posts one
# comment, puts the write-up in the PR description (pr-body.sh), posts the PR line comments
# (pr-comments.ts), and records the run (record.ts). Needs <spec dir>/scope.json (see writeup.ts).
# Usage (from the repo root, after Look): publish.sh <TICKET> [--before-after] [--changed k1,k2]
#   --changed: a re-run's reshot and new scene keys. The Jira comment shows only those (the rest link the
#   comment that last showed them); the PR description shows every scene.
# Prints JIRA= (the comment URL, or why it was skipped), ATTACHED=, PR=, LINE_COMMENTS=; details on stderr.
# Never deletes or edits anything on the ticket: each run adds its attachments and one comment. A name an
# earlier run attached gets a timestamp, so the new comment can't pick up the earlier file.
# Jira auth, as jira.sh: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

usage="usage: publish.sh <TICKET> [--before-after] [--changed k1,k2]"
ticket="${1:?$usage}"
shift
before_after=() changed=()
while (($#)); do
    case $1 in
    --before-after) before_after=(--before-after) && shift ;;
    --changed) changed=(--changed "${2:?$usage}") && shift 2 ;;
    *) echo "$usage" >&2 && exit 2 ;;
    esac
done

SITE=https://citylitics.atlassian.net
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill="$(dirname "$here")"
cd "$(git rev-parse --show-toplevel)"
spec_dir="app/frontend/app/tests/pr/$ticket"
base="$(gh pr view --json baseRefName -q .baseRefName)" || { echo "no PR for this branch" >&2 && exit 1; }
out="$(mktemp -d)"
"$here/collect.sh" "$ticket" "$out" >/dev/null
node "$here/writeup.ts" "$spec_dir" >/dev/null # fails fast on a missing scope.json, before any upload

# api <METHOD> <PATH> [curl args...]: prints the response body; fails on HTTP >= 400.
api() {
    local method=$1 path=$2 response code
    shift 2
    response=$(curl -sS -w '\n%{http_code}' -u "$email:$ATLASSIAN_API_TOKEN" -X "$method" \
        -H 'Accept: application/json' "$@" "$SITE/rest/api/2/$path") || return 1
    code=${response##*$'\n'}
    response=${response%$'\n'*}
    ((code < 400)) || { echo "$method $path → HTTP $code: ${response:0:500}" >&2 && return 1; }
    printf '%s' "$response"
}

# attach <FILE> <NAME>: prints the new attachment's id.
attach() {
    api POST "issue/$ticket/attachments" -H 'X-Atlassian-Token: no-check' -F "file=@$1;filename=$2" | jq -r '.[0].id'
}

fresh_name() {
    if grep -qxF "$1" <<<"$taken"; then echo "${1%.*}-$stamp.${1##*.}"; else echo "$1"; fi
}

# Sets jira to the comment URL, or to why it stopped. Every step checks itself: errexit is off in here.
jira_publish() {
    local zips="$spec_dir/jira-zips.json" hash name f id
    [[ -n ${ATLASSIAN_API_TOKEN:-} ]] || { jira="skipped: ATLASSIAN_API_TOKEN is not set" && return 1; }
    email=${ATLASSIAN_EMAIL:-$(acli jira auth status 2>/dev/null | awk '/Email:/ { print $2 }')}
    [[ -n $email ]] || { jira="skipped: set ATLASSIAN_EMAIL (no acli login to fall back on)" && return 1; }
    taken="$(api GET "issue/$ticket?fields=attachment" | jq -r '.fields.attachment[].filename')" ||
        { jira="skipped: couldn't read $ticket" && return 1; }
    stamp="$(date +%Y%m%d-%H%M%S)"

    # The zip changes only with the spec or the harness: an unchanged one reuses its earlier attachment.
    [[ -f $zips ]] || echo '{}' >"$zips"
    hash="$(unzip -p "$out/$ticket-playwright.zip" | shasum -a 256 | cut -d' ' -f1)"
    zip_id="$(jq -r --arg h "$hash" '.[$h] // empty' "$zips")"
    if [[ -z $zip_id ]]; then
        name="$(fresh_name "$ticket-playwright.zip")"
        zip_id="$(attach "$out/$ticket-playwright.zip" "$name")" || { jira="failed: zip upload" && return 1; }
        attached+=("$name")
        jq --arg h "$hash" --arg id "$zip_id" '.[$h] = $id' "$zips" >"$out/zips.json" && mv "$out/zips.json" "$zips"
    fi

    node "$here/writeup.ts" "$spec_dir" --attachment-id "$zip_id" ${changed[@]+"${changed[@]}"} >"$out/jira.md" ||
        { jira="failed: writeup.ts" && return 1; }
    while IFS= read -r f; do
        [[ -f "$out/$f" ]] || { echo "not in $out: $f" >&2 && continue; }
        name="$(fresh_name "$f")"
        attach "$out/$f" "$name" >/dev/null || { jira="failed: upload of $f" && return 1; }
        attached+=("$name")
        FROM="](./$f)" TO="]($name)" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "$out/jira.md"
    done < <(grep -oE '\]\(\./[^)]+\)' "$out/jira.md" | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u)

    # Strict markdown without raw HTML keeps placeholders like <id> as text. Wiki images resolve to the
    # issue's attachment of that name when the comment is saved; table images are shown as thumbnails.
    pandoc -f markdown_strict+pipe_tables+backtick_code_blocks+fenced_code_attributes+intraword_underscores+autolink_bare_uris-raw_html \
        -t jira "$out/jira.md" |
        sed -E 's/\{anchor:[^}]*\}//g; s/!([^!|]+)\|alt=[^!]*!/!\1!/g; s/\{code:(text|diff)\}/{code}/g; /^\|/ s/!([^!|]+)!/!\1|thumbnail!/g' \
            >"$out/jira.wiki" || { jira="failed: pandoc" && return 1; }
    id="$(jq -n --rawfile body "$out/jira.wiki" '{body: $body}' |
        api POST "issue/$ticket/comment" -H 'Content-Type: application/json' --data @- | jq -r .id)" ||
        { jira="failed: comment not posted" && return 1; }
    jira="$SITE/browse/$ticket?focusedCommentId=$id"
}

attached=() jira="" zip_id=""
jira_publish || echo "Jira $jira" >&2
jira_url="$([[ $jira == https://* ]] && echo "$jira" || true)"

{
    node "$here/writeup.ts" "$spec_dir" --html ${zip_id:+--attachment-id "$zip_id"}
    if [[ -n $jira_url ]]; then printf '\n[Jira comment for this run](%s)\n' "$jira_url"; fi
} >"$out/pr-section.md"
status=0
pr="$("$here/pr-body.sh" "$out/pr-section.md" "$out" "$spec_dir/uploads.json" | tail -1)" || status=$?
comments="$(node "$here/pr-comments.ts" "$spec_dir")" || comments="failed (see stderr)"
node "$skill/rerun/record.ts" "$spec_dir" --base "$base" ${before_after[@]+"${before_after[@]}"} \
    ${changed[@]+"${changed[@]}"} ${jira_url:+--jira "$jira_url"} --section "$out/pr-section.md" >&2

echo "JIRA=${jira:-skipped}"
echo "ATTACHED=${attached[*]:-none}"
echo "PR=${pr:-failed}$( ((status == 3)) && echo " (some files not uploaded; see stderr)" || true)"
echo "LINE_COMMENTS=$comments"
exit "$status"
