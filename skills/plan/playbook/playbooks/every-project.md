# Every project

Practices for any new personal project, whatever its stack. Harvested from portfolio, prices, orca-open-pr, orca-speak-reply, skills, renovate-config, pomodoro, cronbar, questrade-cash-overlay, android-webpage-wrapper and other repos.

## Testing

- **One fast unit suite per package**: run the whole suite with one command and keep it fast enough to run before every push. Slow suites (mutation, end to end, release builds) stay out of the default run. Tools: Jest (TypeScript, proven), Vitest via Vite+ (TypeScript, proven in prices at `prices/package.json` `vp test run`), `node --test` (TypeScript scripts, proven in portfolio at `portfolio/package.json`), Swift Testing (Swift, proven in pomodoro at `pomodoro/Justfile` `swift test`), JUnit with Robolectric (Kotlin, proven in questrade-cash-overlay at `questrade-cash-overlay/gradle/libs.versions.toml`), pytest (Python, proven in skills at `skills/pyproject.toml`). Setup: a `test` script in `package.json`, `Justfile` or `mise.toml`.
- **One test per behavior, no coverage threshold**: test each behavior you add or change and each fixed bug. Skip a test that only repeats the code or reaches a trivial branch, and drop a branch the types make unreachable.
- **Keep coverage roots wide**: the runner only measures never-imported files under its `roots`, so an untested file is missing from the report. Tools: Jest `roots` plus `collectCoverageFrom` (TypeScript, proven). Setup: point `roots` at every source folder.
- **Mutation testing on pure logic**: run mutation tests over the pure core module to prove the tests catch real changes. Keep it out of CI because it is slow. Run it on one file while you work. Tools: Stryker (TypeScript, proven), PIT (Kotlin, untried), Muter (Swift, untried), mutmut (Python, untried). Setup: write `stryker.config.json` with `coverageAnalysis: "perTest"`, `incremental: true` and `ignoreStatic: true`. Run `bun run test:mutation --mutate src/core/<file>.ts`.
- **Property-based tests**: write property tests for pure functions in their own file named `<name>.property.test.ts`. Tools: fast-check (TypeScript, proven), Hypothesis (Python, untried), Kotest property testing (Kotlin, untried), SwiftCheck (Swift, untried). Setup: `bun add -d fast-check`.
- **Never hide hanging tests**: never add `--forceExit`. Find the open handle with `--detectOpenHandles`. Tools: Jest (TypeScript, proven).
- **Test the repo's own config**: a test guards config invariants that no linter checks, such as tool version aliases or plugin lists. Source: `portfolio/AGENTS.md`. Tools: `repo-config.test.ts` (TypeScript, proven). Setup: one test file under `scripts/`.

## Linting and types

- **One linter, strict, type-aware**: use a single linter with every useful rule set on, and treat warnings as errors. Copy recommended sets into the config so a plugin update adds no rules by surprise. Source: `portfolio/AGENTS.md`. Tools: Oxlint with `oxlint-tsgolint` (TypeScript, proven in portfolio), Vite+ lint (TypeScript, proven in prices at `prices/vite.config.ts`), SwiftLint with `opt_in_rules: [all]` and `--strict` (Swift, proven in pomodoro at `pomodoro/.swiftlint.yml` and cronbar), detekt plus Android lint (Kotlin, proven in questrade-cash-overlay at `questrade-cash-overlay/config/detekt/detekt.yml`), Ruff (Python, proven). Setup: set `"typeAware": true` and `"reportUnusedDisableDirectives": "error"` in `.oxlintrc.json`.
- **Anti-slop rules**: vendor the anti-slop lint plugin to block common AI code smells (chained casts, object parameters, module mocking). Update it only with `/install-anti-slop`. Source: `portfolio/AGENTS.md`. Tools: anti-slop Oxlint plugin (TypeScript, proven in portfolio, prices). Setup: add it under `jsPlugins` and ignore its folder in the formatter and Fallow.
- **Strictest compiler flags**: turn on every strict flag and treat compiler warnings as errors. Tools: `tsc` (TypeScript, proven), Swift `-warnings-as-errors` in `Package.swift` (Swift, proven in pomodoro and cronbar per `pomodoro/.github/workflows/ci.yml`), Kotlin `allWarningsAsErrors` (Kotlin, untried), Pyright (Python, proven). Setup: extend a shared `tsconfig.strict.json`.
- **Typecheck every program**: typecheck the app, the server and the Node scripts, each with its own tsconfig. Tools: `tsc --noEmit -p <config>` (TypeScript, proven). Setup: one `typecheck` script that runs each project.
- **Parse outside data with a schema**: parse JSON from APIs, storage or model output with a schema and derive the type from it. Never cast with `as T`. Tools: zod/mini (TypeScript, proven), Codable (Swift, proven in pomodoro), kotlinx.serialization (Kotlin, untried), Pydantic (Python, untried).
- **Lint shell scripts and workflows**: run shellcheck and shfmt on every script, and zizmor on GitHub workflows. Tools: shellcheck and shfmt (bash, proven in portfolio, prices, skills), zizmor (GitHub Actions, proven in prices). Setup: `zizmor --offline .github`.
- **Lint other file types too**: lint CSS and Markdown with their own linters. Tools: Stylelint (CSS, proven in portfolio), rumdl (Markdown, proven).

## Formatting

- **Format on commit, never fail on style**: the pre-commit hook formats staged files and stages the result. Tools: oxfmt (TypeScript, proven in portfolio), `vp fmt` (TypeScript, proven in prices at `prices/lefthook.yml`), swift-format `--strict` (Swift, proven in pomodoro at `pomodoro/.swift-format` and cronbar), ktlint (Kotlin, proven in questrade-cash-overlay at `questrade-cash-overlay/build.gradle.kts`), `ruff format` (Python, untried. Ruff check proven). Setup: a lefthook command with `stage_fixed: true`.
- **Format each file the agent edits**: a Claude Code `PostToolUse` hook formats and lint-fixes each edited file and hands unfixable errors back with exit code 2. Tools: `format-edited-file.sh` (TypeScript, bash and CSS, proven in portfolio). Setup: copy the hook and its `.claude/settings.json` entry.

## Dead code and duplication

- **Fallow with no baseline**: run Fallow for dead code, duplication and architecture boundaries, and fix every finding. Run it on changed files before push and on the whole repo in CI, fed with test coverage for real CRAP scores. Source: `portfolio/AGENTS.md`. Tools: Fallow (TypeScript, proven in portfolio, prices), Periphery (Swift, untried), detekt unused rules (Kotlin, untried), Vulture (Python, untried). Setup: `fallow --quiet --fail-on-issues --changed-since origin/main` in pre-push; `fallow --coverage coverage/coverage-final.json` in CI.
- **Enforce module boundaries**: declare which folders may import which, so pure logic never imports UI or the app. Tools: Fallow `boundaries.zones` (TypeScript, proven). Setup: one zone per layer.
- **Comment every ignore**: each Fallow `entry`, `ignoreDependencies` or `ignoreExports` line gets a comment saying why. Tools: Fallow (proven).

## Git hooks

- **Lefthook for every hook**: manage hooks with lefthook so one file lists them all. Tools: lefthook (all stacks, proven in portfolio, prices, skills, pomodoro, cronbar, orca-open-pr). Setup: `"prepare": "lefthook install"` in `package.json`.
- **Time budget**: keep pre-commit under 3 seconds. Run slower checks in pre-push or CI. Setup: format, secrets scan and typecheck in pre-commit. Lint, Fallow and tests in pre-push on `{push_files}` only.
- **No hook that blocks `main`**: finished work goes straight to `main`, so no hook refuses commits or pushes there.
- **Lint commit messages**: run commitlint in the `commit-msg` hook. Lefthook ignores unknown hook names, so a misspelled hook never runs. Source: `portfolio/AGENTS.md`. Tools: commitlint with `@commitlint/config-conventional` (proven in portfolio at `portfolio/commitlint.config.mjs`, prices). Setup: `commit-msg: commands: commitlint: run: bunx commitlint --edit {1}`.
- **Reinstall when the lock changes**: `post-checkout`, `post-merge` and `post-rewrite` hooks reinstall packages when the lockfile hash changes, since parallel sessions add dependencies. Tools: `install-if-lock-changed.sh` (bun, proven in portfolio, prices). Setup: store the lock hash in `node_modules/.installed-bun-lock-hash`.
- **Skip the install for docs-only worktrees**: create them with `LEFTHOOK=0 git worktree add …`, then format changed files before pushing with `--no-verify`.

## Secrets

- **Scan on commit and in CI**: scan staged files in pre-commit, and scan each pushed commit's patch in CI, since `--no-verify` skips the hook. Run a weekly full-history scan too. Tools: detect-secrets with `.secrets.baseline` (pre-commit, proven in portfolio, prices), Betterleaks (CI, proven in pomodoro, questrade-cash-overlay). Setup: add a `secrets.yml` workflow and a `.gitleaks.toml`, and pass it with `-c`, since Betterleaks v2 does not load it on its own.
- **Accept false positives in the baseline**: run the scan and mark the hit `is_secret: false`. Setup: `bun run secrets:scan`.
- **Audit before the first public release**: run one full security audit by hand and fix what it confirms. It costs about $17 to $51 and 1 to 3 hours, so keep it out of CI. The plugin's diff review mode covers later changes. Tools: `security-audit` plugin from the `fz` marketplace (all stacks, untried). Setup: `/plugin install security-audit@fz`, then ask for a security audit of the repo.
- **Public repos hold no personal data**: write docs, tests and seed rows with invented examples.

## CI

- **One check job mirrored locally**: CI runs lint, typecheck, test and Fallow as separate steps with `if: ${{ !cancelled() }}`, so each result shows. A `check` script runs the same steps in the same order and prints only failed output. Source: `portfolio/AGENTS.md`. Tools: `scripts/check.ts` (TypeScript, proven in portfolio), `just test` (Kotlin, proven in questrade-cash-overlay at `questrade-cash-overlay/Justfile`). Setup: `bun run check`.
- **Run CI on every push to `main`**: trigger CI on `push` to `main` and on `pull_request`. Never require a check or a PR through a ruleset, because that blocks direct pushes. A ruleset can still refuse force pushes and branch deletion. Tools: GitHub rulesets (proven in questrade-cash-overlay).
- **Pin every action to a commit**: commit `.github/workflows/actions.lock` and regenerate it after any `uses:` change. zizmor fails on a `uses:` missing from the lock. Source: `orca-open-pr/AGENTS.md`. Tools: `gh actions-lock` (proven in orca-open-pr, orca-speak-reply). Setup: `GH_TOKEN=$(gh auth token --user Fullchee) gh actions-lock`. Add `gh actions-lock --no-fix` to pre-commit.
- **Harden workflows**: set `permissions: contents: read`, `persist-credentials: false` on checkout, and a `timeout-minutes` on each job. Tools: zizmor (proven in orca-open-pr).
- **Cancel stale PR runs only**: set a `concurrency` group per ref, and cancel in progress only for pull requests so `main` runs finish. Tools: GitHub Actions (proven in pomodoro at `pomodoro/.github/workflows/ci.yml` and orca-open-pr at `orca-open-pr/.github/workflows/ci.yml`).
- **Pin CI tool binaries**: download shellcheck, shfmt and zizmor at fixed versions and check their SHA-256. Tools: curl plus `sha256sum -c` (proven), `jdx/mise-action` (proven in pomodoro and questrade-cash-overlay).
- **Check `main` after merges**: after several PRs merge, check the `main` run with `gh run list --branch main --workflow ci.yml`. Read the whole log, not the last error.

## Dependencies

- **Release-age delay**: skip package versions younger than the delay. Most malicious releases are pulled within days. Set the same value in the package manager and Renovate. Source: `renovate-config/default.json`. Tools: bun `minimumReleaseAge` (TypeScript, proven in portfolio), Renovate `minimumReleaseAge` (all stacks, proven in renovate-config at `renovate-config/default.json`), uv `exclude-newer` (Python, global config, untried per repo). Setup: `[install] minimumReleaseAge = 432000` in `bunfig.toml`.
- **Shared Renovate preset**: extend the shared preset (Monday before 9am Toronto time, 5 open PRs, `dependencies` label, pinned dashboard). Override only what differs. Tools: Renovate (proven in renovate-config at `renovate-config/default.json`, used by every repo). Setup: `{ "extends": ["github>Fullchee/renovate-config"] }`.
- **Group updates that move together**: group dev-dependency minor and patch bumps, the linter toolchain, and GitHub Actions. Disable Renovate for packages another tool pins (Expo SDK, TypeScript aliases). Tools: Renovate `packageRules` (proven in portfolio, prices). Setup: copy `portfolio/renovate.json5`.
- **Leave action bumps to `gh actions-lock`**: Renovate can't rewrite `actions.lock`, so drop `github-actions` from `enabledManagers` where the lock exists. Source: `renovate-config/orca-plugin.json`.
- **Pin the package manager**: set `packageManager` and `engines`, and block other package managers in `preinstall`. Tools: bun (proven). Setup: `"preinstall": "node -e \"if(!(process.env.npm_config_user_agent||'').startsWith('bun/')){…exit(1)}\""`.
- **Trust install scripts explicitly**: bun runs only the install scripts in `trustedDependencies`. After adding a dependency, run `bun pm untrusted`.
- **Update vendored skills weekly**: a scheduled workflow runs `skills update`, pushes a rolling branch and keeps one issue open, since skills are agent instructions a person must read. Tools: `skills` CLI with `skills-lock.json` (proven).

## Toolchains

- **mise pins the CLIs**: pin node, bun, shellcheck, shfmt, zizmor, Betterleaks and others in `mise.toml`, for laptops and CI alike. Put local env values in an untracked `mise.local.toml`. Tools: mise (proven in prices at `prices/mise.toml`, pomodoro, questrade-cash-overlay, skills, android-webpage-wrapper). Setup: `mise install`.
- **Justfile as the command menu**: non-JavaScript repos list every command in a `Justfile` whose default recipe runs `just --list`. Tools: just (Swift, proven in pomodoro at `pomodoro/Justfile`. Kotlin, proven in questrade-cash-overlay at `questrade-cash-overlay/Justfile`. TypeScript, proven).

## Commits, branches and releases

- **Conventional commits**: every commit and PR title follows Conventional Commits. A merge commit also needs an allowed type such as `refactor:`. Source: `portfolio/AGENTS.md`, `portfolio/AGENTS.md`. Tools: commitlint (proven in portfolio, prices).
- **Push finished work to `main`**: work in a worktree, then run `git push origin HEAD:main`. Do not open a PR. Check the CI run on `main`, and push a fix if it fails. Source: `questrade-cash-overlay/AGENTS.md`.
- **Version from the commit type**: `feat` bumps minor, `fix` and `perf` bump patch, `!` bumps major. Docs and chores ship nothing. Tag each release `vX.Y.Z`. Source: `pomodoro/AGENTS.md`, `orca-open-pr/AGENTS.md`, `orca-open-pr/AGENTS.md`.

## Issue tracking and domain docs

- **Agent-skill docs folder**: each repo has `docs/agents/issue-tracker.md` (Backlog.md tasks in `backlog/`), `docs/agents/triage-labels.md` (the five labels `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`), `docs/agents/checks.md`, `docs/agents/worktrees.md` and `docs/agents/domain.md`. AGENTS.md links each with one line. Source: `prices/AGENTS.md`, `pomodoro/AGENTS.md`. Setup: the `fz:setup-repo` skill.
- **Glossary and ADRs**: keep domain terms in a root `GLOSSARY.md` and decisions in numbered `docs/adr/NNNN-<slug>.md` files. Create them lazily when a term or decision is settled. Tools: `/domain-modeling` skill (proven).
- **Product and design docs**: UI projects keep `PRODUCT.md` and `DESIGN.md` at the root. `PRODUCT.md` proven in portfolio, `DESIGN.md` untried.
- **Research before deciding**: record findings under `docs/research/` and cite them in decisions. Proven in portfolio, pomodoro, cronbar.

## Agent files

- **AGENTS.md is the source**: write rules in `AGENTS.md`, and give Claude Code a `CLAUDE.md` that loads it. Nested folders get their own `AGENTS.md` and `CLAUDE.md` pair. Source: `portfolio/AGENTS.md`. Tools: a `check-conventions.ts` script that fails when a `CLAUDE.md` lacks `@AGENTS.md` (proven).
- **Progressive disclosure**: `AGENTS.md`, `README.md` and `REVIEW.md` hold what every reader needs. Move the rest to a path-scoped rule in `.claude/rules/`, a skill or a `docs/` page, and link it with when to read it. Proven in pomodoro at `pomodoro/README.md`.
- **Lessons log at the bottom**: end AGENTS.md with `## Lessons log`, grouped under headings. Each line is one imperative rule from a real mistake, often with an issue number or date. Insert new lines at a random spot in the group so parallel sessions don't collide. Put a folder-only lesson in that folder's AGENTS.md. Source: `questrade-cash-overlay/AGENTS.md`.
- **Untracked local notes**: put machine-only notes in `CLAUDE.local.md`, excluded in `.git/info/exclude`.
- **Skills live in `.agents/skills`**: put each skill in `.agents/skills/<name>` and symlink `.claude/skills/<name>` to it, so other agents (opencode) see it too. Lock vendored skills in `skills-lock.json`. Proven in portfolio.
- **Mirror Claude plugins for opencode**: when you enable a Claude plugin, add its MCP server to `opencode.json`. Proven in portfolio.
- **Skill scripts with tests**: give each skill a `scripts/` folder of stdlib-only Python or bash, with tests in root `tests/`. Source: `skills/AGENTS.md`.

## Worktrees

- **Worktrunk with a setup script**: create worktrees with `wt switch --create <branch>`. A blocking `pre-start` hook copies untracked local files (`mise.local.toml`, `CLAUDE.local.md`, `.dev.vars`) and installs packages. Source: `prices/.config/wt.toml`. Tools: Worktrunk (proven in prices). Setup: copy `.config/wt.toml` and `scripts/setup-worktree.sh`.
- **Prune merged worktrees on session start**: a `SessionStart` hook and a `wt cleanup` alias remove worktrees already merged. Tools: `prune-worktrees.sh` (proven in portfolio).
- **One source for shared setup files**: one repo owns the setup scripts that the others copy. Edit them there, then sync them out with a script.
- **Name one owner per shared file**: when fanning work out to parallel worktree agents, merge shared setup first and name one owner per shared file in each brief.

## Gotchas

- **Rejected push after a green hook**: another session pushed. Fetch, rebase your own commits, and skip hooks only if upstream touched none of your files.
- **Find package files with `require.resolve`**: never hard-code a `node_modules` path, since the linker decides where packages live.
- **Use `gh` as the personal account**: prefix `gh` writes with `GH_TOKEN=$(gh auth token --user Fullchee)`. The active account is the work one.

## Conflicts

Repos differed on these. Use the choice below.

- **Release-age delay**: wait 7 days before installing a new release.
- **CLAUDE.md form**: use a `CLAUDE.md` file that holds `@AGENTS.md`, not a symlink.
- **Action pinning**: use `actions.lock`, not inline SHAs or bare tags.
- **Lint and format tool for TypeScript**: use Vite+ `vp check`, as prices does.
- **Hook time budget**: keep pre-commit under 3 seconds. Run typechecks and full tests in pre-push or CI.
- **Glossary file name**: use `GLOSSARY.md`.
- **Secret scanner in the hook**: use Betterleaks, in pre-commit and CI.
