# `td` CLI capabilities for the day-planning skill

Ticket #32 research. Probed against `td` v1.75.3 (official Doist Todoist CLI) using `--help` and read-only `--dry-run`. No real tasks were created, modified, completed, or deleted.

All write syntax below was confirmed via `--dry-run` only.

## TL;DR

`td` covers everything the skill needs: filter by overdue / today / tomorrow, read + set duration, set a scheduled time-of-day, and reschedule forward. Two real constraints: you **cannot clear a duration** via the CLI, and `td task reschedule` accepts **only strict ISO dates** (no natural language) — so the skill must compute dates itself.

---

## 1. Listing tasks by due window

Use `td task list` with `--json` (or `--ndjson`) for scripting.

| Need                     | Command                                              |
| ------------------------ | ---------------------------------------------------- |
| Overdue                  | `td task list --due overdue --json`                  |
| Due today                | `td task list --due today --json`                    |
| Due tomorrow             | `td task list --due tomorrow --json`                 |
| Today + overdue combined | `td today --json` (built-in daily view)              |
| Arbitrary window         | `td task list --filter "<raw Todoist query>" --json` |

Notes:

- `td task list --due <x>` help documents only `today`, `overdue`, and `YYYY-MM-DD`. **`tomorrow` is accepted and works empirically but is undocumented** — the stable fallback is `--filter "tomorrow"` (raw Todoist filter query), which returns the same result.
- `td today` already merges "due today" + "overdue" in one call — good for the morning planning pass.
- Add `--all` to bypass the 300-item default limit; paginate with `--cursor <nextCursor>`.

## 2. Reading a duration / scheduled time already on a task

Request full fields: `td task list ... --full --json` (or `td task view <ref> --full --json`). Each task object carries:

```jsonc
{
  "id": "6h3RPpjHv8H8M927", // short alphanumeric ID (use as id:6h3... ref)
  "content": "Buy pleco add ons",
  "url": "https://app.todoist.com/app/task/...-6h3RPpjHv8H8M927",
  "duration": { "amount": 30, "unit": "minute" }, // or null
  "due": {
    "isRecurring": false,
    "string": "18 juil. 17:00", // human string in account locale
    "date": "2026-07-18T17:00:00", // <-- see below
    "timezone": null, // non-null = fixed-timezone (not floating)
    "lang": "fr",
  },
}
```

- **Duration**: `duration` is `null` or `{ "amount": <n>, "unit": "minute" }`. Read `amount` for minutes.
- **Scheduled time detection**: `due.date` is `YYYY-MM-DD` when it's a date only, and `YYYY-MM-DDTHH:MM:SS` when a **time-of-day is set**. Presence of the `T...time` component is how you know a task is scheduled to a clock time vs. an all-day due date.

## 3. Setting a duration

```bash
td task update <ref> --duration 45m     # also: 30m, 1h, 2h15m
td task add "..." --duration 1h         # at creation time
```

Formats accepted: `30m`, `1h`, `2h15m`. Confirmed via dry-run.

## 4. Setting a scheduled time-of-day

Two routes:

- **Deterministic (recommended):** `td task reschedule <ref> "YYYY-MM-DDTHH:MM:SS"`
  e.g. `td task reschedule id:6h3... "2026-07-15T14:00:00"` → sets date **and** clock time exactly. Preserves recurrence.
- **Natural language:** `td task update <ref> --due "today at 3pm"` — the string is sent **verbatim** to the server as `due_string`; the server parses it. Works, but see the locale caveat in Gaps.

`reschedule` does **not** accept natural language — `"tomorrow at 2pm"` returns `INVALID_DATE`. It requires `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SS`.

## 5. Rescheduling a due date forward

```bash
td task reschedule <ref> "2026-07-20"              # date only
td task reschedule <ref> "2026-07-20T09:00:00"     # date + time
```

- Preserves recurrence (per command help).
- Alternative: `td task update <ref> --due "tomorrow"` (natural language, verbatim to server).
- **Recommendation:** compute the target date in the skill and pass ISO to `reschedule` for deterministic behavior.

## 6. Identifiers & output formats (for scripting)

- `--json`: `{ "results": [ ...task objects... ], "nextCursor": "..."|null }`.
- `--ndjson`: one task JSON object per line (best for streaming/`jq`).
- `--full`: include ALL fields (needed to reliably get `duration` / full `due`).

---

## Gaps / constraints (design-affecting)

1. **No way to CLEAR a duration via CLI.** `task update` has `--no-due`, `--no-deadline`, `--no-labels`, but **no `--no-duration`**. Once set, a duration can only be changed, not removed, from `td`. If the skill needs to remove a duration, that's a hard gap.
2. **`td task reschedule` is ISO-only** — no natural language (`"tomorrow"`, `"next monday"` → `INVALID_DATE`). The skill must compute concrete `YYYY-MM-DD[THH:MM:SS]` dates itself.
3. **Natural-language `--due` is locale-sensitive and non-deterministic.** `--due` is passed verbatim to the server's `due_string` parser, which runs in the **account's locale** (this account is French — `lang: "fr"`, strings like `"18 juil. 17:00"`). English NL like `"today at 3pm"` may not parse reliably. Prefer ISO via `reschedule` for anything date/time-critical.
4. **`--due tomorrow` filter is undocumented.** Works today but only `today`/`overdue`/`YYYY-MM-DD` are documented; use `--filter "tomorrow"` for stability.
5. **Duration unit is effectively minutes.** Stored as `{ amount, unit: "minute" }`; the CLI accepts `30m`/`1h`/`2h15m` and normalizes.
6. **Time/duration require a due date.** A scheduled clock time can't exist without a date; set the date (via `reschedule`) first/together.
