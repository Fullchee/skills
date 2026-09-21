# skills

Agent skills, grouped by domain.

| Skill | Group | What it does |
| --- | --- | --- |
| [`jira`](./skills/atlassian/jira/SKILL.md) | atlassian | Create and update Jira tickets. |
| [`address-pr-comments`](./skills/code-review/address-pr-comments/SKILL.md) | code-review | Triage PR review comments not written by you: fix valid ones via ponytail, reply, resolve. |
| [`narrated-playwright-video`](./skills/code-review/narrated-playwright-video/SKILL.md) | code-review | Generate and record a narrated Playwright video for a scenario. |
| [`sync-pr`](./skills/code-review/sync-pr/SKILL.md) | code-review | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`todo`](./skills/planning/todo/SKILL.md) | planning | Jot an idea into a GitHub issue that carries the skills to run when it is picked up. |

## Install

Any agent, via the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills@latest add Fullchee/skills                                    # all of them
npx skills@latest add https://github.com/Fullchee/skills/tree/main/skills/atlassian   # one group
```

Claude Code, as a plugin:

```
/plugin marketplace add Fullchee/skills
/plugin install fullchee-skills@fullchee
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.

## Setup

Install the [lefthook](https://github.com/evilmartians/lefthook) pre-commit hook. It checks that `.claude-plugin/plugin.json` lists every skill (any directory with a `SKILL.md`).

```bash
brew install lefthook   # or: mise use -g lefthook
lefthook install        # writes .git/hooks/pre-commit
```

The hook runs `scripts/check-plugin-skills.sh` whenever a skill or `plugin.json` is staged, and fails the commit if the two drift out of sync.
