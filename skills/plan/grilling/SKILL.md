---
name: grilling
description: Grill the user about a plan or design using the built-in AskUserQuestion decision UI, guessing each answer before asking, and update GLOSSARY.md (and ADRs) as terms resolve. Use for "grill me" or "/grilling": a design-tree interview with clickable choices.
---

Interview the user as a design tree, asking through the **AskUserQuestion** tool, and record the domain model like `domain-modeling`.

First, call the Skill tool for `domain-modeling` and read its glossary and ADR rules. Follow them for every doc edit below.

## Guessing

Before each round, privately guess the user's answer to every open decision and rate your confidence (0–100%). Do not print the numbers.

- **Ground the guess**: base it on the code, the docs, the glossary and earlier answers. Look facts up before guessing.
- **High confidence (≥90%)**: do not ask. Adopt the guess and list it in the next round's chat text as "Assuming: …" so the user can object.
- **Lower confidence**: ask. Make the guess the first option, labelled "(Recommended)", and put the reasoning behind it in its `description`.
- **Stay honest**: sometimes the evidence points against what the user seems to want. Recommend what the evidence says anyway; a polite user agrees with a wrong guess.
- **Update**: after each answer, revise every remaining guess. A wrong guess means your model of the user is off; lower confidence on related decisions.

## Asking

- **Tool**: put every decision to the user with `AskUserQuestion`, never as plain chat text.
- **Round**: ask the whole frontier at once, up to 4 questions per call. If the frontier is larger, ask the least confident, most blocking 4 first.
- **Options**: 2-4 concrete choices per question, your guess first. Use `preview` when options are code or layouts to compare.
- **Multi-select**: set `multiSelect: true` only when choices are not mutually exclusive.
- **Free text**: the UI adds "Other" automatically. Do not add it.
- **Header**: a chip of 12 characters or less naming the decision.
- **Facts**: look them up yourself (code, files, sub-agent). Ask only for decisions.
- **Dependent questions**: hold them until the answer they depend on arrives.

## After each round

1. **Challenge terms**: if an answer uses a word that conflicts with `GLOSSARY.md` or is vague, ask a follow-up `AskUserQuestion` offering the precise canonical terms.
2. **Probe "should" answers**: if an answer sounds like best practice ("scalable", "the standard way") rather than a want, ask what they would pick if they did not have to justify it.
3. **Cross-check code**: if an answer contradicts the code, ask which one is right.
4. **Update the glossary**: write each resolved term to the right `GLOSSARY.md` now, in the format from `domain-modeling`. Do not batch. Keep implementation details out. Create the file on the first term.
5. **ADR**: offer one via `AskUserQuestion` only when the decision is hard to reverse, surprising without context, and a real trade-off.
6. **Recompute the frontier and the guesses**, then ask the next round.

## Done

Stop when you can predict the user's answer to every remaining question with ≥95% confidence. If several rounds pass and your guesses keep missing, say so and ask whether something foundational is missing.

Then write a short restate: outcome, constraint, the "Assuming" list, and what is out of scope. Ask one final `AskUserQuestion`: "Shared understanding reached?" with "Yes, proceed" (Recommended) and "No, keep grilling". Do not act on the plan until the user picks yes. Finish with the list of glossary terms and ADRs written.
