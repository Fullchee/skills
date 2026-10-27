---
name: fix-ci
description: Fix a red GitHub PR by fetching its failed GCP Cloud Build logs and handing each failure to a fixer agent, from this branch's PR or a PR link. Use when the user asks to fix CI, why CI failed, for build logs, or to debug a red PR check.
user-invocable: true
argument-hint: "[github PR url or number (default: this branch's PR)]"
---

# Fix failed CI

Find each failed check of a PR, extract the failing part of its Cloud Build log, then hand each failure to a fixer agent. With no argument the target is this branch's PR.

## Steps

### 1. List failed checks

```bash
gh pr checks [PR] --json name,state,link,workflow
```

- Keep `state` = `FAILURE` (or `ERROR`). None failed: report that and stop.
- **Cloud Build check:** `link` matches `/cloud-build/builds/<BUILD_ID>?project=<PROJECT_NUMBER>`. Take both values.
- **GitHub Actions check:** `link` matches `/actions/runs/<RUN_ID>`. Use `gh run view <RUN_ID> --log-failed`.
- Pending or neutral Cloud Build checks link to a trigger (`/triggers/edit/`), not a build. Skip them.

### 2. Check gcloud auth

```bash
gcloud auth print-access-token >/dev/null
```

- Exit 0: go to step 3.
- Failure: **stop and ask the human** to run `! gcloud auth login` in this session. The command opens a browser consent page, so only a human can finish it. Do not run it yourself.
- Continue after the human confirms. Run the check again.

### 3. Resolve the project and fetch the log

`gcloud builds` rejects a numeric project.

```bash
PROJECT=$(gcloud projects describe <PROJECT_NUMBER> --format='value(projectId)')
gcloud builds describe <BUILD_ID> --project="$PROJECT" --format='value(status,failureInfo.detail,steps[].id)'
gcloud builds log <BUILD_ID> --project="$PROJECT" > "${TMPDIR:-/tmp}/build-<BUILD_ID>.log"
```

- Take `<BUILD_ID>` from the check link. Never use `gcloud builds list --filter`: the filter runs client-side and pages forever.
- Save the log to a file, then read it with Grep and Read. Build logs are large.
- **Vitest logs:** strip ANSI codes (`sed 's/\x1b\[[0-9;]*m//g'`), then grep `FAIL|Failed Tests|Test Files`. Plain `error` matches expected stderr noise from passing tests.
- A permission error means the account lacks access to the project. Report the error and stop.

### 4. Report

Every failed check gets one entry:

- **Check:** name and link.
- **Failed step:** the step id from `describe`.
- **Error:** the first real error and about 20 lines around it. Skip the retries and noise after it.
- **Log file:** the saved path.

### 5. Hand off to a fixer agent

Start one `general-purpose` agent per failed check, all in one message so they run in parallel. Each prompt is self-contained and carries:

- **PR:** number, URL and branch.
- **Check:** name, link and failed step from the entry.
- **Error:** the excerpt from the entry, verbatim.
- **Log file:** the saved path, for further Grep and Read.
- **Vitest failure:** compare the failing test with recent source commits (`git log -5 -- <component>`). A source change that was intended makes the test stale: update the test and add a case for the new behavior. Change the source only when the test still states the intended behavior.
- **Task:** find the root cause, fix it in this checkout, run the failing step locally when possible, then report the cause, the fix and the verification result.

Done when every failed check has an entry and a fixer agent. Relay each agent's result. Commit and push only the fixes it reports as verified.
