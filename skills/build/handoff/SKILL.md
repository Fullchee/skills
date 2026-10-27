---
name: handoff
description: Compact the current conversation into a handoff document for another agent to pick up. Callable by the user or by another skill or agent (e.g. handoff-orca, handoff-zed).
argument-hint: "What will the next session be used for?"
---

Write a handoff document summarising the current conversation so a fresh agent can continue the work. Save to the temporary directory of the user's OS (`$TMPDIR`, else `/tmp`; `%TEMP%` on Windows) - not the current workspace.

Include a "suggested skills" section in the document, naming which skills the next agent should call the Skill tool for.

Do not duplicate content already captured in other artifacts (specs, plans, ADRs, issues, commits, diffs). Reference them by path or URL instead.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

If the caller passed arguments, treat them as a description of what the next session will focus on and tailor the doc accordingly.

When called by an agent or skill, do not ask the user questions. Pick sensible defaults, write the document, and reply with its absolute path on the first line.

## Next

End the reply with one recommended next step. Infer it from what just happened and the skills available (name it as a slash command), or say "Done".
