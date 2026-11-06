---
name: process-todoist-inbox
description: Clarify the Todoist Inbox down to zero unsectioned items — one disposition per task (project, section, due date, delete, or defer), a single confirm gate, then execute. Use when the user wants to process/triage/clean out their Todoist inbox, or runs /process-todoist-inbox.
---

# process-todoist-inbox

GTD clarify pass over `td inbox`. This decides *where a task lives*, not *when it gets done*.

Consult for exact CLI shapes, don't re-derive: [`td-todoist.md`](reference/td-todoist.md), [`td-cli.md`](reference/td-cli.md).

## Scope

```bash
td inbox --json --full
```

Only tasks with `sectionId: null` — the genuinely uncategorized capture. Tasks already in an Inbox section (`Therapy`, `Finance`, `With due date`) are parked by the user's own convention; skip them unless asked to re-process a section too.

## Dispositions

Read each task's content, then propose exactly one:

- **Move to a project** — `Work`, `People and Places`, `Shopping`, `Career`, `Priority` (`td project list --json` for the live set, don't hardcode). Actionable, clear next step.
- **Finance section** — finance-shaped but not yet a scheduled task (`td task move <id> --section id:69vCPW294mQwmQPM`).
- **Therapy section** — anxiety/therapy/journal-style reflection, not an action (`td task move <id> --section id:6fcrJxMgc9Q4jjJv`).
- **With due date section + due date** — has a real deadline (`td task update <id> --due <date>` or `td task reschedule <id> <date>`, then move to `id:6cFHRHhvJwRpQmM7`).
- **Delete** — done elsewhere, duplicate, or irrelevant (`td task delete <id> --yes`). Never auto-delete; always a suggestion the user confirms.
- **Leave in Inbox** — genuinely undecidable right now. Don't force a disposition just to clear the list.

## Confirm gate

Grouped by proposed disposition, with a one-line reason each:

```
→ Career (2): "..." — job search action; "..." — clear next step
→ Therapy section (5): "..." — anxiety reflection, not actionable
→ delete (1): "..." — already handled per <comment/context>
→ leave (3): "..." — unclear, needs more thought
```

Preview every write first (`td task move <id> --project "Career" --dry-run`, `td task delete <id> --dry-run`). User confirms per group (or edits individual dispositions), then execute for real.

## Edge cases

- No unsectioned tasks: report "inbox already clean", stop.
- Ambiguous task (could be two dispositions): ask, don't guess.
- Already has a due date but sits unsectioned: still moves to `With due date`, no `--due` write needed.
