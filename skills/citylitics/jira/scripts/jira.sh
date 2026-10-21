#!/usr/bin/env bash
# Jira I/O for the jira skill: read epics/tickets, create and update tickets.
#
# Usage:
#   jira.sh epic <EPIC> [TAG]   # no TAG: SO THAT + every sequence tag and its ticket
#                               # TAG:    SO THAT + the scenario block(s) carrying [TAG]
#   jira.sh view <TICKET>       # title + description (Jira wiki markup)
#   jira.sh create --epic <EPIC> --title <TITLE> --description-file <MD>
#                  [--bug | --improvement] [--label <LABEL>]... [--points <N>] [--file <PATH>]...
#   jira.sh update <TICKET> --description-file <MD> [--title <TITLE>] [--file <PATH>]...
#
# Descriptions are markdown files, converted to Jira wiki markup with pandoc and sent
# through REST API v2 (acli only takes plain text or ADF, and can't upload attachments).
#
# Story points are the sum of the draft's "[N pts] **Scenario" lines, including completed
# "✅ [N pts] **Scenario" ones; --points is only for drafts without them (bugs/improvements).
# Story drafts must follow the SKILL.md Story template (SO THAT, every section, a matching
# Total), and a new Story's title must carry a [Tag#] from its epic. An update --title without a leading [..] keeps the old title's prefixes.
#
# Labels are set at creation, where Jira automation keys on them (P1 incident, P3 tech debt).
# create always files into DEV (the epic is only the parent link), then works around Jira
# automation clobbering the description of fresh tickets: wait for it, self-assign, re-apply
# the description, wait again. update writes once; no automation runs on edits of existing tickets.
#
# Auth: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email).
set -euo pipefail

SITE=https://citylitics.atlassian.net
STORY_POINTS_FIELD=customfield_10023
WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS=3
# Allowed per-scenario estimates, in days (1 pt = 1 day).
SCENARIO_POINTS='0.25 0.5 0.75 1 2 3 4 5'
STORY_SECTIONS=('Scenarios' 'Tests' 'Review Instructions' 'Background' 'Approach' 'References')

die() {
    echo "Error: $*" >&2
    exit 1
}

: "${ATLASSIAN_API_TOKEN:?ATLASSIAN_API_TOKEN is not set}"
email=${ATLASSIAN_EMAIL:-$(acli jira auth status 2>/dev/null | awk '/Email:/ { print $2 }')}
[[ -n $email ]] || die "set ATLASSIAN_EMAIL (no acli login to fall back on)"

# api <METHOD> <PATH> [curl args...] — prints the response body; fails on HTTP >= 400.
api() {
    local method=$1 path=$2 response code
    shift 2
    response=$(curl -sS -w '\n%{http_code}' -u "$email:$ATLASSIAN_API_TOKEN" -X "$method" \
        -H 'Accept: application/json' "$@" "$SITE/rest/api/2/$path")
    code=${response##*$'\n'}
    response=${response%$'\n'*}
    if ((code >= 400)); then
        echo "Error: $method $path → HTTP $code: $response" >&2
        return 1
    fi
    printf '%s' "$response"
}

json_api() {
    api "$1" "$2" -H 'Content-Type: application/json' --data "$3"
}

to_wiki() {
    pandoc -f gfm-gfm_auto_identifiers -t jira "$1" | sed -E 's/\{anchor:[^}]*\}//g' | smart_links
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

reset_description_after_jira_automation_override() {
    local key=$1 wiki=$2
    json_api PUT "issue/$key" "$(jq -n --arg d "$wiki" '{fields: {description: $d}}')" >/dev/null
}

# Re-fetch until Jira holds the description we sent; re-apply on mismatch (automation still
# active). Automation doesn't touch the title, so it isn't checked.
wait_for_jira_automation() {
    local key=$1 wiki=$2 want attempt
    want=$(fingerprint <<<"$wiki")
    for ((attempt = 1; attempt <= WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS; attempt++)); do
        sleep 5
        if [[ $(api GET "issue/$key?fields=description" | jq -r '.fields.description // ""' |
            fingerprint) == "$want" ]]; then
            return 0
        fi
        if ((attempt < WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS)); then
            echo "Automation changed $key; re-applying (attempt $attempt/$WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS)"
            reset_description_after_jira_automation_override "$key" "$wiki"
        fi
    done
    echo "Warning: $key still differs from what was sent after $WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS checks;" \
        "check its description manually." >&2
}

attach() {
    local key=$1 file
    shift
    for file; do
        api POST "issue/$key/attachments" -H 'X-Atlassian-Token: no-check' -F "file=@$file" >/dev/null
        echo "Attached $file"
    done
}

require_files() {
    local file
    for file; do
        [[ -f $file ]] || die "no such file: $file"
    done
}

# check_draft <MD> [strict] — prints the draft's story points: the sum of its
# "[N pts] **Scenario" lines (✅-prefixed or not), or nothing if it has none. strict (Stories)
# also requires the jira-ticket template: SO THAT, every section, ≥1 scenario and a Total.
# Fenced code is ignored.
check_draft() {
    local file=$1 strict=${2:-} body n sum='' total section errors=''
    body=$(awk '/^[ \t]*(```|~~~)/ { fenced = !fenced; next } !fenced' "$file")
    while read -r n; do
        [[ " $SCENARIO_POINTS " == *" $n "* ]] ||
            errors+=$'\n'"  - scenario estimate $n isn't one of: $SCENARIO_POINTS"
        sum=$(awk -v a="$sum" -v b="$n" 'BEGIN { printf "%g", a + b }')
    done < <(sed -nE 's/^(✅ )?\[([0-9.]+) pts?\] \*\*Scenario.*/\2/p' <<<"$body")
    total=$(sed -nE 's/^\*\*Total: ([0-9.]+) pts?\*\*.*/\1/p' <<<"$body" | head -1)

    if [[ -n $sum && -n $total ]] && ! awk -v a="$sum" -v b="$total" 'BEGIN { exit a != b }'; then
        errors+=$'\n'"  - **Total: $total pts** doesn't match the scenarios' sum ($sum)"
    fi
    if [[ -n $strict ]]; then
        grep -qF '**SO THAT**' <<<"$body" || errors+=$'\n'"  - no **SO THAT** line"
        for section in "${STORY_SECTIONS[@]}"; do
            grep -qE "^##[[:space:]]+$section" <<<"$body" || errors+=$'\n'"  - no '## $section' section"
        done
        [[ -n $sum ]] || errors+=$'\n'"  - no '[N pts] **Scenario N**' lines"
        [[ -n $total ]] || errors+=$'\n'"  - no '**Total: N pts**' line"
    fi
    [[ -z $errors ]] || die "$file doesn't match the ticket template:$errors"
    printf '%s' "$sum"
}

# epic_tags <EPIC-DESCRIPTION> — one "TAG → TICKET" (or "TAG → (no ticket)") line per tag.
epic_tags() {
    { grep -oE '\[[TFBPDS][0-9]+\]\*?(\|[^]]*/browse/[A-Z]+-[0-9]+)?' <<<"$1" || true; } |
        sed -E 's/^\[([A-Z][0-9]+)\].*\/browse\/([A-Z]+-[0-9]+)$/\1 → \2/; s/^\[([A-Z][0-9]+)\].*$/\1 → (no ticket)/' |
        sort -u
}

# A Story's title must carry a [Tag#] from its epic; warn if a ticket already claims it.
check_title_tag() {
    local epic=$1 title=$2 re='\[([TFBPDS][0-9]+)\]' tag tags linked
    [[ $title =~ $re ]] || die "title needs a sequence tag like [B1]: $title"
    tag=${BASH_REMATCH[1]}
    tags=$(epic_tags "$(api GET "issue/$epic?fields=description" | jq -r '.fields.description // ""')")
    grep -q "^$tag " <<<"$tags" || die "[$tag] isn't in $epic; run jira.sh epic $epic to list its tags"
    linked=$({ grep -oE "^$tag → [A-Z]+-[0-9]+" <<<"$tags" || true; } | sed 's/.* //' | paste -sd, -)
    [[ -z $linked ]] || echo "Warning: [$tag] in $epic already links to $linked" >&2
}

# The title's leading bracketed groups, e.g. "[AI] [B1] ", "[P] - [AI] " or "[I3C2][] ".
title_prefix() {
    local re='^((\[[^]]*\][ -]*)+)'
    if [[ $1 =~ $re ]]; then
        printf '%s' "${BASH_REMATCH[1]}"
    fi
}

cmd_epic() {
    local epic=${1:?usage: jira.sh epic <EPIC> [TAG]} tag=${2:-} issue desc tags blocks
    issue=$(api GET "issue/$epic?fields=summary,description")
    desc=$(jq -r '.fields.description // ""' <<<"$issue")
    echo "$epic: $(jq -r .fields.summary <<<"$issue")"
    grep -m1 'SO THAT' <<<"$desc" || echo "(no SO THAT statement)"
    echo

    if [[ -z $tag ]]; then
        echo "Sequence tags (tag → linked ticket):"
        tags=$(epic_tags "$desc")
        echo "${tags:-(none)}"
        return
    fi

    tag=${tag#[}
    tag=${tag%]}
    # A block starts at any heading or line mentioning a scenario; print those carrying [TAG].
    blocks=$(awk -v tag="[$tag]" '
        function flush() { if (index(block, tag)) printf "%s\n", block; block = "" }
        /[Ss]cenario/ || /^h[1-6]\./ { flush() }
        { block = block $0 "\n" }
        END { flush() }' <<<"$desc")
    [[ -n $blocks ]] || die "[$tag] isn't in $epic; run without a tag to list them"
    printf '%s\n' "$blocks"
}

cmd_view() {
    local key=${1:?usage: jira.sh view <TICKET>} issue
    issue=$(api GET "issue/$key?fields=summary,description")
    echo "Title: $(jq -r .fields.summary <<<"$issue")"
    echo
    jq -r '.fields.description // "(no description)"' <<<"$issue"
}

cmd_create() {
    local epic='' title='' points_flag='' desc_file='' type=Story files=() labels=() strict='' points wiki key me
    while (($#)); do
        case $1 in
        --epic) epic=$2 && shift 2 ;;
        --title) title=$2 && shift 2 ;;
        --points) points_flag=$2 && shift 2 ;;
        --description-file) desc_file=$2 && shift 2 ;;
        --bug) type=Bug && shift ;;
        --improvement) type=Improvement && shift ;;
        --file) files+=("$2") && shift 2 ;;
        --label) labels+=("$2") && shift 2 ;;
        *) die "unknown create argument: $1" ;;
        esac
    done
    [[ -n $epic && -n $title && -n $desc_file ]] ||
        die "create needs --epic, --title and --description-file"
    [[ $title == '[AI]'* ]] || die "title must start with [AI]: $title"
    require_files "$desc_file" ${files[@]+"${files[@]}"}
    if [[ " ${labels[*]-} " == *" P1 "* && " ${labels[*]-} " == *" P3 "* ]]; then
        die "a ticket can't carry both P1 and P3"
    fi

    [[ $type == Story ]] && strict=1
    points=$(check_draft "$desc_file" "$strict")
    if [[ -z $points ]]; then
        [[ -n $points_flag ]] || die "no [N pts] scenario lines in $desc_file; pass --points"
        [[ $points_flag =~ ^[0-9]+(\.[0-9]+)?$ ]] || die "--points must be a number: $points_flag"
        points=$points_flag
    elif [[ -n $points_flag ]]; then
        die "points come from the scenario lines in $desc_file ($points); drop --points"
    fi
    [[ -z $strict ]] || check_title_tag "$epic" "$title"

    wiki=$(to_wiki "$desc_file")
    key=$(json_api POST issue "$(jq -n --arg type "$type" --arg title "$title" --arg epic "$epic" \
        --arg desc "$wiki" --arg sp "$STORY_POINTS_FIELD" --argjson points "$points" \
        --args '{fields: {project: {key: "DEV"}, issuetype: {name: $type}, summary: $title,
          parent: {key: $epic}, description: $desc, ($sp): $points, labels: $ARGS.positional}}' \
        ${labels[@]+"${labels[@]}"})" | jq -r .key)
    echo "Created $key ($points pts)"

    wait_for_jira_automation "$key" "$wiki"
    # Assign only after automation finishes: it tends to clobber an earlier assignee.
    me=$(api GET myself | jq -r .accountId)
    json_api PUT "issue/$key/assignee" "$(jq -n --arg id "$me" '{accountId: $id}')" >/dev/null
    echo "Assigned $key to you"
    # Assigning can re-trigger automation, so this re-apply is what makes the description stick.
    reset_description_after_jira_automation_override "$key" "$wiki"
    wait_for_jira_automation "$key" "$wiki"

    attach "$key" ${files[@]+"${files[@]}"}
    echo "$SITE/browse/$key"
}

cmd_update() {
    local key=${1:?usage: jira.sh update <TICKET> --description-file <MD> [--title <TITLE>] [--file <PATH>]...}
    local title='' desc_file='' files=() strict='' issue old_title points fields
    shift
    while (($#)); do
        case $1 in
        --title) title=$2 && shift 2 ;;
        --description-file) desc_file=$2 && shift 2 ;;
        --file) files+=("$2") && shift 2 ;;
        *) die "unknown update argument: $1" ;;
        esac
    done
    [[ -n $desc_file ]] || die "update needs --description-file"
    require_files "$desc_file" ${files[@]+"${files[@]}"}

    issue=$(api GET "issue/$key?fields=summary,issuetype")
    old_title=$(jq -r .fields.summary <<<"$issue")
    [[ $(jq -r .fields.issuetype.name <<<"$issue") == Story ]] && strict=1
    points=$(check_draft "$desc_file" "$strict")
    [[ -z $title || $title == '['* ]] || title="$(title_prefix "$old_title")$title"
    [[ $title == "$old_title" ]] && title=''
    fields=$(jq -n --arg d "$(to_wiki "$desc_file")" --arg s "$title" \
        --arg sp "$STORY_POINTS_FIELD" --arg p "$points" \
        '{fields: ({description: $d}
          + if $s == "" then {} else {summary: $s} end
          + if $p == "" then {} else {($sp): ($p | tonumber)} end)}')
    json_api PUT "issue/$key" "$fields" >/dev/null
    echo "Updated $key description"
    [[ -z $points ]] || echo "Story points: $points"
    [[ -z $title ]] || echo "Title: $old_title → $title"

    attach "$key" ${files[@]+"${files[@]}"}
    echo "$SITE/browse/$key"
}

command=${1:-}
shift || true
case $command in
epic | view | create | update) "cmd_$command" "$@" ;;
*) die "usage: jira.sh {epic|view|create|update} ... (see the header of $0)" ;;
esac
