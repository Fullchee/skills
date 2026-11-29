# PR gate

Only for your own PRs (`pr-gate` prints `mine: true`). [Scheduled runs](#scheduled-runs) start it on its own. The gate makes "reviewed" belong to one commit: the `agent-review` commit status sits on a SHA, so a new push leaves the new head with no status. Draft means "waiting for the AI review"; ready means "the owner's turn".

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

## Scheduled runs

An Orca automation reviews your PRs without being asked. Each run, `scripts/next_pr.py` picks one PR across every `gh` account: open, written by you, in a repo Orca has a checkout of, its head quiet for 15 minutes and with no `agent-review` status (or a `pending` one over an hour old, left by a crashed run). It exits 1 when there is none, so it doubles as the precheck.

```bash
orca automations create --name "Agent review of my PRs" --provider claude \
  --repo name:automation --setup skip --trigger "*/20 * * * *" \
  --precheck "python3 $HOME/.agents/skills/review-pr/scripts/next_pr.py >/dev/null" --precheck-timeout 180 \
  --prompt "Run python3 ~/.agents/skills/review-pr/scripts/next_pr.py. It prints one PR as JSON (url, repo, number, path, account); if it prints nothing, stop. Work in the checkout at path. Run every gh call and review-pr helper with GH_TOKEN=\$(gh auth token --user <account>). Run /review-pr <url> on that one PR only."
```

roborev covers the commits in between: its agent hook makes the session that wrote a commit fix what roborev found.

## Changes to this skill

The installed `/review-pr` (from `main`) reviews every PR, including PRs that change it; never load the reviewer from the PR's branch, or a broken change can approve itself. When a PR adds a gate step the installed version lacks, mark it ready by hand once it is clean.
