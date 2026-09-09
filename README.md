# skills

Agent skills, grouped by domain.

| Skill | Group | What it does |
| --- | --- | --- |
| [`confluence`](./skills/atlassian/confluence/SKILL.md) | atlassian | Read Confluence pages (including inline and footer comments) via the REST v2 API. |
| [`jira`](./skills/atlassian/jira/SKILL.md) | atlassian | Create and update Jira tickets. |
| [`pr-comment`](./skills/code-review/pr-comment/SKILL.md) | code-review | Triage PR review comments not written by you: fix valid ones via ponytail, reply, resolve. |
| [`sync-pr`](./skills/code-review/sync-pr/SKILL.md) | code-review | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`walk-me-through-example`](./skills/code-review/walk-me-through-example/SKILL.md) | code-review | Walk through code or a migration using one concrete example with sample rows. |
| [`i-have-adhd`](./skills/personal/i-have-adhd/SKILL.md) | personal | Shape output for an ADHD reader: lead with the next action, number steps, restate state, suppress tangents. |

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
