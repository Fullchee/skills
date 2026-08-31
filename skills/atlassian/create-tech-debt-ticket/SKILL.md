---
name: create-tech-debt-ticket
description: Use when creating a tech debt Jira feature ticket in the DEV project. Triggers on "create tech debt ticket", "file a tech debt issue", or when user wants to log tech debt in Jira.
user-invocable: true
argument-hint: "<title> [epic: DEV-XXXX] | update <DEV-XXXX or URL>"
---

# Create Tech Debt Ticket

Creates or updates a `[Tech debt]` Story in the DEV Jira project with a structured description.

## Modes

- **Create (default):** Steps 1–4 below run in order. A new ticket is created.
- **Update:** If `$ARGUMENTS` starts with `update` followed by a ticket reference (e.g. `update DEV-4557` or `update https://citylitics.atlassian.net/browse/DEV-4557`), extract the ticket ID, then run Steps 2–3 to gather/draft the description, then skip to Step 4c to update the existing ticket. No ticket is created.

## Step 1 — Parse arguments

From `$ARGUMENTS` extract:

- **Title** — the tech debt description (required). Ask if missing.
- **Epic** — `epic: DEV-XXXX` (optional). Default: `DEV-1476`.

## Step 2 — Gather information

Generate a plan to implement the fix and ask the user only about information you cannot infer. Batch all questions into one message.
For each field, first try to infer it from available context (conversation history, current branch, open Jira ticket, selected code, diff, or codebase). Use your best judgment — do NOT ask if you can make a reasonable inference.

Fields to fill:

1. **SO THAT** — what's the business/technical value?
2. **Scenario** — who does what, why, and when? (avoid the "how")
   - Estimated days: 0.25, 0.5, 0.75, 1, 2, 3, 4, or 5
3. **Tests** — what frontend/backend scenarios should be tested?
4. **Context/Background** — any relevant background?
5. **Approach** — implementation plan for each scenario
6. **Review instructions** — step-by-step reviewer instructions (with localhost URLs if applicable)?
7. **Story Points** — sum of all scenario estimated days (derived automatically; do not ask)

## Step 3 — Draft the description as ADF

Build the description as an ADF JSON document (Atlassian Document Format). Do NOT use markdown. See [ADF essentials](../jira-genie/reference/atlassian-mcp.md#adf-essentials-description-payloads) for node shapes.

### Template structure

```
doc.content = [
  paragraph([bold("SO THAT"), text(" {value statement}")]),
  rule,
  heading(2, "Scenarios"),
  heading(3, "[{days} day(s)] Scenario {N} - {Behavior Description}"),
  bulletList([
    listItem([paragraph([text("Given ...")])]),
    listItem([paragraph([text("When ...")])]),
    listItem([paragraph([text("Then ...")])])
  ]),
  // repeat heading(3) + bulletList for each scenario
  rule,
  heading(2, [link("Tests & Data Validation Queries", "https://citylitics.atlassian.net/wiki/spaces/DEV/pages/2070708231/Achieve+Product-Driven+Jira+Ticket+Structure#2.-Tests-&-Data-Validation-Queries")]),
  bulletList([
    listItem([paragraph([text("Frontend")]), bulletList([listItem([paragraph([text("{scenario}")])])])]),
    listItem([paragraph([text("Backend")]),  bulletList([listItem([paragraph([text("{scenario}")])])])])
  ]),
  rule,
  heading(2, "Context/Background"),
  paragraph([text("{context and background}")]),
  rule,
  heading(2, "Approach"),
  heading(3, "Scenario {N} {Behavior description}"),
  paragraph([text("{approach description}")]),
  rule,
  heading(2, "Review instructions"),
  // bullet steps
]
```

Build the ADF doc object in memory — no file needed.

## Step 4 — Create or update the ticket

See [reference/atlassian-mcp.md](../jira-genie/reference/atlassian-mcp.md) for Jira I/O tool basics.

**(Create mode only)**

**4a.** Create the ticket without a description (so Jira automation can inject its template first), including Story Points:

```
createJiraIssue(
  cloudId: "citylitics.atlassian.net",
  projectKey: "DEV",
  issueTypeName: "Story",
  summary: "[Tech debt] " + TITLE,
  parent: EPIC_ID,
  additional_fields: { labels: ["tech-debt"], customfield_10023: STORY_POINTS }
)
```

Capture the returned ticket ID (e.g. `DEV-XXXX`).

**4b.** Wait 5 seconds:

```bash
sleep 5
```

**(Both modes)**

**4c.** Update the ticket description with the ADF doc:

```
editJiraIssue(
  cloudId: "citylitics.atlassian.net",
  issueIdOrKey: TICKET_ID,
  fields: { description: ADF_DOC },
  contentFormat: "adf"
)
```

Output the ticket URL to the user.
