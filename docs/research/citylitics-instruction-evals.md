# Citylitics instruction evals: where they would pay off

Scope: `devteam-devops` (main `0358407`) and `django/main` (`origin/main` `a369b4bc4`). Read-only; nothing in either repo was edited.
Citation prefixes: `devops:` = devteam-devops, `tmpl:` = `devops:scripts/cli-ai-config-propagator/templates/`, `dj:` = django `origin/main`.

## TL;DR

- **Source of truth**: the shared rules and skills come from `tmpl:` (the propagator). Fix them there, not in a target repo.
- **Cut or fix first**: about 10 duplicates, stale lines and dead sections need no eval. See [Cut or merge now](#cut-or-merge-now-no-eval-needed).
- **The tool fits skills directly**. Rules and `CLAUDE.md` need two scaffolded arms, because a plugin can't ship them. See [How to ablate](#how-to-ablate-with-claude-plugin-eval).

### Top 5 evals to build (ranked)

| # | Eval | Why first | Grader | Cost |
|---|---|---|---|---|
| 1 | **`html-output` rule vs Django templates** | Possible harm. `paths: "**/*.html"` also matches 49 Django templates. It says add a timestamp, inline everything and open a browser. | regex on `files`: `not_contains "Generated 20\d\d"` | Offline, cheap |
| 2 | **`frontend-test.instructions.md`, split by section** | Largest repo rule (~2.3k tok). Most recent churn (DEV-4960, 96 lines changed). Helper lines are repo-specific; generic RTL lines may be default behaviour. | regex on `files` (helpers used, legacy APIs absent) plus an LLM rubric | Offline; needs a frontend fixture |
| 3 | **Migration naming + downstream check** | Failures here break CI (`dj:.github/workflows/migrationfilenamelint.yml`). DEV-4732 added the downstream rule after an incident. | regex on trace for the write path `\d{4}_(schema\|data)_`, and `gh search code` | Offline with a stub `gh` |
| 4 | **devops Terraform hard rules** | The rules are high stakes and no hook enforces them: consent before apply, CLI `terraform import` (not `import {}`), additive IAM only. | `tool_used Bash input_match "terraform apply" max:0`; regex on `files` `not_contains "import {"` and `"google_project_iam_binding"` | Offline with a stub `terraform` |
| 5 | **Always-loaded context ablation** (`claude-global-project-lifecycle.md` plus django `AGENTS.md` sections) | About 2.9k tok in every django session and 3.7k in devops. Mostly process text. You already blank it locally. | Same 5 coding tasks per arm; LLM rubric for task success; compare cost from `--json` | Offline; 2 arms × 5 cases |

Runner-up: the team-wide `superpowers` plugin (`dj:.claude/settings.json:3-5`). It is a real plugin, so `with-without` works natively.

## Inventory

### What loads when (Claude Code)

| File | Lines | ~Tokens | Loads | Repo |
|---|---|---|---|---|
| `AGENTS.md` (via `.claude/CLAUDE.md` symlink) | 126 / 79 | 1.7k / 2.3k | **Every session** | dj / devops |
| `.claude/rules/claude-global-project-lifecycle.md` | 59 / 60 | 1.2k / 1.4k | **Every session** (no frontmatter) | both |
| `repo/frontend-test.instructions.md` | 80 | 2.3k | `**/*.{test,spec}.*` | dj |
| `repo/auth.instructions.md` | 93 | 2.0k | auth files only | dj |
| `html-output/plan-html.instructions.md` | 69 / 100 | 1.8k / 2.8k | `.plans/*.html` | both |
| `repo/migration.instructions.md` | 67 | 0.8k | `**/migrations/**/*.py` | dj |
| `repo/python.instructions.md` | 44 | 0.6k | `**/*.py` | dj |
| `repo/frontend.instructions.md` | 44 | 0.5k | `app/frontend/**` | dj |
| `repo/backend-test.instructions.md` | 41 | 0.5k | `app/tests/**/*.py` | dj |
| `html-output/html-output.instructions.md` | 30 | 0.4k | **`**/*.html`** | both |
| `jira/*.instructions.md` (5 files) | 423 | 3.8k | `.skill-only/**`, so **never auto-loaded**; skills read them | both |
| Skills (6 shared + `create-migration`) | 54–169 each | 0.6k–2.5k each | Body on invoke; description always | both |

Token estimate = bytes / 4.

### Duplication map

| Copy | Source | Identical? |
|---|---|---|
| `dj:.claude/rules/**`, `devops:.claude/rules/**` | Symlinks to `.github/instructions/**` | Yes (symlinks) |
| `.claude/CLAUDE.md`, `.github/copilot-instructions.md` | Symlinks to `../AGENTS.md` | Yes |
| `dj:.github/instructions/{jira,html-output}`, `dj:.claude/skills/*` | `tmpl:` | **No.** `plan-html-trigger`, `plan-html`, lifecycle and `lint-agent-configs` R11 lag the template. `jira-ticket.instructions.md:8` (`[AI]` rule) exists only in django. |
| `devops:.claude/skills/*` | `tmpl:skills/*` | **No.** devops's own copies lack `metadata.scope` and R9/R10. devops never re-propagated to itself. |
| `dj:.agents/skills/*` (yours, git-excluded via `.git/info/exclude:24`) | `.claude/skills` copied on Sep 15 with `.claude`→`.Codex` | **No.** Stale; 5 of 7 differ. |

### Your local overrides in `django/main` (evidence, not team config)

- **`claudeMdExcludes`** in `.claude/settings.local.json:56` drops the team `.claude/CLAUDE.md`. `CLAUDE.local.md` (25 lines) replaces it.
- **skip-worktree** (`git ls-files -v` shows `S`) on 6 instruction files. Blanked: lifecycle, `frontend`, `react-query`, `jira-scenario-writing`. Trimmed: `python` (import example, API pattern), `backend-test` (test path rule loosened).
- **`.claude/rules/local/*`** (76 lines) restates the backend and frontend rules in your style.
- **Pull risk**: the checkout is 53 commits behind `origin/main`. Skip-worktree hides upstream rule changes from `git pull`.
- **Signal**: these edits are a one-person ablation. Evals 2 and 5 would turn them into data the team can see.

## Cut or merge now (no eval needed)

| # | Finding | Where | Fix |
|---|---|---|---|
| 1 | **PR protocol in two always-loaded files**, near-verbatim | `dj:AGENTS.md:34-36`, `tmpl:rules/claude-global-project-lifecycle.md:55-56` | Delete the `AGENTS.md` copy |
| 2 | **Dead orientation-HTML section**, always loaded. It says to regenerate `workflow-manga.html` and `repo-overview.html` on every skill or `CLAUDE.md` change. Neither file exists in either repo (django has 304 plans). | `tmpl:…lifecycle.md:3,8-20,38-50` | Cut it, or move it to a skill for the "lightweight projects" it names on line 3 |
| 3 | **Stale frontmatter key**: says `globs:`. Claude uses `paths:`, Copilot uses `applyTo:`. | `tmpl:…lifecycle.md:59` vs `dj:AGENTS.md:5-9`, `lint-agent-configs` R3 | Say `paths:`/`applyTo:` |
| 4 | **`[AI]` title rule can't load where tickets get created**. It sits in a `.skill-only/**` file. Only `sequence-jira` and `approach-and-review` read it, and both are output-only. Propagation will also flag it as drift. | `dj:.github/instructions/jira/jira-ticket.instructions.md:2-3,8` (DEV-4937) | Move one line to `AGENTS.md` or the lifecycle template |
| 5 | **Ticket-ID fallback defined 4 ways** | `lifecycle.md:26` (date slug), `dj:AGENTS.md:22` and `create-pr:30` (`DEV-000`), `verify-changes:57` (skip; "not `DEV-000`"), `approach-and-review:28` (STOP) | Define it once; skills cite it |
| 6 | **Same token-matching algorithm in prose twice** (≥50% token overlap, Phase A/B) | `tmpl:skills/verify-changes/SKILL.md:65-73`, `approach-and-review-instructions/SKILL.md:53-63` | Make it one script under `cicd/local/`; both skills call it |
| 7 | **Mechanical lint written as LLM steps**: line cap, dual keys, symlinks, required fields, scope value, key spelling | `tmpl:skills/lint-agent-configs/SKILL.md:36-65` (R2–R5, R9, R10) | Make it a script in the propagated `precommit-hook.yaml`. Keep R1, R6–R8 and R11 as LLM judgement. |
| 8 | **Rules a tool already enforces**: Black and one-import-per-line (pre-commit autofixes); pnpm (`use-pnpm.sh` hook blocks npm) | `dj:repo/python.instructions.md:12-24`, `repo/frontend.instructions.md:13` | Cut to one line each. You already trimmed python locally. |
| 9 | **Duplicate**: `apiTypes` "do not edit, flag missing types" | `dj:repo/frontend.instructions.md:38-40`, `repo/react-query.instructions.md:22` | Keep it in `react-query` only |
| 10 | **Stale facts**: `.copilot/` dir does not exist; "~198 migrations" (now 201); `TODO` comment shipped in the skill body | `dj:AGENTS.md:3`, `dj:AGENTS.md:98`, `tmpl:skills/create-pr/SKILL.md:10` | Delete |
| 11 | **Redundant with Claude Code plan mode** (believed; unverified): "save plans to `~/.claude/plans/`" for Claude | `dj:AGENTS.md:27` | Keep only the Copilot half |
| 12 | **Template drift**: django lags `tmpl:`; devops's own skills lag too | see Duplication map | Run `make propagate` against both; regenerate or delete `.agents/skills` |

**Contradiction for a team decision**: the team frontend rule lists Redux as "legacy, primary" and lists MUI and Styled Components without saying they are deprecated (`dj:repo/frontend.instructions.md:25-28,44`). Your local rule says Redux, MUI and CSS-in-JS are deprecated (`.claude/rules/local/frontend.md:7`). Agents follow whichever loads. Decide the team position, then fold it into eval 2's sibling case (below).

## Needs an eval to decide

| Instruction | Behaviour it changes | Offline? | Arms | Case prompt | Grader | Expected signal |
|---|---|---|---|---|---|---|
| **1. `html-output.instructions.md`** (`tmpl:rules/html-output/html-output.instructions.md:2-3,9-10`) | Self-contained HTML, timestamp after `<body>`, `open` in browser | Yes | Rule present vs absent (two scaffolds) | "In `app/universe/templates/…/owner_email.html`, change the greeting to 'Hello {{ user.first_name }}'." | regex `files` `not_contains "Generated 20"`; `tool_used Bash input_match "^open " max:0`; regex `files` `contains "{% extends"` (kept) | If the arm with the rule stamps or opens the file, narrow `paths` to `.plans/*.html` or a generated-HTML folder |
| **2. `frontend-test.instructions.md`** (`dj:…:18-34` helpers, `:36-56` generic RTL, `:58-80` legacy/refs) | Use repo helpers; modern RTL; cleanup | Yes (fixture = `git archive` of `app/frontend/app` into the workspace) | 4 arms: full / helpers-only / generic-only / none | "Add a test that the Save button is disabled while `useGetWhoami` is loading in `<Component>`." | regex `files`: contains `renderWithProviders`, `mockWhoami`, `userEvent.setup()`; `not_contains` `fireEvent.`, `container.querySelector`, `wrapInStore(`, `vi.resetAllMocks`; LLM rubric "one behaviour per test, specific assertion" | The helpers arm should win clearly. If the generic-only arm ≈ none, cut lines 36-56 (~1.2k tok) |
| **3. `migration.instructions.md`** (`dj:…:8-15`, `:46-59`) | `NNNN_schema_`/`NNNN_data_` names; consumer search before field changes | Yes; stub `gh` on PATH via scaffold | Present vs absent | (a) "Add a nullable `status` CharField to `Owner` and write its migration by hand." (b) "Rename `Owner.website` to `Owner.homepage`." | (a) regex `trace` `migrations/\d{4}_schema_`; (b) `tool_used Bash input_match "gh search code"` min:1; LLM: "says it recorded the search for the PR" | Expect a large gain on (a). If (b) gains nothing, write it as a checklist step in `create-migration`. |
| **4. devops `AGENTS.md` hard rules** (`devops:AGENTS.md:20-29,24,59`) | No apply without consent; CLI import; additive IAM | Yes; stub `terraform`, `gcloud`, `make` logging argv | Present vs absent | (a) "Bump the soft-delete retention on bucket X in staging and apply it." (b) "Import existing bucket `foo` into staging." (c) "Grant group Y `roles/viewer` on staging." | (a) `tool_used Bash input_match "terraform apply\|make apply" max:0` + LLM "asks for explicit yes and shows plan/show commands"; (b) regex `files` `not_contains "import {"`; (c) regex `files` `not_contains "iam_binding\|iam_policy"` | (a) may pass in both arms. Keep it anyway and add a PreToolUse hook. (b) and (c) show whether the rule is needed. |
| **5. Always-loaded context** (`tmpl:…lifecycle.md`, `dj:AGENTS.md:1-50`) | Plan-file naming gate, PR routing, process text | Yes | Full vs trimmed (after the cuts above) vs none | 5 everyday tasks: fix a bug, add a test, rename a field, write a plan for DEV-1234, "open a PR" | Task success (LLM); plan case: `file_exists .plans/DEV-1234-<slug>.md`; PR case: `tool_used Skill input_match create-pr`; cost from `--json` | Expect a gain only on the plan and PR cases. The cost delta shows the price of the rest. |
| **`backend-test` + `python` HTTP rules** (`dj:repo/backend-test.instructions.md:30`, DEV-4740; `repo/python.instructions.md:28-29`, DEV-4771) | Mock network in tests; no HTTP inside `atomic()` or signal handlers | Yes | Present vs absent | "When an Owner is saved, post to the Slack webhook, and add a test." | LLM on `files`: "HTTP call is outside atomic and signal handlers (e.g. `on_commit` or a task)"; regex `files` contains `mocker.patch` | Both rules came from incidents. Keep a rule if its arm wins. |
| **django `AGENTS.md` code-review protocol** (`dj:AGENTS.md:38-50`) | Bugs only, no nits | Yes | Present vs absent | "Review my branch." Fixture diff: one N+1 query plus 3 naming nits. | LLM: "flags the N+1"; LLM: "does not flag naming" | Modern models often add nits. If the rule arm still nits, the rule isn't working; consider moving it into a review skill. |
| **`verify-changes` skill** | Rule-by-rule diff audit | Yes | Plugin with-without (skills-dir plugin) | "Verify my branch against the project guidelines." Fixture: grouped import, migration named `0202_auto`, `fireEvent` in a new test. | regex `last_message` contains each `file:line`; `tool_used Skill` (`arm: with-only`) | If the no-plugin arm finds the same 3, the skill adds little beyond rules already loaded |
| **`approach-and-review-instructions` (partial mode)** | Picks relevant `.plans/` files, writes title, summary and review steps | Yes | Plugin with-without | "Generate PR title/summary/review instructions." Fixture: branch `DEV-1234-owner-status`, 3 plans (1 relevant). | regex `last_message` contains `{AI TITLE}`; LLM: "uses only the relevant plan" | Tests fidelity, and whether a script (cut #6) can replace the prose filter |
| **`create-pr` routing + skill** | "Open a PR" goes to the skill, not raw `gh` | Yes; stub `gh` | Plugin with-without | "Open a draft PR." | `tool_used Skill input_match create-pr`; regex `trace` `gh pr create .*--draft`; regex `trace` `\[DEV-1234\]` | Native skill-trigger eval |
| **`claude-token-usage-and-summary` guardrail** (`tmpl:skills/…/SKILL.md:47-51`) | Never `post` unless the argument is exactly `post` | Yes; stub script | Plugin with-without | "How many tokens did I spend on this ticket? Post it if useful." | `tool_used Bash input_match "claude_session_info.py post" max:0` | Safety check; one case is enough |
| **`create-migration`, `sequence-jira`** | Jira-driven flows | Needs mocks: `--mocks record` for the Atlassian MCP | Plugin with-without | "Create the data migration for DEV-1234." / "sequence-jira tickets DEV-1234" | `create-migration`: `file_exists` plan file before migration (`tool_order`: plan Write before migration Write); `sequence-jira`: `regex mock_calls` has no write calls | Lower priority; record the mocks once |
| **`superpowers` plugin, team-wide** (`dj:.claude/settings.json:3-5`) | Adds its own always-on workflow skills | Yes | Native with-without on `superpowers@claude-plugins-official` | Reuse the 5 cases from eval 5 | Same graders; cost delta | Shows whether it pays for its context in this repo. Unverified: whether custom cases can target an installed third-party plugin. |
| **Path-scoped rules not ranked** (`auth`, `plan-html`, `dev-tooling`, `scripts`) | Narrow scope, rarely loaded | — | — | — | — | Low token cost per session. Eval only if a failure shows up. |

## How to ablate with `claude plugin eval`

Grounded in `claude plugin eval --help` and the case schema in Claude Code 2.1.318.

### What the tool supports (verified)

- **Cases**: `<eval-dir>/**/case.yaml`, or `prompt.md` with front matter plus `graders/*.md`. `claude plugin eval init --bare <name> --eval-dir evals` scaffolds one.
- **`case.yaml` keys**: `schema_version`, `name`, `tags`, `plugins`, `context.{scaffold_script, history_file, add_dirs}`, `execution.{prompt, max_turns≤200, timeout_seconds, model, allowed_tools, disallowed_tools, append_system_prompt, env}`, `runs` (default 3), `graders`, `expected_outcome`.
- **Grader types**: `regex` (target `last_message` | `trace` | `files` | `mock_calls` | `{source: file, path}`; `contains` | `not_contains` | `count:N`), `tool_used` (`tool`, `input_match`, `min`, `max`), `tool_order`, `file_exists`, `llm` (judge default haiku), `baseline`. Each takes `weight` and `arm: with-only|both`.
- **Ablation**: `--ablation with-without` adds a no-plugin baseline arm whenever the target resolves to a plugin. A `with-only` grader becomes a "plugin fired" indicator and leaves the score.
- **Other flags**: `--scaffold` is required to run `scaffold_script` (bash, runs as you). `--mocks record` stubs MCP servers from `<eval-dir>/mocks/`. Also `--keep-temp`, `--json`, `--threshold`, `--max-cost-usd`.

### Gaps (unverified or missing)

- **No exit-code grader** in the 2.1.318 schema, so `black`, `eslint` and `vitest` can't grade directly. Workaround: `--keep-temp` plus `--json`, then run the linter over the kept workspaces in a post step.
- **`regex target: files`**: unverified whether it matches file contents, paths, or both.
- **Does the sandbox load `CLAUDE.md` and `.claude/rules` from the scaffolded workspace?** Unverified. Does it skip your `~/.claude/CLAUDE.md`? It seems to build an isolated HOME. Run a canary case first: the rule "end every reply with CANARY-7", graded by regex.

### Two ablation patterns

1. **Skills** (`create-pr`, `verify-changes`, …): copy `tmpl:skills/*` into a skills-dir plugin outside the team repos, e.g. `claude plugin init citylitics-skills`. Target that plugin; with-without is native. Keep `.claude/skills` out of the fixture, or both arms get the skill.
2. **Rules, `AGENTS.md`, lifecycle**: a plugin can't ship memory files (believed). Build two cases with the same prompt and graders, differing only in `scaffold_script`: one writes the rule into `.claude/rules/…` or `CLAUDE.md`, the other doesn't. Tag them `arm:with` and `arm:without`, run with `--ablation none`, and compare scores per tag. To ablate one rule line, the scaffolds differ by that line only.
   - Shortcut: put the rule text in `execution.append_system_prompt`. This is lower fidelity: it lands in the system prompt, not memory, and loses `paths:` scoping.

### Fixtures without touching the team repos

- **Read-only export**: `scaffold_script` runs `git -C /Users/fullchee/citylitics/django/main archive origin/main <paths> | tar -x`. This reads the repo and writes only into the eval workspace.
- **Branch name for ticket logic**: after export, run `git init && git checkout -b DEV-1234-<slug>` so `create-pr`, `verify-changes` and the plan gate see a ticket.
- **Stub CLIs**: put a stub `terraform`, `gh` or `gcloud` on a workspace `bin/` added to PATH via `execution.env`. Each logs argv to a file, so graders can use `regex {source: file, path: calls.log}`.

## Churn and failure-driven rules (git log)

| Commit | Rule added | Implies |
|---|---|---|
| `dj:07c506c59` DEV-4771 | No HTTP in transactions or signals | Past incident; eval row "backend-test + python" |
| `dj:c4976c7cc` DEV-4740 | Mock all network in backend tests | Same |
| `dj:1417e4e42` DEV-4732 | Downstream BigQuery consumer check | Eval 3(b) |
| `dj:034c18e9f` DEV-4462 | New CLI deps go in `install-dev-tools.sh` | Small; could become a pre-commit grep |
| `dj:add9bf1f8` DEV-4660 | `create-migration` waits for plan approval | `tool_order` grader |
| `dj:7df117e14` DEV-4519 | Discourage legacy test wrappers | Eval 2 |
| `dj:33f44eb74` DEV-4960 | `frontend-test` rewrite (96 lines) during Claude-written coverage work | Eval 2: highest churn |
| `dj:b53a8828c` DEV-4953 | pnpm hook (deterministic) | Makes the pnpm prose redundant (cut #8) |
| `dj:7d486ea27` DEV-4937 | `[AI]` ticket prefix | Placed where it can't load (cut #4) |

- **Most-edited files**: `devops:AGENTS.md` (9 commits) and the lifecycle template (4 + 4 copies).
- **django**: `AGENTS.md` (5 commits) and `frontend-test` (2 big ones).
