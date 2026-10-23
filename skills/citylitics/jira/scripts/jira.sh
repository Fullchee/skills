#!/usr/bin/env bash
# Jira I/O for the jira skill: read epics/tickets, create and update tickets.
#
# Usage:
#   jira.sh epic <EPIC> [TAG]   # no TAG: SO THAT + every sequence tag and its ticket
#                               # TAG:    SO THAT + the scenario block(s) carrying [TAG]
#   jira.sh view <TICKET>       # title + description (Jira wiki markup) + Environment, if set
#   jira.sh create --epic <EPIC> --title <TITLE> --description-file <MD>
#                  [--bug | --improvement] [--label <LABEL>]... [--points <N>] [--file <PATH>]...
#                  [--link <TICKET>]... [--confluence <URL>]...
#   jira.sh update <TICKET> --description-file <MD> [--title <TITLE>] [--file <PATH>]...
#                  [--link <TICKET>]... [--confluence <URL>]...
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
# the description, wait again. Each <details><summary>T</summary> … </details> block in the
# draft becomes a collapsed expand titled T (new tickets need one: the implementation plan).
# --link adds a "relates to" work item link and --confluence a
# web link to a Confluence page; both skip links the ticket already has.
# update writes once; no automation runs on edits of existing tickets.
#
# Auth: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email), see jira-api.sh.
set -euo pipefail

# shellcheck source=jira-api.sh
source "$(dirname "${BASH_SOURCE[0]}")/jira-api.sh"

STORY_POINTS_FIELD=customfield_10023
WAIT_FOR_JIRA_AUTOMATION_ATTEMPTS=3
# Allowed per-scenario estimates, in days (1 pt = 1 day).
SCENARIO_POINTS='0.25 0.5 0.75 1 2 3 4 5'
STORY_SECTIONS=('Scenarios' 'Tests' 'Review Instructions' 'Background' 'Approach' 'References')

die() {
    echo "Error: $*" >&2
    exit 1
}

jira_auth || die "$JIRA_AUTH_ERROR"

reset_description_after_jira_automation_override() {
    local key=$1 wiki=$2
    json_api PUT "issue/$key" "$(jq -n --arg d "$wiki" '{fields: {description: $d}}')" >/dev/null
    apply_expands "$key"
}

# apply_expands <KEY> — folds each "$EXPAND_START <title>" … "$EXPAND_END" run of top-level
# description nodes into a collapsed ADF expand node. Only API v3 (ADF) can write one.
apply_expands() {
    local key=$1 adf
    adf=$(JIRA_API_VERSION=3 api GET "issue/$key?fields=description" | jq -c '.fields.description')
    grep -qF "$EXPAND_START" <<<"$adf" || return 0
    adf=$(jq -c --arg start "$EXPAND_START" --arg end "$EXPAND_END" '
        def text: [.content[]? | select(.type == "text") | .text] | join("");
        def marker($m): .type == "paragraph" and (text | startswith($m));
        .content |= (reduce .[] as $n ({out: [], open: null};
            if ($n | marker($start)) then
                .open = {type: "expand", attrs: {title: ($n | text | ltrimstr($start) | sub("^ +"; ""))}, content: []}
            elif ($n | marker($end)) and .open then
                .out += [.open] | .open = null
            elif .open then .open.content += [$n]
            else .out += [$n] end)
            | .out + (if .open then [.open] else [] end))' <<<"$adf")
    JIRA_API_VERSION=3 json_api PUT "issue/$key" "$(jq -n --argjson d "$adf" '{fields: {description: $d}}')" >/dev/null
}

# Re-fetch until Jira holds the description we sent; re-apply on mismatch (automation still
# active). Automation doesn't touch the title, so it isn't checked.
wait_for_jira_automation() {
    local key=$1 wiki=$2 want attempt
    # API v2 reads an expand back as its bolded title followed by its content.
    want=$(sed -E "s/^$EXPAND_START ?//; /^$EXPAND_END\$/d" <<<"$wiki" | fingerprint)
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
        attach_file "$key" "$file" >/dev/null
        echo "Attached $file"
    done
}

# link_work_items <KEY> <OTHER>... — "relates to" links, skipping ones that already exist.
link_work_items() {
    local key=$1 other existing
    shift
    existing=$(api GET "issue/$key?fields=issuelinks" |
        jq -r '.fields.issuelinks[] | (.inwardIssue // .outwardIssue).key')
    for other; do
        if grep -qxF "$other" <<<"$existing"; then
            echo "Already linked to $other"
            continue
        fi
        json_api POST issueLink "$(jq -n --arg a "$key" --arg b "$other" \
            '{type: {name: "Relates"}, inwardIssue: {key: $a}, outwardIssue: {key: $b}}')" >/dev/null
        echo "Linked $key to $other"
    done
}

# link_confluence_pages <KEY> <URL>... — web links; the URL is the globalId, so Jira updates a repeat.
link_confluence_pages() {
    local key=$1 url
    shift
    for url; do
        json_api POST "issue/$key/remotelink" "$(jq -n --arg u "$url" \
            '{globalId: $u, object: {url: $u, title: $u}}')" >/dev/null
        echo "Linked Confluence page $url"
    done
}

require_files() {
    local file
    for file; do
        [[ -f $file ]] || die "no such file: $file"
    done
}

# check_draft <MD> [strict] [plan] — prints the draft's story points: the sum of its
# "[N pts] **Scenario" lines (✅-prefixed or not), or nothing if it has none. strict (Stories)
# also requires the jira-ticket template: SO THAT, every section, ≥1 scenario and a Total.
# plan (new tickets) requires a <details> implementation plan. Fenced code is ignored.
check_draft() {
    local file=$1 strict=${2:-} plan=${3:-} body n sum='' total section opens closes errors=''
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
    opens=$(grep -cE '^[[:space:]]*<details' <<<"$body" || true)
    closes=$(grep -cE '^[[:space:]]*</details>[[:space:]]*$' <<<"$body" || true)
    grep -E '^[[:space:]]*<details' <<<"$body" | grep -qvE '^[[:space:]]*<details><summary>.*</summary>[[:space:]]*$' &&
        errors+=$'\n'"  - write each <details> as one line: <details><summary>Title</summary>"
    ((opens == closes)) || errors+=$'\n'"  - $opens <details> lines but $closes </details> lines"
    [[ -z $plan ]] || ((opens > 0)) || errors+=$'\n'"  - no <details><summary>…</summary> implementation plan"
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

# The title's leading bracketed groups, e.g. "[B1] ", "[P] - " or "[I3C2][] ".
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
    issue=$(api GET "issue/$key?fields=summary,description,environment")
    echo "Title: $(jq -r .fields.summary <<<"$issue")"
    echo
    jq -r '.fields.description // "(no description)"' <<<"$issue"
    jq -r '.fields.environment // empty | select(. != "") | "\nEnvironment:\n" + .' <<<"$issue"
}

cmd_create() {
    local epic='' title='' points_flag='' desc_file='' type=Story files=() labels=() links=() pages=() strict='' points wiki key me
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
        --link) links+=("$2") && shift 2 ;;
        --confluence) pages+=("$2") && shift 2 ;;
        *) die "unknown create argument: $1" ;;
        esac
    done
    [[ -n $epic && -n $title && -n $desc_file ]] ||
        die "create needs --epic, --title and --description-file"
    require_files "$desc_file" ${files[@]+"${files[@]}"}
    if [[ " ${labels[*]-} " == *" P1 "* && " ${labels[*]-} " == *" P3 "* ]]; then
        die "a ticket can't carry both P1 and P3"
    fi

    [[ $type == Story ]] && strict=1
    points=$(check_draft "$desc_file" "$strict" plan)
    if [[ -z $points ]]; then
        [[ -n $points_flag ]] || die "no [N pts] scenario lines in $desc_file; pass --points"
        [[ $points_flag =~ ^[0-9]+(\.[0-9]+)?$ ]] || die "--points must be a number: $points_flag"
        points=$points_flag
    elif [[ -n $points_flag ]]; then
        die "points come from the scenario lines in $desc_file ($points); drop --points"
    fi
    [[ -z $strict ]] || check_title_tag "$epic" "$title"

    wiki=$(to_wiki_description "$desc_file")
    key=$(JIRA_RETRIES=0 json_api POST issue "$(jq -n --arg type "$type" --arg title "$title" --arg epic "$epic" \
        --arg desc "$wiki" --arg sp "$STORY_POINTS_FIELD" --argjson points "$points" \
        --args '{fields: {project: {key: "DEV"}, issuetype: {name: $type}, summary: $title,
          parent: {key: $epic}, description: $desc, ($sp): $points, labels: $ARGS.positional}}' \
        ${labels[@]+"${labels[@]}"})" | jq -r .key)
    echo "Created $key ($points pts)"
    apply_expands "$key"

    wait_for_jira_automation "$key" "$wiki"
    # Assign only after automation finishes: it tends to clobber an earlier assignee.
    me=$(api GET myself | jq -r .accountId)
    json_api PUT "issue/$key/assignee" "$(jq -n --arg id "$me" '{accountId: $id}')" >/dev/null
    echo "Assigned $key to you"
    # Assigning can re-trigger automation, so this re-apply is what makes the description stick.
    reset_description_after_jira_automation_override "$key" "$wiki"
    wait_for_jira_automation "$key" "$wiki"

    attach "$key" ${files[@]+"${files[@]}"}
    link_work_items "$key" ${links[@]+"${links[@]}"}
    link_confluence_pages "$key" ${pages[@]+"${pages[@]}"}
    echo "$SITE/browse/$key"
}

cmd_update() {
    local key=${1:?usage: jira.sh update <TICKET> --description-file <MD> [--title <TITLE>] [--file <PATH>]...}
    local title='' desc_file='' files=() links=() pages=() strict='' issue old_title points fields
    shift
    while (($#)); do
        case $1 in
        --title) title=$2 && shift 2 ;;
        --description-file) desc_file=$2 && shift 2 ;;
        --file) files+=("$2") && shift 2 ;;
        --link) links+=("$2") && shift 2 ;;
        --confluence) pages+=("$2") && shift 2 ;;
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
    fields=$(jq -n --arg d "$(to_wiki_description "$desc_file")" --arg s "$title" \
        --arg sp "$STORY_POINTS_FIELD" --arg p "$points" \
        '{fields: ({description: $d}
          + if $s == "" then {} else {summary: $s} end
          + if $p == "" then {} else {($sp): ($p | tonumber)} end)}')
    json_api PUT "issue/$key" "$fields" >/dev/null
    apply_expands "$key"
    echo "Updated $key description"
    [[ -z $points ]] || echo "Story points: $points"
    [[ -z $title ]] || echo "Title: $old_title → $title"

    attach "$key" ${files[@]+"${files[@]}"}
    link_work_items "$key" ${links[@]+"${links[@]}"}
    link_confluence_pages "$key" ${pages[@]+"${pages[@]}"}
    echo "$SITE/browse/$key"
}

command=${1:-}
shift || true
case $command in
epic | view | create | update) "cmd_$command" "$@" ;;
*) die "usage: jira.sh {epic|view|create|update} ... (see the header of $0)" ;;
esac
