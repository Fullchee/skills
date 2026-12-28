---
name: ui-copy
description: Write or change user-visible strings (titles, labels, buttons, placeholders, errors, empty and loading states, accessibility labels). Use when adding or editing UI text, accessibility labels, OS permission prompts, or backend text a person sees, such as API error messages, validation errors and emails.
---

# UI copy

Every string a person sees or hears: titles, labels, buttons, placeholders, errors, empty and loading states, accessibility labels, OS permission prompts, and backend text such as API errors and emails. Logs, exceptions and API errors that only developers see keep their technical detail.

- **Write to the person, never about system state.** Each string answers "what does this mean for me, and what can I do now?". A string that narrates internal state, preconditions or progress is a log line, however accurate. `Stream closed before completion` → `The assistant stopped answering. Ask again.`
- **Errors**: say what happened, then what to do next. `Couldn’t <verb> <object>.` plus the next step. Offer a retry only if it can succeed.
- **Blocked states** give the precondition as an instruction: `Enter your password to continue.`
- **Address the person as "you".** Keep status codes, enum values, raw backend text and internal names out of titles. Map them to a label first.
- **Mechanics**: sentence case, `’` and `…` as in the existing strings, contractions, no `!`. Full sentences end with a period. Fragments (buttons, labels, placeholders) end without one.
- **Changing a shipped string**: fix the defect, not the sentence. A rewrite must read clearer to the person, not only follow these rules. Copy that the repo's design doc records as a decision stays until a person changes it.

Adapted from HumanLayer's [ui-copy skill](https://github.com/humanlayer/humanlayer/blob/08f6748f390ce95281da36eb2e568ae04f55b09f/.claude/skills/ui-copy/SKILL.md?plain=1#L8-L12).
