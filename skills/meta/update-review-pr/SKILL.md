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
6. **Mirror it into the write-time rules**, so Claude follows the rule while writing code, not only at review. Edit the mirror file that matches the review file:

   | Review file | Mirror file |
   |---|---|
   | `rules/general.md`, `cross-file.md` | `## Coding` bullets in `~/.local/share/chezmoi/dot_config/opencode/AGENTS.md` |
   | `rules/pytest.md`, `rules/tests.md` | `~/.local/share/chezmoi/dot_claude/rules/tests.md` |
   | other `rules/<name>.md` | `~/.local/share/chezmoi/dot_claude/rules/<name>.md` (new: copy `paths`, drop `domain` and `exclude`) |
   | `repos/watrhub-django/<name>.md` | `~/citylitics/django/main/.claude/rules/local/` file with matching `paths` (`antd.md` for antd) |

   - Phrase it as what to write ("Use `items` on `Menu`"), not what to flag. Drop review-only wording: "flag", "only new lines", severity.
   - Check that the API or pattern exists at the version the repo pins.
   - Skip the mirror when the rule only makes sense in review, or Claude already writes that way by default. Say so in the report.
   - Update the mirrored line in place when the change sharpens an existing review rule.
7. **Update the README row** for `review-pr` in `<repo>/README.md` only if its behavior or description changed.
8. **Commit and push** with conventional commits, staging only the files you changed (`git commit -- <paths>`):
   - `<repo>`: `docs(review-pr): ...`.
   - chezmoi, for a global mirror: a separate `docs(claude): ...` commit. Its pre-commit hook runs `chezmoi apply`, so run `chezmoi diff` first and copy any home-only edits into the source.
   - The watrhub-django mirror is git-excluded: never commit it.
9. **Report** the change text, the review file and the mirror file (or why there is none).
