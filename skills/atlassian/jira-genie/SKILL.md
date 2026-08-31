---
name: jira-genie
description: Use when creating a new Jira ticket. Triggers on "create a ticket", "create ticket for", "file a ticket", or "update ticket" when user wants to create or update a ticket
user-invocable: true
argument-hint: "<EPIC-ID> [tag e.g. B1] [title]"
---

# jira-genie

Manages Jira tickets.

## Rules files

| File | Read it when |
|---|---|
| [jira-ticket.instructions.md](.claude/rules/jira/jira-ticket.instructions.md) | Always. Title format, points, section template for the description (Steps 3–4). |
| [jira-codebase-context.instructions.md](.claude/rules/jira/jira-codebase-context.instructions.md) | Step 3 codebase scan — tag-to-filepath routing. |
| [jira-scenario-writing.instructions.md](.claude/rules/jira/jira-scenario-writing.instructions.md) | Writing or rewriting Scenarios. |
| [jira-ticket.bugs.improvements.instructions.md](../../../../../citylitics/django/main/.claude/rules/jira/jira-ticket.bugs.improvements.instructions.md) | `IsBug` is true, or the ticket is tech debt / an Improvement. |
| [jira-epic.instructions.md](../../../../../citylitics/django/main/.claude/rules/jira/jira-epic.instructions.md) | Interpreting the epic's sequence tags, or the epic itself is malformed. |

All Jira reads/writes go through `acli` — see [§ Jira via acli](#jira-via-acli) at the bottom. This skill handles arg parsing, epic-context extraction, interview, drafting, and the `[AI]` HARD-GATE.

## Modes

- **Create (default):** Steps 1–5 below run in order.
- **Update:** If `$ARGUMENTS` starts with `update` followed by a ticket reference (e.g. `update DEV-4557`), extract the ticket ID, skip Steps 1–2, run Steps 3–4 to re-draft, then skip to Step 5c (and 5d for any `--file` args / context files).
  - **Title check (HARD-GATE):** Fetch the current ticket summary first ([§ Jira via acli — Read](#jira-via-acli)). If it does NOT start with `[AI]`, prepend `[AI]` (preserving any existing `[Tag#]` / `[Tech debt]` prefixes). Push the corrected summary in Step 5c alongside the description. Never re-draft an update ticket without verifying the `[AI]` prefix.

---

## Step 1 — Parse arguments

From `$ARGUMENTS` extract:

- **EPIC-ID** — parent epic (e.g. `DEV-4538`). Required — ask if missing.
- **Tag** — sequence tag from epic (e.g. `B1`, `F2`). Optional — list available tags in Step 2 if missing.
- **Title** — short descriptive title. Optional — draft from epic context if missing.
- **Labels** — Jira labels to apply. Auto-detect from `$ARGUMENTS` and conversation context:
  - "tech debt" or "technical debt" mentioned → add `tech-debt`
- **IsBug** — set to `true` if "bug" appears anywhere in `$ARGUMENTS` or the conversation context.

---

## Step 2 — Fetch epic context

Fetch epic per [§ Jira via acli — Read](#jira-via-acli).

From the response extract:

- **EPIC_NUMERIC_ID** — internal numeric Jira ID (e.g. `12345`), not the key. Store for use in Step 5a.
- Available sequence tags (`[B#]`, `[F#]`, `[T#]`, `[P#]`, `[D#]`, `[S#]`)
- Scenario lines annotated with the target tag
- SO THAT statement from the epic

If no Tag was provided, list available tags and ask the user which to target.

---

## Step 3 — Interview + gather information

**Explore codebase first.** For every question answerable by code search (models, endpoints, components, existing patterns), grep/read the codebase instead of asking. Follow tag-type routing in `.claude/rules/jira/jira-codebase-context.instructions.md`. Cite `file:line` in your findings.

**Then interview relentlessly.** Walk each design branch — resolve dependencies before moving on. Present one focused question at a time (or a tight cluster when truly independent). For every question, provide your recommended answer:

> **Q:** {question}
> **Rec:** {recommended answer + brief reasoning}

Repeat until shared understanding is reached on ALL fields below. Do NOT proceed to Step 4 until all ambiguities are resolved.

Fields to fill:

1. **Title** — format: `[AI] [Tag#] <descriptive title>` per `.claude/rules/jira/jira-ticket.instructions.md`. **HARD-GATE:** title MUST start with `[AI]`. In create mode, prepend `[AI]` to the drafted title. In update mode, fetch the current summary and prepend `[AI]` if the existing title does not already start with it (case-sensitive match on the literal `[AI]`); preserve any existing `[Tag#]` / `[Tech debt]` prefixes after `[AI]`. If "tech debt" or "technical debt" mentioned, also include `[Tech debt]` prefix after `[AI]`.
2. **SO THAT** — derived from the epic scenario for the target tag
3. **Scenarios** — declarative WHAT (not HOW); 2–3 of the 4 Ws; include acceptance criteria. Estimate days per scenario (0.25, 0.5, 0.75, 1, 2, 3, 4, 5)
4. **Tests** — frontend and backend test names per `[area/component] – [subject] [action] ?[target] ?[result]` format
5. **Background** — expansion on the epic scenario(s) this ticket addresses
6. **Approach** — cite codebase scan results; name models, endpoints, components to touch
7. **Review instructions** — actionable steps with localhost URLs where possible
8. **Initial Plan** — implementation plan derived from Approach + Scenarios; included in ticket description as a markdown code block (do NOT save to local plan files)
9. **Story Points** — sum of scenario days (derived; do not ask)

---

## Step 4 — Draft the description

Build the description per the template + structure rules in `.claude/rules/jira/jira-ticket.instructions.md` (do not duplicate the template here).

Output format is ADF (`acli`) — see [§ Jira via acli — ADF essentials](#jira-via-acli) for node shapes.

Include the Initial Plan as a fenced markdown code block in the ticket description. Do NOT save plan files locally.

---

## Step 5 — Create or update the ticket

**(Create mode only)**

**5a. Create.** Set `ISSUE_TYPE = "Bug"` if `IsBug` else `"Story"`. Call create per [§ Jira via acli — Create](#jira-via-acli). Inputs: `PROJECT_KEY = "DEV"`, `ISSUE_TYPE`, `TITLE`, `EPIC_NUMERIC_ID` (→ `PARENT_NUMERIC_ID`) / `EPIC_ID` (→ `PARENT_KEY`), `STORY_POINTS`, labels list. Capture returned ticket ID.

  - **HARD-GATE — project = DEV.** Always create the work item in the `DEV` project (`PROJECT_KEY = "DEV"`), regardless of which project the parent epic lives in. If `EPIC_ID` belongs to another project, still set `PROJECT_KEY = "DEV"` and use the cross-project epic only as the `parent`/epic link. Never inherit the new item's project from the epic's project.

**5b.** Wait per [§ Jira via acli — Create](#jira-via-acli) (post-create wait), then self-assign per [§ Jira via acli — Assign](#jira-via-acli). Jira automation can overwrite the assignee, so this must run after the wait.

**(Both modes)**

**5c. Edit description (and summary if changed).** Call edit per [§ Jira via acli — Edit](#jira-via-acli). Pass `--summary` whenever the title needed an `[AI]` prefix or other change (update mode HARD-GATE). Output the ticket URL to the user.

**5d. Attach files** (both modes).

Parse files now (not in Step 1, so update mode also runs this):

- **`--file <path>` args** from `$ARGUMENTS`. Multiple allowed.
- **Context files** — files currently open or attached in the LLM conversation context (IDE open files, `ide_selection` references, files read during this session). Auto-attached without `--file` flags.

If no files parsed, skip 5d. Otherwise — `acli` has no attach command — notify the user to attach manually via the ticket URL, listing every file that would have been attached.

---

## Jira via acli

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
