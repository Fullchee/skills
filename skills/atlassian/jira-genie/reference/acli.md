# Jira via acli

All Jira I/O uses `acli jira workitem …`. Descriptions must be plain text or ADF JSON — Jira wiki markup (`h2.`, `*bold*`) is NOT supported and renders literally.

### Read

```bash
acli jira workitem view <KEY> --json
```

Parse the JSON for numeric ID, custom fields, description.

### Create

Schema uses top-level `projectKey`/`type`/`parentIssueId`/`additionalAttributes` (NOT a `fields` wrapper). Build the payload with `jq` (heredoc/echo can race on `/tmp/*.json`). `parentIssueId` is the numeric internal ID, not the key. Story points → `customfield_10023`:

```bash
jq -n \
  --arg type "${ISSUE_TYPE}" \
  --arg summary "${TITLE}" \
  --arg parent "${PARENT_NUMERIC_ID}" \
  --argjson labels "[${LABELS_JSON:-}]" \
  --argjson sp "${STORY_POINTS}" \
  '{projectKey:"DEV", type:$type, summary:$summary, parentIssueId:$parent, labels:$labels, additionalAttributes:{customfield_10023:$sp}}' \
  > /tmp/ct-$$.json

acli jira workitem create --from-json /tmp/ct-$$.json
```

`${LABELS_JSON}` is the labels list (e.g. `"tech-debt"`), or empty if none. Capture the returned ticket ID (e.g. `DEV-XXXX`).

**Post-create wait:** Jira automation may inject a template after create. Wait before editing:

```bash
sleep 5
```

### Assign

Runs after the post-create wait, so Jira automation cannot clobber it:

```bash
acli jira workitem assign --key {TICKET_ID} --assignee "@me" --yes
```

### Edit (update description / summary)

`acli jira workitem update` does NOT exist — use `edit` with `--key` and `--yes`. Write the ADF JSON to `/tmp/ticket-description-$$.json`, then:

```bash
acli jira workitem edit --key {TICKET_ID} --description-file /tmp/ticket-description-$$.json --summary "${TITLE}" --yes
```

Pass `--summary` only when the title changed; omit otherwise.

### ADF essentials (description payloads)

Wrap content:

```json
{ "type": "doc", "version": 1, "content": [ /* nodes */ ] }
```

Common nodes:

- Heading: `{ "type": "heading", "attrs": { "level": 2 }, "content": [{ "type": "text", "text": "Scenarios" }] }`
- Paragraph w/ bold: `{ "type": "paragraph", "content": [{ "type": "text", "text": "SO THAT", "marks": [{ "type": "strong" }] }, { "type": "text", "text": " ..." }] }`
- Bullet list: `{ "type": "bulletList", "content": [{ "type": "listItem", "content": [{ "type": "paragraph", "content": [{ "type": "text", "text": "..." }] }] }] }`
- Code block: `{ "type": "codeBlock", "attrs": { "language": "markdown" }, "content": [{ "type": "text", "text": "..." }] }`
