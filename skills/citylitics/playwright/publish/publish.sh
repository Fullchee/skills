#!/usr/bin/env bash
# Publishes a run in one go: attaches the scene images and the spec zip to the Jira ticket and posts one
# comment, puts the write-up in the PR description (pr-body.sh), posts the PR line comments
# (pr-comments.ts), and records the run (record.ts). Needs <spec dir>/scope.json (see writeup.ts).
# Usage (from the repo root, after Look): publish.sh <TICKET> [--before-after] [--changed k1,k2] [--jira-only]
#   --changed: a re-run's reshot and new scene keys. The Jira comment shows only those (the rest link the
#   comment that last showed them); the PR description shows every scene.
#   --jira-only: resume after JIRA=failed with no comment posted; skips the PR and the run record.
# Prints JIRA= (the comment URL, or why it was skipped), ATTACHED=, PR=, LINE_COMMENTS=; details on stderr.
# Never deletes or edits anything on the ticket: each run adds its attachments and one comment. A file whose
# name and size match an earlier attachment reuses it; any other name an earlier run attached gets a
# timestamp, so the new comment can't pick up the earlier file. The comment's length is checked before any
# upload, so an over-long write-up attaches nothing.
# Jira auth, as jira.sh: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

usage="usage: publish.sh <TICKET> [--before-after] [--changed k1,k2] [--jira-only]"
ticket="${1:?$usage}"
shift
before_after=() changed=() jira_only=""
while (($#)); do
    case $1 in
    --before-after) before_after=(--before-after) && shift ;;
    --changed) changed=(--changed "${2:?$usage}") && shift 2 ;;
    --jira-only) jira_only=1 && shift ;;
    *) echo "$usage" >&2 && exit 2 ;;
    esac
done

SITE=https://citylitics.atlassian.net
JIRA_COMMENT_LIMIT=32767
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
    # HTTP/1.1 and retries: Jira's HTTP/2 uploads fail intermittently ("Error in the HTTP2 framing layer").
    response=$(curl -sS --http1.1 --retry 3 --retry-all-errors -w '\n%{http_code}' -u "$email:$ATLASSIAN_API_TOKEN" -X "$method" \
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

# reusable <FILE> <NAME>: prints an earlier attachment's name for the same file (NAME, or NAME with a run
# stamp, at the same byte size), so a resumed run doesn't attach it twice.
reusable() {
    local size
    size="$(wc -c <"$1" | tr -d ' ')"
    jq -r --arg base "${2%.*}" --arg ext "${2##*.}" --argjson size "$size" '
        .[] | select(.size == $size)
        | select(.filename == "\($base).\($ext)" or (.filename | test("^\($base | gsub("[.]"; "\\.") )-[0-9]{8}-[0-9]{6}[.]\($ext)$")))
        | .filename' <<<"$attachments" | tail -1
}

# to_wiki <MD> <WIKI>: Jira wiki markup, as the comment is posted.
to_wiki() {
    # Strict markdown without raw HTML keeps placeholders like <id> as text. Wiki images resolve to the
    # issue's attachment of that name when the comment is saved; table images are shown as thumbnails.
    pandoc -f markdown_strict+pipe_tables+backtick_code_blocks+fenced_code_attributes+intraword_underscores+autolink_bare_uris-raw_html \
        -t jira "$1" |
        sed -E 's/\{anchor:[^}]*\}//g; s/!([^!|]+)\|alt=[^!]*!/!\1!/g; s/\{code:(text|diff)\}/{code}/g; /^\|/ s/!([^!|]+)!/!\1|thumbnail!/g' \
            >"$2"
}

# Sets jira to the comment URL, or to why it stopped. Every step checks itself: errexit is off in here.
jira_publish() {
    local zips="$spec_dir/jira-zips.json" hash name f id
    [[ -n ${ATLASSIAN_API_TOKEN:-} ]] || { jira="skipped: ATLASSIAN_API_TOKEN is not set" && return 1; }
    email=${ATLASSIAN_EMAIL:-$(acli jira auth status 2>/dev/null | awk '/Email:/ { print $2 }')}
    [[ -n $email ]] || { jira="skipped: set ATLASSIAN_EMAIL (no acli login to fall back on)" && return 1; }
    attachments="$(api GET "issue/$ticket?fields=attachment" | jq '[.fields.attachment[] | {filename, size}]')" ||
        { jira="skipped: couldn't read $ticket" && return 1; }
    taken="$(jq -r '.[].filename' <<<"$attachments")"
    stamp="$(date +%Y%m%d-%H%M%S)"

    # Fail before attaching anything: the stamped names below add a few characters, hence the margin.
    node "$here/writeup.ts" "$spec_dir" --attachment-id 0 ${changed[@]+"${changed[@]}"} >"$out/jira.md" &&
        to_wiki "$out/jira.md" "$out/jira.wiki" || { jira="failed: writeup.ts or pandoc" && return 1; }
    local length
    length="$(wc -m <"$out/jira.wiki" | tr -d ' ')"
    ((length < JIRA_COMMENT_LIMIT - 1000)) || {
        jira="failed: write-up is $length characters, over Jira's $JIRA_COMMENT_LIMIT; trim the scenes' saved responses (shots/*/*.json)"
        return 1
    }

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
        name="$(reusable "$out/$f" "$f")"
        if [[ -z $name ]]; then
            name="$(fresh_name "$f")"
            attach "$out/$f" "$name" >/dev/null || { jira="failed: upload of $f" && return 1; }
            attached+=("$name")
        fi
        FROM="](./$f)" TO="]($name)" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "$out/jira.md"
    done < <(grep -oE '\]\(\./[^)]+\)' "$out/jira.md" | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u)

    to_wiki "$out/jira.md" "$out/jira.wiki" || { jira="failed: pandoc" && return 1; }
    id="$(jq -n --rawfile body "$out/jira.wiki" '{body: $body}' |
        api POST "issue/$ticket/comment" -H 'Content-Type: application/json' --data @- | jq -r .id)" ||
        { jira="failed: comment not posted" && return 1; }
    jira="$SITE/browse/$ticket?focusedCommentId=$id"
}

attached=() jira="" zip_id=""
jira_publish || echo "Jira $jira" >&2
jira_url="$([[ $jira == https://* ]] && echo "$jira" || true)"

if [[ -n $jira_only ]]; then
    echo "JIRA=${jira:-skipped}"
    echo "ATTACHED=${attached[*]:-none}"
    [[ -n $jira_url ]]
    exit
fi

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
