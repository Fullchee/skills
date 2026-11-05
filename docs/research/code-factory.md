# Code factory: ticket to merged PR with agents

Researched 2026-11-05. Scope: Fullchee first, then the Citylitics dev team through shared rules in `devteam-devops`.

Legend: **[repo]** = checked in this workspace. **[unverified]** = not confirmed against a primary source or live data.

## TL;DR

- **Most stages already have a skill.** The gap is the glue: no headless runner, no "ready for agent" signal in Jira, no metrics baseline.
- **Human review is the bottleneck, not coding.** Median first human review is 3.9 h, p75 is 43.6 h (last 60 merged PRs) [repo, see Baseline].
- **Evidence says AI can slow teams down.** METR's RCT found experienced devs 19% slower while believing they were faster ([METR 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)). Measure before and after.
- **Keep humans at three gates:** ticket ready, plan approved, merge.
- **Start with one runner, one ticket type, one person.** Roll out to the team only through `devteam-devops` propagation.

### First 2 weeks (Fullchee only)

1. **Record a baseline** from GitHub: cycle time, PRs merged per week, first-review wait, revert count. Script: see [Metrics](#metrics-measure-honestly).
2. **Add a Jira label `ready-for-agent`** plus a definition-of-ready checklist (below).
3. **Write one headless runner**: [`claude -p`](https://code.claude.com/docs/en/headless) with [`--worktree`](https://code.claude.com/docs/en/worktrees) on one ticket. It chains plan → `tdd` → `review-pr` → draft PR.
4. **Route only small tickets**: ≤1 point, testable scenarios, no migrations, no infra.
5. **Log every agent miss** in a failure log line or a `review-pr` rule (`/update-skill`).

### First quarter (team)

1. **Weeks 3-6:** run 10-20 tickets through the runner. Compare against the baseline. Stop if rework or review wait rises.
2. **Weeks 5-8:** auto-run `fix-ci` on red PRs, capped at 2 tries, then label for a human.
3. **Weeks 6-10:** move the runner to a trigger: Jira label → GitHub Actions or Cloud Build job running [claude-code-action](https://code.claude.com/docs/en/github-actions) in automation mode, or a [scheduled task](https://code.claude.com/docs/en/routines) polling Jira [design; Jira-to-Actions wiring unverified].
4. **Weeks 8-12:** propagate the proven pieces (definition of ready, runner prompt, evals) via `devteam-devops/scripts/cli-ai-config-propagator`.
5. **Each sprint:** a retro run on ~1 in 10 merged agent PRs proposes rule or check changes.

## Stage-by-stage

| Stage | Already have | Gap | Smallest next step |
|---|---|---|---|
| **Intake** | Team ticket template with scenarios and review instructions (`django/main/.claude/rules/jira/jira-ticket.instructions.md:6-20`). `/jira` interviews and drafts a PR breakdown (`skills/plan/jira/SKILL.md:46-57`). `sequence-jira` splits epics, output-only (`django/main/.claude/skills/sequence-jira/SKILL.md:3`). | No signal that a ticket is agent-ready. Local `jira-scenario-writing.instructions.md` is 0 bytes [repo]. | `ready-for-agent` label + checklist. |
| **Plan** | `.plans/<TICKET>-*.md` convention, 265 plan files [repo]. Plan Mode HARD-GATE (`django/main/AGENTS.md:24-28`). `grilling`, `to-spec`, `to-tickets` installed. | Plan approval is implicit in chat. Nothing stops a headless run from skipping it. | Runner stops after writing the plan; human approves by Jira comment or label. |
| **Implement** | Claude Code, Orca worktrees, `tdd`, `implement` (mattpocock). dmypy PostToolUse hook script (`django/main/.claude/hooks/dmypy-check.sh:1-30`). | All runs are interactive. The dmypy hook is not referenced in `.claude/settings*.json` [repo]. | One headless runner script; wire the dmypy hook. |
| **Verify** | CI: pytest + coverage threshold (`django/main/cicd/test-backend.sh:25-27`), Vitest, type-coverage (`cicd/test-frontend.sh:16-26`). `/playwright` and `/repro` run specs on the local stack (`skills/verify/playwright/SKILL.md:29-88`). | Playwright does not run in Cloud Build (`cicd/citylitics-app-ci-cd.yaml` has no Playwright step) [repo]. UI evidence depends on a local stack. | Require `/playwright` evidence on agent PRs that touch `app/frontend`. |
| **Review** | CodeRabbit reviewed 60 of 60 recent PRs [repo]. `create-pr` runs `verify-changes` (`django/main/.claude/skills/create-pr/SKILL.md:49-55`). `/review-pr` fixes and pushes (`skills/review/review-pr/SKILL.md:16-71`). `/address-review`. OCR `delegate-review` command. CODEOWNERS gate on AI config (`django/main/.github/CODEOWNERS:1-3`). | Four AI review passes overlap. Human review wait is the slowest stage. | Pick one AI pass before humans see the PR; measure its false-positive rate. |
| **CI fix** | `/fix-ci` pulls Cloud Build logs and runs parallel fixers (`skills/review/fix-ci/SKILL.md:14-51`). | Manual trigger. No retry cap. Needs a human for `gcloud auth login` (`fix-ci/SKILL.md:24`). | Run it automatically on red agent PRs, max 2 tries, with a service account. |
| **Merge** | Human merges. Deploy runs from Cloud Build triggers managed in Terraform (`devteam-devops/infra/environments/*/citylitics_user_platform/cloud_build_trigger*.tf`). | None. Keep it human. | Track reverts and hotfixes per agent PR. |

### Definition of ready (agent route)

A ticket gets `ready-for-agent` only when all are true:

- **Scenarios are testable**: each maps to a test or a Playwright check.
- **Size**: ≤1 point (1 point = 1 day, `jira-ticket.instructions.md:17`).
- **Files named**: the ticket or plan lists the modules to touch.
- **Review instructions**: localhost URLs a reviewer can click.
- **Excluded**: migrations, auth, infra, payments, data deletes.

## Where humans gate

| Gate | Why a human | Agent does before it |
|---|---|---|
| **Ticket ready** | Agents build the wrong thing when the spec is vague. | `/jira` drafts; `grilling` asks questions. |
| **Plan approved** | Cheapest point to catch a wrong approach. | Writes `.plans/` file and approach. |
| **Merge** | Accountability; one-way doors. | Tests, Playwright evidence, AI review, CI green. |
| **Infra apply** | Prod risk; already a hard rule (`devteam-devops/AGENTS.md:20-29`). | Plan only. |
| **AI config changes** | Rules steer every future run. | Already gated by CODEOWNERS. |

**Route to agents first:**

- **Bug fixes with a repro**: `/repro` proves the bug; the spec becomes the test.
- **Small UI copy, filter or column changes** with Playwright coverage.
- **Lint and type ratchets**: one file per PR.
- **Test backfills** for code with clear behaviour.
- **Dependency bumps** with green CI.

**Keep human-led:** data migrations (`/create-migration` stays interactive), multi-DB routing, auth, Terraform.

## Prior art

What teams that run agent pipelines report. All are self-reported, not controlled studies.

| Team | Setup | Result | Lesson for us |
|---|---|---|---|
| **Stripe Minions** | One-shot agents on devboxes; humans review every PR. | "Over a thousand" PRs merged per week ([Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents)). | Cap CI retries: "at most two CI runs". |
| **Spotify Honk** | Claude Code background agent for fleet migrations. | 1,500+ merged PRs, 60-90% time saved ([part 1](https://engineering.atspotify.com/2025/11/spotifys-background-coding-agent-part-1)). | Stop hook runs checks; an LLM judge vetoes about a quarter of sessions ([part 3](https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3)). |
| **Airbnb** | Staged pipeline with retries for Enzyme to RTL. | 1.5-year estimate done in 6 weeks ([Airbnb](https://airbnb.tech/?p=366)) [URL slug unverified]. | Narrow, repetitive, well-tested work suits agents first. |
| **Google** | LLM-assisted code migrations. | "Reduce the time needed for migrations significantly" ([arXiv 2501.06972](https://arxiv.org/abs/2501.06972)). | Same: migrations with a clear oracle. |
| **Uber uReview** | AI review on most diffs. | 75% of comments rated useful; 65%+ addressed ([Uber](https://www.uber.com/blog/ureview/)). | Track whether AI review comments get addressed. |
| **GitHub Copilot agent** | Agent cannot approve or merge; requester cannot approve its PR. | Built-in limits ([GitHub docs](https://docs.github.com/en/copilot/concepts/agents/cloud-agent/risks-and-mitigations)). | Copy these gates. |

Anthropic guidance that shapes the design:

- **Start simple**: find "the simplest solution possible" before adding agents ([Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)).
- **Give it a check it can run**: "Claude stops when the work looks done… that makes you the test suite" ([best practices](https://code.claude.com/docs/en/best-practices)).
- **Unattended checklist**: does it know what done looks like, can it check its own work, what may it touch ([best practices](https://code.claude.com/docs/en/best-practices)).
- **Long runs**: one feature per session, progress file, and "It is unacceptable to remove or edit tests" ([Effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)).
- **Browser end-to-end checks beat unit tests alone** for agent verification (same post). This backs `/playwright`.
- **Isolate stages**: each subagent has its own context and tools ([subagents](https://code.claude.com/docs/en/sub-agents)).

Claude Code building blocks for the runner:

- **`claude -p`** with `--allowedTools` and `--output-format json` ([headless](https://code.claude.com/docs/en/headless)).
- **`--permission-prompts none`** denies anything that would prompt; use it unattended (same page).
- **`--bare`** skips local skills, hooks and CLAUDE.md for repeatable runs (same page). Trade-off: our runner needs skills, so load them explicitly.
- **Hooks**: a Stop hook with exit 2 keeps the agent working until tests pass ([hooks](https://code.claude.com/docs/en/hooks)).
- **GitHub Action**: only write-access users trigger it; `use_vertex` routes inference through GCP ([GitHub Actions](https://code.claude.com/docs/en/github-actions)).
- **Agent SDK**: same loop as a library, for a custom orchestrator later ([Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview)).


## mattpocock/skills: reuse, adapt, skip

[mattpocock/skills](https://github.com/mattpocock/skills) (read at commit `4ae2317`, 2026-10-31) already sketches a factory. Its in-progress [`software-factory`](https://github.com/mattpocock/skills/blob/main/skills/in-progress/software-factory/SKILL.md) skill defines tasks, triggers, runs and runners. Its rule: "A run never waits for a human: it ends, and the human's later change to the ticket tracker or git host triggers a new run."

**Its pipeline:** `grill-with-docs` → `to-spec` → `to-tickets` (tracer-bullet slices with blocking edges) → `triage` (`ready-for-agent`) → `implement` / `implement-spec` (`tdd` per ticket, worktree per subagent) → `code-review` → `pr` → `retro`.

**Already adopted here:** `grilling`, `tdd`, `domain-modeling`, `codebase-design`, `diagnosing-bugs`, `prototype`, `research`, `wizard`, `writing-for-agents`, and a `handoff` fork (`README.md:12`). Triage labels (`docs/agents/triage-labels.md:5-11`), GitHub issue tracker (`docs/agents/issue-tracker.md:1-14`), `CONTEXT.md` + `docs/adr/`. Also installed in `~/.claude/skills`: `to-spec`, `to-tickets`, `triage`, `implement`, `retro`, `code-review` [repo].

| Verdict | Item | Why |
|---|---|---|
| **Reuse as-is** | `software-factory` vocabulary and its five questions per task | Trigger, reads/writes, next run, human re-entry, dedupe. Use them to design each stage. |
| **Reuse as-is** | "Start slow": one trigger at a time, throttled, "cap every loop of runs at a few tries" | Matches Stripe's two-CI-run cap. |
| **Reuse as-is** | `tdd`, `code-review` (Standards + Spec axes), `retro` | Already installed; `review-pr` can call `code-review` as provider (`skills/review/review-pr/SKILL.md:24`). |
| **Adapt** | `triage` states → Jira labels | Same five states; map `ready-for-agent` to a Jira label, not a GitHub label. |
| **Adapt** | `to-tickets` → `/jira` + `sequence-jira` | Keep tracer-bullet slices and blocking edges; write Jira "blocks" links and the team's scenario template. |
| **Adapt** | `implement-spec` | Its worktree-per-ticket frontier fits Orca. Swap GitHub issue closing for Jira transitions. |
| **Adapt** | `pr` (before/after evidence, one-way vs two-way door) | Fold into `create-pr`'s template; `/playwright` already makes before/after shots. |
| **Adapt** | Example tasks: rework, ratchet, retro on 1 in 10 merges ([EXAMPLE-TASKS.md](https://github.com/mattpocock/skills/blob/main/skills/in-progress/software-factory/EXAMPLE-TASKS.md)) | Run on Cloud Build or Actions instead of a custom orchestrator. |
| **Skip** | `setup-matt-pocock-skills` GitHub-issues flow, `wayfinder` | Team work lives in Jira; wayfinder writes decision tickets to the tracker. |
| **Skip** | `GLOSSARY.md` rename | The team repo uses `CONTEXT-MAP.md` and `.plans/`; do not add a third doc layout. |
| **Note** | `software-factory` is in `skills/in-progress/` | Expect changes; pin a commit if you vendor it. |


## Feedback loops

Two loops keep the factory improving.

**Loop 1: failure logs and rules (per miss)**

1. A human catches a miss in review.
2. Decide: mechanical or judgement? Mechanical → a lint rule, hook or CI check. Judgement → a `review-pr` rule. This follows `retro`'s rule: "Default to building the check over writing the rule" ([retro](https://github.com/mattpocock/skills/blob/main/skills/engineering/retro/SKILL.md)).
3. Record it: `/update-skill` for a skill rule, a failure-log line for a habit.
4. Team-wide rules move to `devteam-devops` templates; `make propagate` copies them (`devteam-devops/AGENTS.md:18`).

**Loop 2: evals (per skill change)**

- **`claude plugin eval`** runs eval suites, compares against a no-plugin baseline, and can gate CI ([plugin evals](https://code.claude.com/docs/en/plugin-evals)).
- **This repo has no eval suites yet** [repo]. Its tests cover scripts only (`tests/`, run by `lefthook.yml` pre-commit).
- **First eval set**: 5-10 closed Jira tickets with known-good PRs. Replay the runner; grade on tests passing and reviewer-rated diff quality.
- **Keep a held-out set** so rules are not tuned to the eval ([Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)).
- **Run evals before propagating** any rule change to the team.


## Metrics (measure honestly)

### Baseline today [repo]

From `gh pr list --state merged --limit 60` on `django/main` (merged 2026-10-13 to 2026-11-05):

| Metric | Value |
|---|---|
| Merged PRs | 60 in ~3.5 weeks |
| Median PR open → merge | 19.6 h (p75 68.2 h) |
| Median first human review | 3.9 h (p75 43.6 h) |
| Median PR size | 168 lines changed |
| Reverts (by title) | 0 |
| PRs with a Jira key in the branch | 56 of 60 |
| PRs reviewed by CodeRabbit | 60 of 60 |
| Author split | 37 of 60 by Fullchee |

The author skew matters: team throughput already depends on one person. Watch per-author numbers, not just totals.

### What to track

| Metric | Why | Source |
|---|---|---|
| **Cycle time** (first commit → merge) | Throughput | GitHub API |
| **PRs merged per week**, agent vs human | Throughput | GitHub labels |
| **First human review wait** | Review bottleneck | GitHub reviews (exclude bots) |
| **Review rounds and comments per PR** | Review load | GitHub |
| **Revert and hotfix rate**, agent PRs vs others | Quality | Git log, Jira bug links |
| **Change fail rate, rework rate** | DORA stability ([DORA metrics](https://dora.dev/guides/dora-metrics/)) | Cloud Build deploys, incidents |
| **Cost per merged PR** | Cost | Already logged: `claude-token-usage-and-summary` posts tokens to Jira on push (`django/main/.pre-commit-config.yaml:55-59`) |

### Honesty rules

- **Baseline first**, for 2-4 weeks, before any change.
- **Label agent PRs** (`agent-authored`) so you can compare cohorts.
- **Do not trust felt speed.** METR devs expected 24% faster and still believed 20% faster after being 19% slower ([METR 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)).
- **The newer METR data is mixed.** Returning devs were 18% faster, but METR calls it an "unreliable signal" ([METR 2026](https://metr.org/blog/2026-02-24-uplift-update/)).
- **DORA 2024**: more AI adoption was linked to 1.5% lower throughput and 7.2% lower stability ([Google Cloud](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report)). Survey correlation, not cause.
- **DORA 2025**: AI is now linked to higher throughput, and acts as "an amplifier" of existing practice ([DORA 2025](https://dora.dev/research/2025/dora-report/)).
- **Watch duplication**: GitClear reports 4x more code cloning, 2020-2024 ([GitClear](https://www.gitclear.com/ai_assistant_code_quality_2025_research)). Vendor research.


## Risks

| Risk | Sign | Mitigation |
|---|---|---|
| **Review bottleneck** | First-review wait or PRs open per reviewer rises | Small PRs (<200 lines); plan gate catches bad approaches early; one AI review pass, not four. |
| **Quality drift** | Revert rate, bug tickets linked to agent PRs, cloned code rise | Deterministic checks first; rules from every miss; retro on 1 in 10 merges. |
| **Agents edit tests to pass** | Test files changed in a bug-fix PR without a reason | PreToolUse hook or review rule; Anthropic: "unacceptable to remove or edit tests" ([harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). |
| **Cost** | Tokens per merged PR climbs | Token logging already exists; cap turns (`--max-turns`) and retries. |
| **Flaky verification** | Playwright or CI failures that pass on rerun | Quarantine flaky specs; `fix-ci` must reproduce locally before fixing (`skills/review/fix-ci/SKILL.md:49`). |
| **Runaway loops** | Same PR pinged by rework runs | Cap at 2 tries, then label for a human ([Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents), [software-factory](https://github.com/mattpocock/skills/blob/main/skills/in-progress/software-factory/SKILL.md)). |
| **Secrets and prod access** | Agent needs `gcloud auth` or DB access | Read-only service account for logs; never prod writes; Terraform apply stays human (`devteam-devops/AGENTS.md:20-29`). |
| **Config drift between machines** | Local skip-worktree edits, e.g. the 0-byte lifecycle rule (`git ls-files -v` shows `S`) | Use `--bare` or a clean checkout for factory runs. |
| **Bus factor** | Factory works only on Fullchee's laptop | Move shared parts into `devteam-devops` templates; personal skills stay opt-in. |


## Sources

**Claude Code docs**

- [Headless mode](https://code.claude.com/docs/en/headless)
- [GitHub Actions](https://code.claude.com/docs/en/github-actions)
- [Hooks](https://code.claude.com/docs/en/hooks), [Subagents](https://code.claude.com/docs/en/sub-agents), [Worktrees](https://code.claude.com/docs/en/worktrees)
- [Scheduled tasks / routines](https://code.claude.com/docs/en/routines) (research preview), [Plugin evals](https://code.claude.com/docs/en/plugin-evals), [Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview)
- [Best practices](https://code.claude.com/docs/en/best-practices)

**Anthropic engineering**

- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- [Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- [How Anthropic teams use Claude Code](https://claude.com/blog/how-anthropic-teams-use-claude-code)

**Team write-ups**

- [Stripe Minions](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents)
- [Spotify Honk part 1](https://engineering.atspotify.com/2025/11/spotifys-background-coding-agent-part-1), [part 3](https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3)
- [Airbnb test migration](https://airbnb.tech/?p=366) [slug unverified]
- [Google LLM migrations](https://arxiv.org/abs/2501.06972), [Uber uReview](https://www.uber.com/blog/ureview/)
- [GitHub Copilot agent risks](https://docs.github.com/en/copilot/concepts/agents/cloud-agent/risks-and-mitigations)
- [mattpocock/skills](https://github.com/mattpocock/skills)

**Velocity research**

- [METR RCT 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/), [METR update 2026](https://metr.org/blog/2026-02-24-uplift-update/)
- [DORA 2024](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report), [DORA 2025](https://dora.dev/research/2025/dora-report/), [DORA metrics](https://dora.dev/guides/dora-metrics/)
- [GitClear 2025](https://www.gitclear.com/ai_assistant_code_quality_2025_research) (vendor)

**Not verified:** Stripe's 1,300/week figure, Google's file counts, Uber's 11% Minion share, and the claim that DORA 2025 still shows instability. Shopify was not researched.

