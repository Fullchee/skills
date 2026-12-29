# Install Backlog.md

1. Pin the CLI where the repo pins its other tools. The result is the command that replaces `{{BACKLOG}}` in the template.

   | Repo | Install | Command |
   | --- | --- | --- |
   | Has a `package.json` at the root | `bun add -d --exact backlog.md`, then `bun pm pkg set scripts.backlog=backlog` | `bun run backlog` |
   | Any other | `mise use --pin npm:backlog.md` | `mise exec -- backlog` |

   Use the repo's own package manager in place of bun when its lock file names another one.

2. Run `<command> init "<Project name>" --defaults --no-agent-instructions`. Without that flag, it writes its own section into `AGENTS.md`, which repeats `issue-tracker.md`.
3. Delete the `default_editor` line from `backlog/config.yml`: `init` copies it from this machine.
4. When the repo's formatter checks Markdown, exclude `backlog/**` from it: the CLI writes tasks in its own style, so the first task fails CI. For Vite+, that is `fmt.ignorePatterns` in `vite.config.ts`.
5. When the repo has a setup script, make sure that it installs the CLI too.
