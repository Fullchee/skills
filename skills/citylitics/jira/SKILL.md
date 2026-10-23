---
name: jira
description: Use when creating a new Jira ticket. Triggers on "create a ticket", "create ticket for", "file a ticket", or "update ticket" when user wants to create or update a ticket
user-invocable: true
argument-hint: "<EPIC-ID> [tag e.g. B1] [title]"
---

# jira

All Jira I/O goes through `bash scripts/jira.sh` (relative to this skill's base directory); its header documents every subcommand. Don't write descriptions through the Atlassian MCP: `jira.sh` alone builds the collapsed expands, through REST API v3, and verifies them. `scripts/jira-api.sh` is the shared REST library that `playwright` and `repro` also source; change it with care.

## Rules files

| File | Read it when |
|---|---|
| [tags.md](rules/tags.md) | Steps 2–3: what the epic's sequence tags mean, the codebase scan, the Approach format. |
| [bugs-improvements.md](rules/bugs-improvements.md) | `IsBug` or `IsImprovement` is true: priority labels, titles, templates. |
| [implementation-plan.md](rules/implementation-plan.md) | Steps 3–4: the collapsed implementation plan and its PR breakdown. |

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
- **Priority** — if IsBug: `P1` (incident), `P2` (default) or `P3` (tech debt), per `bugs-improvements.md`.

---

## Step 2 — Fetch epic context

Run `jira.sh epic <EPIC-ID>` to list the sequence tags and the ticket each already links to. If no Tag was provided, ask which to target. Then run `jira.sh epic <EPIC-ID> <Tag>` for the SO THAT statement and the scenario lines carrying that tag.

---

## Step 3 — Interview + gather information

**Explore codebase first.** For anything answerable by code search (models, endpoints, components, existing patterns), grep/read instead of asking — follow the scan procedure in `tags.md`, cite `file:line`.

**Then interview via `/grilling`** to stress-test the ticket, scoped to the fields below plus whatever the codebase scan couldn't answer. Step 3 is done when every field is resolved:

1. **Title** — `[Tag#] <descriptive title>`. In update mode, rewrite only the descriptive part if it no longer fits the re-drafted scope (common for clones) — the script keeps the existing bracketed prefixes; show old → new during the interview — the rename goes ahead unless the user objects.
2. **SO THAT** — derived from the epic scenario for the target tag
3. **Scenarios** — declarative WHAT (not HOW); 2–3 of the 4 Ws (who/what/why/when); acceptance criteria; estimate days each (0.25, 0.5, 0.75, 1, 2, 3, 4, 5). In update mode, also decide which scenarios are completed — already prefixed `✅`, or shown done by merged PRs, the codebase or the conversation — and list them during the interview.
4. **Tests** — frontend/backend names as `[area/component] – [subject] [action] ?[target] ?[result]`
5. **Background** — expansion on the epic scenario(s) addressed
6. **Approach** — cite codebase scan; name models, endpoints, components to touch
7. **Review instructions** — actionable steps with localhost URLs where possible
8. **PR breakdown** — the small, reviewable PRs of the implementation plan, per `implementation-plan.md`; confirm the split with the user

Story Points aren't a field: 1 pt = 1 day, and the script sums the `[N pts]` scenario lines.

Bugs and improvements skip fields 2–7; resolve their template's sections from `bugs-improvements.md` instead. Every kind resolves field 8.

---

## Step 4 — Draft the description

Write the description as markdown to a temp file (e.g. `/tmp/<EPIC-or-ticket>-description.md`). Stories use the template below; bugs and improvements use theirs from `bugs-improvements.md`. The script rejects a draft missing any section of its template.

```markdown
**SO THAT** {from the epic scenario: <subject> can perform <action>}

## Scenarios

[N pts] **Scenario 1** — {declarative behavior with 2–3 of the 4 Ws}
- {acceptance criteria / definition of done}

[N pts] **Scenario 2** — ...

**Total: N pts**

## Tests

**Frontend**
- {[area/component] – [subject] [action] ?[target] ?[result]}

**Backend**
- ...

## Review Instructions

1. {actionable step, with a localhost URL where possible}

## Background

{expansion on the epic scenario(s) this ticket addresses}

## Approach

{per `tags.md`}

## References

- {relevant links}

<details><summary>🤖 Implementation plan (for agents)</summary>

{per `implementation-plan.md`}

</details>
```

Every new ticket, of any kind, ends with the implementation plan; `create` rejects a draft without one. Write collapsible blocks only as `<details>`; the script rejects `{expand}` macros, which Jira's wiki converter drops. In update mode, keep or refresh the existing plan.

In update mode, prefix every completed scenario line with `✅ ` (e.g. `✅ [1 pts] **Scenario 2**`). Completed scenarios keep their points and still count toward the Total.

Write links as bare URLs (e.g. `https://github.com/WatrHub/x/pull/22`) so they render as Jira smart links; use `[text](url)` only when the label matters more than the preview.

---

## Step 5 — Write the ticket

Collect attachments: every `--file <path>` in `$ARGUMENTS`, plus every context file in the conversation. Pass each as `--file <path>`.

- **Create:** `jira.sh create --epic <EPIC-ID> --title <Title> --description-file <draft> [--bug | --improvement] [--label <L>]...`, with `--bug` if IsBug or `--improvement` if IsImprovement, and `--label P1` / `--label P3` (plus any other labels) per `bugs-improvements.md`. Add `--points <N>` only if the draft has no `[N pts]` scenario lines.
- **Update:** `jira.sh update <ticket> --description-file <draft> [--title <descriptive part>]`, with `--title` unless the user objected to the rename.

Links: the script links every `DEV-N` key, `/browse/` URL and Confluence URL in the draft. Pass `--link <KEY>` or `--confluence <URL>` only for ones cited in `$ARGUMENTS` or the conversation but not in the draft; better, add them to References.

The script handles the DEV project, story points, automation settling, the `[I#C#]` title placeholder, self-assignment, attachments and links. Before writing, it rejects a draft that breaks its template, a Story title whose `[Tag#]` isn't in the epic, or a P3/Improvement title without `[I#C#]` — fix what it lists and rerun. After writing, it fails if any `<details>` didn't become a collapsed expand. Relay its output to the user: the ticket URL, story points, any old → new title, the verified expand count, and any warning or error.
