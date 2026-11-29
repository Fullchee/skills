# PR gate

Only for your own PRs (`pr-gate` prints `mine: true`). The gate makes "reviewed" belong to one commit: the `agent-review` commit status sits on a SHA, so a new push leaves the new head with no status. Draft means "waiting for the AI review"; ready means "the owner's turn".

## 1. Start (before the passes)

- Post `pending` on the head: `gh api repos/<repo>/statuses/<head> -f state=pending -f context=agent-review -f description="Review running"`.
- `personal` and not `draft`: a commit landed after the last review, so run `gh pr ready --undo <number>`. In a repo you don't own, leave a ready PR ready: marking it ready notified teammate reviewers, and flipping it back mid-review confuses them.

## 2. Finish (after the comment)

Use the head after your fix pushes. Fix commits count as reviewed: this run checked them before pushing.

| Verdict | Status | Draft PR |
|---|---|---|
| `Ready to merge` (no unfixed `High`) | `success`, "No unfixed High findings" | `gh pr ready <number>` |
| `Changes needed` | `failure`, "Unfixed High findings: see comment" | Leave it a draft |

- Post it with `gh api repos/<repo>/statuses/<sha> -f state=<state> -f context=agent-review -f description="<description>" -f target_url=<comment URL from step 11>`.
- Push failed: post `failure` on the reviewed head with "Fixes not pushed", and leave it a draft.
- The status is advisory: no ruleset requires it yet.
