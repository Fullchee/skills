# Jira via the Atlassian MCP server

All Jira I/O uses the `mcp__claude_ai_Atlassian__*` tools. `cloudId` is required on every call — pass the site hostname `citylitics.atlassian.net` directly; only fall back to `getAccessibleAtlassianResources` if that's rejected.

Descriptions can be plain Markdown (`contentFormat: "markdown"`) or ADF JSON (`contentFormat: "adf"`). Prefer ADF for the structured ticket template below.

### Read

```
getJiraIssue(cloudId, issueIdOrKey: "DEV-4557", fields: ["*all"])
```

Read `fields.customfield_10023` (story points) and `fields.description`. The numeric internal ID is `id` in the response — needed nowhere with MCP since `parent` accepts the key directly (see Create).

### Create

```
createJiraIssue(
  cloudId,
  projectKey: "DEV",
  issueTypeName: ISSUE_TYPE,       // "Story" or "Bug"
  summary: TITLE,
  parent: EPIC_ID,                 // epic KEY, e.g. "DEV-4538" — no numeric lookup needed
  description: ADF_DOC,            // the doc object, or an ADF JSON string
  contentFormat: "adf",
  additional_fields: { customfield_10023: STORY_POINTS, labels: LABELS }
)
```

Capture the returned issue key (e.g. `DEV-XXXX`).

### Settle after a write (automation-safe)

Jira automation can inject a template or clobber a field shortly after a create or edit. Don't guess a fixed delay — verify automation has actually settled:

1. `sleep 5`
2. Re-fetch the issue (`getJiraIssue`, only the field(s) you need) and compare to what you just sent.
3. Match → done (automation didn't touch it, or already ran and your value stuck).
4. Mismatch → automation is still active: re-apply your value (`editJiraIssue`) and repeat from step 1. Bounded — stop after 3 total attempts and tell the user the field may need a manual check.

Use this after `createJiraIssue` (before assigning — see Assign below) **and** after the final description edit (Step 5c in SKILL.md) — the last write must be verified, not assumed safe.

### Assign

Runs after the create settles (see above), so Jira automation is past the point where it's likely to clobber assignee. Get the current user's account ID once via `atlassianUserInfo`, then:

```
editJiraIssue(cloudId, issueIdOrKey: TICKET_ID, fields: { assignee: { accountId: MY_ACCOUNT_ID } })
```

To assign someone else, resolve their ID first with `lookupJiraAccountId(cloudId, searchString: "name or email")`.

### Edit (update description / summary)

```
editJiraIssue(
  cloudId,
  issueIdOrKey: TICKET_ID,
  fields: { description: ADF_DOC, summary: TITLE },   // omit summary key entirely if unchanged
  contentFormat: "adf"
)
```

### ADF essentials (description payloads)

Wrap content:

```json
{ "type": "doc", "version": 1, "content": [ /* nodes */ ] }
```

Common nodes:

- Heading: `{ "type": "heading", "attrs": { "level": 2 }, "content": [{ "type": "text", "text": "Scenarios" }] }`
- Paragraph w/ bold: `{ "type": "paragraph", "content": [{ "type": "text", "text": "SO THAT", "marks": [{ "type": "strong" }] }, { "type": "text", "text": " ..." }] }`
- Rule (divider): `{ "type": "rule" }`
- Bullet list: `{ "type": "bulletList", "content": [{ "type": "listItem", "content": [{ "type": "paragraph", "content": [{ "type": "text", "text": "..." }] }] }] }` — nest another `bulletList` inside a `listItem.content` for sub-bullets
- Link: `{ "type": "text", "text": "s", "marks": [{ "type": "link", "attrs": { "href": "url" } }] }`
- Code block: `{ "type": "codeBlock", "attrs": { "language": "markdown" }, "content": [{ "type": "text", "text": "..." }] }`

Pass `description` as this object directly (or its JSON-stringified form) with `contentFormat: "adf"` — no `/tmp` file needed.

### Attach a file

Two-phase `uploadAttachmentToJiraIssue`:

```
uploadAttachmentToJiraIssue(cloudId, issueIdOrKey: TICKET_ID, filePath: PATH)   // phase 1 → returns uploadCommand
```

Run the returned `uploadCommand` from the shell to upload the bytes and get a `fileId`, then:

```
uploadAttachmentToJiraIssue(cloudId, issueIdOrKey: TICKET_ID, fileId: FILE_ID)  // phase 2 → attaches it
```

Repeat per file.
