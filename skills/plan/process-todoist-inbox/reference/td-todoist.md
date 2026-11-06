# `td` (Todoist CLI) capabilities for the day-planning skill

Research for [journal#32](https://github.com/Fullchee/journal/issues/32). Probed against the live account on 2026-07-12 (`td` v1.75.3, authenticated as <fullchee@gmail.com>).

**Verdict: no capability gaps.** Everything the skill needs — scoped reads, duration write, scheduled-time write, reschedule-forward — is a first-class `td` command. No design change forced.

## 1. Read tasks: overdue + today + tomorrow

One call covers all three scopes via a raw Todoist filter query:

```bash
td task list --filter "overdue | today | tomorrow" --json --full
```

- Confirmed: returned all 21 matching tasks in one shot, dues spanning `2026-07-12` (today) and `2026-07-13` (tomorrow) plus overdue.
- Alternative single-scope flags: `--due today`, `--due overdue`, `--due YYYY-MM-DD`. `--due` only accepts `today`, `overdue`, or an explicit `YYYY-MM-DD` — **there is no `--due tomorrow`**, so the combined `--filter` query (or an explicit computed date) is the way to get tomorrow.
- Add `--limit <n>` / `--all` if the list can exceed the default 300.

### Output shape

Envelope: `{ "results": [ ...tasks ], "nextCursor": <string|null> }`. Paginate on `nextCursor` (or just pass `--all`).

Each task (with `--full`) carries the fields the skill needs:

```json
{
  "id": "6gxPfhwQCvg7JFjM",
  "content": "Install kitchen cabinet door hinge plates at 120 Parl",
  "projectId": "6HHRgQQPQ2V3Wv5M",
  "priority": 1, // API scale: 1=p4 (lowest) .. 4=p1 (highest)
  "labels": [],
  "deadline": null,
  "duration": null, // null when unset (see §2 for set shape)
  "due": {
    "isRecurring": false,
    "string": "12 juil.", // human string, locale-tagged (this account: fr)
    "date": "2026-07-12", // YYYY-MM-DD when date-only
    "timezone": null, // non-null once a time-of-day is set
    "lang": "fr"
  }
}
```

- **Identifier for scripting**: `id` (opaque string like `6gxPfhwQCvg7JFjM`). Use it as `id:<id>` or bare in all mutating commands. `url` is also present.
- **Date-only vs timed**: date-only tasks have `due.date = "YYYY-MM-DD"` and `due.timezone = null`. Once a time is set (§3), `due` carries the time and `timezone` populates. (No timed tasks in the live sample to snapshot; inferred from the schema + the reschedule input path.)

## 2. Set a duration

```bash
td task update <id> --duration 45m       # accepts 30m, 1h, 2h15m
```

- Confirmed via `--dry-run`: `Duration: 45m`.
- `--duration` lives on `task update`, **not** on `reschedule`.
- Read-back shape when set (per Todoist API v1, **not** empirically confirmed — no durations set on the live account): `duration: { "amount": <n>, "unit": "minute" | "day" }`. Verify the exact shape the first time the skill sets one.

## 3. Set a scheduled time (not just a date)

```bash
td task reschedule <id> 2026-07-13T14:30:00
```

- Confirmed via `--dry-run`: accepts a full ISO datetime and reschedules to it. This is the deterministic way to set a time-of-day — prefer it over `task update --due "today at 2pm"`, which is sent verbatim as a locale-parsed `due_string`.
- `reschedule` preserves recurrence.

## 4. Reschedule (push due date forward)

```bash
td task reschedule <id> 2026-07-15       # date-only
```

- Confirmed via `--dry-run`: `Date: 2026-07-15`.
- Same command as §3, date-only form.

## Notes for the skill build

- **Two writes to fully schedule a task**: time via `reschedule <id> <ISO>`, duration via `update <id> --duration <t>`. No single command sets both.
- Use `--dry-run` for the confirm-before-write flow the map requires (postpone = suggest-only, user confirms each write).
- **Locale**: this account renders `due.string` in French. Rely on `due.date` (ISO), never on `due.string`, for logic.

## Subtasks (parent/child)

Research for [journal#38](https://github.com/Fullchee/journal/issues/38). Probed against the live account on 2026-07-20 (`td` v1.75.3).

**Verdict: yes, native subtasks are fully supported.** No fallback to sibling-task naming/label conventions is needed.

### 1. Setting a parent

- `td task add [content] --parent <ref>` sets the parent at creation time. Confirmed via `td task add --help`.
- `td task move [ref] --parent <ref>` (re)parents an existing task; `--no-parent` removes the parent, moving the task back to the project root. Confirmed via `td task move --help`.
- **`td task update` has no `--parent` flag** — reparenting an existing task goes through `task move`, not `task update`. Confirmed via `td task update --help` (flag absent).

Live test, `td task add "TD-RESEARCH-CHILD-TEST" --parent id:6h77WXm48fxqfWM7 --json`:

```json
{
  "id": "6h77Wc68QMmJqqpf",
  "content": "TD-RESEARCH-CHILD-TEST",
  "parentId": "6h77WXm48fxqfWM7",
  ...
}
```

Confirmed the child's `parentId` matched the parent's `id`. Task created, verified, then deleted (`td task delete id:... --yes`) — no persistent test data left in the account.

### 2. `parentId` in list/read output

- `td task list --json --full` includes a `parentId` field on every task: `null` for top-level tasks, the parent task's `id` string when nested. Confirmed via a live `--full` read (see `have beneficiaries...` example task in §1 of this doc, which shows `"parentId": null`).
- `td task list --parent <ref>` filters to direct children of a given parent. Confirmed via `td task list --help` and a live call (`td task list --parent id:6h77WXm48fxqfWM7 --json --full` returned exactly the one child task with `"parentId": "6h77WXm48fxqfWM7"`).
- No separate `td task` subcommand exposes ancestry beyond one level (e.g. no `--ancestors` walk) — a full path has to be reconstructed client-side by following `parentId` up.

### 3. Nesting depth / count limits (free tier)

- Live test: created parent → child → grandchild (3 levels: `TD-RESEARCH-PARENT-TEST` → `TD-RESEARCH-CHILD-TEST` → `TD-RESEARCH-GRANDCHILD-TEST`), each via `td task add --parent id:<parent>`. All three writes succeeded with no error and no depth-limit rejection from the API.
- Todoist's official usage-limits help page ([todoist.com/help/articles/usage-limits-in-todoist-e5rcSY](https://www.todoist.com/help/articles/usage-limits-in-todoist-e5rcSY)) documents **no nesting-depth limit** for subtasks, free or paid. The only relevant cap is the general **300 active tasks per project** limit, which the page states explicitly includes sub-tasks — nesting doesn't grant extra headroom, it's still 300 total active tasks (incl. sub-tasks and recurring tasks) per project.
- No count limit specific to "children of one task" is documented; the 300-per-project ceiling is the binding constraint.

### Conclusion for #38

The task-breakdown feature can create real Todoist subtasks:

- Create nested: `td task add "<subtask content>" --parent id:<parentTaskId>`.
- Reparent existing: `td task move id:<taskId> --parent id:<parentTaskId>` / `--no-parent` to detach.
- Read parent linkage: `parentId` field in `--json`/`--full` task output; `null` = top-level.
- Filter children: `td task list --parent id:<parentTaskId>`.
- No practical depth limit; only the pre-existing 300-active-tasks-per-project ceiling applies (subtasks count toward it, same as any task).

## Sections vs. labels for grouping tasks (time-block groups)

Research for the `plan-day` time-blocking update (2026-09-05). A section belongs to exactly one project (`sectionId` + `projectId` both present on a task, confirmed via `td task list --project "People and Places" --json`).

**Moving a task into a section silently reassigns its project.** Confirmed via `--dry-run`: moving a "People and Places"-project task into a "Shopping"-project section (`td task move id:<taskId> --section id:<shoppingSectionId> --dry-run`) succeeds with no warning about the cross-project move. Todoist's data model ties a section to one project, so the task's `projectId` changes along with `sectionId`.

- **Safe for a single-project group** (e.g. this skill's Job pool, which is always `projectId == "6h9ggGQqPMhPGGJJ"`): `td section create --name "<label>" --project <ref> --dry-run` then `td task move <id> --section <ref> --dry-run`, both dry-runnable.
- **Not safe for a group spanning multiple projects** (e.g. Personal-pool survivors, which routinely span Inbox/Shopping/Career/etc.): forcing them into one section would silently move each task out of its home project. Use `td task update <id> --labels <a,b,...>` instead — labels aren't project-scoped, so grouping doesn't disturb project placement.
- **`--labels` replaces, not appends.** `td task update --help`: "New labels (replaces existing)". A grouping label must be added by reading the task's current `labels` array first and writing back the union, not just the new label — otherwise existing labels are silently dropped. `--dry-run` is supported on `task update`, so this is previewable.
