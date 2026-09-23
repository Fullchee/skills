---
name: jira
description: Use when creating a new Jira ticket. Triggers on "create a ticket", "create ticket for", "file a ticket", or "update ticket" when user wants to create or update a ticket
user-invocable: true
argument-hint: "<EPIC-ID> [tag e.g. B1] [title]"
---

# jira

Manages Jira tickets via the Atlassian MCP server — read [reference/atlassian-mcp.md](reference/atlassian-mcp.md) before Step 2.

## Rules files

| File | Read it when |
|---|---|
| [jira-ticket.instructions.md](.claude/rules/jira/jira-ticket.instructions.md) | Always. Title format, points, description template (Steps 3–4). |
| [jira-codebase-context.instructions.md](.claude/rules/jira/jira-codebase-context.instructions.md) | Step 3 codebase scan — tag-to-filepath routing. |
| [jira-scenario-writing.instructions.md](.claude/rules/jira/jira-scenario-writing.instructions.md) | Writing or rewriting Scenarios. |
| [jira-ticket.bugs.improvements.instructions.md](.claude/rules/jira/jira-ticket.bugs.improvements.instructions.md) | `IsBug` is true, or the ticket is tech debt / an Improvement. |
| [jira-epic.instructions.md](.claude/rules/jira/jira-epic.instructions.md) | Interpreting the epic's sequence tags, or the epic itself is malformed. |

## Modes

- **Create (default):** Steps 1–5 in order.
- **Update:** `$ARGUMENTS` starts with `update <ticket>` (e.g. `update DEV-4557`) — extract the ticket ID, skip Steps 1–2, run Steps 3–4 to re-draft, then jump to 5c (and 5d for `--file` args / context files).

---

## Step 1 — Parse arguments

From `$ARGUMENTS` extract:

- **EPIC-ID** — required. Ask if missing; if `IsBug`, suggest `DEV-4522` (Platform Bugs Parking Lot); if an AI-related improvement, suggest [DEV-4518](https://citylitics.atlassian.net/browse/DEV-4518).
- **Tag** — sequence tag (e.g. `B1`, `F2`). Optional — list available tags in Step 2 if missing.
- **Title** — optional, draft from epic context if missing.
- **Labels** — `tech-debt` if "tech debt"/"technical debt" appears in `$ARGUMENTS` or the conversation.
- **IsBug** — `true` if "bug" appears in `$ARGUMENTS` or the conversation.

---

## Step 2 — Fetch epic context

Fetch the epic (`getJiraIssue`, per MCP Read) and extract:

- Available sequence tags (`[B#]`, `[F#]`, `[T#]`, `[P#]`, `[D#]`, `[S#]`)
- Scenario lines annotated with the target tag
- SO THAT statement

If no Tag was provided, list available tags and ask which to target.

---

## Step 3 — Interview + gather information

**Explore codebase first.** For anything answerable by code search (models, endpoints, components, existing patterns), grep/read instead of asking — follow `jira-codebase-context.instructions.md`, cite `file:line`.

**Then interview via `/grilling`** to stress-test the ticket, scoped to the fields below plus whatever the codebase scan couldn't answer.

Do NOT proceed to Step 4 until every field is resolved:

1. **Title** — `[AI] [Tag#] <descriptive title>`. **HARD-GATE (create mode only):** must start with `[AI]`. Add `[Tech debt]` after `[AI]` if tech debt was mentioned. In update mode, re-draft the title against the re-drafted scope: keep the existing bracketed prefixes (e.g. `[AI] [I3C2]`), rewrite the descriptive part if it no longer describes the ticket (common for clones). The title is part of the update, not a separate request — show the proposed old → new title during the interview; the rename goes ahead unless the user objects.
2. **SO THAT** — derived from the epic scenario for the target tag
3. **Scenarios** — declarative WHAT (not HOW); 2–3 of the 4 Ws; acceptance criteria; estimate days each (0.25, 0.5, 0.75, 1, 2, 3, 4, 5)
4. **Tests** — frontend/backend names as `[area/component] – [subject] [action] ?[target] ?[result]`
5. **Background** — expansion on the epic scenario(s) addressed
6. **Approach** — cite codebase scan; name models, endpoints, components to touch
7. **Review instructions** — actionable steps with localhost URLs where possible
8. **Initial Plan** — derived from Approach + Scenarios
9. **Story Points** — sum of scenario days (derived; don't ask)

---

## Step 4 — Draft the description

Build per the template in `jira-ticket.instructions.md`. Output is a markdown string (see
`reference/atlassian-mcp.md` — ADF is rejected by this server). Include the Initial Plan as a
fenced code block — do NOT save plan files locally.

---

## Step 5 — Create or update the ticket

**(Create mode only)**

**5a. Create.** `ISSUE_TYPE = "Bug"` if `IsBug` else `"Story"`. Call `createJiraIssue` with the
signature in MCP Create. Capture the returned ticket ID.

  - **HARD-GATE — project = DEV.** Always `projectKey = "DEV"` regardless of the epic's project; the epic is only the `parent` link, never the source of the new item's project.

**5b.** Run MCP "Settle after a write" against what 5a sent. Nothing else touches the ticket
until it settles. Then self-assign (MCP Assign) — deliberately after the settle, so automation
is past the point where it tends to clobber assignee.

**(Both modes)**

**5c. Edit description and title.** **HARD-GATE (create mode):** always re-run this after 5b settles — assigning can trigger automation, so this re-edit is what makes the description stick. Never skip 5a → 5d directly. Call `editJiraIssue` (MCP Edit); pass `summary` whenever the Step 3 title differs from the current one and the user didn't object to it; report the old → new title with the URL. In create mode only, settle again (this is the true last write — confirm it stuck). When editing an existing ticket (update mode), never settle — no create/assign happened, so there's no automation to wait out. Output the ticket URL to the user.

**5d. Attach files** (both modes; parsed here, not Step 1, so update mode runs this too):

- `--file <path>` args from `$ARGUMENTS` (multiple allowed)
- Context files in the conversation (auto-attached, no flag needed)

If none, skip. Otherwise attach each via `uploadAttachmentToJiraIssue` (MCP Attach: `filePath` → `uploadCommand` → run it → `fileId` → attach).
