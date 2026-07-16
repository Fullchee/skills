---
name: walk-me-through-example
description: Walk through code or a migration using one concrete example with sample rows. Show exact data state before and after each major operation. Use when the user wants to understand a migration, algorithm, or data transformation step-by-step.
user-invocable: true
argument-hint: "[file or selection to walk through]"
---

# walk-me-through-example

Explain code by tracing one concrete example from start to finish.

## Process

1. **Pick one example** — construct the smallest realistic sample dataset that exercises the interesting path. Name every row (e.g. `feedback_id=2`, `reaction_id=4`).

2. **Show state before** — display the relevant table/data structure as it exists before any operation runs.

3. **Walk each operation** — for each meaningful step in the code:
   - State what the operation does in one sentence
   - Show which rows are selected, skipped, modified, or deleted
   - Show the resulting data state (only what changed)

4. **Reference the code** — link each step to the specific lines that drive it.

5. **One comment per step** — each step is a self-contained unit. Each references "example from above" so a reader can follow the chain without re-reading earlier steps.

## Rules

- Use the same example rows throughout — never introduce new rows mid-walk
- Show actual values, not placeholders (e.g. `reaction_id=4 (add_to_action_list)` not `reaction_id=X`)
- When a row survives an operation, say so explicitly — silence reads as "touched"
- When a cascading delete or side effect happens, call it out and cite the model/constraint that causes it
- Keep each step to 3–6 lines; if a step needs more, split it

## Output format

Output as a sequence of Markdown comment blocks, each titled **Step N: [operation name]**, with the data state shown as a fenced code block using table-style rows.
