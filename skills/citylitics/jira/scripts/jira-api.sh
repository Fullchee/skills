# shellcheck shell=bash disable=SC2154,SC2034 # jira_auth sets $email; callers read $JIRA_AUTH_ERROR
# The Jira REST library shared by jira.sh, playwright's publish.sh and repro's publish.sh.
# Sourced, never run: it never exits and sets no shell options, so functions return non-zero
# on failure. Call jira_auth first (not in $(...), that would lose $email), then the rest.
# Auth: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).

SITE=https://citylitics.atlassian.net
# Retries per api call. curl --retry also retries HTTP 5xx, so a retried POST that creates
# something can duplicate it: set JIRA_RETRIES=0 for those calls.
JIRA_RETRIES=${JIRA_RETRIES:-3}

# jira_auth: sets $email, or sets $JIRA_AUTH_ERROR and returns 1.
jira_auth() {
    JIRA_AUTH_ERROR=''
    [[ -n ${ATLASSIAN_API_TOKEN:-} ]] || { JIRA_AUTH_ERROR='ATLASSIAN_API_TOKEN is not set' && return 1; }
    email=${ATLASSIAN_EMAIL:-$(acli jira auth status 2>/dev/null | awk '/Email:/ { print $2 }')}
    [[ -n $email ]] || { JIRA_AUTH_ERROR='set ATLASSIAN_EMAIL (no acli login to fall back on)' && return 1; }
}

# api <METHOD> <PATH> [curl args...]: prints the response body; fails on HTTP >= 400.
# JIRA_API_VERSION=3 targets the ADF API; descriptions use 2 (wiki markup) everywhere else.
api() {
    local method=$1 path=$2 response code retry=()
    shift 2
    ((JIRA_RETRIES == 0)) || retry=(--retry "$JIRA_RETRIES" --retry-all-errors)
    # HTTP/1.1 and retries: Jira's HTTP/2 uploads fail intermittently ("Error in the HTTP2 framing layer").
    response=$(curl -sS --http1.1 ${retry[@]+"${retry[@]}"} -w '\n%{http_code}' -u "$email:$ATLASSIAN_API_TOKEN" -X "$method" \
        -H 'Accept: application/json' "$@" "$SITE/rest/api/${JIRA_API_VERSION:-2}/$path") || return 1
    code=${response##*$'\n'}
    response=${response%$'\n'*}
    ((code < 400)) || { echo "$method $path → HTTP $code: ${response:0:500}" >&2 && return 1; }
    printf '%s' "$response"
}

# json_api <METHOD> <PATH> <JSON>
json_api() {
    api "$1" "$2" -H 'Content-Type: application/json' --data "$3"
}

# Wiki markup has no collapsible block, so <details> becomes marker paragraphs that
# jira.sh's apply_expands folds into ADF expand nodes.
EXPAND_START='JIRA-EXPAND-START:'
EXPAND_END='JIRA-EXPAND-END'

# to_wiki_description <MD>: prints Jira wiki markup, as the ticket description is sent.
to_wiki_description() {
    details_to_markers "$1" | pandoc -f gfm-gfm_auto_identifiers -t jira | sed -E 's/\{anchor:[^}]*\}//g' | smart_links
}

# details_to_markers <MD>: <details><summary>T</summary> and </details> lines (outside fenced
# code) become standalone "$EXPAND_START T" and "$EXPAND_END" paragraphs.
details_to_markers() {
    awk -v start="$EXPAND_START" -v end="$EXPAND_END" '
        /^[ \t]*(```|~~~)/ { fenced = !fenced }
        !fenced && /^[ \t]*<details><summary>.*<\/summary>[ \t]*$/ {
            sub(/^[ \t]*<details><summary>/, ""); sub(/<\/summary>[ \t]*$/, "")
            print ""; print start " " $0; print ""; next
        }
        !fenced && /^[ \t]*<\/details>[ \t]*$/ { print ""; print end; print ""; next }
        { print }' "$1"
}

# Bare-URL links ([url]) outside {code}/{noformat} blocks become smart links. Labeled links
# stay plain: a smart link keeps only the URL, so Jira would drop the label and
# wait_for_jira_automation would see a mismatch.
smart_links() {
    awk '
        function smart(s,    out, url) {
            out = ""
            while (match(s, /\[https?:\/\/[^]|]+\]/)) {
                url = substr(s, RSTART + 1, RLENGTH - 2)
                out = out substr(s, 1, RSTART - 1) "[" url "|" url "|smart-link]"
                s = substr(s, RSTART + RLENGTH)
            }
            return out s
        }
        {
            out = ""
            line = $0
            while (match(line, /\{(code|noformat)(:[^}]*)?\}/)) {
                pre = substr(line, 1, RSTART - 1)
                macro = substr(line, RSTART, RLENGTH)
                line = substr(line, RSTART + RLENGTH)
                if (!in_block) pre = smart(pre)
                out = out pre macro
                in_block = !in_block
            }
            print out (in_block ? line : smart(line))
        }'
}

# Jira round-trips wiki markup through ADF, so compare content, not markup: lowercase
# alphanumerics with {code}/{noformat}-style macros stripped.
fingerprint() {
    LC_ALL=C sed -E 's/\{[a-z]+(:[^}]*)?\}//g' | LC_ALL=C tr -cd '[:alnum:]' | LC_ALL=C tr '[:upper:]' '[:lower:]'
}

# to_wiki_comment <MD> <WIKI>: Jira wiki markup, as the comment is posted.
to_wiki_comment() {
    # Strict markdown without raw HTML keeps placeholders like <id> as text. Wiki images resolve to the
    # issue's attachment of that name when the comment is saved; table images are shown as thumbnails.
    pandoc -f markdown_strict+pipe_tables+backtick_code_blocks+fenced_code_attributes+intraword_underscores+autolink_bare_uris-raw_html \
        -t jira "$1" |
        sed -E 's/\{anchor:[^}]*\}//g; s/!([^!|]+)\|alt=[^!]*!/!\1!/g; s/\{code:(text|diff)\}/{code}/g; /^\|/ s/!([^!|]+)!/!\1|thumbnail!/g' \
            >"$2"
}

# attach_file <TICKET> <FILE> [NAME]: uploads one file; prints the new attachment's id.
attach_file() {
    api POST "issue/$1/attachments" -H 'X-Atlassian-Token: no-check' -F "file=@$2${3:+;filename=$3}" | jq -r '.[0].id'
}
