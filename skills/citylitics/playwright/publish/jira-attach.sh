#!/usr/bin/env bash
# Uploads files to a Jira issue as attachments and prints one `<filename>\t<attachment id>` line per file.
# Never deletes or replaces existing attachments: a re-run adds new ones beside the old.
# Usage: jira-attach.sh <TICKET> FILE...   (needs JIRA_EMAIL, JIRA_API_TOKEN, JIRA_BASE_URL)
# Exits 2 when the env vars are unset, so the caller can fall back to the Atlassian MCP route.
set -euo pipefail

ticket="${1:?usage: jira-attach.sh <TICKET> FILE...}"
shift
for var in JIRA_EMAIL JIRA_API_TOKEN JIRA_BASE_URL; do
    [[ -n "${!var:-}" ]] || { echo "$var is unset" >&2; exit 2; }
done

status=0
for file in "$@"; do
    if response="$(curl -sSf -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "X-Atlassian-Token: no-check" \
        -F "file=@$file" "${JIRA_BASE_URL%/}/rest/api/3/issue/$ticket/attachments")"; then
        jq -r '.[] | "\(.filename)\t\(.id)"' <<<"$response"
    else
        echo "failed to attach $file" >&2
        status=1
    fi
done
exit "$status"
