---
name: research
description: Investigate a question against high-trust primary sources and record the findings where they will be reread. Use when the user wants a topic researched, docs or API facts gathered, a tool compared, or reading legwork delegated to a background agent.
---

# Research

Spin up a **background agent** with a fresh context window, so you keep working while it reads.

Its job:

1. Investigate the question against **primary sources** (official docs, source code, specs, first-party APIs), not a secondary write-up of them. Follow every claim back to the source that owns it.
2. Cite each claim's source.
3. Record the findings by the rule below.

## Where the findings go

- **One-off research** (CI tuning, a tool comparison, a measurement that answers today's question): comment it on the branch's ticket or issue (the tracker `docs/agents/issue-tracker.md` names), or on its PR when there is no ticket. Do not add a repo file, even if the repo has a research folder.
- **A question that comes back** (store and account rules, a vendor's recurring limits): write one Markdown file where the repo already keeps such notes, and say where. If it has none, put it somewhere sensible and say where.

When unsure, ask whether the question will come up again. A repo file nobody reopens is clutter; a ticket comment stays with the work that needed it.
