---
name: address-review
description: Triage a GitHub PR's review comments, from this branch's PR or from a PR/review link (e.g. https://github.com/org/repo/pull/123#pullrequestreview-456). Judge each comment, fix the valid ones, commit and push, reply, and resolve the threads that are addressed. Use when the user asks to address/triage/work through PR feedback, respond to reviewers, or resolve PR comments, or pastes a PR/review URL.
user-invocable: true
argument-hint: "[github PR, review or comment url (default: this branch's PR)]"
---

# Address a PR review

Work through every comment of one review, one comment, or the whole PR: decide if it is valid, fix it, push, reply, resolve. With no argument the target is this branch's PR. A link targets any PR, review or comment.

Comments the user wrote themselves (notes to self on their own PR) count. Two kinds are skipped:

- **`[no-bot]` prefix**: meant for a human. Leave it alone.
- **`🤖` prefix**: a reply this skill posted earlier. Replies go out under the user's login, so the marker is the only way to tell them from the user's own comments.

With no link, address only **review comments**: comments that ask for a change, raise a problem or ask a question. Ignore **context comments**: comments that explain or add background to the PR (what a change does, why it was made, screenshots, testing notes, links, a changelog). Context comments need no fix, no reply and no resolve. Doubt: treat the comment as a review comment.

## Steps

All GitHub I/O goes through `scripts/threads.py` (relative to this skill's base directory); its header documents every subcommand and output.

### 1. Resolve the target

```bash
scripts/threads.py target [URL]   # → {owner, repo, number, kind, id, whole_pr}
```

No URL means this branch's PR. Exit 2 means no PR for this branch or a link it can't read: show the user its message and stop. A **whole PR** target (`whole_pr: true`) covers every review comment on it (see above). `$OWNER`, `$REPO` and `$NUMBER` below are its fields.

### 2. Get onto the PR's branch

```bash
gh pr view $NUMBER -R $OWNER/$REPO --json headRefName,headRepositoryOwner,isCrossRepository,state
```

Follow step 1 of [push-fixes](../push-fixes/SKILL.md). A cross-repo PR you can't push to: still triage and reply, but keep fixes local.

### 3. Fetch the threads

```bash
scripts/threads.py fetch [URL]    # same URL as step 1
```

It returns `threads`, `pending_resolve`, `general_comments` and `review_body`, already filtered:

- **Threads**: drops resolved ones, ones outside the review or comment the link names, ones with only skipped comments, and ones whose last comment is our `🤖` reply (nothing new since). Skipped comments stay in a kept thread as context.
- **Pending resolve**: threads an earlier run replied to with `--resolve` but stopped before resolving. Resolve each now (step 7).
- **General PR comments** (whole-PR targets only): drops skipped ones and the ones an earlier `🤖` reply names on a `re:` line. Each has a `url`. General comments have no resolve: skip step 7 for them.
- **Review body** (review links only): `{body, url}`, the summary written when submitting the review, or null once a `🤖` reply names it. Treat any concrete requests in it as extra items, replied to as general comments.

With no link, drop context comments now, thread or general. Judge by content, not author: the PR author often explains a change in a thread too. Keep a thread when any comment in it is a review comment. List the dropped comments in the final report.

Nothing to triage: say so and stop.

### 4. Triage each thread

Read the comment, the file and the surrounding code (the current file, not just `diffHunk`, which may be stale). Decide:

- **Valid**: real bug, correctness or security issue, reasonable style or simplification request, a legitimate question that exposes a gap.
- **Not valid**: already handled, out of scope, based on a misreading, or contradicts the repo's conventions. Say why with evidence from the code.
- **Needs the user**: a product or design call, or a question only they can answer. Don't guess; leave the thread open and list it in the final report.

Think before acting: state the verdict and one-line reason for each thread, then act. Group threads that share one fix.

### 5. Fix, commit, push

One commit per fix (or per group of threads sharing one), minimal change, matching surrounding code. Run the repo's tests or linters for the touched code when cheap. Commit and push as [push-fixes](../push-fixes/SKILL.md) steps 2–4 say. Don't reply or resolve a thread whose fix did not reach the remote.

### 6. Reply

Fixed: say what changed and cite the short SHA. Not fixed: say why, briefly and without defensiveness.

```bash
scripts/threads.py reply $OWNER/$REPO $NUMBER --to $DATABASE_ID --body "<reply>" [--resolve $THREAD_ID]   # thread
scripts/threads.py reply $OWNER/$REPO $NUMBER --general --re $URL [--re $URL …] --body "<reply>"         # general comments or review body
```

The script adds the `🤖 ` prefix so later runs skip the reply. Reply to the thread's first comment only, unless a later comment raises something new. Pass `--resolve` when step 7 says to resolve the thread: the script marks the reply, then resolves, so a run that stops in between finishes it next time. For a general reply, pass `--re` with the `url` of each comment (or the review body) it answers; a comment no reply names comes back next run.

### 7. Resolve

Resolve a thread only if it is addressed: fixed and pushed, or the reply fully answers it. That includes threads the user started. Leave it open if you disagree and want the reviewer to weigh in, or it needs the user (e.g. a question only they can answer).

Resolve with `reply --resolve`, or for a `pending_resolve` thread:

```bash
scripts/threads.py resolve $THREAD_ID   # → STATUS=resolved or STATUS=forbidden
```

`STATUS=forbidden` means no write/triage access on the repo, expected on repos you don't own. Report it and move on.

### 8. Report

A table: thread (`path:line`), reviewer, verdict, action (commit SHA or reason), resolved yes/no. Call out anything left open and why, and any unpushed commits.

## Gotchas

- Two IDs that are not interchangeable: replying needs the comment's numeric `databaseId`, resolving needs the thread's `threadId` (GraphQL node ID).
- Replying and resolving are outward-facing. Do them only after the fix is pushed.
