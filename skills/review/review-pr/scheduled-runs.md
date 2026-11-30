# Scheduled runs

One-time setup for the Orca automation that runs `/review-pr` on your PRs without being asked. Each run, `scripts/next_pr.py` picks one PR across every `gh` account: open, written by you, in a repo Orca has a checkout of, its head quiet for 15 minutes, not in the ledger, and with no `agent-review` status (or a `pending` one over two hours old, left by a crashed run). It exits 1 when there is none, so it doubles as the precheck.

```bash
orca automations create --name "Agent review of my PRs" --provider claude \
  --repo name:automation --setup skip --trigger "*/20 * * * *" \
  --precheck "python3 $HOME/.agents/skills/review-pr/scripts/next_pr.py >/dev/null" --precheck-timeout 180 \
  --prompt "Run python3 ~/.agents/skills/review-pr/scripts/next_pr.py. It prints one PR as JSON; if it prints nothing, stop. Work in the checkout at its path and run /review-pr <url> on that one PR only."
```
