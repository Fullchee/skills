# Jira via the Atlassian MCP server

Jira I/O uses the Atlassian MCP tools — `mcp__atlassian__*` as the server is currently
registered. Refer to operations by bare name (`getJiraIssue`, `createJiraIssue`, …); the
prefix follows however the server is registered, so don't hardcode it in reasoning.

**Primary tools** (callable directly): `getJiraIssue`, `createJiraIssue`, `editJiraIssue`,
`atlassianUserInfo`, `searchJiraIssuesUsingJql`, `getAccessibleAtlassianResources`.

**Everything else is not a primary tool** — `uploadAttachmentToJiraIssue`,
`lookupJiraAccountId`, `findJiraIssueAssignableUsers`. Reach these via `discover` to get the
exact operation name and inputs, then run it with `executeRead` (lookups) or `executeWrite`
(attachments). Never guess an operation name.

`cloudId` is required on every call and is never auto-resolved. Pass
`https://citylitics.atlassian.net`, or call `getAccessibleAtlassianResources` once per
session and reuse the UUID. On execute-family calls it is a **top-level** argument, a
sibling of `name`/`inputs` — never inside `inputs`.

## Description format: markdown, not ADF

`contentFormat` accepts only `"markdown"` (default) or `"html"`. **`"adf"` is rejected** with
`Invalid enum value ... at contentFormat`. Pass `description` as a plain markdown string;
the server converts it to ADF itself. Headings, bold, nested bullets and fenced code blocks
(including the Initial Plan block) all survive the conversion — no hand-built node JSON.

### Read

```
getJiraIssue(cloudId, issueIdOrKey: "DEV-4557", view: "evidence")
```

Use the `view` preset rather than `fields: ["*all"]`, which fetches every field and is
expensive. `compact` (the default) omits custom fields; `evidence` fetches and maps them.
Custom fields come back under `fields.customFields` — **not** as top-level `customfield_*`
keys. Story points and `fields.description` are what this skill needs.

### Create

```
createJiraIssue(
  cloudId,
  projectKey: "DEV",
  issueType: ISSUE_TYPE,           // "Story" or "Bug" — the param is issueType, NOT issueTypeName
  summary: TITLE,
  parent: EPIC_ID,                 // epic KEY, e.g. "DEV-4538" — no numeric lookup needed
  description: MARKDOWN,
  labels: LABELS,                  // top-level array of strings, not additional_fields
  additional_fields: { "Story Points": STORY_POINTS }   // resolved by name; customfield_10023 also works
)
```

Capture the returned issue key (e.g. `DEV-XXXX`). A rejected create returns the required
fields and their allowed values — retry from that rather than guessing.

`createJiraIssue` also takes a top-level `assignee` (accountId), but this skill assigns
*after* the create settles — see Assign.

### Settle after a write (automation-safe)

Jira automation can inject a template or clobber a field shortly after a create or edit.
Don't guess a fixed delay — verify automation has actually settled:

1. `sleep 5`
2. Re-fetch the issue (`getJiraIssue`, only the field(s) you need) and compare to what you sent.
3. Match → done (automation didn't touch it, or already ran and your value stuck).
4. Mismatch → automation is still active: re-apply your value (`editJiraIssue`) and repeat
   from step 1. Bounded — stop after 3 total attempts and tell the user the field may need a
   manual check.

Only run this for a newly created ticket — never when editing an existing ticket.
SKILL.md Step 5 says where this runs.

### Assign

Get the current user's account ID once via `atlassianUserInfo`, then:

```
editJiraIssue(cloudId, issueIdOrKey: TICKET_ID, fields: { assignee: { accountId: MY_ACCOUNT_ID } })
```

To assign someone else, resolve their ID first via `discover` → `executeRead` with
`findJiraIssueAssignableUsers` (returns only users assignable on the project) or
`lookupJiraAccountId` (resolves anyone, without that check).

### Edit (update description / summary)

```
editJiraIssue(
  cloudId,
  issueIdOrKey: TICKET_ID,
  fields: { description: MARKDOWN, summary: TITLE },   // omit summary key entirely if unchanged
  contentFormat: "markdown"
)
```

### Attach a file

Not a primary tool — `discover` the `uploadAttachmentToJiraIssue` operation first, then run
it with `executeWrite`. It is two-phase: call it with `filePath` to get an `uploadCommand`,
run that command from the shell to upload the bytes and get a `fileId`, then call it again
with that `fileId` to attach. Repeat per file.
