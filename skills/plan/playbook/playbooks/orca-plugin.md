# Orca plugin

Practices for an Orca editor plugin (a TypeScript worker, plus optional panels), harvested from orca-open-pr and orca-speak-reply.

Orca plugins run TypeScript only, so every tool below is TypeScript on Bun. Cross-cutting practices (conventional commits, branch-blocking hooks, Renovate base config, actions pinning) live in every-project.md.

## Project layout

- **Manifest at the root**: keep `orca-plugin.json` with `$schema`, `manifestVersion: 2`, an `id`, a semver `version`, `engines.orca` and `main: "src/worker.ts"`. The manifest version is the release version, so `package.json` has no `version`. Tools: orca-plugin.json (TypeScript, proven in orca-open-pr at orca-plugin.json and orca-speak-reply at orca-plugin.json). Setup: copy orca-open-pr/orca-plugin.json and change `id`, `name`, `description`, `repository`, `contributes`.
- **Worker entry plus pure modules**: `src/worker.ts` only wires Orca to small pure modules (`src/pull-request.ts`, `src/status-bar.ts`, `src/reply.ts`). Pure modules test without a mounted worker. Tools: plain TS modules (TypeScript, proven in orca-open-pr at src/ and orca-speak-reply at src/). Setup: one module per concern, imported with explicit `.ts` extensions.
- **Injected side effects**: export `createActivate(deps)` and make the default export `createActivate({ real deps })`. Tests pass fakes for `runOrca`, `gh` and audio. Tools: dependency injection (TypeScript, proven in orca-open-pr at src/worker.ts:11 and orca-speak-reply at src/worker.ts:119). Setup: `export type Deps = { runOrca: RunOrca; ... }`.
- **Typed panel requests in one file**: declare panel-to-worker requests by augmenting `orca`'s `PluginRequests` in `src/requests.ts`, and import it from the worker. Both sides then share one typed contract. Tools: module augmentation (TypeScript, proven in orca-speak-reply at src/requests.ts). Setup: `declare module 'orca' { interface PluginRequests { 'x.list': { output: T } } }`.
- **Commit the Orca types**: run `orca plugin types .` and force-add `.orca/types`, while `.gitignore` ignores the rest of `.orca/`. CI has no Orca app to generate them. Tools: `orca plugin types` (TypeScript, proven in orca-open-pr at .gitignore:2 and .orca/types/). Setup: `.gitignore` holds `.orca/`, then `git add -f .orca/types`.
- **tsconfig extends the Orca types**: extend `./.orca/types/tsconfig.json` and list the six `orca*` type packages plus `node`. Tools: tsc 7 (TypeScript, proven in orca-open-pr at tsconfig.json). Setup: copy orca-open-pr/tsconfig.json.

## Manifest and capabilities

- **Ask for the least access**: request only the capabilities the code calls, such as `workspace:read`, `workspace:write` or `agent:read`. Explain each one in a README "Access" section, since Orca shows them at install. Tools: `capabilities` in orca-plugin.json (TypeScript, proven in orca-open-pr at orca-plugin.json:14 and README.md:39, orca-speak-reply at orca-plugin.json:14 and README.md:31).
- **Use `trusted-worker` only to run commands**: if the worker runs `orca`, `gh` or system commands, set `"execution": "trusted-worker"`. Say why in README "Access". Tools: orca-plugin.json (TypeScript, proven in orca-open-pr at orca-plugin.json:4 and orca-speak-reply at orca-plugin.json:4).
- **Give every command a keybinding and a status bar item**: register commands under `<id>.<verb>`, bind a `Mod+...` key, and put the shortcut in the tooltip. Users then find the action by mouse or key. Tools: `contributes.commands`, `keybindings`, `statusBarItems` (TypeScript, proven in orca-open-pr at orca-plugin.json:15 and orca-speak-reply at orca-plugin.json:15).

## Worker runtime

- **Get the focused workspace from Orca, not the CLI**: the worker runs from `/`, so `orca ... --worktree active` finds nothing. Call `orca.host.call('workspace.readContext', {})` (needs `workspace:read`), or read `context.workspaceId` from the `workspace.changed` event, and pass that id to `--worktree`. Tools: workspace.readContext (TypeScript, proven in orca-speak-reply at src/worker.ts:137), workspace.changed event (TypeScript, proven in orca-open-pr at src/worker.ts:24). Source: ~/.claude/CLAUDE.md global failure log, "Claude Code" section.
- **Find the bundled `orca` CLI from `process.execPath`**: derive `<App>.app/Contents/Resources/bin/orca` and fall back to `orca`. The worker has no login shell PATH. Tools: `orcaCliPath` (TypeScript, proven in orca-open-pr at src/pull-request.ts:30 and orca-speak-reply at src/reply.ts). Setup: copy `orcaCliPath`.
- **Add Homebrew to PATH for other CLIs**: before you run `gh`, prepend `/opt/homebrew/bin:/usr/local/bin` to `PATH`. Orca starts the worker without the login shell's PATH. Call macOS tools by absolute path (`/usr/bin/say`). Tools: `execFile` env (TypeScript, proven in orca-open-pr at src/worker.ts:43 and orca-speak-reply at src/worker.ts:202).
- **Read the CLI's JSON even on a non-zero exit**: `orca ... --json` exits 1 on a failed lookup but still prints `{ ok, error }`. If stdout exists, resolve with it. Turn `ok: false` into a message. Tools: `execFile` callback (TypeScript, proven in orca-open-pr at src/worker.ts:45 and orca-speak-reply at src/worker.ts:189).
- **Drop stale async results**: bump a counter on each refresh and paint only the newest one. A slow lookup for a workspace the user left must not repaint the UI. Tools: turn counter (TypeScript, proven in orca-open-pr at src/worker.ts:15 and orca-speak-reply at src/worker.ts:65).
- **Ignore repeat `workspace.changed` events**: terminals that open, close or get renamed also fire the event. Compare the workspace id with the last one shown before refreshing. Tools: (TypeScript, proven in orca-open-pr at src/worker.ts:26).
- **Unref background timers**: call `.unref()` on `setInterval` polls and log errors with `orca.log`, so a failed poll never crashes the worker. Tools: (TypeScript, proven in orca-open-pr at src/worker.ts:20 and :31).

## Testing

- **Test through `orca plugin test`**: write tests with `orca/testing` (`test`, `assert`, `mountWorker`, `mount`, `mockHost`) and run `bun run test`, which calls `orca plugin test .`. Tools: orca/testing (TypeScript, proven in orca-open-pr at test/worker.test.ts and orca-speak-reply at test/). Setup: `"test": "orca plugin test ."` in package.json.
- **Mount the worker with a mock host**: give `mockHost({ results: { 'statusBar.update': ..., 'workspace.readContext': ... } })` canned answers, run `worker.command(...)` or `worker.emit(...)`, then assert on `worker.host.callsOf(...)`. Tools: mountWorker (TypeScript, proven in orca-open-pr at test/worker.test.ts:4 and test/status-bar.test.ts:25, orca-speak-reply at test/worker.test.ts).
- **Test panels with mocked requests**: mount the panel module with `mockHost({ requests: { ... } })` and find nodes by type, such as `view.findAll({ type: 'ListItem' })`. Tools: mount (TypeScript, proven in orca-speak-reply at test/panel.test.ts).
- **Validate the manifest**: run `orca plugin validate .` in the release script and in CI. Tools: (TypeScript, proven in orca-open-pr at package.json:10 and .github/workflows/ci.yml:46).
- **Live reload while developing**: run `orca plugin dev watch .` to load into Orca, reload on save and stream logs. Tools: (TypeScript, proven in orca-open-pr at README.md:50).

## Linting and types

- **Let `test` calls float**: oxlint's `no-floating-promises` flags `orca/testing`'s `test(...)`. Allow it by name and path instead of disabling the rule. Tools: oxlint type-aware (TypeScript, proven in orca-open-pr at .oxlintrc.json:13). Setup: `allowForKnownSafeCalls: [{ from: "file", name: "test", path: ".orca/types/orca-testing/index.d.ts" }]`.
- **Exclude generated Orca types from lint and format**: add `.orca/**` to oxlint `ignorePatterns` and `.orca/` to oxfmt `ignorePatterns`. Tools: oxlint, oxfmt (TypeScript, proven in orca-open-pr at .oxlintrc.json:3 and .oxfmtrc.json:7).

## CI

- **Install the Orca desktop CLI in CI**: `orca plugin test` loads `orca/testing` from the desktop app, which the server build lacks. Download the `.deb` from stablyai/orca releases, extract it, and link `orca-ide` as `orca`. Tools: GitHub Actions (TypeScript, proven in orca-open-pr at .github/workflows/ci.yml:32). Setup: copy that step with `ORCA_VERSION` as an env var.
- **Let Renovate bump the Orca version**: a regex manager matches `ORCA_VERSION: v...` in ci.yml against stablyai/orca GitHub releases. Tools: Renovate custom.regex (TypeScript, proven in renovate-config at orca-plugin.json:8, which orca-open-pr extends).
- **Never cancel main runs**: set `cancel-in-progress` only for pull requests, because a run on `main` can tag a release. Tools: (TypeScript, proven in orca-open-pr at .github/workflows/ci.yml:11).
- **Tag and release from CI on main**: a `release` job runs after `check`. It reads the manifest version, adds a missing `vX.Y.Z` tag, and runs `gh release create --verify-tag --generate-notes`. It skips versions already released. Tools: gh in Actions (TypeScript, proven in orca-open-pr at .github/workflows/ci.yml:63).

## Release

- **Ship every change to the running Orca**: after a change's PR merges, run `bun run release minor` for a feature or `patch` for a fix from an up-to-date `main`. Skip it for docs or tooling. Orca installs from the newest tag, so a merged commit alone changes nothing. Source: orca-open-pr/AGENTS.md, orca-speak-reply/AGENTS.md.
- **Release through an auto-merged PR**: the script bumps the manifest version on a `release/vX.Y.Z` branch and runs lint, typecheck, test and validate. It opens a PR with `gh pr merge --auto --squash`. It waits for the GitHub Release, then installs it. Tools: scripts/release.sh (bash, proven in orca-open-pr at scripts/release.sh and orca-speak-reply at scripts/release.sh). Setup: copy the script and change the repo name on lines 63, 68 and 74. Source: orca-open-pr/AGENTS.md.
- **Tag every release `vX.Y.Z`**: `orca plugin update` reports "up-to-date" for untagged commits on `main`. Source: orca-open-pr/AGENTS.md, orca-speak-reply/AGENTS.md.
- **Bump the version with sed, not jq**: jq rewrites the whole manifest's layout. Tools: sed (bash, proven in orca-open-pr at scripts/release.sh:36).
- **Auto-approve the owner's own installs**: an update that adds access makes `orca plugin install` exit 3. The script reads the `--approve ap1-...` fingerprint and runs the install again with it. Then it confirms `orca plugin list` shows the new version as `running`. Tools: (bash, proven in orca-open-pr at scripts/release.sh:61). Source: orca-open-pr/AGENTS.md.
- **Install from GitHub, no clone**: document `orca plugin install <owner>/<repo>`, the approve step, and update and uninstall commands in the README. Add `"plugin:install"` to package.json. Tools: (TypeScript, proven in orca-open-pr at README.md:23 and package.json:11, orca-speak-reply at README.md:15).

## Agent files

- **AGENTS.md with a release section and Lessons log**: open with one line on what the plugin does and link the README for commands. Then add "Ship every change to the running Orca", "GitHub Actions" and a "Lessons log" grouped by topic. CLAUDE.md holds only `@AGENTS.md`. Tools: (proven in orca-open-pr at AGENTS.md and CLAUDE.md, orca-speak-reply at AGENTS.md and CLAUDE.md).

## Open questions

None. Both repos share the same configs, hooks, CI and release script; only names and domain code differ. orca-open-pr is newer (last commit 2026-11-30 01:03 UTC vs 00:35 UTC).
