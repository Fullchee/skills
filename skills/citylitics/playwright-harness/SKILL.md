---
name: playwright-harness
description: Shared Playwright harness, spec rules and gotchas for the citylitics local stack. Read by the `playwright` and `repro` skills; not run on its own.
user-invocable: false
metadata:
  scope: repo
---

# Playwright harness

The scripts, examples and rules that the `playwright` and `repro` skills share to write and run throwaway specs against the local stack. `$HARNESS` means this skill's base directory. Every script's header comment gives its usage.

- `harness/` is copied into `app/frontend/app/tests/pr/` by `setup.sh` and runs from there.
- `bundle.sh` packs a ticket's spec and the harness files it needs into a zip that unpacks at `app/frontend/app`.
- `examples/` holds `api.spec.ts` and `ui.spec.ts`.
- `reference/ui.md`: read it when a flow goes through `app/frontend/app/src`.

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
- **Annotate every screenshot**, in plain runs too: call `highlight(locator, { color, note })` on the element that shows the change just before `shoot`. Use green `#2e7d32` for what the PR adds or fixes, red `#d32f2f` for what it removes, orange `#ed6c02` for "unchanged". Put the badge on a wide element (a value cell, not a narrow label) so it doesn't clip. A shot with no badge is unfinished.
- **Evidence scenes** have no screenshot. Do the action (a `page.request` call, an admin form save, a `djangoShell` call of the changed code), then pass `evidence` the data it changed, read with `djangoJson`, plus `source`: the query or call that read it (e.g. ``"`SELECT action, model FROM user_data_accessauditlog`"``). Keep the data small: the rows or counts the "Then" is about, with timestamps and ids in `mask`. The captions become the before/after table's cells, so state each side's result ("no audit rows", "3 rows: create, update, delete").
- **Reset in `beforeEach`** through `djangoJson(python)`. Delete every row that would turn the action into a no-op or a toggle-off, and print JSON with the IDs and names the assertions need. Pick data at runtime, from `page.request` or a DB query.
- **Network assertions:** wrap the action in `responseTo`, then assert status, headers, and body.
- **Node type-stripping:** use explicit `.ts` import extensions, `import type` for type-only imports, and no enums, namespaces, or parameter properties. Import the harness `from "../support.ts"`.

## Harness (`support.ts`)

Edit the harness in `$HARNESS/harness/`: `setup.sh` overwrites `tests/pr/` on every run.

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
