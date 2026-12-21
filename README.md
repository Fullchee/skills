# skills

Agent skills, grouped by software development lifecycle phase: plan, build, verify, review, ship, meta.

Browse them, with a map of how they connect, at <https://fullchee.github.io/skills/>. The site source is in [`site/`](./site).

| Skill | Phase | What it does |
| --- | --- | --- |
| [`research-before-asking-devteam`](./skills/plan/research-before-asking-devteam/SKILL.md) | plan | Check Jira tickets, epics and Confluence PRDs for an answer, then draft the question in #devteam with that context via Slack CLI. |
| [`jira`](./skills/plan/jira/SKILL.md) | plan | Create and update Jira tickets. |
| [`read-devteam-answers`](./skills/plan/read-devteam-answers/SKILL.md) | plan | Read only the new replies to a #devteam thread, update the PRD and Jira, and draft a thread reply. Safe to rerun. |
| [`repro`](./skills/plan/repro/SKILL.md) | plan | Check whether a Jira bug reproduces on the checked-out commit with a throwaway Playwright spec of its expected behaviour, then post the verdict, screenshots, and spec to the ticket. |
| [`grilling`](./skills/plan/grilling/SKILL.md) | plan | Matt Pocock's `grilling`, asked through clickable choices with a guessed answer for each question, like `interview-me`. |
| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot an idea into a GitHub issue that carries the skills to run when it is picked up. |
| [`research`](./skills/plan/research/SKILL.md) | plan | Investigate a question against primary sources in a background agent, then put the findings on the issue or PR, or in a repo note if the question comes back. |
| [`domain-modeling`](./skills/plan/domain-modeling/SKILL.md) | plan | Build and sharpen the domain model: `GLOSSARY.md` terms and ADRs. Copy of `mattpocock/skills`. |
| [`triage`](./skills/plan/triage/SKILL.md) | plan | Move issues through triage roles and labels, verify, and write agent briefs. Copy of `mattpocock/skills`. |
| [`handoff`](./skills/build/handoff/SKILL.md) | build | Compact the conversation into a handoff doc in the temp directory. Callable by users and agents. Fork of `mattpocock/skills`. |
| [`handoff-orca`](./skills/build/handoff-orca/SKILL.md) | build | Run `/handoff` to write a handoff doc to the temp directory, then launch a new Claude chat (Opus by default, Sonnet on request, bypass permissions) in Orca's chat UI that reads it. |
| [`hex-vocabulary`](./skills/build/hex-vocabulary/SKILL.md) | build | Add a "replace work tree with worktree" rule to Hex's dictation vocabulary file in the chezmoi repo, commit it, apply it, and report what changed. |
| [`wizard`](./skills/build/wizard/SKILL.md) | build | Generate an interactive bash wizard that walks a human through steps only they can do, from a shfmt- and shellcheck-clean template. Fork of `mattpocock/skills`. |
| [`tdd`](./skills/build/tdd/SKILL.md) | build | Test-driven development: red, green, refactor. Copy of `mattpocock/skills`. |
| [`diagnosing-bugs`](./skills/build/diagnosing-bugs/SKILL.md) | build | Diagnosis loop for hard bugs and performance regressions. Copy of `mattpocock/skills`. |
| [`codebase-design`](./skills/build/codebase-design/SKILL.md) | build | Shared vocabulary for designing deep modules. Copy of `mattpocock/skills`. |
| [`improve-codebase-architecture`](./skills/build/improve-codebase-architecture/SKILL.md) | build | Scan for deepening opportunities, report them as HTML, then grill through the chosen one. Copy of `mattpocock/skills`. |
| [`ui-copy`](./skills/build/ui-copy/SKILL.md) | build | Write or change user-visible strings: titles, labels, errors, empty states and accessibility labels. |
| [`playwright`](./skills/verify/playwright/SKILL.md) | verify | Generate and run Playwright specs for the current PR's Jira scenarios, capturing screenshots, a trace, and annotated before/after side-by-sides, or a before/after table of DB or API evidence when nothing visible changes (never video). |
| [`playwright-harness`](./skills/verify/playwright-harness/SKILL.md) | verify | Shared Playwright harness, spec rules and gotchas for the citylitics local stack, read by `playwright` and `repro`. |
| [`url`](./skills/verify/url/SKILL.md) | verify | Give the localhost:3000 URL where a component, modal or feature is visible, and open it in a browser signed in as a local user. |
| [`address-review`](./skills/review/address-review/SKILL.md) | review | Triage the review comments of this branch's PR, or of a PR or review link: judge each comment, fix the valid ones, commit and push, reply, and resolve the threads. |
| [`explain-change`](./skills/review/explain-change/SKILL.md) | review | Answer a question about changed lines and post the answer as an inline comment on this branch's PR. |
| [`eli5-diff`](./skills/review/eli5-diff/SKILL.md) | review | Explain a diff, branch, or PR like I'm five in an 8-line chat overview, then dig deeper one layer at a time on request. |
| [`explain-diff`](./skills/review/explain-diff/SKILL.md) | review | Produce a rich, interactive single-file HTML explanation of a diff, branch, or PR, with background, diagrams, code walkthrough, and a quiz. |
| [`fix-ci`](./skills/review/fix-ci/SKILL.md) | review | Fix a red PR: fetch its failed GCP Cloud Build logs and hand each failure to a fixer agent, asking the human to run `gcloud auth login` when needed. |
| [`push-fixes`](./skills/review/push-fixes/SKILL.md) | review | Shared rules for committing and pushing fixes to a PR or branch safely, read by `review-pr` and `address-review`. |
| [`review-pr`](./skills/review/review-pr/SKILL.md) | review | [Reviews the PR, branch, or files in two passes: bugs via a provider skill (default built-in `code-review`) and style via path-scoped rules in `rules/` and the target repo's `.claude/rules/` (one sub-agent per backend/frontend bucket, so each reads only its own files and rules), fixes bugs and style issues, commits, pushes, and prints both as tables without posting to GitHub.] |
| [`close-orca-tab`](./skills/ship/close-orca-tab/SKILL.md) | ship | Close the Orca terminal tab Claude runs in, once the work is finished and pushed. |
| [`sync-pr`](./skills/ship/sync-pr/SKILL.md) | ship | Ensure a `.plans/` file exists for the branch, then create/update the PR description. |
| [`create-pr`](./skills/ship/create-pr/SKILL.md) | ship | Open or update a PR from the branch: fill the repo's PR template (or a default), link the GitHub issue, and publish it with `scripts/pr_body.py`. |
| [`merge-pr`](./skills/ship/merge-pr/SKILL.md) | ship | Wait for CI, update a branch that falls behind its base, then squash-merge each PR and report why any stopped. |
| [`update-skill`](./skills/meta/update-skill/SKILL.md) | meta | Apply a described change to a skill: `/update-skill <skill_name> <change>`. Turns review lessons into `review-pr` rules and mirrors them into write-time rules. |
| [`writing-for-agents`](./skills/meta/writing-for-agents/SKILL.md) | meta | Style guide for skills, `AGENTS.md` and `CLAUDE.md`. Copy of `mattpocock/skills`. |
| [`retro`](./skills/meta/retro/SKILL.md) | meta | Retrospective on a coding session: suggest changes to the agent's environment. Copy of `mattpocock/skills`. |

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
/plugin install hooks@fullchee
/plugin install workflows@fullchee   # implement-tickets
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.

The `workflows` plugin ships `implement-tickets`. The other Claude Code workflows, with their helper scripts, install from a checkout of this repo:

```bash
mise run install-workflows   # copies the committed workflows/ into ~/.claude/workflows
```

The `SessionEnd` hook in this repo runs it again through `mise run update-skills`.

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
