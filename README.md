# skills

Agent skills, grouped by domain.

| Skill | Group | What it does |
| --- | --- | --- |
| [`address-pr-comments`](./skills/citylitics/address-pr-comments/SKILL.md) | citylitics | Triage PR review comments not written by you: fix valid ones via ponytail, reply, resolve. |
| [`jira`](./skills/citylitics/jira/SKILL.md) | citylitics | Create and update Jira tickets. |
| [`sync-pr`](./skills/citylitics/sync-pr/SKILL.md) | citylitics | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`playwright-video`](./skills/generic/playwright-video/SKILL.md) | generic | Generate and record a narrated Playwright video for a scenario. |
| [`todo`](./skills/generic/todo/SKILL.md) | generic | Jot an idea into a GitHub issue that carries the skills to run when it is picked up. |

## Install

Any agent, via the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills@latest add Fullchee/skills                                    # all of them
npx skills@latest add https://github.com/Fullchee/skills/tree/main/skills/citylitics   # one group
```

Claude Code, as a plugin (one per group):

```
/plugin marketplace add Fullchee/skills
/plugin install citylitics@fullchee
/plugin install generic@fullchee
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.

## Setup

Install the [lefthook](https://github.com/evilmartians/lefthook) pre-commit hook. It checks that `.claude-plugin/marketplace.json` lists every skill (any directory with a `SKILL.md`).

```bash
brew install lefthook   # or: mise use -g lefthook
lefthook install        # writes .git/hooks/pre-commit
```

The hook runs `scripts/check-plugin-skills.sh` whenever a skill or `marketplace.json` is staged, and fails the commit if the two drift out of sync.
