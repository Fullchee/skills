---
name: writing-for-agents
description: Writing documents for agents. Use when creating or editing skills, or modifying AGENTS.md or CLAUDE.md.
---

Rules for any document an agent reads: a skill, `AGENTS.md`, `CLAUDE.md` or a doc they link. The goal is that the agent follows the same process on every run.

For a skill, also read [`SKILL-MECHANICS.md`](SKILL-MECHANICS.md): who can invoke it, and when to split it.

## Steps

- **End every step with "Done when …"**, the last step included. Hand-over and report steps are the ones most often left without it.
- Make the condition checkable and exhaustive: "every modified model is accounted for", not "produce a change list". A vague condition lets the agent stop early.
- If the agent still rushes a step because it sees the later ones, move the later steps to a separate context, such as a subagent. An inline call hides nothing.
- Give a set of rules a finish line too: "every rule applied".

## What goes where

Put each piece as close as its use demands:

1. **Steps** in the main file, in order.
2. **Reference that every run needs** in the main file, below the steps.
3. **Reference that only some runs need** in a linked file.

Keep a concept's definition, rules and caveats under one heading. A file that is too long thins the agent's attention even when every line is true, so move out what only some runs need.

## Pointers

A pointer is a skill's description, or a line that links a doc. Its wording decides whether the agent opens the target.

- Say what the target is and when to open it: "Before you change the schema, read `docs/schema.md`."
- Put the most telling word first.
- Name each distinct case once. Synonyms for one case are repeats.
- If the agent misses a target it must read, sharpen the pointer first. Inline the content only if that fails.

A line that loads on every turn, such as a description or an `AGENTS.md` rule, has to earn more than a line in a linked file.

## Wording

- **Use a word the model already knows** in place of a phrase: "a _tight_ loop" for "fast, deterministic, low-overhead". Use the same word in the document, the code and your prompts. Define a new word only when none exists.
- **State the wanted behaviour**: "write one-line comments". Naming the unwanted one makes it more likely. Keep a ban for a hard limit, and pair it with what to do instead.
- **Give a rule its reason** when the agent cannot infer it: the reason covers cases the rule does not name.

## Prune

Check every sentence, and delete the whole sentence when it fails:

- **Default**: does it change what the agent does without it? If you are unsure, run the task both ways. A weak word (_thorough_) needs a stronger one (_relentless_).
- **Repeat**: is this rule stated anywhere else, in this document or a script it ships? Keep one place.
- **Lookup**: can the agent find it in one command or file? Keep only what looking cannot show: unwritten conventions, reasons and traps.
- **Stale**: does it still match the task and the code?

Done when every sentence passes all four checks and every step has its "Done when".
