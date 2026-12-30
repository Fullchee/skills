# skills

Agent skills, grouped by software development lifecycle phase: plan, build, verify, review, ship, meta.

Browse them, with a map of how they connect, at <https://fullchee.github.io/skills/>. The site source is in [`site/`](./site).

| Skill | Phase | What it does |
| --- | --- | --- |
| [`grilling`](./skills/plan/grilling/SKILL.md) | plan | Matt Pocock's `grilling`, asked through clickable choices with a guessed answer for each question, like `interview-me`. Attacks the premise first when the evidence is against it. Ends with a `/goal` line to paste when a command can prove the work is done. |
| [`domain-modeling`](./skills/plan/domain-modeling/SKILL.md) | plan | Build and sharpen the domain model: `GLOSSARY.md` terms and ADRs. Copy of `mattpocock/skills`. |
| [`playbook`](./skills/plan/playbook/SKILL.md) | plan | Good practices per project type, such as a Cloudflare Worker, Next.js site or macOS app. `scripts/update-playbooks.sh` updates the pages weekly. |
| [`questionnaire`](./skills/plan/questionnaire/SKILL.md) | plan | Turn decisions you cannot make alone into a checked questionnaire for one person, publish it at a secret Cloudflare link, and merge the answers back into the repo. Started from `to-questionnaire` in `mattpocock/skills`. |
| [`triage`](./skills/plan/triage/SKILL.md) | plan | Move one issue, or every untriaged one, through triage roles and labels, verify, write agent briefs and set the build order. Fork of `mattpocock/skills`. |
| [`handoff`](./skills/build/handoff/SKILL.md) | build | Compact the conversation into a handoff doc in the temp directory. Callable by users and agents. Fork of `mattpocock/skills`. |
| [`handoff-orca`](./skills/build/handoff-orca/SKILL.md) | build | Run `/handoff` to write a handoff doc to the temp directory, then launch a new Claude chat (Opus by default, Sonnet on request, bypass permissions) in Orca's chat UI that reads it. |
| [`hex-vocabulary`](./skills/build/hex-vocabulary/SKILL.md) | build | Add a "replace work tree with worktree" rule to Hex's dictation vocabulary file in the chezmoi repo, commit it, apply it, and report what changed. |
| [`wizard`](./skills/build/wizard/SKILL.md) | build | Do each setup step the agent can, then ask for the rest in chat or in an interactive bash wizard, from a shfmt- and shellcheck-clean template. Fork of `mattpocock/skills`. |
| [`tdd`](./skills/build/tdd/SKILL.md) | build | Test-driven development: red, green, refactor. Fork of `mattpocock/skills`. |
| [`diagnosing-bugs`](./skills/build/diagnosing-bugs/SKILL.md) | build | Diagnosis loop for hard bugs and performance regressions. Copy of `mattpocock/skills`. |
| [`codebase-design`](./skills/build/codebase-design/SKILL.md) | build | Shared vocabulary for designing deep modules. Copy of `mattpocock/skills`. |
| [`improve-codebase-architecture`](./skills/build/improve-codebase-architecture/SKILL.md) | build | Scan for deepening opportunities, report them as HTML, then grill through the chosen one. Fork of `mattpocock/skills`. |
| [`ui-copy`](./skills/build/ui-copy/SKILL.md) | build | Write or change user-visible strings: titles, labels, errors, empty states, accessibility labels, permission prompts, API errors and emails. |
| [`address-review`](./skills/review/address-review/SKILL.md) | review | Triage the review comments of this branch's PR, or of a PR or review link: judge each comment, fix the valid ones, commit and push, reply, and resolve the threads. |
| [`explain-change`](./skills/review/explain-change/SKILL.md) | review | Answer a question about changed lines and post the answer as an inline comment on this branch's PR. |
| [`eli5-diff`](./skills/review/eli5-diff/SKILL.md) | review | Explain a diff, branch, or PR like I'm five in an 8-line chat overview, then dig deeper one layer at a time on request. |
| [`explain-diff`](./skills/review/explain-diff/SKILL.md) | review | Produce a rich, interactive single-file HTML explanation of a diff, branch, or PR, with background, diagrams, code walkthrough, and a quiz. |
| [`fix-ci`](./skills/review/fix-ci/SKILL.md) | review | Fix a red PR: fetch its failed Cloud Build or GitHub Actions logs, fix each root cause and push. Hands CircleCI failures to `/circleci:fix-run`. |
| [`push-fixes`](./skills/review/push-fixes/SKILL.md) | review | Shared rules for committing and pushing fixes to a PR or branch safely, read by `review-pr` and `address-review`. |
| [`review-pr`](./skills/review/review-pr/SKILL.md) | review | Review a PR, branch, local diff or files in parallel passes (bugs, style rules, cross-file rules, spec, security, merge risk), verify each finding, then fix and push the real ones. |
| [`artifact`](./skills/ship/artifact/SKILL.md) | ship | Write a report, chart or small tool as an MDX doc in the current repo, and publish it: GitHub Pages for a public repo, Cloudflare behind a login for a private one. |
| [`create-pr`](./skills/ship/create-pr/SKILL.md) | ship | Open or update a PR from the branch: fill the repo's PR template (or a default), link the GitHub issue, and publish it with `scripts/pr_body.py`. |
| [`merge-pr`](./skills/ship/merge-pr/SKILL.md) | ship | Wait for CI, update a branch that falls behind its base, then squash-merge each PR and report why any stopped. |
| [`update-dependencies`](./skills/ship/update-dependencies/SKILL.md) | ship | Land the Renovate updates that automerge leaves behind: fix each major or stuck PR, rate and test its merge risk, then merge it or say what blocks it. |
| [`setup-repo`](./skills/meta/setup-repo/SKILL.md) | meta | Write a repo's `docs/agents/` files: Backlog.md tasks, triage labels, checks, worktree setup and domain docs. Started from `setup-matt-pocock-skills` in `mattpocock/skills`. |
| [`update-skill`](./skills/meta/update-skill/SKILL.md) | meta | Apply a described change to a skill: `/update-skill <skill_name> <change>`. Turns review lessons into `review-pr` rules and mirrors them into write-time rules. |
| [`writing-for-agents`](./skills/meta/writing-for-agents/SKILL.md) | meta | Style guide for skills, `AGENTS.md` and `CLAUDE.md`. Copy of `mattpocock/skills`. |
| [`retro`](./skills/meta/retro/SKILL.md) | meta | Retrospective on a coding session: suggest changes to the agent's environment. Fork of `mattpocock/skills`. |
| [`log-session-lessons`](./skills/meta/log-session-lessons/SKILL.md) | meta | Review the past week's Claude sessions in a repo, add each new lesson to its Lessons log, and list cleanup candidates. Made for a weekly scheduled run. |

## Install

Any agent, via the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills@latest add Fullchee/skills                                    # all of them
npx skills@latest add https://github.com/Fullchee/skills/tree/main/skills/review   # one phase
```

Claude Code, as one plugin with every skill, workflow and hook. The scripts need `git`, `gh`, `jq` and Python 3.9 or later:

```
/plugin marketplace add Fullchee/skills
/plugin install fz@fz
```

For repos that build on CircleCI, a second plugin adds [`/circleci:fix-run`](./plugins/circleci/skills/fix-run/SKILL.md), which follows a run, fixes its failures and pushes until it passes. It needs `fz` and the [`circleci` CLI](https://cli.circleci.com). Run this in each such repo:

```
/plugin install circleci@fz --scope project
```

The `work` plugin adds the `/work:review-my-prs` workflow, which reviews each of your open PRs in the current repo. It runs the `review-and-fix-pr` skill, so the repo also needs the private `dev-tools` plugin:

```
/plugin install work@fz --scope local
```

Another plugin installs Cloudflare's [`security-audit`](https://github.com/cloudflare/security-audit-skill) skill from its own repo, at a pinned commit. Renovate moves the pin to the newest commit that has been on `main` for 5 days. With it, `/fz:review-pr` adds a security pass to risky diffs. It needs Node.js 18 or later:

```
/plugin install security-audit@fz
```

Or drop any `skills/<group>/<skill>/` folder into your agent's skills directory.

Commands carry the plugin's name, such as `/fz:grilling`. `review-my-prs` and `skill-evals` also need their helper scripts, which install from a checkout of this repo:

```bash
mise run install-workflows   # copies the workflows' helper scripts into ~/.claude/workflows/scripts
```

The `SessionEnd` hook in this repo runs it again through `mise run update-skills`.

## Change a skill

Run `scripts/setup.sh` once per clone or worktree: it installs the tools, dependencies and git hooks. The pre-commit hook keeps the table above and the plugin's skill list in sync. [docs/contributing.md](docs/contributing.md) covers what it asks and how to run it by hand.

## Tasks

Open work lives in `backlog/tasks/`. Run `mise exec -- backlog browser` to see the board. Commands: [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md).
