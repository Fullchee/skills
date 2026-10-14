# Before/after runs

Extra rules when the user asks for a comparison with the base branch. Pass `--before-after` to `delta.ts`, `publish.sh`, and `record.ts`.

## Spec

- **Backend changes get their own scenes.** When the diff touches backend code (models, serializers, views, admin, tasks), add a scene that shows the change where a person would see it:
  - the Django Admin page for the affected row: `loginAs(page, "staff")`, then ``page.goto(`${API_BASE}/admin/<app>/<model>/<id>/change/`)``, and shoot the form. `call` is the admin URL;
  - or the API response, via `apiShot` as staff.
  
  `highlight` the changed field or key on each side, and set the scene's `api`. Seed the data in `beforeEach` so both phases look at the same row.
- **Evidence scenes read the DB with raw SQL.** The local DB keeps the PR's migrations applied in both phases, so its new tables and columns exist on the before side, but its models don't import there. Query them with `connection.cursor()` and count only rows the test made (filter on an id or timestamp taken in `beforeEach`).
- **`beforeEach` and `afterEach` run in both phases.** Seed and restore with models and queries that exist on the base branch; a PR-added import fails the whole before side.
- **A new route is a 404 on the before side.** `apiShot` shoots Django's 404 summary there and saves only the page title, so assert `404` when `PHASE === "before"`.
- **Response diffs come with `apiShot`.** The write-up shows each `apiShot` scene's before/after response as a text diff under its image. For a UI scene whose point is a response, also call `saveResponse(scene, await responseTo(...))`. Put timestamps and newly created ids in the scene's `mask`.
- **Shoot an element** (the card or panel that changes), not the page.
- **Branch on `PHASE`:** assert the old behaviour when `PHASE === "before"` (proof the comparison is real) and the new one otherwise. Unchanged scenarios assert the same thing in both.
- **Annotate every scene** with `highlight(locator, { color, note })` before shooting, on both sides:
  - red `#d32f2f` "hidden after" or "changed" on the before side, for what the PR removes or changes;
  - green `#2e7d32` on the after side, for what's new or kept;
  - orange `#ed6c02` for "unchanged" callouts.
  
  Put badges in a wide element (a value cell, not a narrow label cell) so they don't clip.
- When a scene needs data the snapshot lacks, mutate a row with `.update()` (no signals) in the test, and restore its saved values in `afterEach`.

## Run

Once the plain run passes, run `tests/pr/before-after.sh $TICKET` from `app/frontend/app`, in the background: it takes two full runs.

- It reverts every file the PR changed under `app/` to the merge base and runs with `PR_PHASE=before`. Then it restores them, runs with `PR_PHASE=after`, and composes `$SPEC_DIR/side-by-side/<key>.png` and `index.html`.
- A trap restores the files even on failure. Confirm `git status` is clean afterwards.
- Reports land in `app/frontend/app/test-results/$TICKET-report-{before,after}/`.

## Look and Report

- At Look, read the `side-by-side/*.png` files instead of `shots/plain/`, and evidence scenes' `shots/{before,after}/<key>.json`.
- In the Report, point to `pnpm exec playwright show-report test-results/$TICKET-report-after` and the `side-by-side/` path.
