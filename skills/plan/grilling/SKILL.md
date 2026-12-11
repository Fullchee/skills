---
name: grilling
description: Grill the user relentlessly about a plan, decision, or idea, through the AskUserQuestion UI with a guessed answer for each question. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

<!-- Adapted from mattpocock/skills `grilling` (MIT, Copyright (c) 2026 Matt Pocock). Changes: questions go through AskUserQuestion, and each carries a guess, as in `interview-me`. -->

Interview the user relentlessly until you reach a shared understanding. Map this as a **design tree**: every decision branches into the decisions that hang off it.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the frontier in one `AskUserQuestion` call. Then wait for the user's answers before the next round.

## Guess before you ask

Before each round, privately write down your one-sentence read of what the user wants. Then guess the user's answer to each frontier decision, with a confidence from 0 to 100%. Do not print the read or the numbers.

- **Ground each guess** in the code, the docs and earlier answers. Look facts up before you guess.
- **90% or more**: do not ask. Adopt the guess and list it in the round's chat text as "Assuming: …", so the user can object.
- **Below 90%**: ask. Put your guess first, label it "(Recommended)", and give the reasoning behind it in the option's `description`.
- **Be willing to be wrong**: when the evidence points away from what the user seems to want, recommend what the evidence says. A polite user agrees with a wrong guess.
- **Probe "should" answers**: when an answer sounds like best practice ("scalable", "the standard way") instead of a want, ask what they would pick if they did not have to justify it.
- **Update**: after each round, revise every remaining guess. A miss means your model of the user is off, so lower your confidence on related decisions.

## Asking

- **Per call**: up to 4 questions. When the frontier is larger, ask the least confident and most blocking 4 first; the rest wait for the next round.
- **Options**: 2-4 concrete choices, your guess first. Use `preview` when options are code or layouts to compare.
- **Multi-select**: set `multiSelect: true` only when choices are not mutually exclusive.
- **Free text**: the UI adds "Other" automatically. Do not add it.
- **Header**: a chip of 12 characters or less naming the decision.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent with a fresh context window to find it; don't ask the user for anything you could look up yourself. The _decisions_ are the user's: put each to them and wait.

## Done

The session is done when the frontier is empty: every branch of the design tree visited, every fact looked up, nothing left silently assumed. Test it: you can predict the user's answer to the next three questions you would ask. If several rounds pass and your guesses keep missing, say so and ask whether something foundational is missing.

Then restate the plan in a few lines: outcome, constraint, the "Assuming" list, and what is out of scope. Ask one final `AskUserQuestion`: "Shared understanding reached?" with "Yes, proceed" (Recommended) and "No, keep grilling". Do not act on it until the user picks yes.
