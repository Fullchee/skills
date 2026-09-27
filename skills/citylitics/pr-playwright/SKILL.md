---
name: pr-playwright
description: Generate and run Playwright specs that exercise the current PR's Jira scenarios against the local app, recording video, trace, and screenshots so the change can be seen. Use when asked to demo, visually check, or e2e-test a PR or ticket.
user-invocable: true
argument-hint: "[TICKET-ID (default: from branch name)]"
metadata:
  scope: repo
---

# PR Playwright

Turn the branch's Jira ticket plus its PR diff into throwaway Playwright specs, run them against the local stack, and report each scenario. Paths are relative to the repo root. Nothing gets committed.

The harness lives beside this file:

- `setup.sh`: preflight and install.
- `support.ts`: login, Django shell, and screenshots.
- `reset-local-password.sh`: called by `loginAs`.
- `example.spec.ts`: a worked example (DEV-4896).

## Steps

1. **Preflight.** Run `.claude/skills/pr-playwright/setup.sh $ARGUMENTS`.
   - If it exits non-zero, relay its bullet list to the user and stop.
   - On success it prints `TICKET`, `BASE`, and `SPEC_DIR`. It has also copied `support.ts` to `app/frontend/app/tests/pr/support.ts` and added `tests/pr/` to `.git/info/exclude`.

2. **Gather.**
   - Read the ticket with `mcp__atlassian__getJiraIssue` (cloudId `c2dee625-26c4-437d-af7b-8c4a9d771a78`, `issueIdOrKey: $TICKET`).
   - Read the diff with `git diff $BASE...HEAD`.

3. **Scope every scenario.**
   - Take the ticket's Given/When/Then scenarios. If it has none, derive one per user-visible behaviour change in the diff.
   - Mark a scenario **in scope** when the diff touches code on its path *and* its outcome is observable from the browser: DOM, a network response or header, or data the page refetches.
   - Everything else gets no test. Record it as ⏭️ with a one-line reason naming what the diff lacks, e.g. "no toast renderer in this diff; only the `X-Radar-Added` header".
   - Done when every scenario carries one of the two labels.

4. **Map each in-scope flow.** Find the route, the clickable elements (test id, role and name, or text), any modal steps, and the endpoint the action hits.
   - Use CodeGraph (`codegraph explore`) first.
   - Delegate to an Explore agent when there are more than about 3 flows.
   - Pick the role per scenario. `user` is the default for anything a customer does: staff get 401 on feedback, and like, bullseye, and Add to List are disabled for them.

5. **Write** `$SPEC_DIR/$TICKET.spec.ts` following [Spec rules](#spec-rules). Model it on `example.spec.ts`.

6. **Run and iterate.** From `app/frontend/app`:

   ```bash
   PW_DISABLE_TS_ESM=1 PW_TEST_HTML_REPORT_OPEN=never pnpm exec playwright test tests/pr/$TICKET/ --project=chromium --reporter=line,html
   ```

   - Fix selector, timing, and state-reset failures for up to **3 rounds**. Keep each assertion as strict as the scenario's "Then".
   - A failure that survives 3 rounds with a correct selector is a finding: a possible PR bug. Report it; don't mask it.
   - Re-run a single test with `-g "<title fragment>"`.

7. **Look.** `Read` two or three PNGs from `app/frontend/app/playwright-report/data/`, including an "after" checkpoint for the scenario the PR changes most. Done when each one you open shows the change itself: not a covering modal, a login wall, or an error page.

8. **Report** in chat:
   - one line per scenario: ✅ passed, ❌ failed (with the assertion error), or ⏭️ not in this PR's diff (with the reason)
   - then `cd app/frontend/app && pnpm exec playwright show-report`
   - then offer to promote any spec into `app/frontend/app/tests/`. Promotion is the user's call. Leave everything uncommitted.

## Spec rules

- **One `test()` per scenario**, titled with the scenario's name (e.g. `Scenario 2: ...`). Put the assertion for the scenario's "Then" inside it. When one scenario lists several triggers (for example, Like or Sync), build one test per trigger from a data table.
- **File header:** one comment naming the ticket, the branch, and what this layer makes observable. Then:

  ```ts
  test.use({ video: "on", trace: "on" });
  test.describe.configure({ mode: "default" }); // sequential: tests share local DB rows
  ```

  Put `test.use` at the top level of the file, never inside a `describe`.
- **Before and after screenshots:** call `checkpoint(page, "before: ...")` and `checkpoint(page, "after: ...")` around the action. Call `dismissDialogs(page)` before the "after" one.
- **Reset in `beforeEach`** through `djangoJson(python)`. Delete every row that would turn the action into a no-op or a toggle-off (existing membership, overrides, reactions, sync rows), and have it print JSON with the IDs and names the assertions need. Pick data at runtime, from an API call through `page.request` or a DB query.
- **Network assertions:** start `page.waitForResponse` *before* the click, then assert status, headers, and body (see `responseTo` in the example).
- **Node type-stripping rules:** use explicit `.ts` import extensions, `import type` for type-only imports, and no enums, namespaces, or parameter properties. Import the harness with `from "../support.ts"`.

## Harness (`support.ts`)

| Export | Use |
|---|---|
| `loginAs(page, "staff" \| "user")` | Reuses the role's saved session cookie (`tests/pr/.auth/<role>.json`) while `/api/rest-auth/user/` accepts it. Otherwise it signs in through the UI and recovers once from each of: "email or password ... not correct" (runs `reset-local-password.sh`) and "Too many login attempts" (clears the `throttle_login_*` cache keys). |
| `USERS` | `staff` is devops@citylitics.com on team 1; `user` is market-sales-demo@citylitics.com on team 995 (not staff). Both use `localpassword`. |
| `API_BASE` | `http://localhost` (Django). The `page.request` calls share the login cookies. |
| `djangoShell(code)` / `djangoJson<T>(code)` | Pipe Python into `manage.py shell` in `local-dev-django-1`. `djangoJson` parses the last stdout line. |
| `checkpoint(page, name)` | Attaches a full-page screenshot to the HTML report. |
| `dismissDialogs(page)` | Presses Escape until no dialog is visible. |

Change the harness in `.claude/skills/pr-playwright/`. `setup.sh` overwrites `tests/pr/support.ts` on every run.

## Gotchas

- **Keep the env var:** without `PW_DISABLE_TS_ESM=1`, Playwright hangs indefinitely, even for `--list`. With it, Node 24 loads the specs natively, which is why the type-stripping rules exist.
- **Always pass a spec path.** Loading the whole `tests/` dir can die on unrelated files: a git-excluded local spec with `test.use({ video })` inside a `describe` fails with "forces a new worker".
- **`--reporter=line` alone replaces the config's `html` reporter** and no report gets written. Keep `line,html`.
- **Keep `PW_TEST_HTML_REPORT_OPEN=never`.** Otherwise, after any failure, the `html` reporter serves the report and blocks until Ctrl+C, so the command never exits.
- **Log in with `loginAs`.** `POST /api/rest-auth/login/` with `{email, password}` returns 500 (the throttle reads `request.data["username"]`). The UI login is throttled at 40 attempts per hour, keyed by IP alone: the frontend sends `email`, so the throttle's `username` is empty, and the on-success reset never clears that key. `loginAs` reuses a saved session so that repeated runs don't trip it.
- **No proxy on `:3000`.** The frontend calls `http://localhost` (Django on :80), so raw API calls need `API_BASE`.
- **`toBeVisible()` ignores occlusion.** An AI Email output modal sat over the tag being asserted: the test passed, but the screenshot showed only the modal.
- **antd patterns:**
  - "Actions" and "N Insights Selected" menus open on **hover**, not click.
  - Row selection test ids (`row-selection-row-<insight id>`) sit on a `<span>`, so chain `.getByRole("checkbox")` before `.check()`.
  - Modals keep their DOM after closing, so filter dialogs with `{ visible: true }`.
- **Local data is a GCS snapshot.** Hardcoded opportunity IDs rot. Query for them in `beforeEach`.
- **LLM-backed features (AI Email) work locally,** but a response takes about 10s; `responseTo` waits up to 90s.
- **REX answers never reach Django from the browser.** The browser calls rex-agent on :5555 (usually not running), and rex-agent then calls Django. Treat REX outcomes as unobservable unless rex-agent is up.
