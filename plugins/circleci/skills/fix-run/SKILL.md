---
name: fix-run
description: "Fix a failed CircleCI run on a branch, `main` included, and follow it until it passes: read the failure report, fix the root cause, push and watch the new run. Use when a push to a repo with `.circleci/config.yml` fails CI, or when the user asks to watch or fix its CircleCI run."
user-invocable: true
argument-hint: "[run ID, run number or CircleCI URL (default: the pushed commit's run)]"
---

# Fix a CircleCI run

Works on a branch's run, with or without a PR. Run every command inside the repo: the CLI reads the project from the git remote.

If `circleci auth me` fails, ask the human to run `! circleci auth login`, then continue. Never ask for a token.

## 1. Find the run

- **Given a run**: use it.
- **Given nothing**: `git fetch origin <branch>`, then `circleci run watch --branch <branch> --sha "$(git rev-parse FETCH_HEAD)"`. `<branch>` is the branch you pushed to, such as `main`, not the worktree's local branch: without `--branch`, the CLI searches only the local branch and finds no run. It blocks for up to 30 minutes, so run it in the background. The first line of its output holds the run ID.

`run watch` exits with the result:

| Exit | Meaning | Next |
| --- | --- | --- |
| 0 | passed | Report it and stop. |
| 1 | failed | Step 2. |
| 6 | cancelled | Report it and stop. Do not rerun: someone cancelled it. |
| 7 | config rejected | Fix what `circleci config validate` reports, then step 4. |
| 8 | timed out | Report the jobs that still run or wait for approval, and stop. |
| other | the command failed | Read its message. For `No run found`, look in `circleci run list --branch <branch>`: a run can register late. |

Before you fix a run you were given, look at `circleci run list --branch <branch> --limit 5`. If a newer run on that branch passed, a later commit already fixed it: name that commit and stop.

## 2. Read the failures

`circleci run get <run ID> --failure-report` prints the output of every failed step. Then:

- **Tests failed**: `circleci testresult list <job ID>` names each failed test. Add `--json` for its message.
- **The report omits the cause**: it cuts long logs. `circleci job output get <job ID> --step-num <N> > <file>` saves the whole step. Grep that file.
- **`## blocked jobs`**: the plan stopped the job, for example because the credits ran out. It has no logs and a rerun fails the same way. Report the reason. Say which commits did not deploy. Then stop.

For each failed job, quote the line that shows the cause before you go to step 3.

## 3. Fix or rerun

- **The code, a test or the config is wrong**: reproduce the failure locally with the command of the failed step, fix the root cause, and run that command again. A retry, a skipped test or a guard around the failing value hides the cause.
- **A test is flaky**: `circleci testresult flaky` lists the known ones. Fix the race in the test or the code.
- **The infrastructure failed** (a network timeout, a lost executor): rerun with `circleci workflow rerun <workflow ID> --from-failed`, once. If it fails the same way, it is not infrastructure. If a deploy or release job failed or partly ran, or if the branch has a newer commit, ask the human first: the rerun can deploy twice or ship old code.

## 4. Push and follow

Commit and push as the `fz:push-fixes` skill says. Then watch the new commit as step 1 says. If it fails, return to step 2. If the same job fails for the same cause after two fixes, stop and report what you tried.

Finish only after the run for your last commit passed, or after you reported why it cannot pass. Report the cause, the fix and the run ID.
