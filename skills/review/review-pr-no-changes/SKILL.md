---
name: review-pr-no-changes
description: Run `/review-pr` as a read-only review, with no edits, commits, pushes or GitHub comments. Human-invoked only.
user-invocable: true
disable-model-invocation: true
argument-hint: "[PR number | PR comment URL | branch | local | <files/dirs>...] [--provider <skill>] [--base <branch>]"
metadata:
  scope: repo
---

# Review PR, no changes

Invoke the `review-pr` skill with this skill's arguments unchanged, and tell it to change nothing:

- Run steps 1–6 as written: resolve, review, merge and verify.
- Skip steps 7–11. Edit no files, make no commits, push nothing and post nothing to GitHub.
- In step 12, put every kept finding in the Not fixed table. Start Reason not fixed with `⚠️ Not fixed: review only`, and give the fix in Suggested fix.
- Omit the Bugs and Style tables. Set `Domain docs:` to `not checked`.
