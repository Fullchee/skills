---
applyTo: ".skill-only/**"
paths: ".skill-only/**"
---

# Jira Epic Standards

## Letter-Type Tag Legend

```
T# F# B# P# D# S#
```
Sequence Tags (each explained in ## Epic Template Example) on the Gherkin line that most specifically describes the work delivered by that ticket.
- Ask: which exact `Given` / `When` / `Then` line best represents this ticket’s contribution?
- A scenario may include multiple sequence tags on different lines when multiple tickets together implement the full scenario.
- Stacked Tag: Put multiple tags on the same line when that single step requires multiple implementation dimensions.
Numbered tags (for example, `[B1]`) represent independent backend tickets.
Unnumbered tags bundle into the numbered primary tag on that line.
Example: `[F1][B]` means mainly frontend work, but also some backend work in support

## Epic Template Example

```markdown
**SO THAT** {extracted from PRD — the business outcome this epic delivers}

---

T# – mock-data/test-data/data tickets
F# – frontend tickets
B# – backend tickets
P# – patches when a behavior wasn't honored or found broken
D# – documentations created _(also cite documents surfaced during this project — e.g. if a PRD URL was provided, it's a "document candidate", and can be listed here)_
  - PRD: {confluence URL}
  - {Figma, design docs}
S# – research / no outcome / pivot

---

h2. Background

----

{Context from PRD: problem statement, current state, why this matters}

---

h2. Data Querying

_Add High-level schema during design phase_
_Add Basic SQL statements showing where/how new tables/data an be used_

see [Example|https://citylitics.atlassian.net/browse/DEV-3787]

---

h2.  Scenarios

_(Ordered by implementation priority and logical sequencing)_

### Scenario 1: {expected outcome most describe the work of the ticket}

**Given** {precondition}
**When** {action/trigger}
**Then** {expected outcome} **[F1]**

### Scenario 2: {two independent tickets worth of work required and different tag domains}

**Given** {precondition} **[B2]**
**When** {action/trigger}
**Then** {expected outcome} **[F3]**

### Scenario 3: {stacked tag, work is mainly frontend but also some backend}

**Given** {precondition}
**When** {action/trigger}
**Then** {expected outcome} **[F4][B]**

h2. References
{Useful links that did not belong to #D section above}

-  {External articles, links to Slack threads, etc.}
```

## Declarative Style Rules

See `jira-scenario-writing.instructions.md`.

## Compliance Checks

When auditing an epic, verify:
1. **SO THAT** statement present
2. Tag legend section present (T# F# B# P# D# S#)
3. `h2. Background` section present
4. `h2. Data Querying` section present
5. `h2. Scenarios` section present with ≥1 Gherkin scenario
6. Each Gherkin scenario has Given / When / Then lines
7. Each sequence tag (e.g. `[B1]`) appears on exactly one scenario line (no duplicates per number)
8. Scenarios are declarative per `jira-scenario-writing.instructions.md`

## Source Weighting Rule

PRD → Epic → Tickets (downstream = more current).
Flag divergences as "upstream may be stale" — not "downstream is wrong."
Note the staleness direction before flagging.

### Drift Severity

- **Major** — new scenarios or features in PRD → flag + suggest amendment
- **Minor** — rewording, added context, clarifications → flag only, no amendment
