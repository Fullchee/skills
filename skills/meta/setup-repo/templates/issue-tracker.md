# Issue tracker: Backlog.md

Tasks and specs for this repo are Markdown files in `backlog/tasks/`, managed with the [Backlog.md](https://github.com/MrLesk/Backlog.md) CLI. Run it as `{{BACKLOG}} <command>`; the examples below shorten that to `backlog`. Never use `npx backlog`: that is another package.

{{PRIVACY: "The repo is public, so keep private details out of tasks." For a private repo, name what must stay out, or delete this line.}}

## Conventions

- **Start from the latest `main`**: run `git fetch origin main` and work in your own worktree on it. {{REMOTE: without a remote, replace this step with "work in your own worktree on the local `main`".}} A finished blocker unblocks a task only in a checkout that has it.
- **Change tasks with the CLI**, never by hand: it keeps the history and the links between tasks correct.
- **Guides**: for task-writing guidance, run `backlog agent-instructions <guide>` (`task-creation`, `task-execution`, `task-finalization` or `records`). The rules in this file win.
- **Create**: `backlog task create "<title>" -d "<body>" --ac "<criterion>" -l <label>`. Add `-p <parent id>` for a child task.
- **Read**: `backlog task view <id> --plain` shows the body and the comments.
- **List**: `backlog task list --plain`. Add `--ready`, `--labels <label>`, `--parent <id>`, `--search "<words>"` or `--json`.
- **Blocking**: `backlog task edit <id> --add-dep <blocker id>`. `--ready` lists only tasks whose blockers are all Done.
- **Claim**: `backlog task edit <id> -a {{ASSIGNEE: @ and the repo owner's GitHub login}} -s "In Progress"`. If the CLI asks for `--take-over`, another session holds the task: choose another one.
- **Release**: `backlog task edit <id> --clear-assignees -s "To Do"`. If the CLI asks for `--take-over <revision>` on your own claim, repeat the command with it.
- **Comment**: `backlog task edit <id> --comment "<text>" --comment-author @<name>`
- **Labels**: `--add-label <label>` and `--remove-label <label>` on `task edit`.
- **Order**: when triage adds `ready-for-agent`, give the task a place with `--ordinal <number>`. The lowest number is built first, and a task with none comes last. Leave gaps of 1000. Read the other tasks' numbers from `task list --labels ready-for-agent --json`.
  - Put a task after one that changes the same code, to avoid merge conflicts.
  - Use `--add-dep` only when a task cannot work without the other, because it hides the task from `--ready`.
- **Next task**: `backlog task list --ready --labels ready-for-agent --plain` lists what an agent can start, in that order.
- **Close**: check each verified criterion with `--check-ac <n>`, then run `backlog task edit <id> -s Done --final-summary "<result>"`
- **Reject**: comment with the reason, add the `wontfix` label, then run `backlog task archive <id>`.
- **Ask the owner**: `backlog task ask <id> "<question>"`. `task answer <id> <n> "<answer>"` records the reply.
- **Board**: the owner runs `backlog browser`.

Commit a task's change with the work it describes, and name the task (`TASK-8`) in the commit body. A task change reaches other machines when it is on `main`; on this machine, the CLI also reads the other worktrees.

## What stays on GitHub

{{GITHUB: "Renovate writes its `Dependency Dashboard` to issue #<n>. Do not copy it into a task." For a `Fullchee/*` repo, add "For any `gh` call, prefix `GH_TOKEN=$(gh auth token --user Fullchee)`; never run `gh auth switch`." With nothing on GitHub, delete this section.}}

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

## When a skill says "publish to the issue tracker"

Create a task.

## When a skill says "fetch the relevant ticket"

Run `backlog task view <id> --plain`.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single task with **child** tasks as tickets.

- **Map**: a task labelled `wayfinder:map` that holds the Notes, Decisions so far and Fog body.
- **Child ticket**: `task create "<title>" -p <map id> -l wayfinder:<type>` (`research`, `prototype`, `grilling` or `task`).
- **Blocking**: as above. A ticket is unblocked when every dependency is Done.
- **Frontier query**: `task list --parent <map id> --ready --json`, then drop any with an assignee.
- **Claim**: as above, the session's first write.
- **Resolve**: `task edit <id> --comment "<answer>" -s Done`, then add the decision to the map with `task edit <map id> --append-notes "- <title> (<id>): <gist>"`.
