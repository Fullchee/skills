# AGENTS.md

Uses [lefthook.yml](lefthook.yml) for git hooks.

## Agent skills

### Issue tracker

Issues live in GitHub Issues (Fullchee/skills). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five canonical labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout (`CONTEXT.md` + `docs/adr/` at root). See `docs/agents/domain.md`.

## Failure log

- Source `jira-api.sh` from bash (`bash -c 'source …'`), never zsh: its `local path` overwrites zsh's `$path` and so `PATH`.
