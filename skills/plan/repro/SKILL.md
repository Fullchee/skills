---
name: repro
description: Check whether a Jira bug reproduces on the checked-out commit by running a throwaway Playwright spec of its expected behaviour against the local app, then post the verdict, screenshots, and spec to the ticket.
user-invocable: true
disable-model-invocation: true
argument-hint: "[TICKET-ID (default: from branch name)]"
metadata:
  scope: repo
---

# Bug repro

Turn a Jira bug into a throwaway Playwright spec that asserts the behaviour the reporter **expected**, run it against the local stack on the commit the user has checked out, and give each claim a verdict:

- 🐞 **reproduced**: the test fails on its `THEN` assertion, and the screenshot shows the reported state;
- ✅ **not reproduced**: the test passes, with every reported condition met;
- ⚠️ **inconclusive**: a reported condition can't be met locally, or the test fails somewhere other than `THEN` after 3 rounds of fixes;
- ⏭️ **skipped**: nothing local can show the claim (e.g. rex-agent is down, or the claim is about email delivery).

The spec stays in `tests/pr/$TICKET/`, uncommitted. Once a fix exists, the `playwright` skill builds on it, and the `THEN` assertions become its "after" side. Publish posts to Jira without asking first.

This skill reads tickets with the `jira` skill's `jira.sh`, so install `jira` too. It runs on the `playwright-harness` skill, so install that too. `$HARNESS` means `$SKILL_DIR/../playwright-harness`, where `$SKILL_DIR` is this skill's base directory. Paths are relative to the repo root.

## Steps

1. **Preflight.** From the repo root, run `$HARNESS/harness/setup.sh [TICKET]`. If it exits non-zero, relay its output and stop.
   - Note `BRANCH` and the short HEAD sha: the verdict is about this commit.
   - If `TICKET_RANGE` lists commits, this branch may already carry a fix. Ask the user whether to check this commit or the base branch, and stop until they answer. They check the branch out themselves.

2. **Gather.**
   - Read the ticket: run `$SKILL_DIR/../jira/scripts/jira.sh view $TICKET`. It prints the title, the description in Jira wiki markup, and the Environment.
   - Pull out the **conditions** for each claim: who saw it (role, team), the URL or endpoint, the steps, the data (ids, names, states), the feature flags, the expected result, and the actual result.
   - Done when every claim has an expected result. If the ticket only gives the actual result, infer the expected one from the code and label it as inferred in the write-up.

3. **Scope every claim** as a scenario. Pick the first observation that shows it:
   - **screenshot:** the browser shows it (DOM, a network response, a Django Admin page);
   - **evidence:** only data shows it (rows a save writes, a count, a response no page renders).
   - A claim is ⏭️ only when neither works locally. Give a one-line reason naming what's missing.
   - **Data:** first query for the ticket's own ids, since the local DB is a snapshot. When they're missing, pick rows at runtime that match the report's conditions, and record the substitution in the scene's "Data: ..." step.
   - **Map each flow** to its route, clickable elements, and endpoint with CodeGraph (`codegraph explore`). Delegate to an Explore agent when there are more than about 3 flows. When a flow goes through `app/frontend/app/src`, read `$HARNESS/reference/ui.md`.

4. **Write** `$SPEC_DIR/$TICKET.spec.ts`. Read the `playwright-harness` skill's [Spec rules](../playwright-harness/SKILL.md#spec-rules), [Harness](../playwright-harness/SKILL.md#harness-supportts), and [Gotchas](../playwright-harness/SKILL.md#gotchas) sections, then model the spec on `$HARNESS/examples/ui.spec.ts` or `api.spec.ts`. Apply these changes:
   - **One `THEN` assertion per test.** It asserts the expected result, and its message starts with `THEN:`. All other assertions are preconditions, so leave them untagged:

     ```ts
     await shoot(page, card, SCENES.summary);
     await expect(card.getByTestId("summary"), "THEN: the summary shows the latest note").toContainText(note);
     ```

   - **Shoot before `THEN`**, so the picture shows the state the bug leaves. Before shooting, `highlight` the element the claim is about in red `#d32f2f`, with the reported symptom as the note.
   - **Captions:** `before` is the reported (actual) result, and `after` is the expected one. Leave out `paths` and `lines`: they come from a PR diff, and a repro has none.
   - **No `PHASE` branches.** The header comment names the ticket, the commit, and that this spec is a repro.

5. **Run and iterate** with `app/frontend/app/tests/pr/run.sh $TICKET`. It prints ✅/❌ per test, and the first lines of the error for each failure.
   - A failure without `THEN:` is a selector, timing, or state-reset problem. Fix it, for up to **3 rounds**.
   - A `THEN:` failure is the verdict. The `THEN` assertion stays exactly as strict as the expected result: it is the measurement, never a target to make pass.
   - A pass is ✅ only if the run met every condition from step 2. Read a flag as the server sees it (Gotchas). Any unmet condition makes the claim ⚠️, naming that condition.
   - Done when every scenario is 🐞, ✅, ⚠️, or ⏭️.

6. **Look.** `Read` the PNG in `$SPEC_DIR/shots/plain/` of every 🐞 and ✅ scenario (for evidence scenes, read the `.json`). A 🐞 shot must show the reported symptom, and a ✅ shot the expected state. A shot that shows neither (a covering modal, a login wall, an error page, a clipped element) is a step 5 problem. Fix it, or make the claim ⚠️.

7. **Publish.**
   - Run `$SKILL_DIR/scripts/verdict.py <one verdict per scenario>`, e.g. `verdict.py 🐞 ✅ ⏭️`. It prints `VERDICT=`, `LABEL=`, and `PUBLISH=`. On `PUBLISH=no` (every scenario is ⏭️), skip the rest of this step.
   - Write `$SPEC_DIR/repro.md`:

     ```markdown
     ### Repro on `<BRANCH>@<sha>` (local stack, <YYYY-MM-DD>)

     **Verdict:** <VERDICT> <LABEL>[: <for ⚠️, one line on why>]

     #### 🐞 <scenario title>

     1. <the scene's steps, as recorded in shots/scenes.json>

     | Expected | Actual |
     | --- | --- |
     | <after caption> | <what the run showed> |

     ![<key>](./<key>.png)
     ```

     Write one `####` section per scenario. Show an evidence scene's data in a code block in place of the image. Then list the ⏭️ claims, one line each with its reason.
   - Run `$SKILL_DIR/publish.sh $TICKET $SPEC_DIR/repro.md`. It prints `JIRA=` and `ATTACHED=`.
   - It never edits or deletes anything on the ticket. After a `JIRA=failed` that posted no comment, fix the cause and run it once more. A rerun attaches fresh copies of the files.

8. **Report** in chat, once:
   - one line per scenario: its verdict, plus the `THEN` error, the unmet condition, or the ⏭️ reason;
   - the commit it ran on, and any data you substituted;
   - how to look: `app/frontend/app/tests/pr/run.sh $TICKET --ui`;
   - what Publish did, from its two lines;
   - for 🐞, next steps: the fix goes on a branch named after the ticket, and the `playwright` skill reuses this spec from there.

## Next

End the report with one recommendation: 🐞 → fix on a branch named after the ticket (`/tdd` or `/diagnosing-bugs`), then `/playwright` to prove the fix; ✅ → `/ask-devteam` if the reporter needs to clarify, else update the ticket with `/jira`; ⚠️ → name the missing condition and who can supply it.
