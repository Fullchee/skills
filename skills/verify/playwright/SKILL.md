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

`$SKILL_DIR` means this skill's base directory. `$HARNESS` means `$SKILL_DIR/../playwright-harness`: install that skill too, and read its [SKILL.md](../playwright-harness/SKILL.md) before step 4. Its Spec rules, Harness table and Gotchas live there. Every script's header comment gives its usage. This skill holds:

- `rerun/` holds `delta.ts` and `record.ts`, which let a second run redo only what changed.
- `publish/publish.sh` does all of Publish.

`playwright-harness` holds the rest: `harness/` (copied into `app/frontend/app/tests/pr/` by `setup.sh` and run from there), `bundle.sh`, `examples/` (`api.spec.ts` and `ui.spec.ts`), and `reference/ui.md`.

Two branches load extra reference:

- **Before/after:** the user asks for "before and after", "side by side", or "compared to main", or every in-scope scenario is an evidence scene (step 3). Read [reference/before-after.md](reference/before-after.md) before step 5.
- **UI:** the diff touches `app/frontend/app/src`. Read `$HARNESS/reference/ui.md` before step 4.

## Steps

1. **Preflight.** From the repo root, run `$HARNESS/harness/setup.sh [TICKET] [PR]`. Pass the user's ticket key or PR number, or nothing to take the ticket from the branch name.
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
     - **evidence:** only data shows it: rows a save now writes, a count, a column's values, a response no page renders. It becomes an evidence scene (see [Spec rules](../playwright-harness/SKILL.md#spec-rules)), and the write-up shows it in a before/after table.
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

5. **Write** `$SPEC_DIR/$TICKET.spec.ts` following [Spec rules](../playwright-harness/SKILL.md#spec-rules). Model it on `$HARNESS/examples/ui.spec.ts` when the diff touches `app/frontend/app/src`, otherwise on `$HARNESS/examples/api.spec.ts`.
   - When the spec already exists from the `repro` skill, build on it. Its `THEN:` assertions are the fixed behaviour. Add the scene's `paths` and `lines`, and for a before/after run, assert the reported bug when `PHASE === "before"`.

6. **Run and iterate** with `app/frontend/app/tests/pr/run.sh $TICKET`. It prints ✅/❌ per test, and the first lines of the error for each failure.
   - Fix selector, timing, and state-reset failures for up to **3 rounds**. Keep each assertion as strict as the scenario's "Then".
   - A failure that survives 3 rounds with a correct selector is a finding, a possible PR bug. Report it as one.
   - To re-run one test: `run.sh $TICKET -g "<title fragment>"`. Extra arguments go to `playwright test`.

7. **Look.** `Read` two or three PNGs from `$SPEC_DIR/shots/plain/`, including the "after" shot for the scenario the PR changes most. Done when each one shows the change itself: not a covering modal, a login wall, an error page, or a clipped badge, and each carries a `highlight` badge on the change. A shot without one: add the `highlight` and re-run. For evidence scenes, read their `.json` instead: done when the before and after data differ the way the scene's captions say.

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

## Next

End the report with one recommendation: ❌ scenarios → `/diagnosing-bugs`, fix, then rerun; all ✅ → `/review-pr`, then `/sync-pr` to refresh the PR body.
