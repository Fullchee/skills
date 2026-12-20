---
name: push-fixes
description: "Shared rules for committing and pushing fixes to a PR or branch safely: worktrees, conventional commits, push once, never force push. Read by `review-pr`, `fix-ci` and `address-review`. Not run on its own."
user-invocable: false
metadata:
  scope: repo
---

# Push fixes

The fix, commit and push loop that `review-pr`, `fix-ci` and `address-review` share. The calling skill says what to fix and how to group the commits. This skill says where to work and how to ship.

## Repo facts

Read these in the target repo before step 1. A missing file means its default.

- **`<repo>`**: `gh repo view --json nameWithOwner --jq .nameWithOwner`. When that fails (a cloud session's `origin` can be a proxy URL), use the `owner/repo` that `AGENTS.md` names.
- **Setup command** for a new worktree: `docs/agents/worktrees.md`. Default: none.
- **Check command**: `docs/agents/checks.md`. Default: `make check` when `make -n check` succeeds, else none. With none, say in the report that nothing ran.

## Steps

1. **Get onto the target branch.**
   - Already on the target branch in the right repo: work in place. Uncommitted changes there: stop and ask. Never stash or discard.
   - Branch already checked out in another worktree (`git worktree list`): work there, with the same rule for uncommitted changes.
   - Another branch or PR: `git worktree add --detach <path>`, then `git fetch origin <branch>`, `git switch <branch>` and `git merge --ff-only origin/<branch>` (for a PR, its head branch from `gh api repos/<repo>/pulls/<n> --jq .head.ref`) inside it, so the user's checkout stays untouched. Run the setup command in it before editing, so the check command and the hooks work. After the push succeeds, remove it. If the push fails, keep it.
   - PR closed or merged: stop.
   - Cross-repo PR (`isCrossRepository`) you cannot push to: still do the work, keep the commits local, and say so.

2. **Commit.** Use conventional commits. Stage only the files you changed (`git add <files>`), never `git add -A`. Make one commit per logical group, as the calling skill groups them.

3. **Push once**, after all commits, so CI runs once: `git push`. If the branch has no upstream, use `git push -u origin <branch>`.

4. **Handle failures.**
   - Failing hook: fix the cause and commit again. Never `--no-verify`.
   - Rejected push, branch behind: merge, never rebase or force push. Run `git fetch origin <branch>` and `git merge FETCH_HEAD`. If the PR also conflicts with its base (`gh api repos/<repo>/pulls/<n> --jq .mergeable` is `false`), do the same with the base. Group a function change with its import. For each conflict, state what HEAD holds and what the other side holds. Then say which you keep or combine, and why, from both sides' recent commits. Resolve every conflict, run the check command, then commit with the subject `chore: merge <branch or base> at <short sha>` and a body listing each resolution and its reason. Then push once. When a conflict needs a product or design decision, `git merge --abort` and report your analysis instead. Tell the caller which commits the branch merge brought in (`git log --oneline HEAD..FETCH_HEAD`, run before that merge), because nobody reviewed them.
   - Rejected push, no write access: keep the commits local and report it.

5. **Go outward only after the push.** PR comments, replies and resolved threads wait until the push reaches the remote. If the push failed, do not claim the fix is live.

The skill is done when the commits are on the remote branch. Otherwise, it is done when the caller's report records why they are not.
