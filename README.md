# skills

Agent skills, grouped by software development lifecycle phase: plan, build, verify, review, ship, meta.

| Skill | Phase | What it does |
| --- | --- | --- |
| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot an idea into a GitHub issue that carries the skills to run when it is picked up. |
| [`handoff`](./skills/build/handoff/SKILL.md) | build | Compact the conversation into a handoff doc in the temp directory. Callable by users and agents. Fork of `mattpocock/skills`. |
| [`handoff-orca`](./skills/build/handoff-orca/SKILL.md) | build | Run `/handoff` to write a handoff doc to the temp directory, then launch a new Claude chat (Opus by default, Sonnet on request, bypass permissions) in Orca's chat UI that reads it. |
| [`handoff-zed`](./skills/build/handoff-zed/SKILL.md) | build | Run `/handoff` to write a handoff doc to the temp directory, open a new Zed agent thread pre-filled to read it, and copy its path to the clipboard. |
| [`hex-vocabulary`](./skills/build/hex-vocabulary/SKILL.md) | build | Add a "replace work tree with worktree" rule to Hex's dictation vocabulary file in the chezmoi repo, commit it, apply it, and report what changed. |
| [`wizard`](./skills/build/wizard/SKILL.md) | build | Generate an interactive bash wizard that walks a human through steps only they can do, from a shfmt- and shellcheck-clean template. Fork of `mattpocock/skills`. |
| [`address-review`](./skills/review/address-review/SKILL.md) | review | Triage the review comments of this branch's PR, or of a PR or review link: judge each comment, fix the valid ones, commit and push, reply, and resolve the threads. |
| [`explain-change`](./skills/review/explain-change/SKILL.md) | review | Answer a question about changed lines and post the answer as an inline comment on this branch's PR. |
| [`eli5-diff`](./skills/review/eli5-diff/SKILL.md) | review | Explain a diff, branch, or PR like I'm five in an 8-line chat overview, then dig deeper one layer at a time on request. |
| [`explain-diff`](./skills/review/explain-diff/SKILL.md) | review | Produce a rich, interactive single-file HTML explanation of a diff, branch, or PR, with background, diagrams, code walkthrough, and a quiz. |
| [`update-skill`](./skills/meta/update-skill/SKILL.md) | meta | Apply a described change to a skill: `/update-skill <skill_name> <change>`. Turns review lessons into `review-pr` rules and mirrors them into write-time rules. |

Citylitics team skills (jira, review-pr, fix-ci, sync-pr, playwright and others) moved to the `home` plugin in WatrHub/home. `address-review` reads its `push-fixes` skill.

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
/plugin install review@fullchee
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
