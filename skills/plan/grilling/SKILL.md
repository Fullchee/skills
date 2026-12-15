---
name: grilling
description: Grill the user about a plan, decision, or idea until you are 95% sure what they want. Ask through the AskUserQuestion UI, with a guessed answer for each question. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

<!-- Adapted from mattpocock/skills `grilling` (MIT, Copyright (c) 2026 Matt Pocock). Changes: questions go through AskUserQuestion, each carries a guess, and the session stops at 95% confidence, as in Addy Osmani's `interview-me`. It also loads `domain-modeling`, as Matt's `grill-with-docs` does. -->

Interview the user until you reach a shared understanding, and no further. Map this as a **design tree**: every decision branches into the decisions that hang off it. The goal is to predict what the user wants, not to visit every branch.

## Keep the glossary current

Before the first question, call the Skill tool for `domain-modeling` and follow it for the whole session. Challenge each term against `GLOSSARY.md`, and write a term there the moment the user resolves it. When a decision passes the skill's three ADR tests, offer an ADR.

## Start with your read

Before the first question, privately write your one-sentence read of what the user wants and an overall confidence from 0 to 100%. Ground it in the request, the code and the docs. Do not print the numbers.

- **95% or more**: ask nothing. Go straight to **Done** and restate the plan.
- **Below 95%**: name what is missing (who, why, success, the binding constraint) and grill only on that.

## Rounds

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you have not heard yet. Ask the frontier in one `AskUserQuestion` call. Then wait for the user's answers before the next round.

Before each round, guess the user's answer to each frontier decision, with a confidence. Then sort it:

- **Skip**: if you are 90% sure, or if the choice is cheap to change later, do not ask. Adopt the guess and list it in the round's chat text as "Assuming: …", so the user can object.
- **Ask** the rest. Put your guess first, label it "(Recommended)", and give the reasoning behind it in the option's `description`.
- **Ground each guess** in the code, the docs and earlier answers. Look facts up before you guess.
- **Be willing to be wrong**: when the evidence points away from what the user seems to want, recommend what the evidence says. A polite user agrees with a wrong guess.
- **Probe best-practice answers**: if an answer sounds like best practice ("scalable", "the standard way") instead of a want, probe it. Ask what they pick if they do not have to justify it.
- **Update**: after each round, revise your overall read and every remaining guess. A miss means your model of the user is off, so lower your confidence on related decisions.

## Asking

- **Per call**: up to 4 questions. When the frontier is larger, ask the least confident and most blocking 4 first. The rest wait for the next round.
- **Options**: 2-4 concrete choices, your guess first. If options are code or layouts to compare, use `preview`.
- **Multi-select**: only if choices are not mutually exclusive, set `multiSelect: true`.
- **Free text**: the UI adds "Other" automatically. Do not add it.
- **Header**: a chip of 12 characters or less naming the decision.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. If a frontier question needs a fact from the environment, dispatch a sub-agent with a fresh context window to find it. Do not ask the user for anything you can look up yourself. The _decisions_ are the user's: put each to them and wait.

## Done

Stop when your overall confidence reaches 95%, even with branches unvisited. Test it: you can predict the user's answer to the next three questions you would ask. Fold the unasked branches into the "Assuming" list. If several rounds pass and your guesses keep missing, say so and ask whether something foundational is missing.

Then restate the plan in the user's words, one line each: outcome, who it is for, success, constraint, the "Assuming" list, and what is out of scope. Ask one final `AskUserQuestion`: "Shared understanding reached?" with "Yes, proceed" (Recommended) and "No, keep grilling". Do not act on it until the user picks yes. "Whatever you think" is not a yes: re-ask with two concrete options.
