---
name: journal
description: Write to the owner's live journal (Growth track) from any folder. Use when the owner wants to add, edit or delete a Habit, Goal, Check-in, Reflection, Clinical record, Connection, the Treatment plan or a sleep row.
---

# Journal

Every write goes to **production**: the phone app shows it at once. Call the API with `~/.agents/skills/journal/scripts/journal-api.sh METHOD PATH [JSON | @file]`. The script logs in through Cloudflare Access as the owner; when the session has expired it opens the browser, so tell the owner to enter the email PIN.

## Vocabulary

Use the words in `/Users/fullchee/personal-projects/journal/CONTEXT.md`. Read it before drafting a Habit or Goal: it defines kind, stage, target, record and why each Habit names a felt **why**.

## Steps

1. **Draft.** Turn the conversation into the fields below. Ask only for what you can't infer; take the defaults for the rest.
2. **Read before you change.** For an edit or delete, GET the current row first.
3. **Gate.**
   - **Create**: write straight away.
   - **Edit or delete**: show a before/after (or the row being deleted) and wait for the owner's OK.
4. **Write**, then report the result in one line: what changed and its id. The step is done when the API returns 2xx; on 4xx, read the handler named below for the rule that failed, fix the payload, and retry.

Checking off a Habit for a day stays in the app; leave the `check` change to it.

## Endpoints

The handlers in `/Users/fullchee/personal-projects/journal/functions/api/` are the source of truth for validation.

| What | Read | Write |
|---|---|---|
| Habits | `GET /api/habits?view=tracker` (all Habits plus Goals) | `POST /api/habits` with `{"type": "habit", ...}`; add `"id"` to edit. Delete: `{"type": "delete-habit", "id"}` |
| Goals | `GET /api/notes/goals[/<id>]` | `POST` `{title, why, state}`; `PATCH /<id>` same fields; `PUT /<id>` `{body}`; `DELETE /<id>` |
| Reflections | `GET /api/notes/reflections[/<id>]` | `POST` `{periodKind: week\|month\|quarter\|year, period: "2026-W45", body}`; `PUT /<id>` `{body}`; `DELETE /<id>` |
| Clinical records | `GET /api/notes/clinical-records[/<id>]` | `POST` `{title, body}`; `PUT /<id>` `{body}`; `DELETE /<id>` |
| Check-ins | `GET /api/check-ins` | `POST` `{score: 1-8, note}`; `PATCH` `{id, note, place, doing, thought, anxious: 0-5, low: 0-5, score, checkedInAt}`; `DELETE` `{id}` |
| Connections | `GET /api/connections[/<id>]`; `GET /api/connections?q=<text>` searches names, notes, follow-ups, meetups and date labels, returning `{found: [{id, name, match}]}` | `POST` `{name}`; `PATCH /<id>` any of `{name, circle: ""\|close\|friend\|family, cadenceDays: null\|7\|14\|30\|90, followUps, growCloser: bool, meetups: [{label, days: [0-6], time?: "HH:MM"}], dates: [{label, date: YYYY-MM-DD, yearly}], contacted: true, planChecked: true, appendNote: "- **Nov 6:** one line"}` (`meetups` and `dates` replace all; 0 = Sunday; `appendNote` adds one line after the notes); `PUT /<id>` `{body}` (notes); `DELETE /<id>` |
| Treatment plan | `GET /api/treatment-plan` | `PUT` `{body}` (Markdown, whole plan) |
| Sleep | `GET /api/sleep` | `POST` `{rows: [{date, sleep_start, sleep_end, duration_min, sleep_score}]}` |

## Habit payload

An edit sends `id` plus only the fields to change; the API keeps the rest. When you set `stackedAfter`, also send `cueType: "stacked"` (or `""` when clearing it).

Fields and defaults come from `blankHabit` in `/Users/fullchee/personal-projects/journal/src/lib/habits-view.ts`. The ones the owner usually means:

- `name`, `description` (Markdown), `why`, `usualWhen`, `usualWhere`
- `kind`: `good` or `bad`. `stage`: `seed`, `sprout`, `plant`, `tree`. `priority`: `high`, `normal`, `low`. `active`: false puts it in the Backlog.
- `target`: `{type: "daily" | "weekly" | "days" | "none", count: 1-7, days: [0-6]}`. `none` makes a Reference Habit.
- `record`: `check` or `count`. `goals`: Goal ids. `alarm`: `null` or `{time: "HH:MM", kind: "alarm" | "persistent"}`.

## Long bodies

For a Markdown body, write the JSON to a file in the scratchpad and pass `@path`; shell quoting mangles long text.
