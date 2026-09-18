---
name: narrated-playwright-video
description: Generate a one-off Playwright video script for a scenario, confirm the step sequence with the user first, then record a video with narration subtitles burned in via ffmpeg. Use when the user wants a scenario turned into a recorded, narrated browser video (not a CI test).
user-invocable: true
argument-hint: "<scenario description>"
metadata:
  scope: repo
---

# Narrated Playwright video

## Step 1. Propose the step sequence — do not write code yet

From `$ARGUMENTS`, break the scenario into a numbered list of concrete browser
actions (login, navigate, click X, assert Y visible, ...), each with a short
narration line describing it in plain language. Use CodeGraph/`Explore` to
confirm real routes, test-ids, and locators before proposing steps — don't
guess selectors.

Present the numbered plan (action + narration text per step) and ask the user
to confirm or edit it. **Do not generate the script until they approve.**

## Step 2. Ensure the narration helper exists

Check for `app/frontend/app/tests/helpers/narrate.ts`. If missing, copy this
skill's template into place (do not read the template into context — just
copy the file):

```
cp <this-skill's-dir>/helpers/narrate.ts app/frontend/app/tests/helpers/narrate.ts
```

`<this-skill's-dir>` is the directory containing this `SKILL.md`.

## Step 3. Write the demo spec

Create `app/frontend/app/tests/manual-<scenario-slug>.spec.ts` (not part of
the CI suite — same convention as other `manual-*.spec.ts` files):

- `test.use({ video: "on" })`, plus `storageState: { cookies: [], origins: [] }` unless the user needs a specific stored session.
- At test start: `const startedAt = Date.now(); const cues = []; const narrate = narrator(startedAt, cues);`
- For each approved step: perform the action, then `await narrate(page, "<narration text>")`.
- In `test.afterEach`, or right before the test body ends, write cues via `writeSrt(cues, testInfo.outputPath("narration.srt"))`.
- Use real locators/routes confirmed in Step 1 — never invented selectors.

## Step 4. Run it

```
npx playwright test app/frontend/app/tests/manual-<scenario-slug>.spec.ts --project=chromium
```

Find the recorded video and `narration.srt` under the test's `test-results/<...>/` output directory (printed in the run output).

## Step 5. Burn in subtitles

```
ffmpeg -i test-results/<dir>/video.webm \
  -vf "subtitles=test-results/<dir>/narration.srt:force_style='FontSize=20,Outline=1'" \
  -c:a copy test-results/<dir>/demo-narrated.mp4
```

Report the final `demo-narrated.mp4` path to the user.
