# PR gate

Only when `pr-gate` prints `mine`. The `agent-review` commit status sits on one SHA, so a new push leaves the new head with none. Draft means "waiting for the AI review"; ready means "the owner's turn". Post every status with `$SKILL_DIR/scripts/review_helpers.py set-status <repo> <sha> <state> "<description>" [--target-url <url>]`.

## Start (before the passes)

- Post `pending` on the head with "Review running".
- `personal`, not `draft` and `status` is not `success`: run `gh pr ready --undo <number>`, so the PR stays a draft until this review finishes. When not `personal`, leave a ready PR ready: marking it ready notified teammate reviewers, and flipping it back mid-review confuses them.

## Finish (after the comment)

Use the head after your fix pushes. Fix commits count as reviewed: this run checked them before pushing.

| Verdict | Status | Draft PR |
|---|---|---|
| `Ready to merge` | `success`, "No unfixed High findings" | `gh pr ready <number>` |
| `Changes needed` | `failure`, "Unfixed High findings: see comment" | Leave it a draft |

- Pass `--target-url` the URL `upsert-comment` printed.
- Push failed: post `failure` on the reviewed head with "Fixes not pushed", and leave it a draft.

Scheduled runs pick PRs with `scripts/next_pr.py`; setup is in [scheduled-runs.md](scheduled-runs.md).

## Changes to this skill

The installed `/review-pr` (from `main`) reviews every PR, including PRs that change it; never load the reviewer from the PR's branch, or a broken change can approve itself. When a PR adds a gate step the installed version lacks, mark it ready by hand once it is clean.
