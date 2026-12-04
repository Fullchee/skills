# skills

The personal skills (handoff, wizard, address-review, explain-diff and others) moved to Fullchee/home on 2026-12-03. The rest move to WatrHub/home in #20.

Agent skills, grouped by software development lifecycle phase: plan, verify, review, ship.

| Skill | Phase | What it does |
| --- | --- | --- |
| [`research-before-asking-devteam`](./skills/plan/research-before-asking-devteam/SKILL.md) | plan | Check Jira tickets, epics and Confluence PRDs for an answer, then draft the question in #devteam with that context via Slack CLI. |
| [`jira`](./skills/plan/jira/SKILL.md) | plan | Create and update Jira tickets. |
| [`read-devteam-answers`](./skills/plan/read-devteam-answers/SKILL.md) | plan | Read only the new replies to a #devteam thread, update the PRD and Jira, and draft a thread reply. Safe to rerun. |
| [`repro`](./skills/plan/repro/SKILL.md) | plan | Check whether a Jira bug reproduces on the checked-out commit with a throwaway Playwright spec of its expected behaviour, then post the verdict, screenshots, and spec to the ticket. |
| [`playwright`](./skills/verify/playwright/SKILL.md) | verify | Generate and run Playwright specs for the current PR's Jira scenarios, capturing screenshots, a trace, and annotated before/after side-by-sides, or a before/after table of DB or API evidence when nothing visible changes (never video). |
| [`playwright-harness`](./skills/verify/playwright-harness/SKILL.md) | verify | Shared Playwright harness, spec rules and gotchas for the citylitics local stack, read by `playwright` and `repro`. |
| [`url`](./skills/verify/url/SKILL.md) | verify | Give the localhost:3000 URL where a component, modal or feature is visible, and open it in a browser signed in as a local user. |
| [`fix-ci`](./skills/review/fix-ci/SKILL.md) | review | Fix a red PR: fetch its failed GCP Cloud Build logs and hand each failure to a fixer agent, asking the human to run `gcloud auth login` when needed. |
| [`push-fixes`](./skills/review/push-fixes/SKILL.md) | review | Shared rules for committing and pushing fixes to a PR or branch safely, read by `review-pr` and `address-review`. |
| [`review-pr`](./skills/review/review-pr/SKILL.md) | review | [Reviews the PR, branch, or files in two passes: bugs via a provider skill (default built-in `code-review`) and style via path-scoped rules in `rules/` and `repos/` (one sub-agent per backend/frontend bucket, so each reads only its own files and rules), fixes bugs and style issues, commits, pushes, and prints both as tables without posting to GitHub.] |
| [`review-pr-no-changes`](./skills/review/review-pr-no-changes/SKILL.md) | review | Run `/review-pr` read-only: report findings without editing, committing, pushing or commenting. Human-invoked only. |
| [`sync-pr`](./skills/ship/sync-pr/SKILL.md) | ship | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |

## Install

Any agent, via the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills@latest add Fullchee/skills                                    # all of them
npx skills@latest add https://github.com/Fullchee/skills/tree/main/skills/review   # one phase
```

Claude Code, as a plugin (one per phase):

```
/plugin marketplace add Fullchee/skills
/plugin install plan@fullchee
/plugin install build@fullchee
/plugin install verify@fullchee
/plugin install review@fullchee
/plugin install ship@fullchee
/plugin install meta@fullchee
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.

## Setup

Install the [lefthook](https://github.com/evilmartians/lefthook) pre-commit hook. It keeps `.claude-plugin/marketplace.json` and the table above listing every skill (any directory with a `SKILL.md`).

```bash
brew install lefthook   # or: mise use -g lefthook
lefthook install        # writes .git/hooks/pre-commit
```

The hook runs `scripts/check_plugin_skills.py` whenever a skill, `marketplace.json`, or this README is staged. On drift it prompts you in the terminal — add the skill, drop the stale entry, confirm a move — then rewrites both files and stages them into the commit you were already making. A new group also gets a plugin entry and a `/plugin install` line.

Answer `n` to any prompt and the commit fails instead, so nothing is edited behind your back.

```bash
uv run scripts/check_plugin_skills.py          # same prompts, outside a commit
uv run scripts/check_plugin_skills.py --check  # report only, never prompts (CI)
```

Without a terminal it falls back to `--check`, so it still fails loudly in CI rather than hanging.
