---
name: update-review-pr
description: Change the `review-pr` skill from a short description, e.g. turn a review lesson into a rule. Human-invoked only.
user-invocable: true
disable-model-invocation: true
argument-hint: "<description of what to change>"
metadata:
  scope: user
---

# Update review-pr

Apply a described change to the `review-pr` skill. It lives at `<repo>/skills/review/review-pr/`. `<repo>` is `~/personal-projects/skills` or `~/projects/skills`, whichever exists.

Usage: `/update-review-pr <description of what to change>`

## Steps

1. **Parse the argument.** The whole argument is the change. None given: use the lesson from the conversation, else ask.
2. **Read the skill.** Read `SKILL.md` and any file it links that the change touches.
3. **State the change** in one sentence.
4. **Pick the file.** Put the change where the skill keeps similar content. Check for a duplicate: sharpen an existing line instead of adding a new one.
   - A rule for every repo goes in the `rules/` file whose `paths` cover the files it applies to.
   - A rule for one repo goes in `repos/<repo-name>/`.
   - A rule that needs every changed file at once goes in `cross-file.md`.
   - A new rule file needs `paths` frontmatter, plus `domain` when it belongs to the backend or frontend bucket. Add a case to `tests/test_review_pr_route_rules.py`.
5. **Write the change.** Follow the file's style and `writing-for-agents`:
   - One bullet, imperative, active voice.
   - Name the signs the agent can see. Say what the fix looks like.
   - Do not name the PR, ticket or files that prompted it.
6. **Update the README row** for `review-pr` in `<repo>/README.md` only if its behavior or description changed.
7. **Commit and push** in `<repo>` with a conventional commit (`docs(review-pr): ...`). Stage only the files you changed.
8. **Report** the change text and the file it went in.
