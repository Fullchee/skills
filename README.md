# skills

Agent skills, grouped by domain.

| Skill | Group | What it does |
| --- | --- | --- |
| [`address-review`](./skills/citylitics/address-review/SKILL.md) | citylitics | Triage the review comments of this branch's PR, or of a PR or review link: judge each comment, fix the valid ones, commit and push, reply, and resolve the threads. |
| [`ask-devteam`](./skills/citylitics/ask-devteam/SKILL.md) | citylitics | Check Jira tickets, epics and Confluence PRDs for an answer, then draft the question in #devteam with that context via Slack CLI. |
| [`fix-ci`](./skills/citylitics/fix-ci/SKILL.md) | citylitics | Fix a red PR: fetch its failed GCP Cloud Build logs and hand each failure to a fixer agent, asking the human to run `gcloud auth login` when needed. |
| [`explain-change`](./skills/citylitics/explain-change/SKILL.md) | citylitics | Answer a question about changed lines and post the answer as an inline comment on this branch's PR. |
| [`jira`](./skills/citylitics/jira/SKILL.md) | citylitics | Create and update Jira tickets. |
| [`playwright`](./skills/citylitics/playwright/SKILL.md) | citylitics | Generate and run Playwright specs for the current PR's Jira scenarios, capturing screenshots, a trace, and annotated before/after side-by-sides, or a before/after table of DB or API evidence when nothing visible changes (never video). |
| [`playwright-harness`](./skills/citylitics/playwright-harness/SKILL.md) | citylitics | Shared Playwright harness, spec rules and gotchas for the citylitics local stack, read by `playwright` and `repro`. |
| [`push-fixes`](./skills/citylitics/push-fixes/SKILL.md) | citylitics | Shared rules for committing and pushing fixes to a PR or branch safely, read by `review-pr` and `address-review`. |
| [`read-devteam-answers`](./skills/citylitics/read-devteam-answers/SKILL.md) | citylitics | Read only the new replies to a #devteam thread, update the PRD and Jira, and draft a thread reply. Safe to rerun. |
| [`repro`](./skills/citylitics/repro/SKILL.md) | citylitics | Check whether a Jira bug reproduces on the checked-out commit with a throwaway Playwright spec of its expected behaviour, then post the verdict, screenshots, and spec to the ticket. |
| [`review-pr`](./skills/citylitics/review-pr/SKILL.md) | citylitics | [Reviews the PR, branch, or files in two passes: bugs via a provider skill (default built-in `code-review`) and style via `code-style.md` plus per-repo rules in `repos/`, fixes bugs and style issues, commits, pushes, and prints both as tables without posting to GitHub.] |
| [`sync-pr`](./skills/citylitics/sync-pr/SKILL.md) | citylitics | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`update-skill`](./skills/citylitics/update-skill/SKILL.md) | citylitics | Apply a described change to a skill: `/update-skill <skill_name> <change>`. Turns review lessons into `review-pr` rules. |
| [`explain-diff`](./skills/generic/explain-diff/SKILL.md) | generic | Produce a rich, interactive single-file HTML explanation of a diff, branch, or PR, with background, diagrams, code walkthrough, and a quiz. |
| [`handoff`](./skills/generic/handoff/SKILL.md) | generic | Compact the conversation into a handoff doc in the temp directory. Callable by users and agents. Fork of `mattpocock/skills`. |
| [`handoff-orca`](./skills/generic/handoff-orca/SKILL.md) | generic | Run `/handoff` to write a handoff doc to the temp directory, then launch a new Claude Code instance in Orca that reads it. |
| [`handoff-zed`](./skills/generic/handoff-zed/SKILL.md) | generic | Run `/handoff` to write a handoff doc to the temp directory, open a new Zed agent thread pre-filled to read it, and copy its path to the clipboard. |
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
