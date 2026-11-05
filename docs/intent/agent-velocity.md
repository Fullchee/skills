# Intent: agent velocity and evals

Confirmed 2026-11-05.

- **Outcome:** faster Jira-ticket-to-merged-PR with agents. Evals show which skills and instructions actually help.
- **User:** me first. The team later, through shared rules in `devteam-devops`.
- **Why now:** new models keep shipping. Some rules may cost context without adding value. I blanked two in `django/main` on that hunch, with no proof yet.
- **Success:**
  - any measurable speedup, against a baseline of current tickets
  - faster verifying and understanding of changes
  - PRs reviewers can take in faster: smaller, explained and already verified
  - proof, either way, about the blanked rules
- **First experiment:** the committed lifecycle and `jira-scenario-writing` rules vs. blank.
- **Constraint:** cheap runs, started by hand when a model ships or after a big edit. Not in CI.
- **In scope:**
  - skills that need the local app (`playwright`, `repro`, `verify-changes`)
  - skills that call Slack, Jira or GCP, with fake inputs. Never write to real services from an eval.
  - skills that call services accept saved input (e.g. `/fix-ci --log build.log`), so evals test their judgment directly
- **Out of scope for now:**
  - team rollout
  - deciding `review-pr` vs. `/code-review` first; it is one experiment, not a blocker

## Research

- [LLM code review evals](../research/llm-code-review-evals.md)
- [Citylitics instruction evals](../research/citylitics-instruction-evals.md)
- [Code factory](../research/code-factory.md)

## Next steps

1. Run the baseline metrics script from `code-factory.md`.
2. Canary cases: do eval runs load project rules, and can they reach `localhost:3000`?
3. Blanked-rules eval.
