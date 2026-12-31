# Issue tracker: Backlog.md

Tasks and specs for this repo are Markdown files in `backlog/tasks/`, managed with the [Backlog.md](https://github.com/MrLesk/Backlog.md) CLI. Run it as `mise exec -- backlog <command>`; the examples below shorten that to `backlog`. Never use `npx backlog`: that is another package.

The repo is public, so keep private details out of tasks.

## Conventions

- **Change tasks with the CLI**, never by hand: it keeps the history and the links between tasks correct.
- **Guides**: for task-writing guidance, run `backlog agent-instructions <guide>` (`task-creation`, `task-execution`, `task-finalization` or `records`). The rules in this file win.
- **Create**: `backlog task create "<title>" -d "<body>" --ac "<criterion>" -l <label>`
- **Read**: `backlog task view <id> --plain` shows the body and the comments.
- **List**: `backlog task list --plain`. Add `--ready`, `--labels <label>`, `--parent <id>`, `--search "<words>"` or `--json`.
- **Claim**: `backlog task edit <id> -a @Fullchee -s "In Progress"`, from your own worktree. If the CLI asks for `--take-over`, another session holds the task: choose another one.
- **Comment**: `backlog task edit <id> --comment "<text>" --comment-author @<name>`
- **Labels**: `--add-label <label>` and `--remove-label <label>` on `task edit`.
- **Close**: check each verified criterion with `--check-ac <n>`, then run `backlog task edit <id> -s Done --final-summary "<result>"`
- **Reject**: comment with the reason, add the `wontfix` label, then run `backlog task archive <id>`.
- **Ask the owner**: `backlog task ask <id> "<question>"`. `task answer <id> <n> "<answer>"` records the reply.
- **Board**: the owner runs `backlog browser`.

Commit a task's change with the work it describes, and name the task (`TASK-8`) in the commit body. A task change reaches other sessions when it is on `main`; the CLI also reads the other worktrees on this machine.

Tasks 1 to 8 keep the number of the GitHub issue they came from.

## What stays on GitHub

Renovate writes its `Dependency Dashboard` to issue #10. Do not copy it into a task.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

## When a skill says "publish to the issue tracker"

Create a task.

## When a skill says "fetch the relevant ticket"

Run `backlog task view <id> --plain`.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single task with **child** tasks as tickets.

- **Map**: a task labelled `wayfinder:map`. Its description holds the destination, notes, fog and scope; its implementation notes hold the decisions, one line each.
- **Child ticket**: `task create "<title>" -p <map id> -l wayfinder:<type>` (`research`, `prototype`, `grilling` or `task`).
- **Blocking**: `task edit <id> --add-dep <blocker id>`. A ticket is unblocked when every dependency is Done.
- **Frontier query**: `task list --parent <map id> --ready --json`, then drop any with an assignee.
- **Claim**: as above, the session's first write.
- **Waiting on the owner**: `task ask` each question. `task list --parent <map id> --needs-feedback` lists the tickets that still wait.
- **Resolve**: `task edit <id> --comment "<answer>" -s Done`, then add the decision to the map's implementation notes, its only list of decisions, with `task edit <map id> --append-notes "- <title> (<id>): <gist>"`.
