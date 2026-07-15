# skills

Agent skills, grouped by domain.

| Skill | Group | What it does |
| --- | --- | --- |
| [`sync-pr`](./skills/code-review/sync-pr/SKILL.md) | code-review | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`visual-plan`](./skills/code-review/visual-plan/SKILL.md) | code-review | Turn text plans into interactive visual plans with diagrams, file maps, annotated code. |
| [`visual-recap`](./skills/code-review/visual-recap/SKILL.md) | code-review | Turn a PR, branch, commit, or diff into an interactive visual recap. |
| [`walk-example`](./skills/code-review/walk-example/SKILL.md) | code-review | Walk through code or a migration using one concrete example with sample rows. |
| [`django-admin`](./skills/django/django-admin/SKILL.md) | django | Write/edit Django admin code (ModelAdmin, inlines) following house conventions — linked relations, no N+1, `@admin.display`. |
| [`create-tech-debt-ticket`](./skills/jira/create-tech-debt-ticket/SKILL.md) | jira | Create a tech debt Jira feature ticket in the DEV project. |
| [`jira-genie`](./skills/jira/jira-genie/SKILL.md) | jira | Create a Jira Story or Bug under a parent epic in the DEV project. |

## Install

```bash
npx skills@latest add Fullchee/skills
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.
