# AGENTS.md

Uses [lefthook.yml](lefthook.yml) for git hooks.

When you add a dependency or tool to this repo, update [scripts/setup.sh](scripts/setup.sh) in the same commit, unless `mise.toml`, `uv.lock`, `site/bun.lock` or `skills/plan/questionnaire/site/bun.lock` already covers it: the script installs from those.

## Agent skills

### Issue tracker

Backlog.md tasks in `backlog/`, through `mise exec -- backlog`. Read `docs/agents/issue-tracker.md` before you create, claim or close a task.

### Triage labels

Default five canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Checks and worktrees

Read `docs/agents/checks.md` before you push, and `docs/agents/worktrees.md` when you create a worktree.

### Domain docs

Single-context layout (`GLOSSARY.md` + `docs/adr/` at root). See `docs/agents/domain.md`.

## Lessons log

- Keep `!skills/build/` in `.gitignore`: the global gitignore's `build/` otherwise hides new skill files.
- Put each skill's scripts in its own `scripts/` folder (bash, or stdlib-only Python that runs on 3.9, because users run it with their own `python3`) and their tests in root `tests/`, loaded with `tests/script_loader.py`; run `mise run test`.
- In a new worktree, run `scripts/setup.sh` before `mise run test`: the site tests need `site/node_modules`, and bun 1.3 cannot read its `bun.lock` (2026-12-26).
- In a workflow, give every agent that runs code `isolation: "worktree"`: an eval agent's `cd` failed and its `git checkout --orphan` moved the shared checkout off `main` (2026-12-31).
- In a workflow, catch errors from `agent()` around every call that has a clean-up step: it throws on an API error, although the workflow reference says it returns null, and a dead builder's claim was left in place.
- Keep `claude` commands out of `scripts/update-skills.sh`: `claude plugin update` fires the SessionEnd hook that runs the script, and it once spawned over 100 copies of itself.
- In a `pty` test, read the terminal while the script runs, not after it exits: macOS's small buffer fills and the script hangs.
- Quote a SKILL.md `description` that contains ` #` (e.g. `#devteam`): YAML reads the rest as a comment and agents see a cut-off description.
- If `scripts/update-skills.sh` ends with `chezmoi: git: exit status 1`, run its last `git commit` by hand: the chezmoi pre-commit hook times out on the lock that `chezmoi add` still holds.
