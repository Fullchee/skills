---
name: jira
description: Use when creating a new Jira ticket. Triggers on "create a ticket", "create ticket for", "file a ticket", or "update ticket" when user wants to create or update a ticket
user-invocable: true
argument-hint: "<EPIC-ID> [tag e.g. B1] [title]"
---

# jira

All Jira I/O goes through `bash scripts/jira.sh` (relative to this skill's base directory); its header documents every subcommand.

## Rules files

| File | Read it when |
|---|---|
| [jira-ticket.instructions.md](.claude/rules/jira/jira-ticket.instructions.md) | Always. Title format, points, description template (Steps 3–4). |
| [jira-codebase-context.instructions.md](.claude/rules/jira/jira-codebase-context.instructions.md) | Step 3 codebase scan — tag-to-filepath routing. |
| [jira-scenario-writing.instructions.md](.claude/rules/jira/jira-scenario-writing.instructions.md) | Writing or rewriting Scenarios. |
| [jira-ticket.bugs.improvements.instructions.md](.claude/rules/jira/jira-ticket.bugs.improvements.instructions.md) | `IsBug` or `IsImprovement` is true. |
| [jira-epic.instructions.md](.claude/rules/jira/jira-epic.instructions.md) | Interpreting the epic's sequence tags, or the epic itself is malformed. |

## Modes

- **Create (default):** Steps 1–5 in order.
- **Update:** `$ARGUMENTS` starts with `update <ticket>` (e.g. `update DEV-4557`). Run `jira.sh view <ticket>`, then Steps 3–5.

---

## Step 1 — Parse arguments

From `$ARGUMENTS` extract:

- **EPIC-ID** — required. Ask if missing; if `IsBug`, suggest `DEV-4522` (Platform Bugs Parking Lot); if an AI-related improvement, suggest [DEV-4518](https://citylitics.atlassian.net/browse/DEV-4518).
- **Tag** — sequence tag (e.g. `B1`, `F2`). Optional — Step 2 lists them.
- **Title** — optional, draft from epic context if missing.
- **IsBug** — "bug" appears in `$ARGUMENTS` or the conversation.
- **IsImprovement** — "improvement" appears in `$ARGUMENTS` or the conversation (and not IsBug).

---

## Step 2 — Fetch epic context

Run `jira.sh epic <EPIC-ID>` to list the sequence tags and the ticket each already links to. If no Tag was provided, ask which to target. Then run `jira.sh epic <EPIC-ID> <Tag>` for the SO THAT statement and the scenario lines carrying that tag.

---

## Step 3 — Interview + gather information

**Explore codebase first.** For anything answerable by code search (models, endpoints, components, existing patterns), grep/read instead of asking — follow `jira-codebase-context.instructions.md`, cite `file:line`.

**Then interview via `/grilling`** to stress-test the ticket, scoped to the fields below plus whatever the codebase scan couldn't answer. Step 3 is done when every field is resolved:

1. **Title** — `[AI] [Tag#] <descriptive title>`. In update mode, rewrite only the descriptive part if it no longer fits the re-drafted scope (common for clones) — the script keeps the existing bracketed prefixes; show old → new during the interview — the rename goes ahead unless the user objects.
2. **SO THAT** — derived from the epic scenario for the target tag
3. **Scenarios** — declarative WHAT (not HOW); 2–3 of the 4 Ws; acceptance criteria; estimate days each (0.25, 0.5, 0.75, 1, 2, 3, 4, 5). In update mode, also decide which scenarios are completed — already prefixed `✅`, or shown done by merged PRs, the codebase or the conversation — and list them during the interview.
4. **Tests** — frontend/backend names as `[area/component] – [subject] [action] ?[target] ?[result]`
5. **Background** — expansion on the epic scenario(s) addressed
6. **Approach** — cite codebase scan; name models, endpoints, components to touch
7. **Review instructions** — actionable steps with localhost URLs where possible

Story Points aren't a field: the script sums the `[N pts]` scenario lines.

---

## Step 4 — Draft the description

Write the description as markdown per the template in `jira-ticket.instructions.md` to a temp file (e.g. `/tmp/<EPIC-or-ticket>-description.md`).

In update mode, prefix every completed scenario line with `✅ ` (e.g. `✅ [1 pts] **Scenario 2**`). Completed scenarios keep their points and still count toward the Total.

Write links as bare URLs (e.g. `https://github.com/WatrHub/x/pull/22`) so they render as Jira smart links; use `[text](url)` only when the label matters more than the preview.

---

## Step 5 — Write the ticket

Collect attachments: every `--file <path>` in `$ARGUMENTS`, plus every context file in the conversation. Pass each as `--file <path>`.

- **Create:** `jira.sh create --epic <EPIC-ID> --title <Title> --description-file <draft> [--bug | --improvement]`, with `--bug` if IsBug or `--improvement` if IsImprovement. Add `--points <N>` only if the draft has no `[N pts]` scenario lines.
- **Update:** `jira.sh update <ticket> --description-file <draft> [--title <descriptive part>]`, with `--title` unless the user objected to the rename.

The script handles the DEV project, story points, automation settling, self-assignment and attachments. Before writing, it rejects a Story draft that breaks the template or a title whose `[Tag#]` isn't in the epic — fix what it lists and rerun. Relay its output to the user: the ticket URL, story points, any old → new title, and any warning.
