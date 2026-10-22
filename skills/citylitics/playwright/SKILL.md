---
name: playwright
description: Generate and run Playwright specs that exercise the current PR's Jira scenarios against the local app, capturing screenshots and a trace (optionally annotated before/after side-by-sides against the base branch) so the change can be seen, or a before/after table of DB or API evidence when nothing in the browser changes. Never records video. Use when asked to demo, visually check, e2e-test, or screenshot before/after for a PR or ticket.
user-invocable: true
disable-model-invocation: true
argument-hint: "[TICKET-ID or this branch's PR number (default: from branch name)]"
metadata:
  scope: repo
---

# PR Playwright

Turn the branch's Jira ticket plus its PR diff into throwaway Playwright specs, run them against the local stack, and report each scenario. The output is screenshots and a trace. It is never video, even when asked: offer those instead and point to [ADR 0001](../../../docs/adr/0001-playwright-skill-never-records-video.md). Paths are relative to the repo root. Nothing gets committed. Publish then posts to Jira and the PR without asking first.

This skill reads tickets with the `jira` skill's `jira.sh`, so install `jira` too.

`$SKILL_DIR` means this skill's base directory. Every script's header comment gives its usage. The scripts are grouped by when they run:

- `harness/` is copied into `app/frontend/app/tests/pr/` by `setup.sh` and runs from there.
- `rerun/` holds `delta.ts` and `record.ts`, which let a second run redo only what changed.
- `publish/publish.sh` does all of Publish.
- `examples/` holds `api.spec.ts` and `ui.spec.ts`.

Two branches load extra reference:

- **Before/after:** the user asks for "before and after", "side by side", or "compared to main", or every in-scope scenario is an evidence scene (step 3). Read [reference/before-after.md](reference/before-after.md) before step 5.
- **UI:** the diff touches `app/frontend/app/src`. Read [reference/ui.md](reference/ui.md) before step 4.

## Steps

1. **Preflight.** From the repo root, run `$SKILL_DIR/harness/setup.sh [TICKET] [PR]`. Pass the user's ticket key or PR number, or nothing to take the ticket from the branch name.
   - If it exits non-zero, relay its output to the user and stop. The run stays on the branch the user has checked out: a PR number for another branch is theirs to check out.
   - On success it prints `TICKET`, `BASE`, `SPEC_DIR`, `PR` (number or `none`), `HEAD_PUSHED`, and `TICKET_RANGE` with its `--stat`. `TICKET_RANGE` runs from the merge base with the PR's base branch, so a stacked PR's parent tickets and merges from the base drop out.
   - Then run `node $SKILL_DIR/rerun/delta.ts $SPEC_DIR --base $BASE [--before-after]`. If it prints `MODE=partial` or `MODE=none`, read [reference/reruns.md](reference/reruns.md) and follow it instead of steps 2–8. `MODE=full` means do every step.

2. **Gather.**
   - Read the ticket: run `$SKILL_DIR/../jira/scripts/jira.sh view $TICKET`. It prints the title and the description in Jira wiki markup.
   - Read the diff: `git diff $TICKET_RANGE`.

3. **Scope every scenario.**
   - Take the ticket's Given/When/Then scenarios. If it has none, derive one per behaviour change in the diff.
   - A scenario is **in scope** when the diff touches code on its path *and* its outcome can be read somewhere. Pick the first that shows it:
     - **screenshot:** the browser shows it: DOM, a network response or header, a Django Admin page, or data the page refetches;
     - **evidence:** only data shows it: rows a save now writes, a count, a column's values, a response no page renders. It becomes an evidence scene (see [Spec rules](#spec-rules)), and the write-up shows it in a before/after table.
   - A scenario is ⏭️ only when its outcome can't be read anywhere locally (e.g. a pure refactor, or a service that isn't running). Give a one-line reason naming what's missing.
   - Done when every scenario is a screenshot, evidence, or ⏭️.

4. **Map each in-scope flow, then write `$SPEC_DIR/scope.json`.**
   - Use CodeGraph (`codegraph explore`) first. Delegate to an Explore agent when there are more than about 3 flows.
   - For each flow, find:
     - the route, the clickable elements (test id, role and name, or text), and any modal steps;
     - the endpoint, plus the page and control that call it (the scene's `api.from`);
     - every PR-changed file on its path (the scene's `paths`);
     - the changed lines that cause what its screenshot shows (the scene's `lines`).
   - Pick the role per scenario. `user` is the default for anything a customer does: staff get 401 on feedback, and like, bullseye, and Add to List are disabled for them.
   - Search the repo, and sibling repos such as the Airflow DAGs, for **every caller** of the changed surface. Each caller becomes a table row and needs a scene: a caller you skip here ends up with no screenshot. If a caller can't be driven (e.g. a DAG outside this repo), play its role in a scene with the request, response, and DB row.
   - Write the scope. `writeup.ts` renders it into the write-up:

     ```json
     {
       "summary": "One line: what was compared (endpoint or page) and the PR number.",
       "callers": [{ "scene": "<scene key>", "diff": "What this PR changes for this caller, one sentence.", "caller": "bot | React modal | staff user", "call": "`GET /api/...`", "auth": "only when rows differ" }],
       "skipped": [{ "title": "Scenario 1: ...", "reason": "no toast renderer in this diff; only the `X-Radar-Added` header" }]
     }
     ```

   - Done when every caller has a row naming a scene the spec will shoot, and every ⏭️ scenario is in `skipped`.

5. **Write** `$SPEC_DIR/$TICKET.spec.ts` following [Spec rules](#spec-rules). Model it on `$SKILL_DIR/examples/ui.spec.ts` when the diff touches `app/frontend/app/src`, otherwise on `$SKILL_DIR/examples/api.spec.ts`.
   - When the spec already exists from the `repro` skill, build on it. Its `THEN:` assertions are the fixed behaviour. Add the scene's `paths` and `lines`, and for a before/after run, assert the reported bug when `PHASE === "before"`.

6. **Run and iterate** with `app/frontend/app/tests/pr/run.sh $TICKET`. It prints ✅/❌ per test, and the first lines of the error for each failure.
   - Fix selector, timing, and state-reset failures for up to **3 rounds**. Keep each assertion as strict as the scenario's "Then".
   - A failure that survives 3 rounds with a correct selector is a finding, a possible PR bug. Report it as one.
   - To re-run one test: `run.sh $TICKET -g "<title fragment>"`. Extra arguments go to `playwright test`.

7. **Look.** `Read` two or three PNGs from `$SPEC_DIR/shots/plain/`, including the "after" shot for the scenario the PR changes most. Done when each one shows the change itself: not a covering modal, a login wall, an error page, or a clipped badge. For evidence scenes, read their `.json` instead: done when the before and after data differ the way the scene's captions say.

8. **Publish.** Run `$SKILL_DIR/publish/publish.sh $TICKET [--before-after]` straight after Look. Skip it when every scenario is ⏭️ or `PR=none`, and run `node $SKILL_DIR/rerun/record.ts $SPEC_DIR --base $BASE` instead.
   - It attaches the images and the spec zip to Jira, posts one comment, writes the PR's `## Playwright demo` section, posts the PR line comments, and records the run. It prints `JIRA=`, `ATTACHED=`, `PR=`, and `LINE_COMMENTS=`.
   - It never deletes or edits anything on the ticket. Each run adds new attachments and one comment.
   - After it has run once, never run it again in the same run: that would post a second Jira comment. Rerun only the step that failed:
     - `JIRA=failed` with no comment posted (an upload error, or a write-up over Jira's 32,767-character limit) is the one case to run it again, as `publish.sh $TICKET --jira-only`. It reuses the attachments already on the ticket and leaves the PR alone. For an over-long write-up, first shrink the scenes' saved responses in `shots/*/*.json`.
     - A `pr-comments.ts` 422 naming a line that "could not be resolved" means the line is outside the diff's hunks. Move that `lines` entry to a changed line in the same hunk, or drop it, then run `node $SKILL_DIR/publish/pr-comments.ts $SPEC_DIR`.
     - When `LINE_COMMENTS` says local HEAD isn't the PR's head, report that the line numbers would be wrong.
     - A warning about `private-user-images` links means GitHub is failing. Tell the user the image links are still unwrapped.

9. **Report** in chat, once, after Publish:
   - one line per scenario: ✅ passed, ❌ failed (with the assertion error), or ⏭️ (with the reason);
   - how to look: `app/frontend/app/tests/pr/run.sh $TICKET --ui`, or `cd app/frontend/app && pnpm exec playwright show-report`;
   - any data facts that make a scenario impossible or role-limited (e.g. a NOT NULL column);
   - what Publish did, from its four lines. If a destination failed or Publish was skipped, say which and why;
   - an offer to promote any spec into `app/frontend/app/tests/`. Promotion is the user's call. Leave everything uncommitted.

## Spec rules

- **One `test()` per scenario**, titled with the scenario's name (e.g. `Scenario 2: ...`), holding the assertion for its "Then". When one scenario lists several triggers (for example, Like or Sync), build one test per trigger from a data table.
- **File header:** one comment naming the ticket, the branch, and what this layer makes observable. Then, at the top level of the file:

  ```ts
  test.use({ trace: "on" });
  test.describe.configure({ mode: "default" }); // sequential: tests share local DB rows
  ```

- **Every test records a scene.** Keep one scene object per test in a `SCENES` constant at the top of the spec. Call `shoot(page, locator, scene)` once per test, `apiShot` for an API response, or `evidence(scene, source, data)` for an evidence scene. A scene is `{ key, title, steps, api?, paths, lines?, mask?, before, after }`:
  - `key`: a numbered file key, e.g. `"2-bulk-sync"`. `title`: the scenario title.
  - `steps`: numbered instructions a person could follow by hand. Cover which user logs in (role and email), the URL (path with query), each click, hover, or field filled (by its visible label), and what to look at. Add a one-line "Data: ..." step when the scene depends on seeded state.
  - `api`: set it whenever the screenshot or assertion is about a request or response. `who` is the role and email whose session made it, and `call` is the method and path with query. `from` is the page and control that fire it in the real app, plus how the test made it if different.
  - `paths`: every PR-changed file on the flow's path, repo-relative. A re-run reshoots the scene when one of them changes.
  - `lines`: one to three `{ path, line, side? }` on the lines that carry the change. Each must sit inside one of the diff's hunks. `line` is numbered in the PR's version of the file; for a deleted line, use `side: "LEFT"` and the base's number. Omit `lines` only when no single changed line explains the scene.
  - `mask`: response keys, at any depth, whose values differ between phases anyway (`created_at`, `modified`, new ids). Their values are saved as `"<masked>"` so the response diff skips them.
  - `before` / `after`: one caption per side saying what to look for.
- **Evidence scenes** have no screenshot. Do the action (a `page.request` call, an admin form save, a `djangoShell` call of the changed code), then pass `evidence` the data it changed, read with `djangoJson`, plus `source`: the query or call that read it (e.g. ``"`SELECT action, model FROM user_data_accessauditlog`"``). Keep the data small: the rows or counts the "Then" is about, with timestamps and ids in `mask`. The captions become the before/after table's cells, so state each side's result ("no audit rows", "3 rows: create, update, delete").
- **Reset in `beforeEach`** through `djangoJson(python)`. Delete every row that would turn the action into a no-op or a toggle-off, and print JSON with the IDs and names the assertions need. Pick data at runtime, from `page.request` or a DB query.
- **Network assertions:** wrap the action in `responseTo`, then assert status, headers, and body.
- **Node type-stripping:** use explicit `.ts` import extensions, `import type` for type-only imports, and no enums, namespaces, or parameter properties. Import the harness `from "../support.ts"`.

## Harness (`support.ts`)

Edit the harness in `$SKILL_DIR/harness/`: `setup.sh` overwrites `tests/pr/` on every run.

| Export | Use |
|---|---|
| `loginAs(page, "staff" \| "user")` | Reuses the role's saved session, or signs in through the UI. Recovers once from a wrong password and once from the login throttle. |
| `USERS` | `staff` is devops@citylitics.com on team 1. `user` is market-sales-demo@citylitics.com on team 995 (not staff). |
| `API_BASE` | Django's URL. `page.request` calls share the login cookies. |
| `djangoShell(code)` / `djangoJson<T>(code)` | Pipe Python into `manage.py shell`. `djangoJson` parses the last stdout line. |
| `apiGet(page, path)` | Returns the JSON response for assertions, and leaves DRF's browsable page open for the shot. |
| `apiShot(page, path, scene)` | `apiGet`, then `shoot` of the browsable page's status, headers, and body (or Django's 404 summary, for a route the base lacks), then `saveResponse`. |
| `saveResponse(scene, response)` | Writes the response's status, notable headers, and body to `shots/<PHASE or plain>/<key>.json`. Publish diffs the before and after files under the scene's image. |
| `evidence(scene, source, data)` | Records a scene with no screenshot: saves `data` to `shots/<PHASE or plain>/<key>.json`, which the write-up diffs before/after, with `source` in its table. |
| `responseTo(page, path, action, method = "POST")` | Starts waiting for the response before running `action`. |
| `checkpoint(page, name)` | Attaches a full-page screenshot to the HTML report. |
| `dismissDialogs(page)` | Presses Escape until no dialog is visible. |
| `shoot(page, locator, scene)` | Element screenshot saved to `shots/<PHASE or plain>/<key>.png`. Records the scene in `shots/scenes.json`. |
| `highlight(locator, { color, note })` | Outlines every match and adds a coloured badge. |
| `PHASE` | `"before"`, `"after"`, or `undefined` (plain run). |

## Gotchas

- **Run Playwright through `run.sh`.** It needs `PW_DISABLE_TS_ESM=1` (without it Playwright hangs; with it Node 24 loads the specs natively, hence the type-stripping rules). It also passes the spec path and this checkout's `-c tests/pr/playwright.config.ts`. The dev server has no API proxy, so raw API calls go to `API_BASE`.
- **Log in with `loginAs`.** `POST /api/rest-auth/login/` returns 500, and UI logins are throttled at 40 an hour per IP.
- **API URLs render as HTML in the browser** (DRF's browsable API), so assert on `apiGet`'s response and never parse the page.
- **Local data is a GCS snapshot.** Hardcoded IDs rot: query for them in `beforeEach`.
- **Snapshot-wide ORM queries take minutes.** Narrow first, e.g. `.order_by("-id").values_list("id", flat=True)[:500]` with team and status filters, then inspect the slice in Python.
- **Customers only see insights with `delivery_status="ready"`** (`InsightQuerySet.visible_to`). Filter on it when picking data for `user`.
- **`Update` insights are hidden from non-staff** while `SHOW_UPDATE_INSIGHT` is off. Use `staff` for them.
- **No update insight is dated this month, and only team 1 sees any.** For a scene about this month's updates, seed in `beforeEach`: a `ThroughInsightTeam` row for the team, a Radar List `ListEntry`, and `display_date` set to today with `.update()`. Then restore all three in `afterEach`.
- **Feature flags are live in the server only.** `local-dev/entrypoint.sh` loads the LaunchDarkly key from `secrets-development.ejson` into Django's own process, so `djangoShell` evaluates every flag as off. Read a flag as the server sees it with `page.request.get(`${API_BASE}/api/feature_flags/`)` after `loginAs`.
- **`Insight.display_date` is NOT NULL.** An empty Date can't happen; skip scenes built on one.
- **REX answers never reach Django from the browser.** The browser calls rex-agent on :5555 (usually down). Treat REX outcomes as unobservable unless rex-agent is up.
