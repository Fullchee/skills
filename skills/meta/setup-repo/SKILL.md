---
name: setup-repo
description: Set up a repo's `docs/agents/` files, which tell the other skills and workflows its issue tracker, triage labels, check command, worktree setup and domain docs. Use when starting a repo, when a skill needs one of these files and it is missing, or when switching issue tracker.
argument-hint: "[backlog | github]"
---

# Set up a repo

Write the facts that the other skills and workflows read, so each one stops guessing. A good run asks the user one round of questions at most.

## 1. Explore

Read what exists before you propose anything:

- **Remote**: `git remote -v`, and `gh repo view --json nameWithOwner,visibility`. Treat a repo without a remote as private.
- **Instruction files**: root `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, and any `## Agent skills` section in them.
- **Earlier output**: every file in `docs/agents/`.
- **Tracker**: a `backlog/` folder, open GitHub issues, Jira keys in the commit log.
- **Checks**: `package.json` scripts, `mise.toml` tasks, `justfile`, `Makefile`, the git hooks and the CI configuration.
- **Worktree setup**: a setup script, and the untracked files a fresh worktree lacks (`.env`, `.dev.vars`, `mise.local.toml`).
- **Domain docs**: `GLOSSARY.md`, `GLOSSARY-MAP.md`, `docs/adr/`, and the older name `CONTEXT.md`.

Done when you can fill each row of the table in step 2, or name the fact that is missing.

## 2. Choose

| File | Holds | Default |
| --- | --- | --- |
| `issue-tracker.md` | How to create, claim and close a task | The tracker in use, else Backlog.md |
| `triage-labels.md` | The label for each triage role | The template as it is |
| `checks.md` | What to run before a push, and how to look at a changed page if the repo has pages | The commands that CI runs, else the repo's own check and test scripts |
| `worktrees.md` | How to prepare a new worktree | The setup script, else the install command |
| `domain.md` | Where the glossary and ADRs live | One root `GLOSSARY.md` and `docs/adr/` |

Show the five choices in one short table. Ask, with your recommended answer first, only about a choice that the repo leaves open. An argument to this skill settles the tracker.

- **Existing tracker**: keep it unless the user asks to switch. When they switch, ask before you copy open issues across.
- **Repo owned by a team**: keep the setup private. Write the section in the untracked `CLAUDE.local.md`, and add it and `docs/agents/` to the file that `git rev-parse --git-path info/exclude` prints. When the team already tracks `docs/agents/`, add only the new files there.
- **Older glossary name**: when `CONTEXT.md` is a glossary, offer to `git mv` it to `GLOSSARY.md` and update its references.

## 3. Write

Update files that exist in place, and keep every fact the user added.

1. **Tracker**: fill in [templates/issue-tracker-backlog.md](templates/issue-tracker-backlog.md) or [templates/issue-tracker-github.md](templates/issue-tracker-github.md). For Backlog.md, first follow [backlog-install.md](backlog-install.md) unless `backlog/config.yml` exists. For another tracker, such as Jira, keep the Backlog.md template's headings and write that tracker's commands under them.
2. **Labels**: copy [templates/triage-labels.md](templates/triage-labels.md). On GitHub, create each label that `gh label list` lacks.
3. **Domain docs**: copy [templates/domain.md](templates/domain.md).
4. **Checks and worktrees**: write `checks.md` and `worktrees.md` as a numbered list of commands, each with what it covers. Put only commands that you ran in this session.
5. **Optional files**: write one only when the repo has a fact that differs from the default of its reader.

   | File | Holds | Read by |
   | --- | --- | --- |
   | `unattended.md` | Limits for a run nobody watches: live data, releases, ports | `wayfinder-build` |
   | `ci.md` | The command that lists CI failures | `fix-ci` |
   | `review.md` | Delivery paths, one-way triggers, files to strip | `review-pr`, `create-pr` |
   | `pull-requests.md` | Title rules and how to take screenshots | `create-pr` |

6. **Instruction file**: put the section below in `AGENTS.md`. When only `CLAUDE.md` exists, use that. When neither exists, create `AGENTS.md`, and a `CLAUDE.md` that holds `@AGENTS.md`.

```markdown
## Agent skills

### Issue tracker

<where tasks live, and the command>. Read `docs/agents/issue-tracker.md` before you create, claim or close a task.

### Triage labels

<the five labels>. See `docs/agents/triage-labels.md`.

### Checks and worktrees

Read `docs/agents/checks.md` before you push, and `docs/agents/worktrees.md` when you create a worktree.

### Domain docs

<the layout>. See `docs/agents/domain.md`.
```

Add one line for each optional file, with when to read it.

## 4. Check

- The tracker's **List** command runs from the repo root and exits 0.
- `grep -rn '{{' docs/agents` finds no placeholder.
- Every command in `checks.md` passes with the new files in place.
- Every `docs/agents/` path in the instruction file exists, and every file in `docs/agents/` has a line there.

Commit as `docs(agents): set up the agent docs`, except in a team's repo, where the files stay untracked. Then report the choices, and name one skill to try next: `/fz:triage` when issues are open, else `/fz:grilling`.
