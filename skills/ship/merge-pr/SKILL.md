---
name: merge-pr
description: "Squash-merge one or more GitHub PRs once CI passes: wait for the checks, update a branch that falls behind its base, then merge, and report why each unmerged PR stopped. Use when asked to merge a PR."
user-invocable: true
argument-hint: "<PR number or URL>..."
---

# Merge PRs

`$SKILL_DIR` is this skill's base directory. If the repo has its own `.claude/skills/merge-pr/SKILL.md`, follow that one instead.

## Steps

1. **Find the checks.** Read the repo's `AGENTS.md` or `CLAUDE.md` for the CI check that must pass. If it names one, pass it as `--check <name>`. Without it, the script waits for the base branch's required checks. If the branch has none, it waits for every check on the head commit.
2. **Run** `$SKILL_DIR/scripts/merge_pr.py <PR>... [--check <name>]` in a background shell, from a checkout of the repo. The PRs merge in the order you give. The script:
   - waits for the checks
   - updates a branch that falls behind its base, then waits for the new CI run
   - squash-merges with the PR title and number as the commit subject

   It gives up on a PR after an hour.
3. **Report** the result after the script exits. For each unmerged PR, give the reason from its last `#<n>: stop (…)` line. Send a failed check to `fix-ci`. A conflict or a missing approval needs a person.
