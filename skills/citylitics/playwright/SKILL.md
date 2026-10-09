---
name: playwright
description: Generate and run Playwright specs that exercise the current PR's Jira scenarios against the local app, capturing screenshots and a trace (optionally annotated before/after side-by-sides against the base branch) so the change can be seen. Records video only when the user explicitly asks for a video or recording. Use when asked to demo, visually check, e2e-test, or screenshot before/after for a PR or ticket.
user-invocable: true
argument-hint: "[TICKET-ID (default: from branch name)]"
metadata:
  scope: repo
---

# PR Playwright

Turn the branch's Jira ticket plus its PR diff into throwaway Playwright specs, run them against the local stack, and report each scenario. The default output is screenshots (side-by-sides for before/after); video is opt-in, see [Video](#video-opt-in). Paths are relative to the repo root. Nothing gets committed. The last step publishes the media to Jira and the PR and drafts a Slack message to the user.

The harness lives beside this file:

- `setup.sh`: preflight, and installs the files below into `app/frontend/app/tests/pr/`.
- `support.ts`: login, Django shell, screenshots, before/after shots, and the scene record (steps, API call).
- `reset-local-password.sh`: called by `loginAs`.
- `bundle.sh`: zips the spec with the harness files it needs, for Publish.
- `before-after.sh`: runs the specs on the base branch, then on the PR's branch (all changes, backend included), then `compose.ts`.
- `compose.ts`: lays each before/after pair side by side under the scene's steps, API box, and captions.
- `example.spec.ts`: a worked example (DEV-4896).

`$SKILL_DIR` below means this skill's base directory, shown as "Base directory for this skill" when it loads.

## Steps

1. **Preflight.** From the repo root, run `$SKILL_DIR/setup.sh [TICKET]`. Pass only a ticket key (or nothing, to take it from the branch name), never the user's request text.
   - If it exits non-zero, relay its bullet list to the user and stop.
   - On success it prints `TICKET`, `BASE`, `STACK`, `CONFIG`, and `SPEC_DIR`. It has also copied the harness into `app/frontend/app/tests/pr/` and added `tests/pr/` to `.git/info/exclude`.
   - Note whether the user wants **before/after** comparisons ("before and after", "side by side", "compared to main"). That switches on the extra rules marked *(before/after)* below.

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
   - Pick the role per scenario. `user` is the default for anything a customer does: staff get 401 on feedback, and like, bullseye, and Add to List are disabled for them.

5. **Write** `$SPEC_DIR/$TICKET.spec.ts` following [Spec rules](#spec-rules). Model it on `example.spec.ts`.

6. **Run and iterate.** From `app/frontend/app`:

   ```bash
   PW_DISABLE_TS_ESM=1 PW_TEST_HTML_REPORT_OPEN=never pnpm exec playwright test -c tests/pr/playwright.config.ts tests/pr/$TICKET/ --project=chromium --reporter=line,html
   ```

   - Fix selector, timing, and state-reset failures for up to **3 rounds**. Keep each assertion as strict as the scenario's "Then".
   - A failure that survives 3 rounds with a correct selector is a finding: a possible PR bug. Report it; don't mask it.
   - Re-run a single test with `-g "<title fragment>"`.

   - *(before/after)* Once the plain run passes, run `tests/pr/before-after.sh $TICKET` from `app/frontend/app` (in the background; it takes two full runs). It reverts every file the PR changed under `app/` (frontend and backend) to the merge base, runs with `PR_PHASE=before`, restores them, runs with `PR_PHASE=after`, and composes `$SPEC_DIR/side-by-side/<key>.png` + `index.html`. Reports land in `$SPEC_DIR/report-{before,after}/`. A trap restores the files even on failure; confirm `git status` is clean afterwards.

7. **Look.** `Read` two or three PNGs from `app/frontend/app/playwright-report/data/`, including an "after" checkpoint for the scenario the PR changes most. *(before/after)* Read the `side-by-side/*.png` files instead. Done when each one you open shows the change itself: not a covering modal, a login wall, an error page, or a clipped badge.

8. **Report** in chat:
   - one line per scenario: ✅ passed, ❌ failed (with the assertion error), or ⏭️ not in this PR's diff (with the reason)
   - then `cd app/frontend/app && pnpm exec playwright show-report` (*(before/after)*: `show-report tests/pr/$TICKET/report-after`, and the `side-by-side/` path)
   - any data facts you discovered that make a scenario impossible or role-limited (e.g. a NOT NULL column)
   - then offer to promote any spec into `app/frontend/app/tests/`. Promotion is the user's call. Leave everything uncommitted.

9. **Publish.** Skip this step if no scenario passed or failed (all ⏭️), or if there is no open PR (`gh pr view`). Collect the media first: *(before/after)* `$SPEC_DIR/side-by-side/*.png`, otherwise the PNGs the Look step opened; plus each scenario's `video.webm` under `app/frontend/app/test-results/**/` only if the user asked for video. Copy them to a temp dir with names like `<key>-<scenario slug>.png|webm`, and keep to the files that show a scenario's outcome. Also build the runnable bundle into that temp dir with `$SKILL_DIR/bundle.sh $TICKET <temp dir>`, which writes `<TICKET>-playwright.zip` (not media, so exempt from the "outcome" filter). It unpacks at `app/frontend/app` into `tests/pr/setup.sh`, `support.ts`, `reset-local-password.sh`, and `<TICKET>/<TICKET>.spec.ts`: the spec plus every harness file it imports. `stack.json` and `playwright.config.ts` are left out because they hold per-checkout ports; the bundled `setup.sh` regenerates them.
   - **Run it yourself section** (appended to the end of the scenario write-up, so the Jira comment and PR description both carry it). It points to the Claude Code prompt below and gives the manual commands. Substitute the real ticket key:

     ````markdown
     ### Run the scenarios yourself

     Paste the prompt below into Claude Code, opened in your `watrhub-django` checkout on this PR's branch (`<branch>`). The zip is attached to the Jira ticket (`<TICKET>-playwright.zip`).

     <the prompt, in a ```text code block>

     Or by hand:

     ```bash
     cd app/frontend/app
     unzip -o ~/Downloads/<TICKET>-playwright.zip          # creates tests/pr/
     tests/pr/setup.sh <TICKET>                            # preflight + writes stack.json and playwright.config.ts
     PW_DISABLE_TS_ESM=1 pnpm exec playwright test -c tests/pr/playwright.config.ts tests/pr/<TICKET>/ --project=chromium --ui
     ```

     `tests/pr/` is git-excluded by `setup.sh`, so nothing shows up in `git status`.
     ````

     The prompt, in a `text` code block so it copies cleanly:

     ````text
     Run the Playwright scenarios for <TICKET> locally in the Playwright UI.

     1. Make sure I'm on branch <branch> in this watrhub-django checkout.
     2. Using the Atlassian MCP server, download the attachment <TICKET>-playwright.zip from Jira issue <TICKET> (attachment id <zip attachment id>; use downloadJiraIssueAttachment and run the curl command it returns). Put the zip in a new empty temp directory, not in the repo.
     3. Unzip it into app/frontend/app so it creates app/frontend/app/tests/pr/ (setup.sh, support.ts, reset-local-password.sh, <TICKET>/<TICKET>.spec.ts). It is git-excluded by setup.sh, so nothing should show up in git status.
     4. From the repo root run app/frontend/app/tests/pr/setup.sh <TICKET>. It checks that the Django container (make start-backend) and the frontend dev server (cd app/frontend/app && pnpm start) are running from this checkout, and writes tests/pr/stack.json and tests/pr/playwright.config.ts. If it reports problems, tell me what to start and wait; don't start long-running servers without asking.
     5. From app/frontend/app run:
        PW_DISABLE_TS_ESM=1 pnpm exec playwright test -c tests/pr/playwright.config.ts tests/pr/<TICKET>/ --project=chromium --ui
        Keep PW_DISABLE_TS_ESM=1 (Playwright hangs without it) and always pass the spec path.
     6. Tell me when the UI is open, and summarise any failing scenario.
     ````

     The Jira attachment id comes from the upload step, so it is only known after the zip is attached: upload the zip first, then write this section. The reviewer's Claude needs the Atlassian MCP server to fetch the zip; the by-hand block covers everyone else.

   - **Scenario write-up** (Jira comment and PR description use the same one, table included). Build it from `$SPEC_DIR/shots/scenes.json`, keeping only keys in the spec's `SCENES`. Open with a one-line summary of what was compared (the endpoint or page, and the PR number), then a **Who calls what, from where** table with one row per consumer of the changed surface, found by searching the repo (and sibling repos such as the Airflow DAGs when they call the API) for its callers:

     | Screenshot | Diff | Caller | Call | Auth |
     |---|---|---|---|---|

     - *Screenshot* comes first, and every row has one (see below)
     - *Diff*: one short sentence on what this PR changes for that caller, e.g. "Accepted. The DAGs don't send it yet."
     - *Caller*: who or what makes the call (bot, React modal, staff user)
     - *Call*: the method and path, or the form POST when it isn't the API
     - *Auth*: token, session, or permission. Include this column only when the rows differ; if every row has the same value, drop the column
     - *Screenshot* detail: it is the composed, annotated before/after image (`side-by-side/<key>.png`, with steps, API box, captions, and the `highlight` callouts on both sides) of the scene that exercises that caller, never a lone "after" screenshot from the Look step; in a plain run with no composed image, use the scene's screenshot (Jira: inline media from the attachment; PR: `![<alt>](./<file>)`), or, when the user asked for video, the scene's `video.webm` (still alongside the image). Rows may share a scene only when one test truly drives both callers. If a row has no scene, go back to the spec and add one before publishing; if the caller can't be driven (e.g. an Airflow DAG outside this repo), play its role in a scene (the request, response and DB row, as for backend changes) rather than leaving the cell empty

     Then, for each scenario, in order:
     - a heading: ✅/❌/⏭️ and the scenario title
     - for ✅/❌, the scene's `steps` as a numbered list, so a reviewer can repeat it by hand:

       ```markdown
       1. Log in as `user` (market-sales-demo@citylitics.com)
       2. Go to `/intfeeds/priority/opportunity/1234?team_id=995`
       3. Click **Like**
       4. See the **REX AI** tag appear without a reload
       ```

     - when the scene has `api`, one line: **API:** `<who>` → `<call>`, from <from>
     - the scene's image (Jira: the attachment name; PR: `![<scenario title>](./<file>)`, using the temp-dir filename), then the ❌ assertion error or the ⏭️ reason
   - **Jira.** Upload every file, the bundle zip included, as an attachment (before writing the run-it-yourself section, which needs the zip's attachment id; with the Atlassian MCP route, `uploadAttachmentToJiraIssue` returns it as `attachmentId`): `curl -sS -u "$JIRA_EMAIL:$JIRA_API_TOKEN" -H "X-Atlassian-Token: no-check" -F "file=@<path>" "$JIRA_BASE_URL/rest/api/3/issue/$TICKET/attachments"`. If an attach operation turns up via `mcp__atlassian__discover`, use that instead. If the env vars are unset and no operation exists, say so and skip Jira. **Never delete or edit anything on the ticket, even on a re-run for the same ticket and PR:** earlier attachments and comments stay as history, and this run adds new ones (a re-run may leave same-named attachments; the new comment's links point at the new ids). Then add one comment with `mcp__atlassian__addOrEditJiraIssueComment` holding the scenario write-up (including the run-it-yourself section, which links the attached zip), with the table's Screenshot cells holding the uploaded files as inline media, then post the prompt again as its own short comment (heading, one line on where to paste it, the `text` code block) so it is easy to find and copy; Jira's `<pre><code class="language-text">` renders it as a code block. Keep the first comment's id so the PR can link to it: `<jira base URL>/browse/$TICKET?focusedCommentId=<comment id>`.
   - **PR.** Put the scenario write-up, with the same table, in the **PR description**, not a comment, and let `gh` upload the media: it accepts images and videos through `--attach`, and rewrites any `![alt](./<file>)` reference in the body to the uploaded asset. Read the body with `gh pr view --json body -q .body` and keep the author's existing text. Wrap the section in `<!-- pr-playwright:start -->` / `<!-- pr-playwright:end -->` markers under a `## Playwright demo` heading, and replace the text between the markers if they already exist, so re-runs don't stack duplicates; otherwise append the section at the end. Also attach the zip: try `--attach './<TICKET>-playwright.zip#<TICKET>-playwright.zip'` and link it from the run-it-yourself section as `[<TICKET>-playwright.zip](./<TICKET>-playwright.zip)`. If GitHub rejects the zip, link the Jira attachment instead (and, when Jira was skipped too, put the spec in a collapsed `<details>` block as a fenced `ts` code block), and say which route was used. Add a link to the Jira comment that holds the same media (the `focusedCommentId` URL from the Jira step); if the Jira step was skipped or failed, omit it. Write the body to a file whose `./<file>` references resolve from the working directory, run from the temp dir holding the media, then `gh pr edit --body-file <file> --attach './<file>#<alt text>'` once per file (up to 50 per command). Reference each file in the body so it renders where it belongs; an attached file the body doesn't reference is appended at the end. If some attachments fail, `gh` still updates the PR, so check the body afterwards and say which files are missing. A re-run overrides the section (the markers make this the only part of the description that changes), and the new uploads are not deduplicated.
     - **Then link each image to its permanent URL.** In a private repo, GitHub wraps a plain `![alt](https://github.com/user-attachments/assets/<id>)` in a link to a `private-user-images…?jwt=` URL signed at render time; it expires 5 minutes later, so clicking a screenshot on a page that's been open longer gives a 404. An image you wrap yourself keeps your href, and `github.com/user-attachments/assets/<id>` redirects signed-in viewers to a freshly signed copy on every click. So after the `--attach` edit, read the body back, wrap every embed, and save it again without `--attach`:

       ```bash
       gh pr view --json body -q .body \
         | perl -0pe 's{(?<!\[)!\[([^\]]*)\]\((https://github\.com/user-attachments/assets/[^)\s]+)\)}{[![$1]($2)]($2)}g' > linked.md
       gh pr edit --body-file linked.md
       ```

       The lookbehind makes it idempotent and it leaves the author's text alone. GitHub strips `target="_blank"` from authored links, so the image opens in the same tab (Cmd-click for a new one); nothing in markdown or HTML can force a new tab. Done when `gh api repos/{owner}/{repo}/pulls/<n> -H "Accept: application/vnd.github.html+json" -q .body_html` shows every screenshot's `<a href>` as `https://github.com/user-attachments/assets/…`, not `private-user-images`. If `gh pr edit` fails with a GraphQL "Something went wrong" error, `PATCH repos/{owner}/{repo}/pulls/<n>` with `--input` a `{"body": …}` JSON file is the REST fallback; if that also returns 500, GitHub is failing, so retry later and tell the user the links are still unwrapped.
   - **PR line comments.** After the description is updated, post the side-by-sides as review comments on the lines they demonstrate, so a reviewer reading the diff sees each change's effect beside it. Skip this when no scene has `lines`, or when local `HEAD` differs from the PR's `headRefOid` (`gh pr view --json headRefOid`): the line numbers would point at the wrong code, so say so instead.
     1. Reuse the uploads from the description rather than uploading again: `gh pr view --json body -q .body | grep -oE '!\[[^]]*\]\(https://github.com/user-attachments/assets/[^)]+\)'` prints each embed with its alt text (the scenario title), which maps it back to its scene.
     2. Delete the previous run's comments (always, on a re-run for the same PR; the Jira ticket is the one place old output is kept): list `gh api --paginate repos/{owner}/{repo}/pulls/<n>/comments`, keep those whose `user.login` is yours (`gh api user -q .login`) and whose body contains `<!-- pr-playwright:`, and `gh api -X DELETE repos/{owner}/{repo}/pulls/comments/<id>` each.
     3. Write one review to a JSON file and post it with `gh api repos/{owner}/{repo}/pulls/<n>/reviews --input <file>`: `{"commit_id": "<headRefOid>", "event": "COMMENT", "comments": [...]}`, one comment per entry in each scene's `lines`, `{"path", "line", "side", "body"}` (side defaults to `RIGHT`). Each body is `<!-- pr-playwright:<key> -->`, the ✅/❌ and scenario title in bold, the image embed from step 1 wrapped as `[![alt](<url>)](<url>)` (same reason as in the description), then `Before: <before caption> → After: <after caption>`.
     4. A 422 naming a line that "could not be resolved" means it fell outside the diff's hunks and rejects the whole review: move that comment onto a changed line in the same hunk, or drop it, and post again.

     Done when every scene with `lines` has a comment on each of them; check with the comments list from 2.
   - **Slack.** Find the user's own Slack ID with `slack_search_users` (their email from the session context), then call `slack_send_message_draft` to that ID, never `slack_send_message`. The draft reads: the PR title and URL, the Jira link, the ✅/❌/⏭️ summary, and a "review this PR" ask. Tell the user the draft is waiting in Slack; they send it themselves.
   - Report the Jira attachment names (bundle zip included), the PR URL, how many line comments were posted, and that the Slack draft exists. If a destination failed, say which one and why.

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
| `shoot(page, locator, scene)` | Element screenshot attached to the report. Always records the scene (steps, `api`, `lines`, captions) in `shots/scenes.json`; with `PHASE` set, also saves `shots/<PHASE>/<key>.png` for `compose.ts`. |
| `highlight(locator, { color, note })` | Outlines every match and appends a coloured badge. Returns the match count. |

Change the harness in `$SKILL_DIR`, never in `tests/pr/`: `setup.sh` overwrites those copies on every run.

## Gotchas

- **Keep the env var:** without `PW_DISABLE_TS_ESM=1`, Playwright hangs indefinitely, even for `--list`. With it, Node 24 loads the specs natively, which is why the type-stripping rules exist.
- **Always pass a spec path.** Loading the whole `tests/` dir can die on unrelated files: a git-excluded local spec with `test.use({ video })` inside a `describe` fails with "forces a new worker". Keep any `test.use` at file top level.
- **`--reporter=line` alone replaces the config's `html` reporter** and no report gets written. Keep `line,html`.
- **Keep `PW_TEST_HTML_REPORT_OPEN=never`.** Otherwise, after any failure, the `html` reporter serves the report and blocks until Ctrl+C, so the command never exits.
- **Log in with `loginAs`.** `POST /api/rest-auth/login/` with `{email, password}` returns 500 (the throttle reads `request.data["username"]`). The UI login is throttled at 40 attempts per hour, keyed by IP alone: the frontend sends `email`, so the throttle's `username` is empty, and the on-success reset never clears that key. `loginAs` reuses a saved session so that repeated runs don't trip it.
- **Ports differ per worktree.** `setup.sh` finds the Django container mounting this checkout and the node dev server whose cwd is its frontend, then writes `tests/pr/stack.json` and a `tests/pr/playwright.config.ts` whose `baseURL` is that dev server. Always run with `-c tests/pr/playwright.config.ts`, or specs hit the repo default `:3000`. The dev server has no API proxy, so raw API calls need `API_BASE`.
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
- **`--reporter=line` output is full of `ESC[1A` escapes.** To summarise a run, grep for `[0-9]+ (passed|failed)` instead of filtering out escape lines.
- **REX answers never reach Django from the browser.** The browser calls rex-agent on :5555 (usually not running), and rex-agent then calls Django. Treat REX outcomes as unobservable unless rex-agent is up.
