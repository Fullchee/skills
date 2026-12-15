# AGENTS.md

Uses [lefthook.yml](lefthook.yml) for git hooks.

## Workflow

- Push every change straight to `main` (`git push origin HEAD:main`).
- If a skill such as `create-pr` says to open a PR, skip it. Never push a feature branch.

## Agent skills

### Issue tracker

Issues live in GitHub Issues (Fullchee/skills). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout (`CONTEXT.md` + `docs/adr/` at root). See `docs/agents/domain.md`.

## Failure log

- Source `jira-api.sh` from bash (`bash -c 'source …'`), never zsh: its `local path` overwrites zsh's `$path` and so `PATH`.
- Keep `!skills/build/` in `.gitignore`: the global gitignore's `build/` otherwise hides new skill files.
- Put each skill's scripts in its own `scripts/` folder (stdlib-only Python or bash) and their tests in root `tests/`, loaded with `tests/script_loader.py`; run `mise run test`.
- Quote a SKILL.md `description` that contains ` #` (e.g. `#devteam`): YAML reads the rest as a comment and agents see a cut-off description.
- If `scripts/update-skills.sh` ends with `chezmoi: git: exit status 1`, run its last `git commit` by hand: the chezmoi pre-commit hook times out on the lock that `chezmoi add` still holds.
