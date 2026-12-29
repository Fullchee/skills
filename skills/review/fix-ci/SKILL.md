---
name: fix-ci
description: "Fix a red PR: fetch the logs of its failed checks (Cloud Build or GitHub Actions), find each root cause, then fix, rerun and push. Hands CircleCI failures to `circleci:fix-run`. Use when the user asks to fix CI or why CI failed. Also use for build logs or a red PR check, on this branch's PR or a PR number or link."
user-invocable: true
argument-hint: "[PR number or URL (default: this branch's PR)]"
---

# Fix failed CI

If the repo has its own `.claude/skills/fix-ci/SKILL.md`, follow that one instead: this personal skill hides it.

## Repo facts

Read these in the target repo first. A missing file means its default.

- **Failures command**: `docs/agents/ci.md`. It also says how to read that command's output. Default: `<this skill's base directory>/scripts/failed_logs.py [PR]`, read as step 2 says.
- **Check command** and **stale state**: `docs/agents/checks.md`. Stale state is the list of local caches to reset before you suspect the code. Default check command: if `make -n check` succeeds, `make check`, else none. Default stale state: none.

## 1. Fetch the failures

Run the failures command. The default one saves each log under `${TMPDIR:-/tmp}` and prints one JSON object. Branch on `status`:

- **`no_failures`**: no log to fetch. Name the checks in `pending`: they are still running. Name the checks in `skipped`: they failed, but their link is a Cloud Build trigger page, not a build. Then stop.
- **`no_pr`** or **`gh_error`** (exit 2): report `message`. With no PR, go to **CircleCI** below if the repo has `.circleci/config.yml`, else ask for the PR number.
- **`gcloud_auth_required`** (exit 3): ask the human to run `! gcloud auth login` in this session, then rerun. Never run it yourself: only a human can finish its browser consent page.
- **`failures`**: go to step 2. Name the checks in `skipped` in your report, because their logs were not fetched.

A non-zero exit with no JSON is a `gh` or `gcloud` error: report its stderr and stop.

## 2. Read each failure

With a repo failures command, read its output as `docs/agents/ci.md` says. With the default one, every entry in `checks` is one failed check:

- **`kind`**: `cloud_build`, `github_actions`, `circleci` or `unknown`. For `circleci`, go to **CircleCI** below. An `unknown` link has no log: report its name and link.
- **`failed_step`**, **`detail`**: the failed build step or Actions step, and Cloud Build's failure detail.
- **`fetch_error`**: set when `gcloud` or `gh` failed for this check. `PERMISSION_DENIED` means the account cannot read that project: report it, and go on with the other failures.
- **`error_excerpt`**: about 20 lines around the first real error. For Vitest and pytest logs it anchors on the failure summary, not on `ERROR` lines or tracebacks that passing tests log. With no error line, it is the log's tail.
- **`log_file`**: the saved log. Logs are large: if the excerpt is not enough, Grep and Read it.

Make sure that the excerpt shows the cause. If it shows a retry or noise, grep the log file for the earlier error and use that.

### CircleCI

Get onto the PR branch as `push-fixes` step 1 says, then use the `circleci:fix-run` skill. It fixes, pushes and follows the run, so step 3 here covers only the other failed checks. Fix and push those first.

- **With a PR**: pass it the `link` of a failed check. Checks whose links share a workflow ID are one run: pass one link per workflow.
- **With no PR**: pass it nothing. It finds the run of the pushed commit.
- **Skill not available**: ask the human to run `/plugin install circleci@fz --scope project`, then stop.

## 3. Fix

Get onto the PR branch as `push-fixes` step 1 says, then:

1. **Find the cause.** Suspect state before code. If the failed check fails locally too, reset each item in the stale state list and rerun before you edit anything. A failure that survives the resets is in the code. A failing test can be stale: compare it with recent commits to the code it tests (`git log -5 -- <file>`). If the code change was intended, update the test and add a case for the new behavior. If the test still states the intended behavior, change the code. Fix the root cause. A retry, a skipped test or check, or a guard around the failing value hides it.
2. **Fix it.** Then grep for the same pattern elsewhere and fix every instance. Rerun the failed check, then run the check command before pushing, because one fix can break another check.
3. **Commit and push** as the `push-fixes` skill says. The commit subject names the root cause, not the symptom: `fix(chat): reducer dropped the retry state on reconnect`, not `fix: chat test fails`.

Fix the failures yourself, one after another, because they usually share one cause. If two or more failures are in unrelated code, start one `general-purpose` agent per failure, all in one message so they run in parallel. Each prompt is self-contained and carries:

- **PR**: number, URL and branch.
- **Check**: its name, link and failed step.
- **Error**: the excerpt (or the better one you found), verbatim. Add `detail` if it is set.
- **Log file**: for further Grep and Read.
- **Task**: steps 1 and 2 above, with the stale state list and check command. Report the cause, the fix and the rerun result. Do not commit or push.

Then commit only the fixes whose rerun passed.

At the end, every failure is fixed and pushed, or reported with its cause.
