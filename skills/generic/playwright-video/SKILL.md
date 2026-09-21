---
name: playwright-video
description: Generate a one-off Playwright video script for a scenario, confirm the step sequence with the user first, capture real locators via playwright codegen, then record a video with narration subtitles burned in via ffmpeg. Use when the user wants a scenario turned into a recorded, narrated browser video (not a CI test).
user-invocable: true
argument-hint: "<scenario description>"
metadata:
  scope: repo
---

# Playwright video

## Step 1. Propose the step sequence + start URL — do not launch anything yet

From `$ARGUMENTS`, break the scenario into a numbered list of concrete browser
actions (login, navigate, click X, assert Y visible, ...), each with a short
narration line describing it in plain language. Use CodeGraph/`Explore` to
confirm real routes before proposing steps — selectors will come from codegen
in Step 2, so don't guess them here.

Also determine the start URL (dev/staging/prod? which route? authenticated or
fresh session?). If ambiguous, ask the user.

Present the numbered plan (action + narration text per step) plus the start
URL, and ask the user to confirm or edit it. **Do not run codegen or generate
the script until they approve.**

## Step 2. Capture real locators via codegen — human clicks through

Preferred path: launch codegen yourself so the human just clicks and the code
lands on disk (no copy-paste):

```
npx playwright codegen --target typescript -o /tmp/codegen-<scenario-slug>.spec.ts <start-url>
```

(Add `--load-storage=<auth.json>` if the flow needs an authenticated session,
`--viewport-size="1280,720"` to match the final recording viewport.)

Tell the user: a browser window plus the Playwright Inspector will open —
click through *only* the approved steps from Step 1 (use the assert tools in
the Inspector for the visibility/text checks), then close the browser. Closing
writes the generated file to `-o` path. Read that file yourself afterward.

Fallback (only if you cannot open a browser — e.g. remote/headless session
with no display): ask the human to run the same command locally and paste the
Inspector output back into chat. Continue with the pasted code exactly as if
you had read it from the `-o` file.

Either way, the codegen output is the source of truth for locators/routes in
Step 4 — never invent selectors.

## Step 3. Ensure the narration helper exists

Check for `app/frontend/app/tests/helpers/narrate.ts`. If missing, copy this
skill's template into place (do not read the template into context — just
copy the file):

```
cp <this-skill's-dir>/helpers/narrate.ts app/frontend/app/tests/helpers/narrate.ts
```

`<this-skill's-dir>` is the directory containing this `SKILL.md`.

## Step 4. Write the demo spec

Create `app/frontend/app/tests/manual-<scenario-slug>.spec.ts` (not part of
the CI suite — same convention as other `manual-*.spec.ts` files) by adapting
the Step 2 codegen output (extract the actions from its `test()` wrapper —
don't copy the wrapper verbatim):

- `test.use({ video: "on" })`, plus `storageState: { cookies: [], origins: [] }` unless the user needs a specific stored session.
- At test start: `const startedAt = Date.now(); const cues = []; const narrate = narrator(startedAt, cues);`
- For each approved step: perform the action, then `await narrate(page, "<narration text>")`.
- In `test.afterEach`, or right before the test body ends, write cues via `writeSrt(cues, testInfo.outputPath("narration.srt"))`.
- `page.goto()` the Step 1 start URL — never a guessed root.
- Use real locators/routes from the Step 2 codegen output — never invented selectors (prefer its `getByRole`/`getByTestId` locators as-is, cleaning up only timing flakiness).

## Step 5. Run it

```
npx playwright test app/frontend/app/tests/manual-<scenario-slug>.spec.ts --project=chromium
```

Find the recorded video and `narration.srt` under the test's `test-results/<...>/` output directory (printed in the run output).

## Step 6. Burn in subtitles

```
ffmpeg -i test-results/<dir>/video.webm \
  -vf "subtitles=test-results/<dir>/narration.srt:force_style='FontSize=20,Outline=1'" \
  -c:a copy test-results/<dir>/demo-narrated.mp4
```

Report the final `demo-narrated.mp4` path to the user.
