---
name: fix-ci
description: Fix a red GitHub PR by fetching its failed GCP Cloud Build logs and handing each failure to a fixer agent, from this branch's PR or a PR link. Use when the user asks to fix CI, why CI failed, for build logs, or to debug a red PR check.
user-invocable: true
argument-hint: "[github PR url or number (default: this branch's PR)]"
---

# Fix failed CI

Find each failed check of a PR, extract the failing part of its log, then hand each failure to a fixer agent. With no argument the target is this branch's PR.

## Steps

### 1. Fetch the failed logs

```bash
scripts/failed_logs.py [PR]   # relative to this skill's base directory
```

It lists the PR's failed checks, fetches each Cloud Build or GitHub Actions log, and saves it under `${TMPDIR:-/tmp}`. Its header documents the output. It prints one JSON object. Branch on `status`:

- **`no_failures`:** report that no check failed and stop.
- **`gh_error`** (exit 2): report `message` and stop.
- **`gcloud_auth_required`** (exit 3): **stop and ask the human** to run `! gcloud auth login` in this session. The command opens a browser consent page, so only a human can finish it. Do not run it yourself. Rerun the script after the human confirms.
- **`failures`:** go to step 2.

`skipped` lists failed checks whose link is a Cloud Build trigger page, not a build. Mention them; there is no log to fetch.

### 2. Read each entry

Every entry in `checks` is one failed check:

- **`kind`:** `cloud_build`, `github_actions` or `unknown`. An `unknown` link has no log: report its name and link.
- **`fetch_error`:** set when gcloud or gh failed for this check. `PERMISSION_DENIED` means the account lacks access to the project. Report the error; the other entries are still valid.
- **`error_excerpt`:** about 20 lines around the first real error. For Vitest logs it anchors on `Failed Tests`/`FAIL`, not on `error` from passing tests' stderr. With no error line, it is the log's tail.
- **`log_file`:** the saved log. Logs are large: read more of it with Grep and Read when the excerpt is not enough.

Check that the excerpt shows the cause. When it shows a retry or noise, Grep the log for the earlier error and use that instead.

### 3. Hand off to a fixer agent

Start one `general-purpose` agent per failed check, all in one message so they run in parallel. Each prompt is self-contained and carries:

- **PR:** number, URL and branch.
- **Check:** `name`, `link` and `failed_step` from the entry.
- **Error:** the entry's `error_excerpt` (or the better one you found), verbatim, plus `detail` when set.
- **Log file:** the entry's `log_file`, for further Grep and Read.
- **Vitest failure:** compare the failing test with recent source commits (`git log -5 -- <component>`). A source change that was intended makes the test stale: update the test and add a case for the new behavior. Change the source only when the test still states the intended behavior.
- **Task:** find the root cause, fix it in this checkout, run the failing step locally when possible, then report the cause, the fix and the verification result.

Done when every failed check has an entry and a fixer agent. Relay each agent's result. Commit and push only the fixes it reports as verified.

## Next

End with one recommendation: fixes pushed → wait for CI, then `/review-pr` if not yet reviewed, else "recheck CI in about 10 minutes"; a failure the fixers could not verify → name it and the human action needed.
