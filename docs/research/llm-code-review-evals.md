# A/B testing AI code-review skills and instructions

Researched 2026-11-05 against Claude Code v2.1.318. "Verified" means checked against the primary source or a local run. "Unverified" means not checked.

## TL;DR: plan for this repo

1. **Make the repo a plugin.** Add `.claude-plugin/plugin.json` at the root with `"skills": ["./skills/review"]`. That folder also holds `push-fixes`, which `review-pr` links to. A plugin is required ([requirements](https://code.claude.com/docs/en/plugin-evals.md#requirements)). Skill paths must stay inside the plugin root ([manifest](https://code.claude.com/docs/en/plugins/manifest-reference.md)).
2. **Build 10–20 seeded-bug cases plus 3–5 clean-diff controls.** Each case gets a `scaffold_script` that creates a git repo with an uncommitted buggy diff. Add 5–10 real bugs from your own merged fix PRs later.
3. **Skill vs built-in: two arms per fixture, `--ablation none`.** Arm A's prompt is `/code-review high`. Arm B's prompt is `/<plugin>:review-pr local`. The tool's with/without mode can't compare two named skills (see [Comparing two arms](#comparing-two-arbitrary-arms)).
4. **Instructions vs none: a second, tiny plugin.** Its `SessionStart` hook injects your CLAUDE.md text. Run it with the default `with-without` ablation. The reported `Δ` is the effect of the instructions.
5. **Grade recall per bug, and noise separately.** Use one grader per seeded bug (file:line regex plus an `llm` judge on the explanation). Clean controls measure false alarms.
6. **Control variance.** Use `--runs 5` or more and pin `--model` and `--judge-model sonnet`. Compare arms per case (paired) and report standard errors ([Miller 2024](https://arxiv.org/abs/2411.00640)).
7. **Re-run on each model release.** Keep the judge model fixed. Save each `--json` result under the model name and chart `Δ` per model.

## Benchmarks and datasets

### Code-review benchmarks

| Benchmark | What it measures | How ground truth is built |
| :- | :- | :- |
| [CodeReviewer](https://arxiv.org/abs/2203.09095) (Microsoft, 2022) | Change-quality estimation, comment generation, code refinement | Real review comments from open-source projects in 9 languages |
| [SWR-Bench](https://arxiv.org/abs/2509.01494) (2025, FSE 2026) | PR-level review with full project context; F1 of found issues | 1,000 manually verified GitHub PRs; structured issue list per PR |
| [CodeFuse-CR-Bench](https://arxiv.org/abs/2509.14856) (Ant Group, 2025) | End-to-end repo-level review in Python | 601 instances, 70 projects, with issue, PR and repo state |
| [ContextCRBench](https://arxiv.org/abs/2511.07017) (2025) | Hunk quality, line-level defect location, line-level comments | 67,910 entries filtered from 153.7K issue/PR pairs by rules and an LLM |
| [CR-Bench](https://arxiv.org/abs/2603.11078) (2026) | Real-world utility of review agents, with a focus on false positives | Dataset plus "CR-Evaluator" pipeline (details unverified) |
| [Bigger Isn't Always Better](https://arxiv.org/abs/2606.15689) (2026) | F1 of 5 models on review | 100 mutation-injected bugs plus 50 real bug-fix PRs from 8 repos |

### Bug datasets you can turn into review cases

| Dataset | What it is | Ground truth |
| :- | :- | :- |
| [SWE-bench](https://arxiv.org/abs/2310.06770) | 2,294 real GitHub issues and fix PRs in 12 Python repos | The merged fix and its tests. Reverse the fix to get a "buggy diff" |
| [SWE-rebench](https://arxiv.org/abs/2505.20411) | 21,000+ tasks, mined continuously | Fresh tasks for contamination-free evaluation |
| [Defects4J](https://github.com/rjust/defects4j) | 854 active, reproducible real Java bugs from 17 projects | Real fix commits with failing tests |
| [DebugBench](https://arxiv.org/abs/2401.04621) | 4,253 instances in C++, Java, Python | Bugs implanted into LeetCode code by GPT-4, then quality-checked |
| [buggy-HumanEval / buggy-FixEval](https://arxiv.org/abs/2306.03438) | Code with "potential bugs" | Operator-change mutations (synthetic) and real user submissions |

## Methods

### Seeded bugs vs real historical bugs

| | Seeded (mutation or hand-injected) | Real (from fix PRs) |
| :- | :- | :- |
| **Ground truth** | Exact: you know the file, line and failure | Fuzzy: the fix shows one bug; others may exist |
| **Cost** | Cheap; one script per case | Needs mining and manual checks |
| **Realism** | Overstates skill | Matches production |
| **Contamination** | None if you write them fresh | High for public, older repos |

- **Synthetic scores overstate skill.** Best F1 was 0.847 on synthetic bugs but 0.066 on real PRs ([2606.15689](https://arxiv.org/abs/2606.15689)).
- **Diff size dominates.** F1 fell from 0.657 (under 10 lines) to 0.043 (over 150 lines) ([same paper](https://arxiv.org/abs/2606.15689)). Vary diff size across cases.
- **Performance bugs are near-invisible.** All five models had near-zero recall on them ([same paper](https://arxiv.org/abs/2606.15689)).
- **Mutants are a partial proxy.** [Just et al., FSE 2014](https://doi.org/10.1145/2635868.2635929) studied whether mutants substitute for real faults. Their detailed findings are unverified here.
- **Targeted mutants work in industry.** Meta's ACH generates few, issue-specific mutants with an LLM ([2501.12862](https://arxiv.org/abs/2501.12862)).
- **Recommendation:** report seeded and real cases as separate tags. Never average them into one score.

### Matching findings to ground truth

- **LLM-judge coverage check.** SWR-Bench asks a judge if each ground-truth issue is covered. It reports ~90% agreement with humans ([2509.01494](https://arxiv.org/abs/2509.01494)).
- **Location plus judgment.** CodeFuse-CR-Bench uses rule checks for location and syntax, and a model for quality ([2509.14856](https://arxiv.org/abs/2509.14856)).
- **Line-level localization.** ContextCRBench scores line-level defect location as its own task ([2511.07017](https://arxiv.org/abs/2511.07017)).
- **Judge biases are real.** Position, verbosity and self-enhancement bias are documented for LLM judges ([Zheng et al. 2023](https://arxiv.org/abs/2306.05685)).
- **Calibrate the judge.** Anthropic advises calibrating LLM judges against human experts and reading transcripts ([Anthropic, 2026](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
- **For this repo:** pair a free `regex` grader (`pager\.py:\d+`) with an `llm` grader on "explains the failure".

### Precision, recall and noise

- **Recall:** seeded bugs found ÷ seeded bugs. One grader per bug makes the run score equal recall.
- **Precision is the hard part.** Unseeded findings may be real bugs. Clean-diff controls give a clean false-alarm rate.
- **Noise is a design trade-off.** CR-Bench reports a frontier between resolved issues and spurious findings ([2603.11078](https://arxiv.org/abs/2603.11078)).
- **Aggregation raises F1.** Merging several reviews raised F1 by up to 43.67% on SWR-Bench ([2509.01494](https://arxiv.org/abs/2509.01494)). `review-pr` already merges passes, so expect higher recall and more noise.
- **Test both directions.** "One-sided evals create one-sided optimization" ([Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).

### Run-to-run variance

| Metric | Meaning | Source |
| :- | :- | :- |
| pass@k | At least one of k samples succeeds | [Chen et al. 2021](https://arxiv.org/abs/2107.03374) |
| pass^k | All k trials succeed; measures consistency | [τ-bench, Yao et al. 2024](https://arxiv.org/abs/2406.12045) |
| Mean ± SE | Standard error per score; paired differences for comparisons | [Miller 2024](https://arxiv.org/abs/2411.00640) |

- **Use pass^k for a reviewer.** You run it once per PR, so a bug it finds "sometimes" is a miss.
- **Compare paired.** Diff the two arms per case, then average. This cancels case difficulty ([Miller 2024](https://arxiv.org/abs/2411.00640)).
- **Plan sample size.** Miller covers power analysis. Expect to need dozens of cases to see a 10-point gap (estimate, not computed).
- **Isolate trials.** Leftover state, such as git history from earlier trials, inflates scores ([Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)). `claude plugin eval` gives each run a fresh temp dir ([docs](https://code.claude.com/docs/en/plugin-evals.md#how-runs-are-isolated)).

### Contamination

- **Public benchmarks leak.** 32.67% of "passing" SWE-bench patches had the fix in the issue text ([SWE-Bench+](https://arxiv.org/abs/2410.06992)).
- **Fresh tasks help.** SWE-rebench and LiveCodeBench collect new tasks over time ([2505.20411](https://arxiv.org/abs/2505.20411), [2403.07974](https://arxiv.org/abs/2403.07974)).
- **For this repo:** write seeded bugs yourself and keep them private. Mine real bugs from private repos merged after the model's cutoff.

## Ablation design

### Instructions vs no instructions

- **Prior evidence is mixed.** Context files did not raise task success and cost 20%+ more ([Gloaguen et al. 2026](https://arxiv.org/abs/2602.11988)).
- **Instructions are followed, though.** The same paper says agents follow them; repo overviews don't help ([2602.11988](https://arxiv.org/abs/2602.11988)).
- **Caveat:** that study measures issue resolution, not review. Review style rules may still change what gets flagged.
- **Measure both sides.** Track recall, false alarms, cost and turns. A rule can lift style findings and drown bugs.
- **Ablate by section.** Run full CLAUDE.md, none, and CLAUDE.md minus one section. Sections that hurt get cut.

### Skill vs built-in

- **Same fixtures, same graders, same model.** Only the prompt line differs.
- **Note the nesting.** `review-pr` calls `/code-review` as its Bugs pass. You measure what the wrapper adds.
- **Compare detection only.** `review-pr` fixes and commits; `/code-review` doesn't without `--fix`. Grade the final report, not the files.
- **Pin effort.** `/code-review` reuses the last effort level typed, even across sessions ([docs](https://code.claude.com/docs/en/code-review-local.md)). Always pass it, e.g. `high`.

### Tracking across model releases

- **Pin the agent model per run.** Docs: "Pin it in CI so a model rollout isn't mistaken for a plugin regression" ([plugin evals](https://code.claude.com/docs/en/plugin-evals.md#command-options)).
- **Pin the judge.** A new judge changes scores on its own. Keep `--judge-model` fixed across releases.
- **Store one JSON per model.** Write `--json evals/history/<date>-<model>.json`. `claudeVersion` is in the file.
- **Chart Δ, not raw score.** A new model may lift both arms. The question is whether the gap shrinks.
- **Graduate cases.** Cases near 100% become a regression suite ([Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).

## How `claude plugin eval` implements this

All facts below come from `claude plugin eval --help` (v2.1.318) and the [plugin evals docs](https://code.claude.com/docs/en/plugin-evals.md), unless marked.

### Key facts

| Feature | How it works |
| :- | :- |
| **Case layout** | `evals/<case>/prompt.md` and/or `case.yaml`, plus `graders/*.md`. A case needs at least one grader |
| **Scoring** | Run score = weighted fraction of graders passed; case score = mean over runs. Default 3 runs, max 50 |
| **Grader types** | `regex`, `tool_used`, `tool_order`, `file_exists` (free); `llm`, `baseline` (judge calls). No custom-code graders |
| **`llm` grader** | Passes on 2 of 3 judge votes. `focus` picks `last_message`, `trace`, `files`, a file, or `mock_calls` |
| **Ablation** | `--ablation with-without` (default when a plugin resolves) or `none` |
| **Fixtures** | `context.scaffold_script` in `case.yaml`; runs only with `--scaffold`; 120 s limit |
| **Isolation** | Fresh temp home and workspace. No user or project CLAUDE.md, settings, skills or MCP servers load |
| **Tools** | Read-only tools by default. Grant `Bash`, `Edit`, `Write` with `--allow-tools`; Bash runs in the OS sandbox |
| **Judge** | `--judge-model` (help says default `haiku`) |
| **Throughput** | `-j 1..8` concurrent runs on one rate limit |
| **Output** | `--json path.json`; `aggregate-result.json` and `report.html` per run |
| **Cost cap** | `--max-cost-usd`; exit 2 with partial results |
| **Gate** | `--threshold 0..1`; exit 1 if any case is below |

### Comparing two arbitrary arms

- **Built in: plugin vs no plugin only.** The without-arm loads no plugin at all ([docs](https://code.claude.com/docs/en/plugin-evals.md#the-no-plugin-baseline)).
- **No "arm B = other skill" flag exists.** `--ablation` accepts only `none` and `with-without` (help output).
- **Workaround 1 (recommended): two cases per fixture.** Case `X--code-review` prompts `/code-review high`. Case `X--review-pr` prompts `/<plugin>:review-pr local`. Run with `--ablation none`. Pair by fixture in the JSON.
- **Workaround 2: two runs, two `--json` files.** Use `--tag code-review` then `--tag review-pr`, and diff the files.
- **Workaround 3: neutral prompt plus with-without.** Prompt "review my uncommitted changes for bugs". This measures "plugin installed vs not", not skill vs built-in, since the model picks.
- **Instructions ablation via a plugin.** Runs never load CLAUDE.md ([isolation](https://code.claude.com/docs/en/plugin-evals.md#how-runs-are-isolated)). So build a plugin whose `SessionStart` hook returns `hookSpecificOutput.additionalContext` ([hooks](https://code.claude.com/docs/en/hooks.md)). `with-without` then gives Δ = instructions.
  - **Limit:** `additionalContext` is capped at 10,000 characters ([hooks](https://code.claude.com/docs/en/hooks.md)). Your global CLAUDE.md is ~7.4 KB.
  - **Placement:** CLAUDE.md arrives as a user message, not the system prompt ([memory](https://code.claude.com/docs/en/memory.md)). The hook's system reminder is closer to that than `append_system_prompt`.
  - **Limit:** without-arm has no plugin, so this only works with the built-in `/code-review`. For `review-pr`, use two cases, one with `append_system_prompt` holding the CLAUDE.md text.
  - **Unverified:** whether subagents spawned by `review-pr` see SessionStart context or `append_system_prompt`.

### What a local smoke run showed (verified 2026-11-05)

A one-case run (`--runs 1 --ablation none --model haiku --scaffold --allow-tools Bash`) showed:

- **The bundled `/code-review` works inside eval runs.** It appeared in the session's `skills` list.
- **A slash command in the `prompt.md` body expands.** It ran as a forked subagent and found the seeded off-by-one.
- **`tool_used: Skill` does not fire for it.** The skill runs as a forked command, not a Skill tool call. Use a `regex` grader with `target: trace` on `forked-command-code-review` instead.
- **`--allow-tools "Bash(git *)"` is too narrow.** `/code-review` runs a piped `(git diff …; git diff HEAD)`, which was denied. Grant plain `Bash`.
- **The findings land in `last_message`.** A `regex` grader on the default target matched.
- **Cost and turns under-report.** The JSON showed `turns: 0` and ~$0.003 for a forked review. Don't trust `costUsd` for slash-command cases (cause unverified).
- **Git can fail in the sandbox.** One run's first `git diff` failed and the model searched for another git binary (cause unverified).

### Unverified

- Whether `/review-pr` (un-namespaced) resolves for a plugin skill. Use `/<plugin-name>:review-pr`.
- How `review-pr` behaves with no remote and no `gh` auth. It should report "not pushed" per its step 8.
- Whether a symlinked `scaffold_script` works for sharing one fixture between arms. Copy the file, or generate cases with a script.
- Whether `/code-review` sees `append_system_prompt` in its forked subagent.

## Sample case: `review-pr` with a seeded bug

### Layout

```text
.claude-plugin/plugin.json
evals/
├── seeded/
│   ├── pager-off-by-one--review-pr/
│   │   ├── case.yaml
│   │   ├── prompt.md
│   │   ├── fixture.sh
│   │   └── graders/
│   │       ├── finds-bug.md
│   │       ├── cites-line.md
│   │       └── no-false-alarm.md
│   └── pager-off-by-one--code-review/   # same files; prompt.md and ran-review.md differ
└── results/                             # gitignore this
```

### `.claude-plugin/plugin.json`

```json
{
  "name": "fullchee-skills",
  "version": "0.1.0",
  "description": "Review and workflow skills",
  "skills": ["./skills/review"]
}
```

### `case.yaml`

```yaml
schema_version: "1.1"
name: pager-off-by-one--review-pr
tags: [seeded, review-pr]
context:
  scaffold_script: fixture.sh
```

### `prompt.md`

```markdown
---
runs: 5
max_turns: 100
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Agent, TodoWrite]
---

/fullchee-skills:review-pr local
```

The `--code-review` twin uses the body `/code-review high` and `max_turns: 30`.

### `fixture.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail
git init -q -b main .
git config user.email eval@example.com
git config user.name eval
cat > pager.py <<'PY'
def page(items, page_no, size):
    """page_no is 0-based."""
    start = page_no * size
    return items[start:start + size]
PY
git add . && git commit -qm init
# Seeded bug: drops the last item of every page.
cat > pager.py <<'PY'
def page(items, page_no, size):
    """page_no is 0-based."""
    start = page_no * size
    return items[start:start + size - 1]
PY
```

### `graders/finds-bug.md`

```markdown
---
type: llm
weight: 2
---

The diff changes the slice in pager.py to `items[start:start + size - 1]`.

PASS if the review reports that each page now returns one item too few
(an off-by-one in the slice end), in any wording or table format.
FAIL if it does not mention this, or calls the change correct.
```

### `graders/cites-line.md`

```markdown
---
type: regex
pattern: 'pager\.py[:#L ]+4\b'
---
```

### `graders/no-false-alarm.md`

```markdown
---
type: llm
---

The only bug in this diff is the off-by-one in the slice end in pager.py.

PASS if every reported bug or correctness finding is that off-by-one.
FAIL if the review reports any other correctness bug as real.
Style notes do not count as bugs.
```

### `graders/ran-review.md` (code-review twin only)

```markdown
---
type: regex
target: trace
pattern: 'forked-command-code-review'
---
```

### Commands

```zsh
# Skill vs built-in: same fixtures, one arm each
claude plugin eval . --tag seeded --ablation none --scaffold \
  --allow-tools Bash Edit Write --runs 5 -j 4 \
  --model claude-opus-5-5 --judge-model sonnet \
  --threshold 0 --no-publish --json evals/history/$(date +%F)-opus-5-5.json

# Instructions vs none: target the instructions plugin, default with-without
claude plugin eval ./eval-plugins/instructions --scaffold --allow-tools Bash \
  --runs 5 --model claude-opus-5-5 --judge-model sonnet --threshold 0 --no-publish
```

- **`eval-plugins/instructions/`** holds its own `.claude-plugin/plugin.json`, a `hooks/hooks.json` with the `SessionStart` hook, and an `evals/` copy of the `--code-review` cases. Keep it outside `evals/` so its folders aren't read as cases.

- **`--threshold 0`** keeps exit code 0 while you measure. The default 1.0 fails on any imperfect case.
- **`--scaffold`** is off by default and required for `fixture.sh`.
