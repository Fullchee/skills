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
#                  [--label <LABEL>]... [--remove-label <LABEL>]...
#                  [--link <TICKET>]... [--confluence <URL>]...
#
# Descriptions are markdown files, converted to Jira wiki markup with pandoc and sent
# through REST API v2 (acli only takes plain text or ADF, and can't upload attachments).
#
# Story points are the sum of the draft's "### [N] Scenario" headings, including completed
# "### ✅ [N] Scenario" ones; --points is only for drafts without them (bugs/improvements).
# Story drafts must follow the SKILL.md Story template (SO THAT, every section, a matching
# Total), and a new Story's title must carry a [Tag#] from its epic. An update --title without a leading [..] keeps the old title's prefixes.
#
# Every draft is checked against its template (Story, Bug or Debt/Improvement); a P3 or
# Improvement title must start with [I#C#]. Literal {expand} wiki macros are rejected: Jira's
# wiki converter drops them, so write <details> instead.
#
# Labels are set at creation, where Jira automation keys on them (P1 incident, P3 tech debt).
# create always files into DEV (the epic is only the parent link), then works around Jira
# automation clobbering the description of fresh tickets: it waits for automation's one
# edit (it runs only on creation), then writes the description and self-assigns. P3 and
# Improvement titles lose automation's [I#C#][…] placeholder. Each <details><summary>T</summary>
# … </details> block in the draft becomes a collapsed expand titled T (every draft ends with one: the implementation plan), written through
# REST API v3 (ADF); the script re-reads the ticket and fails if any expand is missing.
# --link adds a "relates to" work item link and --confluence a web link to a Confluence page;
# DEV-N keys, /browse/ URLs and Confluence URLs in the draft are linked too. Both skip links
# the ticket already has.
# update writes once; no automation runs on edits of existing tickets.
#
# Auth: $ATLASSIAN_API_TOKEN + $ATLASSIAN_EMAIL (defaults to the acli login email), see jira-api.sh.
set -euo pipefail

# shellcheck source=jira-api.sh
source "$(dirname "${BASH_SOURCE[0]}")/jira-api.sh"

STORY_POINTS_FIELD=customfield_10023
AUTOMATION_TIMEOUT_SECONDS=20
# Allowed per-scenario estimates, in days (1 pt = 1 day).
SCENARIO_POINTS='0.25 0.5 0.75 1 2 3 4 5'
STORY_SECTIONS=('Scenarios' 'Review Instructions' 'Background' 'References')
BUG_SECTIONS=('What project/product' '3\) Test Names' '1\) Symptoms' 'References')
DEBT_SECTIONS=('Where/What is the Debt' 'Complexity Rationale' 'References')

die() {
    echo "Error: $*" >&2
    exit 1
}

# shellcheck disable=SC2310 # jira_auth reports its own failure in $JIRA_AUTH_ERROR
jira_auth || die "${JIRA_AUTH_ERROR}"

write_description() {
    local key=$1 wiki=$2 body
    body=$(jq -n --arg d "${wiki}" '{fields: {description: $d}}')
    json_api PUT "issue/${key}" "${body}" >/dev/null
    apply_expands "${key}"
}

# apply_expands <KEY> — folds each "$EXPAND_START <title>" … "$EXPAND_END" run of top-level
# description nodes into a collapsed ADF expand node. Only API v3 (ADF) can write one.
apply_expands() {
    local key=$1 adf body
    adf=$(JIRA_API_VERSION=3 api GET "issue/${key}?fields=description" | jq -c '.fields.description')
    grep -qF "${EXPAND_START}" <<<"${adf}" || return 0
    adf=$(jq -c --arg start "${EXPAND_START}" --arg end "${EXPAND_END}" '
        def text: [.content[]? | select(.type == "text") | .text] | join("");
        def marker($m): .type == "paragraph" and (text | startswith($m));
        .content |= (reduce .[] as $n ({out: [], open: null};
            if ($n | marker($start)) then
                .open = {type: "expand", attrs: {title: ($n | text | ltrimstr($start) | sub("^ +"; ""))}, content: []}
            elif ($n | marker($end)) and .open then
                .out += [.open] | .open = null
            elif .open then .open.content += [$n]
            else .out += [$n] end)
            | .out + (if .open then [.open] else [] end))' <<<"${adf}")
    body=$(jq -n --argjson d "${adf}" '{fields: {description: $d}}')
    JIRA_API_VERSION=3 json_api PUT "issue/${key}" "${body}" >/dev/null
}

# verify_expands <KEY> <N> — re-reads the ticket and fails unless it holds N expand nodes and
# no leftover marker text, folding once more before giving up.
verify_expands() {
    local key=$1 want=$2 attempt adf found
    for attempt in 1 2; do
        adf=$(JIRA_API_VERSION=3 api GET "issue/${key}?fields=description" | jq -c '.fields.description')
        found=$(jq '[.content[]? | select(.type == "expand")] | length' <<<"${adf}")
        if ((found == want)) && ! grep -qF -e "${EXPAND_START}" -e "${EXPAND_END}" <<<"${adf}"; then
            ((want == 0)) || echo "Verified ${found} collapsed expand(s) on ${key}"
            return 0
        fi
        ((attempt == 2)) || apply_expands "${key}"
    done
    die "${key} has ${found} expand(s), expected ${want}; check that each <details> line sits at the top level, not inside a list"
}

# wait_for_jira_automation <KEY> — polls the changelog until Jira automation has rewritten the
# new ticket's description. Automation runs only on creation, within a few seconds.
wait_for_jira_automation() {
    local key=$1 waited=0
    while ((waited < AUTOMATION_TIMEOUT_SECONDS)); do
        sleep 2
        waited=$((waited + 2))
        # shellcheck disable=SC2310 # a failed poll just polls again
        api GET "issue/${key}/changelog" | jq -e '.values | any(.author.displayName == "Automation for Jira"
            and any(.items[]; .field == "description"))' >/dev/null && return 0
    done
    echo "Warning: no automation edit to ${key}'s description after ${AUTOMATION_TIMEOUT_SECONDS}s; writing anyway" >&2
}

attach() {
    local key=$1 file
    shift
    for file; do
        attach_file "${key}" "${file}" >/dev/null
        echo "Attached ${file}"
    done
}

# link_work_items <KEY> <OTHER>... — "relates to" links, skipping ones that already exist.
link_work_items() {
    local key=$1 other existing body
    shift
    existing=$(api GET "issue/${key}?fields=issuelinks" |
        jq -r '.fields.issuelinks[] | (.inwardIssue // .outwardIssue).key')
    for other; do
        if grep -qxF "${other}" <<<"${existing}"; then
            echo "Already linked to ${other}"
            continue
        fi
        body=$(jq -n --arg a "${key}" --arg b "${other}" \
            '{type: {name: "Relates"}, inwardIssue: {key: $a}, outwardIssue: {key: $b}}')
        # shellcheck disable=SC2310 # api returns its own failures; a failed link only warns
        if json_api POST issueLink "${body}" >/dev/null; then
            echo "Linked ${key} to ${other}"
        else
            echo "Warning: couldn't link ${key} to ${other}" >&2
        fi
    done
}

# link_confluence_pages <KEY> <URL>... — web links; the URL is the globalId, so Jira updates a repeat.
link_confluence_pages() {
    local key=$1 url body
    shift
    for url; do
        body=$(jq -n --arg u "${url}" '{globalId: $u, object: {url: $u, title: $u}}')
        json_api POST "issue/${key}/remotelink" "${body}" >/dev/null
        echo "Linked Confluence page ${url}"
    done
}

# unfenced <MD> — the draft without fenced code blocks.
unfenced() {
    awk '/^[ \t]*(```|~~~)/ { fenced = !fenced; next } !fenced' "$1"
}

# draft_work_items <MD> <SKIP>... — DEV-N keys and /browse/ keys cited outside fenced code.
draft_work_items() {
    local file=$1 skip
    shift
    skip=$(printf '%s\n' "$@")
    unfenced "${file}" | { grep -oE '(/browse/[A-Z][A-Z0-9]+-[0-9]+|\bDEV-[0-9]+\b)' || true; } | sed 's|.*/||' |
        sort -u | { grep -vxF -e "${skip:-#}" || true; }
}

# draft_confluence_pages <MD> — Confluence page URLs cited outside fenced code.
draft_confluence_pages() {
    unfenced "$1" | { grep -oE "${SITE}/wiki/[^][ )>|\"']+" || true; } | sort -u
}

require_files() {
    local file
    for file; do
        [[ -f ${file} ]] || die "no such file: ${file}"
    done
}

# check_draft <MD> <story|bug|debt> — prints the draft's story points: the sum of its
# "### [N] Scenario" headings (✅-prefixed or not), or nothing if it has none. Each kind needs
# its template's sections; a story also needs SO THAT, ≥1 scenario and a Total. Every draft
# ends with a <details> implementation plan. Fenced code is ignored.
check_draft() {
    local file=$1 kind=$2 body estimates last_line n sum='' total section opens closes errors='' sections=()
    body=$(unfenced "${file}")
    estimates=$(sed -nE 's/^###[[:space:]]+(✅ )?\[([0-9.]+)\][[:space:]]+Scenario.*/\2/p' <<<"${body}")
    while read -r n; do
        [[ -n ${n} ]] || continue
        [[ " ${SCENARIO_POINTS} " == *" ${n} "* ]] ||
            errors+=$'\n'"  - scenario estimate ${n} isn't one of: ${SCENARIO_POINTS}"
        sum=$(awk -v a="${sum}" -v b="${n}" 'BEGIN { printf "%g", a + b }')
    done <<<"${estimates}"
    total=$(sed -nE 's/^\*\*Total: ([0-9.]+) pts?\*\*.*/\1/p' <<<"${body}" | head -1)

    if [[ -n ${sum} && -n ${total} ]] && ! awk -v a="${sum}" -v b="${total}" 'BEGIN { exit a != b }'; then
        errors+=$'\n'"  - **Total: ${total} pts** doesn't match the scenarios' sum (${sum})"
    fi
    opens=$(grep -cE '^[[:space:]]*<details' <<<"${body}" || true)
    closes=$(grep -cE '^[[:space:]]*</details>[[:space:]]*$' <<<"${body}" || true)
    grep -E '^[[:space:]]*<details' <<<"${body}" | grep -qvE '^[[:space:]]*<details><summary>.*</summary>[[:space:]]*$' &&
        errors+=$'\n'"  - write each <details> as one line: <details><summary>Title</summary>"
    ((opens == closes)) || errors+=$'\n'"  - ${opens} <details> lines but ${closes} </details> lines"
    last_line=$({ grep -vE '^[[:space:]]*$' <<<"${body}" || true; } | tail -1)
    grep -E '^[[:space:]]*<details' <<<"${body}" | tail -1 | grep -qi 'implementation plan' &&
        [[ ${last_line} =~ ^[[:space:]]*\</details\>[[:space:]]*$ ]] ||
        errors+=$'\n'"  - end with the <details><summary>🤖 Implementation plan (for agents)</summary> block"
    grep -qE '\{expand' <<<"${body}" &&
        errors+=$'\n'"  - replace {expand} macros with <details><summary>Title</summary> … </details>"
    case ${kind} in
    story) sections=("${STORY_SECTIONS[@]}") ;;
    bug) sections=("${BUG_SECTIONS[@]}") ;;
    debt) sections=("${DEBT_SECTIONS[@]}") ;;
    *) die "check_draft: unknown kind ${kind}" ;;
    esac
    for section in "${sections[@]}"; do
        grep -qE "^##[[:space:]]+${section}" <<<"${body}" || errors+=$'\n'"  - no '## ${section//\\/}' section"
    done
    if [[ ${kind} == story ]]; then
        grep -qF '**SO THAT**' <<<"${body}" || errors+=$'\n'"  - no **SO THAT** line"
        [[ -n ${sum} ]] || errors+=$'\n'"  - no '### [N] Scenario N' headings"
        [[ -n ${total} ]] || errors+=$'\n'"  - no '**Total: N pts**' line"
    fi
    [[ -z ${errors} ]] || die "${file} doesn't match the ticket template:${errors}"
    printf '%s' "${sum}"
}

# count_details <MD> — how many <details> blocks the draft has, outside fenced code.
count_details() {
    unfenced "$1" | { grep -cE '^[[:space:]]*<details' || true; }
}

# ticket_kind <TYPE> <LABEL>... — the template a ticket follows: story, bug or debt.
ticket_kind() {
    local type=$1
    shift
    case ${type} in
    Story) echo story ;;
    Improvement) echo debt ;;
    *) [[ " $* " == *" P3 "* ]] && echo debt || echo bug ;;
    esac
}

# epic_tags <EPIC-DESCRIPTION> — one "TAG → TICKET" (or "TAG → (no ticket)") line per tag.
epic_tags() {
    { grep -oE '\[[TFBPDS][0-9]+\]\*?(\|[^]]*/browse/[A-Z]+-[0-9]+)?' <<<"$1" || true; } |
        sed -E 's/^\[([A-Z][0-9]+)\].*\/browse\/([A-Z]+-[0-9]+)$/\1 → \2/; s/^\[([A-Z][0-9]+)\].*$/\1 → (no ticket)/' |
        sort -u
}

# A Story's title must carry a [Tag#] from its epic; warn if a ticket already claims it.
check_title_tag() {
    local epic=$1 title=$2 re='\[([TFBPDS][0-9]+)\]' tag description tags linked
    [[ ${title} =~ ${re} ]] || die "title needs a sequence tag like [B1]: ${title}"
    tag=${BASH_REMATCH[1]}
    description=$(api GET "issue/${epic}?fields=description" | jq -r '.fields.description // ""')
    tags=$(epic_tags "${description}")
    grep -q "^${tag} " <<<"${tags}" || die "[${tag}] isn't in ${epic}; run jira.sh epic ${epic} to list its tags"
    linked=$({ grep -oE "^${tag} → [A-Z]+-[0-9]+" <<<"${tags}" || true; } | sed 's/.* //' | paste -sd, -)
    [[ -z ${linked} ]] || echo "Warning: [${tag}] in ${epic} already links to ${linked}" >&2
}

# The title's leading bracketed groups, e.g. "[B1] ", "[P] - " or "[I3C2][] ".
title_prefix() {
    local re='^((\[[^]]*\][ -]*)+)'
    if [[ $1 =~ ${re} ]]; then
        printf '%s' "${BASH_REMATCH[1]}"
    fi
}

# add_links <KEY> <MD> <PARENT> <TICKET>... -- <URL>... — links the given work items and
# Confluence pages plus those the draft cites, minus the ticket itself and its parent.
# label_changes +ADD -REMOVE ...: the Jira "update" ops for labels, as a JSON array.
label_changes() {
    # Read from stdin: jq parses a "-label" positional as an option.
    (($#)) || { echo '[]' && return; }
    printf '%s\n' "$@" | jq -Rnc '[inputs | if startswith("+") then {add: .[1:]} else {remove: .[1:]} end]'
}

add_links() {
    local key=$1 file=$2 parent=$3 items=() pages=() cited
    shift 3
    while (($#)) && [[ $1 != -- ]]; do items+=("$1") && shift; done
    shift || true
    pages=("$@")
    cited=$(draft_work_items "${file}" "${key}" "${parent}")
    while read -r item; do [[ -z ${item} ]] || items+=("${item}"); done <<<"${cited}"
    cited=$(draft_confluence_pages "${file}")
    while read -r item; do [[ -z ${item} ]] || pages+=("${item}"); done <<<"${cited}"
    # shellcheck disable=SC2207 # keys and URLs hold no spaces
    items=($(printf '%s\n' ${items[@]+"${items[@]}"} | grep -vxF -e "${key}" -e "${parent:-#}" | sort -u))
    # shellcheck disable=SC2207
    pages=($(printf '%s\n' ${pages[@]+"${pages[@]}"} | sort -u))
    link_work_items "${key}" ${items[@]+"${items[@]}"}
    link_confluence_pages "${key}" ${pages[@]+"${pages[@]}"}
}

cmd_epic() {
    local epic=${1:?usage: jira.sh epic <EPIC> [TAG]} tag=${2:-} issue summary desc tags blocks
    issue=$(api GET "issue/${epic}?fields=summary,description")
    desc=$(jq -r '.fields.description // ""' <<<"${issue}")
    summary=$(jq -r .fields.summary <<<"${issue}")
    echo "${epic}: ${summary}"
    grep -m1 'SO THAT' <<<"${desc}" || echo "(no SO THAT statement)"
    echo

    if [[ -z ${tag} ]]; then
        echo "Sequence tags (tag → linked ticket):"
        tags=$(epic_tags "${desc}")
        echo "${tags:-(none)}"
        return
    fi

    tag=${tag#[}
    tag=${tag%]}
    # A block starts at any heading or line mentioning a scenario; print those carrying [TAG].
    blocks=$(awk -v tag="[${tag}]" '
        function flush() { if (index(block, tag)) printf "%s\n", block; block = "" }
        /[Ss]cenario/ || /^h[1-6]\./ { flush() }
        { block = block $0 "\n" }
        END { flush() }' <<<"${desc}")
    [[ -n ${blocks} ]] || die "[${tag}] isn't in ${epic}; run without a tag to list them"
    printf '%s\n' "${blocks}"
}

cmd_view() {
    local key=${1:?usage: jira.sh view <TICKET>} issue summary
    issue=$(api GET "issue/${key}?fields=summary,description,environment")
    summary=$(jq -r .fields.summary <<<"${issue}")
    echo "Title: ${summary}"
    echo
    jq -r '.fields.description // "(no description)"' <<<"${issue}"
    jq -r '.fields.environment // empty | select(. != "") | "\nEnvironment:\n" + .' <<<"${issue}"
}

cmd_create() {
    local epic='' title='' points_flag='' desc_file='' type=Story files=() labels=() links=() pages=() kind points wiki body key me summary expands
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
    [[ -n ${epic} && -n ${title} && -n ${desc_file} ]] ||
        die "create needs --epic, --title and --description-file"
    require_files "${desc_file}" ${files[@]+"${files[@]}"}
    if [[ " ${labels[*]-} " == *" P1 "* && " ${labels[*]-} " == *" P3 "* ]]; then
        die "a ticket can't carry both P1 and P3"
    fi

    kind=$(ticket_kind "${type}" ${labels[@]+"${labels[@]}"})
    if [[ ${kind} == debt && ! ${title} =~ ^\[I[1-5]C[1-5]\]\  ]]; then
        die "a P3 or Improvement title starts with [I#C#] (impact, complexity 1-5): ${title}"
    fi
    points=$(check_draft "${desc_file}" "${kind}")
    if [[ -z ${points} ]]; then
        [[ -n ${points_flag} ]] || die "no ### [N] Scenario headings in ${desc_file}; pass --points"
        [[ ${points_flag} =~ ^[0-9]+(\.[0-9]+)?$ ]] || die "--points must be a number: ${points_flag}"
        points=${points_flag}
    elif [[ -n ${points_flag} ]]; then
        die "points come from the scenario lines in ${desc_file} (${points}); drop --points"
    fi
    [[ ${kind} != story ]] || check_title_tag "${epic}" "${title}"

    wiki=$(to_wiki_description "${desc_file}")
    body=$(jq -n --arg type "${type}" --arg title "${title}" --arg epic "${epic}" \
        --arg desc "${wiki}" --arg sp "${STORY_POINTS_FIELD}" --argjson points "${points}" \
        --args '{fields: {project: {key: "DEV"}, issuetype: {name: $type}, summary: $title,
          parent: {key: $epic}, description: $desc, ($sp): $points, labels: $ARGS.positional}}' \
        ${labels[@]+"${labels[@]}"})
    key=$(JIRA_RETRIES=0 json_api POST issue "${body}" | jq -r .key)
    echo "Created ${key} (${points} pts)"

    # Automation overwrites the description (and a set assignee) once, right after creation.
    wait_for_jira_automation "${key}"
    write_description "${key}" "${wiki}"
    me=$(api GET myself | jq -r .accountId)
    body=$(jq -n --arg id "${me}" '{accountId: $id}')
    json_api PUT "issue/${key}/assignee" "${body}" >/dev/null
    echo "Assigned ${key} to you"
    expands=$(count_details "${desc_file}")
    verify_expands "${key}" "${expands}"
    # P3/Improvement automation prepends a literal [I#C#][…] placeholder to the title.
    summary=$(api GET "issue/${key}?fields=summary" | jq -r .fields.summary)
    if [[ ${kind} == debt && ${summary} != "${title}" ]]; then
        body=$(jq -n --arg s "${title}" '{fields: {summary: $s}}')
        json_api PUT "issue/${key}" "${body}" >/dev/null
        echo "Title: ${summary} → ${title}"
    fi

    attach "${key}" ${files[@]+"${files[@]}"}
    add_links "${key}" "${desc_file}" "${epic}" ${links[@]+"${links[@]}"} -- ${pages[@]+"${pages[@]}"}
    echo "${SITE}/browse/${key}"
}

cmd_update() {
    local key=${1:?usage: jira.sh update <TICKET> --description-file <MD> [--title <TITLE>] [--file <PATH>]...}
    local title='' desc_file='' files=() links=() pages=() changes=() label_ops issue old_title points fields parent labels label_list type kind wiki expands
    shift
    while (($#)); do
        case $1 in
        --title) title=$2 && shift 2 ;;
        --description-file) desc_file=$2 && shift 2 ;;
        --file) files+=("$2") && shift 2 ;;
        --link) links+=("$2") && shift 2 ;;
        --confluence) pages+=("$2") && shift 2 ;;
        --label) changes+=("+$2") && shift 2 ;;
        --remove-label) changes+=("-$2") && shift 2 ;;
        *) die "unknown update argument: $1" ;;
        esac
    done
    [[ -n ${desc_file} ]] || die "update needs --description-file"
    require_files "${desc_file}" ${files[@]+"${files[@]}"}

    issue=$(api GET "issue/${key}?fields=summary,issuetype,labels,parent")
    old_title=$(jq -r .fields.summary <<<"${issue}")
    parent=$(jq -r '.fields.parent.key // empty' <<<"${issue}")
    label_list=$(jq -r '.fields.labels | join(" ")' <<<"${issue}")
    read -ra labels <<<"${label_list}"
    type=$(jq -r .fields.issuetype.name <<<"${issue}")
    kind=$(ticket_kind "${type}" ${labels[@]+"${labels[@]}"})
    points=$(check_draft "${desc_file}" "${kind}")
    [[ -z ${title} || ${title} == '['* ]] || title="$(title_prefix "${old_title}")${title}"
    [[ ${title} == "${old_title}" ]] && title=''
    wiki=$(to_wiki_description "${desc_file}")
    label_ops=$(label_changes ${changes[@]+"${changes[@]}"})
    fields=$(jq -n --arg d "${wiki}" --arg s "${title}" \
        --arg sp "${STORY_POINTS_FIELD}" --arg p "${points}" --argjson l "${label_ops}" \
        '{fields: ({description: $d}
          + if $s == "" then {} else {summary: $s} end
          + if $p == "" then {} else {($sp): ($p | tonumber)} end)}
         + if $l == [] then {} else {update: {labels: $l}} end')
    json_api PUT "issue/${key}" "${fields}" >/dev/null
    apply_expands "${key}"
    echo "Updated ${key} description"
    expands=$(count_details "${desc_file}")
    verify_expands "${key}" "${expands}"
    [[ -z ${points} ]] || echo "Story points: ${points}"
    [[ -z ${title} ]] || echo "Title: ${old_title} → ${title}"
    ((${#changes[@]} == 0)) || echo "Labels: ${changes[*]}"

    attach "${key}" ${files[@]+"${files[@]}"}
    add_links "${key}" "${desc_file}" "${parent}" ${links[@]+"${links[@]}"} -- ${pages[@]+"${pages[@]}"}
    echo "${SITE}/browse/${key}"
}

# Sourced (by tests): define the functions only.
[[ ${BASH_SOURCE[0]} == "$0" ]] || return 0

command=${1:-}
shift || true
case ${command} in
epic | view | create | update) "cmd_${command}" "$@" ;;
*) die "usage: jira.sh {epic|view|create|update} ... (see the header of $0)" ;;
esac
