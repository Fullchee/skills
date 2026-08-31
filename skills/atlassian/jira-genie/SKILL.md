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
| [jira-ticket.bugs.improvements.instructions.md](.claude/rules/jira/jira-ticket.bugs.improvements.instructions.md) | `IsBug` is true, or the ticket is tech debt / an Improvement. |
| [jira-epic.instructions.md](.claude/rules/jira/jira-epic.instructions.md) | Interpreting the epic's sequence tags, or the epic itself is malformed. |

All Jira reads/writes go through `acli` — read [reference/acli.md](reference/acli.md) before Step 2. This skill handles arg parsing, epic-context extraction, interview, drafting, and the `[AI]` HARD-GATE.

## Modes

- **Create (default):** Steps 1–5 below run in order.
- **Update:** If `$ARGUMENTS` starts with `update` followed by a ticket reference (e.g. `update DEV-4557`), extract the ticket ID, skip Steps 1–2, run Steps 3–4 to re-draft, then skip to Step 5c (and 5d for any `--file` args / context files).
  - **HARD-GATE:** fetch the current summary (`acli` Read) and fix the `[AI]` prefix per Step 3 field 1 before re-drafting. Push it in Step 5c.

---

## Step 1 — Parse arguments

From `$ARGUMENTS` extract:

- **EPIC-ID** — parent epic (e.g. `DEV-4538`). Required — ask if missing.
- **Tag** — sequence tag from epic (e.g. `B1`, `F2`). Optional — list available tags in Step 2 if missing.
- **Title** — short descriptive title. Optional — draft from epic context if missing.
- **Labels** — add `tech-debt` if "tech debt" / "technical debt" appears in `$ARGUMENTS` or the conversation.
- **IsBug** — `true` if "bug" appears in `$ARGUMENTS` or the conversation.

---

## Step 2 — Fetch epic context

Fetch epic per `acli` Read.

From the response extract:

- **EPIC_NUMERIC_ID** — internal numeric Jira ID (e.g. `12345`), not the key. Store for use in Step 5a.
- Available sequence tags (`[B#]`, `[F#]`, `[T#]`, `[P#]`, `[D#]`, `[S#]`)
- Scenario lines annotated with the target tag
- SO THAT statement from the epic

If no Tag was provided, list available tags and ask the user which to target.

---

## Step 3 — Interview + gather information

**Explore codebase first.** For every question answerable by code search (models, endpoints, components, existing patterns), grep/read the codebase instead of asking. Follow the tag-type routing in `jira-codebase-context.instructions.md`. Cite `file:line` in your findings.

**Then interview via `/grilling`.** Invoke the `grilling` skill to stress-test the ticket, scoped to the fields below and to whatever the codebase scan could not answer.

Do NOT proceed to Step 4 until every field is resolved.

Fields to fill:

1. **Title** — format: `[AI] [Tag#] <descriptive title>`. **HARD-GATE:** title MUST start with `[AI]`. In create mode, prepend `[AI]` to the drafted title. In update mode, fetch the current summary and prepend `[AI]` if the existing title does not already start with it (case-sensitive match on the literal `[AI]`); preserve any existing `[Tag#]` / `[Tech debt]` prefixes after `[AI]`. If "tech debt" or "technical debt" mentioned, also include `[Tech debt]` prefix after `[AI]`.
2. **SO THAT** — derived from the epic scenario for the target tag
3. **Scenarios** — declarative WHAT (not HOW); 2–3 of the 4 Ws; include acceptance criteria. Estimate days per scenario (0.25, 0.5, 0.75, 1, 2, 3, 4, 5)
4. **Tests** — frontend and backend test names per `[area/component] – [subject] [action] ?[target] ?[result]` format
5. **Background** — expansion on the epic scenario(s) this ticket addresses
6. **Approach** — cite codebase scan results; name models, endpoints, components to touch
7. **Review instructions** — actionable steps with localhost URLs where possible
8. **Initial Plan** — implementation plan derived from Approach + Scenarios
9. **Story Points** — sum of scenario days (derived; do not ask)

---

## Step 4 — Draft the description

Build the description per the template + structure rules in `jira-ticket.instructions.md`.

Output format is ADF — see the ADF essentials in `reference/acli.md` for node shapes.

Include the Initial Plan as a fenced markdown code block in the ticket description. Do NOT save plan files locally.

---

## Step 5 — Create or update the ticket

**(Create mode only)**

**5a. Create.** Set `ISSUE_TYPE = "Bug"` if `IsBug` else `"Story"`. Call create per `acli` Create. Inputs: `PROJECT_KEY = "DEV"`, `ISSUE_TYPE`, `TITLE`, `EPIC_NUMERIC_ID` (→ `PARENT_NUMERIC_ID`) / `EPIC_ID` (→ `PARENT_KEY`), `STORY_POINTS`, labels list. Capture returned ticket ID.

  - **HARD-GATE — project = DEV.** Always create the work item in the `DEV` project (`PROJECT_KEY = "DEV"`), regardless of which project the parent epic lives in. If `EPIC_ID` belongs to another project, still set `PROJECT_KEY = "DEV"` and use the cross-project epic only as the `parent`/epic link. Never inherit the new item's project from the epic's project.

**5b.** Wait per `acli` Create (post-create wait), then self-assign per `acli` Assign. Jira automation can overwrite the assignee, so this must run after the wait.

**(Both modes)**

**5c. Edit description (and summary if changed).** Call edit per `acli` Edit. Pass `--summary` only if the title changed. Output the ticket URL to the user.

**5d. Attach files** (both modes).

Parse files now (not in Step 1, so update mode also runs this):

- **`--file <path>` args** from `$ARGUMENTS`. Multiple allowed.
- **Context files** — files in the conversation context. Auto-attached, no `--file` flag needed.

If no files parsed, skip 5d. Otherwise — `acli` has no attach command — notify the user to attach manually via the ticket URL, listing every file that would have been attached.
