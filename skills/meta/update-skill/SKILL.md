---
name: update-skill
description: Change one of the user's own skills, from any repo. Use when asked to update, teach or improve a skill.
user-invocable: true
argument-hint: "<skill_name> <description of what to change>"
metadata:
  scope: user
---

# Update skill

Skills live under `<repo>/skills/<phase>/<skill_name>/`. `<repo>` is `~/personal-projects/skills` or `~/projects/skills`, whichever exists.

1. **Write the change** with `writing-for-agents`, next to similar content. Sharpen an existing line before you add a new one. State the general rule, without the PR, ticket or files that prompted it.
2. **Update the skill's row** in `<repo>/README.md` if its behavior or description changed.
3. **Commit and push** in `<repo>`, not the repo you started in. Stage only the files you changed.
