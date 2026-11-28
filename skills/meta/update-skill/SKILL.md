---
name: update-skill
description: Change an existing skill in this repo from a short description, e.g. turn a review lesson into a `review-pr` rule. Use when asked to update, teach or improve a skill, or when told "the review should have flagged this".
user-invocable: true
argument-hint: "<skill_name> <description of what to change>"
metadata:
  scope: user
---

# Update skill

Apply a described change to one skill. Skills live under `<repo>/skills/<phase>/<skill_name>/`. `<repo>` is `~/personal-projects/skills` or `~/projects/skills`, whichever exists.

Usage: `/update-skill <skill_name> <description of what to change>`

## Steps

1. **Parse the argument.** The first word is the skill name. The rest is the change. Find the skill dir. No match: list close names and ask. No description: use the lesson from the conversation, else ask.
2. **Read the skill.** Read `SKILL.md` and any file it links that the change touches.
3. **State the change** in one sentence.
4. **Pick the file.** Put the change where the skill keeps similar content. Check for a duplicate: sharpen an existing line instead of adding a new one.
5. **Write the change.** Follow the file's style and `writing-for-agents`:
   - One bullet, imperative, active voice.
   - Name the signs the agent can see. Say what the fix looks like.
   - Do not name the PR, ticket or files that prompted it.
6. **`review-pr` only:**
   - A rule for every repo goes in the `rules/` file whose `paths` cover the files it applies to. A rule for one repo goes in `repos/<repo-name>/`. A rule that needs every changed file at once goes in `cross-file.md`. A new rule file needs `paths` frontmatter, plus `domain` when it belongs to the backend or frontend bucket; add a case to `tests/test_review_pr_route_rules.py`.
   - **Mirror it into the write-time rules**, so Claude follows the rule while writing code, not only at review:

     | Review file | Mirror file |
     |---|---|
     | `rules/general.md`, `cross-file.md` | `## Coding` bullets in `~/.local/share/chezmoi/dot_config/opencode/AGENTS.md` |
     | `rules/pytest.md`, `rules/tests.md` | `~/.local/share/chezmoi/dot_claude/rules/tests.md` |
     | other `rules/<name>.md` | `~/.local/share/chezmoi/dot_claude/rules/<name>.md` (new: copy `paths`, drop `domain` and `exclude`) |
     | `repos/watrhub-django/<name>.md` | `~/citylitics/django/main/.claude/rules/local/` file with matching `paths` (`antd.md` for antd) |

   - Phrase the mirror as what to write ("Use `items` on `Menu`"), not what to flag. Drop review-only wording: "flag", "only new lines", severity. Check that the API or pattern exists at the version the repo pins. Update a mirrored line in place when the change sharpens it.
   - Skip the mirror when the rule only makes sense in review, or Claude already writes that way by default. Say so in the report.
7. **Update the README row** in `<repo>/README.md` only if the skill's behavior or description changed.
8. **Commit and push** in `<repo>` with a conventional commit (`docs(<skill_name>): ...`). Stage only the files you changed.
   - A global mirror gets a separate `docs(claude): ...` commit in chezmoi. Its pre-commit hook runs `chezmoi apply`, so run `chezmoi diff` first and copy any home-only edits into the source.
   - The watrhub-django mirror is git-excluded: never commit it.
9. **Report** the change text and the file it went in, plus the mirror file for `review-pr` (or why there is none).
