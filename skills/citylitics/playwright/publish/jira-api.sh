# shellcheck shell=bash disable=SC2154 # the caller sets $email
# Sourced, not run: the Jira REST helpers shared by this skill's publish.sh and repro's publish.sh.
# The caller sets $email and $ATLASSIAN_API_TOKEN before calling api.

SITE=https://citylitics.atlassian.net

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

# to_wiki <MD> <WIKI>: Jira wiki markup, as the comment is posted.
to_wiki() {
    # Strict markdown without raw HTML keeps placeholders like <id> as text. Wiki images resolve to the
    # issue's attachment of that name when the comment is saved; table images are shown as thumbnails.
    pandoc -f markdown_strict+pipe_tables+backtick_code_blocks+fenced_code_attributes+intraword_underscores+autolink_bare_uris-raw_html \
        -t jira "$1" |
        sed -E 's/\{anchor:[^}]*\}//g; s/!([^!|]+)\|alt=[^!]*!/!\1!/g; s/\{code:(text|diff)\}/{code}/g; /^\|/ s/!([^!|]+)!/!\1|thumbnail!/g' \
            >"$2"
}
