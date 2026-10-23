---
name: update-skill
description: Change an existing skill in this repo from a short description, e.g. turn a review lesson into a `review-pr` rule. Use when asked to update, teach or improve a skill, or when told "the review should have flagged this".
user-invocable: true
argument-hint: "<skill_name> <description of what to change>"
metadata:
  scope: user
---

# Update skill

Apply a described change to one skill. Skills live under `/Users/fullchee/personal-projects/skills/skills/{citylitics,generic}/<skill_name>/`.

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
6. **`review-pr` only:** a rule for every repo goes in `code-style.md`. A rule for one repo goes in `repos/<repo-name>.md`.
7. **Update the README row** in `/Users/fullchee/personal-projects/skills/README.md` only if the skill's behavior or description changed.
8. **Commit and push** in `/Users/fullchee/personal-projects/skills` with a conventional commit (`docs(<skill_name>): ...`). Stage only the files you changed.
9. **Report** the change text and the file it went in.
