---
name: playwright
description: Generate and run Playwright specs that exercise the current PR's Jira scenarios against the local app, capturing screenshots and a trace (optionally annotated before/after side-by-sides against the base branch) so the change can be seen. Records video only when the user explicitly asks for a video or recording. Use when asked to demo, visually check, e2e-test, or screenshot before/after for a PR or ticket.
user-invocable: true
disable-model-invocation: true
argument-hint: "[TICKET-ID (default: from branch name)]"
metadata:
  scope: repo
---

# PR Playwright

Turn the branch's Jira ticket plus its PR diff into throwaway Playwright specs, run them against the local stack, and report each scenario. The default output is screenshots (side-by-sides for before/after); video is opt-in, see [Video](#video-opt-in). Paths are relative to the repo root. Nothing gets committed. Publish then posts the media to Jira and the PR and drafts a Slack message to the user, without asking first.

The skill's files are grouped by when they run:

- `harness/`: copied into `app/frontend/app/tests/pr/` by `setup.sh` and run from there.
  - `setup.sh`: preflight, and installs the run-time files into `app/frontend/app/tests/pr/`.
  - `run.sh`: runs a ticket's specs with the flags they always need and prints ✅/❌ per test.
  - `support.ts`: login, Django shell, screenshots, before/after shots, and the scene record (steps, API call).
  - `results.ts`: reads the run's JSON results and recorded scenes; `node results.ts <spec dir>` prints the summary.
  - `reset-local-password.sh`: called by `loginAs`.
  - `before-after.sh`: runs the specs on the base branch, then on the PR's branch (all changes, backend included), then `compose.ts`.
  - `compose.ts`: lays each before/after pair side by side under the scene's steps, API box, and captions.
- `examples/example.spec.ts`: a worked example (DEV-4896).
- `rerun/`: what lets a second run on the same PR do only what changed, run from the repo root: `delta.ts` (what changed since the last run, and which scenes to reshoot) and `record.ts` (saves this run as the baseline in `$SPEC_DIR/last-run.json`).
- `publish/`: the Publish scripts, run from the repo root: `collect.sh` (media + `bundle.sh` zip), `writeup.ts` (scenario sections, plus `templates/run-yourself.md` and `templates/reviewer-prompt.txt` filled in), `pr-body.sh`, `pr-comments.ts`. Each one's header comment gives its usage.

`$SKILL_DIR` below means this skill's base directory, shown as "Base directory for this skill" when it loads.

## Steps

1. **Preflight.** From the repo root, run `$SKILL_DIR/harness/setup.sh [TICKET]`. Pass only a ticket key (or nothing, to take it from the branch name), never the user's request text.
   - If it exits non-zero, relay its bullet list to the user and stop.
   - On success it prints `TICKET`, `BASE`, `STACK`, `CONFIG`, `SPEC_DIR`, and, for Publish, `BRANCH`, `PR` (number or `none`), and `HEAD_PUSHED` (`yes` when local HEAD is the PR's head). It has also copied the harness into `app/frontend/app/tests/pr/` and added `tests/pr/` to `.git/info/exclude`.
   - Note whether the user wants **before/after** comparisons ("before and after", "side by side", "compared to main"). That switches on the extra rules marked *(before/after)* below.
   - Then check for an earlier run: `node $SKILL_DIR/rerun/delta.ts $SPEC_DIR --base $BASE` (add `--before-after` if asked for). It prints `MODE`:
     - `full`, with a `REASON`: no usable earlier run. Do every step as written.
     - `partial` or `none`: an earlier run of this ticket on this checkout exists. Follow [Re-runs](#re-runs) instead of steps 2–8. If it prints `BEFORE_AFTER=yes`, the earlier run was before/after, so this one is too.

2. **Gather.**
   - Read the ticket with `mcp__atlassian__getJiraIssue` (cloudId `c2dee625-26c4-437d-af7b-8c4a9d771a78`, `issueIdOrKey: $TICKET`).
   - Read the diff with `git diff $BASE...HEAD`.

3. **Scope every scenario.**
   - Take the ticket's Given/When/Then scenarios. If it has none, derive one per user-visible behaviour change in the diff.
   - Mark a scenario **in scope** when the diff touches code on its path *and* its outcome is observable from the browser: DOM, a network response or header, or data the page refetches.
   - Everything else gets no test. Record it as ⏭️ with a one-line reason naming what the diff lacks, e.g. "no toast renderer in this diff; only the `X-Radar-Added` header".
   - Done when every scenario carries one of the two labels.

4. **Map each in-scope flow.** Find the route, the clickable elements (test id, role and name, or text), any modal steps, and the endpoint the action hits, plus the page and component that call it (a scene's `api.from`). List every caller of the changed surface now: each one becomes a row of the Publish table, and each row needs its own scene, so a caller you skip here ends up with no screenshot. Also note, per flow, the changed lines in `git diff $BASE...HEAD` that cause what its screenshot shows (the condition that flipped, the serializer field added, the JSX that renders the new badge): they become the scene's `lines`, where Publish anchors its review comments.
   - Use CodeGraph (`codegraph explore`) first.
   - Delegate to an Explore agent when there are more than about 3 flows.
   - Note every PR-changed file on each flow's path, too (the view, serializer, hook, component): it becomes the scene's `paths`, which tells a re-run when to reshoot it.
   - Pick the role per scenario. `user` is the default for anything a customer does: staff get 401 on feedback, and like, bullseye, and Add to List are disabled for them.

5. **Write** `$SPEC_DIR/$TICKET.spec.ts` following [Spec rules](#spec-rules). Model it on `examples/example.spec.ts`.

6. **Run and iterate** with `app/frontend/app/tests/pr/run.sh $TICKET`. It prints ✅/❌ per test with the first error line; the full output is in `tests/pr/$TICKET/run.log`.

   - Fix selector, timing, and state-reset failures for up to **3 rounds**. Keep each assertion as strict as the scenario's "Then".
   - A failure that survives 3 rounds with a correct selector is a finding: a possible PR bug. Report it; don't mask it.
   - Re-run a single test with `run.sh $TICKET -g "<title fragment>"`; extra arguments go to `playwright test`.

   - *(before/after)* Once the plain run passes, run `tests/pr/before-after.sh $TICKET` from `app/frontend/app` (in the background; it takes two full runs). It reverts every file the PR changed under `app/` (frontend and backend) to the merge base, runs with `PR_PHASE=before`, restores them, runs with `PR_PHASE=after`, and composes `$SPEC_DIR/side-by-side/<key>.png` + `index.html`. Reports land in `app/frontend/app/test-results/$TICKET-report-{before,after}/` (outside `tests/`, which tsconfig type-checks). A trap restores the files even on failure; confirm `git status` is clean afterwards.

7. **Look.** `Read` two or three PNGs from `$SPEC_DIR/shots/plain/`, including an "after" checkpoint for the scenario the PR changes most. *(before/after)* Read the `side-by-side/*.png` files instead. Done when each one you open shows the change itself: not a covering modal, a login wall, an error page, or a clipped badge.

8. **Publish.** Run it straight after Look, without asking the user first: publishing is part of every run, and they review the result in Jira, the PR, and the Slack draft. Skip this step only if no scenario passed or failed (all ⏭️), or if `setup.sh` printed `PR=none`. Work in a new temp dir, `$OUT`. Run each script from the repo root unless noted.

   1. **Collect.** `$SKILL_DIR/publish/collect.sh $TICKET $OUT` (add `--video` only if the user asked for video). It copies each scene's image to `$OUT/<TICKET>-<key>.png`: the side-by-side after before/after, otherwise the plain shot. It also writes `<TICKET>-playwright.zip`, the spec plus every harness file it needs, which unpacks into `app/frontend/app/tests/pr/`. `stack.json` and `playwright.config.ts` are left out of the zip because they hold per-checkout ports; the bundled `setup.sh` regenerates them.
   2. **Attach to Jira.** Upload with the Atlassian MCP's `uploadAttachmentToJiraIssue` (call it through `mcp__atlassian__executeWrite`). It works in two phases: call it with `filePath` to get an `uploadCommand`, run that command in the shell to get a `fileId`, then call it again with the `fileId` to attach the file to the issue.
      - **Images:** run phase 1 only. Keep each `fileId` and its collection for step 4, which embeds them inline in the comment. Don't also run phase 2 for them.
      - **Zip:** run both phases. Then read its numeric attachment id from `getJiraIssue` with `fields: ["attachment"]`; `writeup.ts` and the reviewer prompt need it.
      - If the upload fails, say so and skip Jira.
      **Never delete or edit anything on the ticket, even on a re-run:** earlier attachments and comments stay as history, and each run adds new ones.
   3. **Write up.** Run `node $SKILL_DIR/publish/writeup.ts app/frontend/app/tests/pr/$TICKET --attachment-id <zip id>`, adding `--video` if collected. It prints one section per scenario: ✅/❌ heading, the scene's numbered `steps`, the **API:** line, the image as `![<title>](./<TICKET>-<key>.png)`, and the error for ❌. It ends with the run-it-yourself section. Without a Jira zip id, leave the flag out and say the section was skipped. Write `$OUT/section.md` with these parts, in order:
      - a one-line summary of what was compared (the endpoint or page, and the PR number)
      - the **Who calls what, from where** table (below)
      - a ⏭️ heading and reason for each scenario with no test
      - the script's output
      - a link to the Jira comment, added after step 4

      The table has one row per consumer of the changed surface, found by searching the repo (and sibling repos such as the Airflow DAGs when they call the API) for its callers:

      | Screenshot | Diff | Caller | Call | Auth |
      |---|---|---|---|---|

      - *Screenshot*: the scene's `./<TICKET>-<key>.png`, the same reference the write-up uses. Every row has one. Rows may share a scene only when one test truly drives both callers. If a row has no scene, go back to the spec and add one. If the caller can't be driven (e.g. an Airflow DAG outside this repo), play its role in a scene (the request, response and DB row, as for backend changes).
      - *Diff*: one short sentence on what this PR changes for that caller, e.g. "Accepted. The DAGs don't send it yet."
      - *Caller*: who or what makes the call (bot, React modal, staff user).
      - *Call*: the method and path, or the form POST when it isn't the API.
      - *Auth*: token, session, or permission. Include this column only when the rows differ.
   4. **Jira comment.** Post `section.md` with `mcp__atlassian__addOrEditJiraIssueComment`. Swap each `./<file>` image for its phase-1 `fileId` as an inline media node (`contentFormat: html`), and point the zip link at its attachment. Then post the reviewer prompt alone as a second short comment, from `node $SKILL_DIR/publish/writeup.ts <spec dir> --prompt --attachment-id <zip id>`: a heading, one line on where to paste it, and the prompt in a `text` code block. Keep the first comment's id for the PR link: `https://citylitics.atlassian.net/browse/$TICKET?focusedCommentId=<comment id>`.
   5. **PR description.** Add that Jira link to `section.md`, then run `$SKILL_DIR/publish/pr-body.sh $OUT/section.md $OUT app/frontend/app/tests/pr/$TICKET/uploads.json`. It puts the section between `<!-- pr-playwright:start/end -->` markers under `## Playwright demo`, replacing an earlier run's section or appending, and never touches the author's text. It uploads every `./<file>` the section references, except files whose bytes it uploaded before (the `uploads.json` cache), which get their earlier URL. It wraps each image as `[![alt](url)](url)`. (In private repos, GitHub's own image link expires after 5 minutes; this link redirects to a fresh copy.) It prints the PR URL.
      - Exit 3 lists the files GitHub rejected. If the zip is one of them, rerun with the zip link pointing at the Jira attachment. When Jira was skipped too, put the spec in a collapsed `<details>` block as a fenced `ts` code block instead. Say which route was used.
      - A warning about `private-user-images` links means GitHub is failing. Retry later, and tell the user the links are still unwrapped.
   6. **PR line comments.** Run `node $SKILL_DIR/publish/pr-comments.ts app/frontend/app/tests/pr/$TICKET`. For each scene with `lines`, it posts the image from the description (matched by alt text) as review comments on those lines. Before posting, it deletes this skill's comments from the previous run. If local HEAD isn't the PR's head, it posts nothing and exits 1; report that the line numbers would be wrong. A 422 naming a line that "could not be resolved" means the line falls outside the diff's hunks. Move that `lines` entry to a changed line in the same hunk, or drop it, then rerun.
   7. **Slack.** Find the user's own Slack ID with `slack_search_users` (their email from the session context), then call `slack_send_message_draft` to that ID, never `slack_send_message`. The draft reads: the PR title and URL, the Jira link, the ✅/❌/⏭️ summary, and a "review this PR" ask. Tell the user the draft is waiting in Slack; they send it themselves.
   8. **Record.** `node $SKILL_DIR/rerun/record.ts $SPEC_DIR --base $BASE --jira <Jira comment link> --section $OUT/section.md` (add `--before-after` if it was). When Publish is skipped, run it after Look without `--jira`/`--section`. The next run builds on this.

9. **Report** in chat, once, after Publish:
   - one line per scenario: ✅ passed, ❌ failed (with the assertion error), or ⏭️ not in this PR's diff (with the reason)
   - then `app/frontend/app/tests/pr/run.sh $TICKET --ui` to open the Playwright UI, or `cd app/frontend/app && pnpm exec playwright show-report` (*(before/after)*: `show-report test-results/$TICKET-report-after`, and the `side-by-side/` path)
   - any data facts you discovered that make a scenario impossible or role-limited (e.g. a NOT NULL column)
   - on a re-run: which scenes were reshot and why, which were kept, and the commit they're unchanged since
   - what Publish did: the Jira attachment names (bundle zip included), the PR URL, how many line comments were posted, and that the Slack draft exists. If a destination failed or Publish was skipped, say which and why.
   - then offer to promote any spec into `app/frontend/app/tests/`. Promotion is the user's call. Leave everything uncommitted.

## Re-runs

A second run on the same ticket and checkout reshoots only the scenes whose behaviour changed since the last recorded run, and reuses everything else: the spec, the shots, the results, and the uploads. `delta.ts` printed:

- `CHANGED`: PR files edited since the last run (formatting-only edits and files only a merge from the base touched are left out), and `DIFF`, the command that shows those edits.
- `SCENES`: `rerun` or `keep` per scene, with the reason (a changed file in its `paths` or `lines`, a failure last run, or new).
- `UNMAPPED`: changed files no scene lists.
- `LINES`: kept scenes' `lines` it moved past edits above them. It has already updated `shots/scenes.json`; copy each move into the spec's `SCENES` so the next run starts from them. A line "in an edited hunk" means that scene must be reshot, or its line moved by hand.

Then:

1. **Decide.** Read the ticket again, and the `DIFF` output (not the whole PR diff). Set each scene to reshoot or keep:
   - Keep a `rerun` scene whose files changed without changing what the browser shows: a rename, refactor, comment, log line, type, or test-only edit. Say why in the report.
   - An `UNMAPPED` file, or a ticket scenario not in the spec or in the ⏭️ list of `$SPEC_DIR/last-section.md`, may be new behaviour: scope it (step 3) and map it (step 4) like a first run, and add a test.
   - When nothing is reshot or added, skip to step 5.
2. **Spec.** Edit only the reshot and new tests in `$SPEC_DIR/$TICKET.spec.ts`, plus the `LINES` moves. Leave the other tests alone.
3. **Run** only those tests: `app/frontend/app/tests/pr/run.sh $TICKET -g "<title>|<title>"` (titles are a regex; escape special characters). Results for the tests it skips carry over from the last run. *(before/after)*: `tests/pr/before-after.sh $TICKET -g "<title>|<title>"`, which keeps the other scenes' shots and side-by-sides. Iterate as in step 6.
4. **Look** at the reshot scenes' images only.
5. **Publish** as in step 8, with these changes. Call the reshot and new scene keys `$CHANGED` (comma-separated).
   - Nothing reshot: skip Collect through Slack. If `LINES` moved anything and `HEAD_PUSHED=yes`, run only `pr-comments.ts`, so the line comments sit on the current lines. Then Record without `--changed`/`--jira`/`--section`.
   - **Attach to Jira:** upload only the `$CHANGED` scenes' images, plus the zip when the spec changed (otherwise reuse the zip attachment id from the last comment, linked in `last-section.md`).
   - **Write up:** start from `$SPEC_DIR/last-section.md` and change only what the edit changed: the summary line, the table rows of reshot or new callers, the ⏭️ reasons. Write the Jira version with `writeup.ts ... --changed $CHANGED`: kept scenes get one line linking the comment that last showed them. Write the PR version (`$OUT/pr-section.md`) without `--changed`: every scene in full. `pr-body.sh` uploads only the reshot images; the kept ones match its cache and reuse their URLs.
   - **Record:** add `--changed $CHANGED`, so kept scenes keep their earlier Jira link, and pass `--section $OUT/pr-section.md`, the full version.

## Spec rules

- **One `test()` per scenario**, titled with the scenario's name (e.g. `Scenario 2: ...`). Put the assertion for the scenario's "Then" inside it. When one scenario lists several triggers (for example, Like or Sync), build one test per trigger from a data table.
- **File header:** one comment naming the ticket, the branch, and what this layer makes observable. Then:

  ```ts
  test.use({ trace: "on" });
  test.describe.configure({ mode: "default" }); // sequential: tests share local DB rows
  ```

  Put `test.use` at the top level of the file, never inside a `describe`.
- **Before and after screenshots:** call `checkpoint(page, "before: ...")` and `checkpoint(page, "after: ...")` around the action. Call `dismissDialogs(page)` before the "after" one.
- **Every test records a scene.** Keep one scene object per test in a `SCENES` constant at the top of the spec, and call `shoot(page, locator, scene)` once per test (plain runs too) so the Publish step can read it from `shots/scenes.json`. A scene is `{ key, title, steps, api?, before, after }`:
  - `key`: a numbered file key, e.g. `"2-bulk-sync"`. `title`: the scenario title.
  - `steps`: what the test does, as numbered instructions a person could follow by hand: which user logs in (role and email), the URL it goes to (path with query, not `localhost:<port>`), each click, hover, or field it fills (by its visible label), and what to look at. Mirror the test's actions; keep `beforeEach` DB resets out, except a one-line "Data: ..." step when the scene depends on seeded state.
  - `api`: set it whenever the screenshot or assertion is about a request or response (JSON body, header, status). `who` is the role and email whose session made it; `call` is the method and path with query; `from` is the page and control that fire it in the real app (find it in step 4), plus how the test made it if different (e.g. "the Sync to CRM dialog's Submit on /intfeeds/priority; this test opened the URL directly as staff"). `compose.ts` renders it above the side-by-side, so a JSON screenshot is never a bare blob.
  - `paths`: every PR-changed file on the flow's path (step 4), repo-relative. A re-run reshoots the scene when one of them, or a `lines` file, changes; a scene with neither is reshot on any change.
  - `lines`: the diff lines from step 4 this scene demonstrates, as `{ path, line, side? }` (repo-relative path; `line` numbered in the PR's version of the file, or `side: "LEFT"` with the base's number for a deleted line). Each must sit inside one of the diff's hunks. One to three per scene, on the line that carries the change rather than the whole hunk. Omit it only when no single changed line explains the scene.
  - `before` / `after`: one caption per side saying what to look for. Plain runs still need them; only before/after shows both.
- *(before/after)* **Backend changes get their own scenes.** When the diff touches backend code (models, serializers, views, admin, tasks), add a scene that shows the diff where a person would see it: the Django Admin page for the affected row (`loginAs(page, "staff")`, `page.goto(\`${API_BASE}/admin/<app>/<model>/<id>/change/\`)`), or the API response (`page.goto` the endpoint as staff; the browser renders the JSON) and `shoot` the form or `body`. `highlight` the changed field or key on each side, and set the scene's `api` (for the Admin page, `call` is the admin URL). Seed the data in `beforeEach` so both phases look at the same row.
- *(before/after)* **Shooting:**
  - Shoot an element (the card or panel that changes), not the page.
  - Branch on `PHASE`: assert the old behaviour when `PHASE === "before"` (proves the comparison is real) and the new behaviour otherwise. Unchanged scenarios assert the same thing in both.
  - Annotate every scene, since its image goes into the Publish table: call `highlight(locator, { color, note })` before shooting, on both sides: red `#d32f2f` "hidden after"/"changed" on the before side for what the PR removes or changes, green `#2e7d32` on the after side for what's new or kept, orange `#ed6c02` for "unchanged" callouts. Put badges in a wide element (a value cell, not a narrow label cell) or they clip.
  - When a scene needs data the snapshot lacks, mutate a row with `.update()` (no signals) in the test, and restore its saved values in `afterEach`.
- **Reset in `beforeEach`** through `djangoJson(python)`. Delete every row that would turn the action into a no-op or a toggle-off (existing membership, overrides, reactions, sync rows), and have it print JSON with the IDs and names the assertions need. Pick data at runtime, from an API call through `page.request` or a DB query.
- **Network assertions:** start `page.waitForResponse` *before* the click, then assert status, headers, and body (see `responseTo` in the example).
- **Node type-stripping rules:** use explicit `.ts` import extensions, `import type` for type-only imports, and no enums, namespaces, or parameter properties. Import the harness with `from "../support.ts"`.

## Video (opt-in)

Never record video unless the user explicitly asks for a video or recording. Screenshots and side-by-sides are the deliverable. When asked, change the header to `test.use({ video: "on", trace: "on" });` (still top level) and include the `video.webm` files in Publish.

## Harness (`support.ts`)

| Export | Use |
|---|---|
| `loginAs(page, "staff" \| "user")` | Reuses the role's saved session cookie (`tests/pr/.auth/<role>.json`) while `/api/rest-auth/user/` accepts it. Otherwise it signs in through the UI and recovers once from each of: "email or password ... not correct" (runs `reset-local-password.sh`) and "Too many login attempts" (clears the `throttle_login_*` cache keys). |
| `USERS` | `staff` is devops@citylitics.com on team 1; `user` is market-sales-demo@citylitics.com on team 995 (not staff). Both use `localpassword`. |
| `API_BASE` | `http://localhost` (Django). The `page.request` calls share the login cookies. |
| `djangoShell(code)` / `djangoJson<T>(code)` | Pipe Python into `manage.py shell` in this checkout's Django container (`stack.json`). `djangoJson` parses the last stdout line. |
| `checkpoint(page, name)` | Attaches a full-page screenshot to the HTML report. |
| `dismissDialogs(page)` | Presses Escape until no dialog is visible. |
| `PHASE` | `"before"`, `"after"`, or `undefined` (plain run), from `PR_PHASE`. |
| `shoot(page, locator, scene)` | Element screenshot attached to the report and saved to `shots/<PHASE or plain>/<key>.png`. Records the scene (steps, `api`, `lines`, captions), its test's title, and its video path in `shots/scenes.json`. The Publish scripts match scenes to results by that title. |
| `highlight(locator, { color, note })` | Outlines every match and appends a coloured badge. Returns the match count. |

Change the harness in `$SKILL_DIR/harness/`, never in `tests/pr/`: `setup.sh` overwrites those copies on every run.

## Gotchas

- **Run Playwright through `run.sh`.** Its flags are each load-bearing. Without `PW_DISABLE_TS_ESM=1`, Playwright hangs, even for `--list`; with it, Node 24 loads the specs natively, which is why the type-stripping rules exist. A run without the spec path loads all of `tests/` and can die on unrelated local specs. `PW_TEST_HTML_REPORT_OPEN=never` stops a failed run from serving its report and blocking.
- **Log in with `loginAs`.** `POST /api/rest-auth/login/` with `{email, password}` returns 500 (the throttle reads `request.data["username"]`). The UI login is throttled at 40 attempts per hour, keyed by IP alone: the frontend sends `email`, so the throttle's `username` is empty, and the on-success reset never clears that key. `loginAs` reuses a saved session so that repeated runs don't trip it.
- **Ports differ per worktree.** `setup.sh` finds the Django container mounting this checkout and the node dev server whose cwd is its frontend, then writes `tests/pr/stack.json` and a `tests/pr/playwright.config.ts` whose `baseURL` is that dev server. `run.sh` passes `-c tests/pr/playwright.config.ts`; without it, specs hit the repo default `:3000`. The dev server has no API proxy, so raw API calls need `API_BASE`.
- **`toBeVisible()` ignores occlusion.** An AI Email output modal sat over the tag being asserted: the test passed, but the screenshot showed only the modal.
- **antd patterns:**
  - "Actions" and "N Insights Selected" menus open on **hover**, not click.
  - Row selection test ids (`row-selection-row-<insight id>`) sit on a `<span>`, so chain `.getByRole("checkbox")` before `.check()`.
  - Modals keep their DOM after closing, so filter dialogs with `{ visible: true }`.
- **Local data is a GCS snapshot.** Hardcoded opportunity IDs rot. Query for them in `beforeEach`.
- **LLM-backed features (AI Email) work locally,** but a response takes about 10s; `responseTo` waits up to 90s.
- **`fullPage` screenshots cut off app pages.** The layout scrolls an inner container, so `page.screenshot({ fullPage: true })` stops at the viewport. Use `shoot()` on an element, and raise the viewport height (`test.use({ viewport: { width: 1280, height: 2400 } })`) for long cards.
- **Customers only see insights with `delivery_status="ready"`** (`InsightQuerySet.visible_to`). Filter on it when picking data for the `user` role, or the card silently isn't there.
- **`Update` insights are hidden from non-staff** while `SHOW_UPDATE_INSIGHT` is off (`filter_out_update_insights`). Use `staff` for Update-insight scenarios.
- **Edit mode isn't on the intfeeds page.** `/intfeeds/.../opportunity/:id` hardcodes `OpportunityTypeEnum.INDICATOR`, so its Edit toggle never renders, and `/opportunities/:id` redirects home. As `staff`, open the intfeeds page, read the "Original Opportunity" link's `href` (`/intrpt/opportunity?opportunity_id=…&team_id=<opportunity's own team>`), `page.goto` it, then click the "Edit" button.
- **`Insight.display_date` is NOT NULL.** An empty Date can't happen; don't build a scene around it.
- **Snapshot-wide ORM queries take minutes.** Narrow first (`.order_by("-id").values_list("id", flat=True)[:500]` with team and status filters), then inspect the slice in Python.
- **REX answers never reach Django from the browser.** The browser calls rex-agent on :5555 (usually not running), and rex-agent then calls Django. Treat REX outcomes as unobservable unless rex-agent is up.
