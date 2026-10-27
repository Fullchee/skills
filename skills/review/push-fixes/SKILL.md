---
name: push-fixes
description: "Shared rules for committing and pushing fixes to a PR or branch safely: worktrees, conventional commits, push once, never force push. Read by `review-pr` and `address-review`; not run on its own."
user-invocable: false
metadata:
  scope: repo
---

# Push fixes

The fix, commit and push loop that `review-pr` and `address-review` share. The calling skill says what to fix and how to group the commits. This skill says where to work and how to ship.

## Steps

1. **Get onto the target branch.**
   - Already on the target branch in the right repo: work in place. Uncommitted changes there: stop and ask. Never stash or discard.
   - Another branch or PR: `git worktree add` on its head branch (`gh pr checkout` inside it for a PR), so the user's checkout stays untouched. Remove the worktree at the end.
   - PR closed or merged: stop.
   - Cross-repo PR (`isCrossRepository`) you cannot push to: still do the work, keep the commits local, and say so.

2. **Commit.** Use conventional commits. Stage only the files you changed (`git add <files>`), never `git add -A`. Make one commit per logical group, as the calling skill groups them.

3. **Push once**, after all commits, so CI runs once: `git push`, or `git push -u origin <branch>` when there is no upstream.

4. **Handle failures.**
   - Failing hook: fix the cause and commit again. Never `--no-verify`.
   - Rejected push (branch behind, or no write access): keep the commits local and report it. Never force push.

5. **Go outward only after the push.** PR comments, replies and resolved threads wait until the push reaches the remote. If the push failed, do not claim the fix is live.

Done when the commits are on the remote branch, or the reason they are not is recorded for the caller's report.
