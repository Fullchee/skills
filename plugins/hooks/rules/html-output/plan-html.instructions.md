---
paths: ".plans/*.html"
---

# Plan Visualization HTML

The HTML companion to `.plans/<ticket>-<slug>.md`: same basename, a short stakeholder view of the plan. The HTML Output Conventions rule also applies.

## Three tabs

1. **High level**: WHY → WHAT → HOW, in falling visual weight.
   - **WHY** (biggest): the problem and its consequence ("…and that blocks Y"). No subject-matter content.
   - **WHAT** (hero): the deliverable, who benefits, and its cost (effort, files touched, code or docs only). State any part of WHY the plan leaves unsolved here, not in HOW.
   - **HOW** (collapsed `<details>`): numbered steps tagged `new` / `edit` / `check` / `later`, with a one-line legend, plus resolved decisions.
   - The biggest element answers "what are we building", not "what is this about". Subject-matter diagrams go in tab 2.
2. **Deep dive**, in this order, each full width:
   1. **Checklist** from the `.md`'s `## Checklist`: disabled checkboxes, done items struck through, an `n/m done` counter, `columns:2` on desktop. Each item links to its scenario's `id` (`→ <a href="#scn-…">name</a>`).
   2. **Change flow chart**: _system → change → effect_, made with the `archify` skill. Keep the spec as `.plans/<basename>.archify.json`. Embed a cropped PNG screenshot as a data URI, not archify's viewer. Without archify, hand-draw a small inline SVG and say so.
   3. **Narrative**: the research, as declarative scenarios (behaviour, never UI steps or calls) with detail in sub-bullets.
3. **References considered**: each source, why it was consulted and what it added.

## Fidelity

- Every fact in the HTML traces to the `.md`. A new fact goes into the `.md` first.
- High level shows 5–15% of the `.md`'s words. Facts (names, `file:line`, counts) stay reachable through a tooltip or `<details>`; never invent rationale.
- Deep dive never exceeds the `.md`'s word count.
- Tooltips use `data-tip` with CSS `::after`, not `title=`. Tabs use radio inputs placed as direct siblings of the container holding the tab bar and panels.

## Review loop

- After every write, run `plannotator annotate <file>.html` in the background (longest timeout). Without `plannotator`, `open` the file.
- Apply annotations to the `.md`, regenerate, and reopen in Plannotator.
- Stop when the person submits with no annotations, closes it, or it times out. After a timeout, give them `! plannotator annotate <file>.html`.

## Before presenting

1. Parse the HTML with a real parser to check tag balance.
2. Screenshot every tab with headless Chrome and look at each image.
3. Get an independent review (stakeholder and engineer fact-check). If that isn't possible, trace each Deep dive sentence to the `.md` yourself.
