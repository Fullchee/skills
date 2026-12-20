# PR Title

<!-- Each comment tells you what goes in its section. pr_body.py strips the comments. -->

## Summary

<!--
2–4 bullets that a non-engineer understands: what changes for the user or team, and why. No file names or code terms.
End with one **Note:** bullet: the reviewer warning, deliberate omission or surprising decision in this diff, else `None`.
-->

{AI SUMMARY}

<!--
Sketch: two Mermaid `flowchart`s, Before and After, that show how the flow works at a high level.
Give each 3–6 boxes. Label each box with a plain phrase, never a function, file or variable name.
Use the same labels for the boxes that do not change, so the reader can spot the difference.
In Before, give each removed or changed box `:::removed` and a `− ` label prefix.
In After, give each added or changed box `:::added` and a `+ ` label prefix.
A change that only adds or only removes boxes marks one sketch only. End each marked sketch with its class:
`classDef removed fill:#ffebe9,stroke:#cf222e,stroke-dasharray:5 5,color:#1f2328`
`classDef added fill:#dafbe1,stroke:#1a7f37,stroke-width:2px,color:#1f2328`
For a new flow with nothing before it, leave the Before sketch empty: its label goes too.
For a change to an API contract or schema, show the changed type as a `diff` block instead.
For a one-line or docs-only change, or a summary that says it all, leave both sketches empty.
-->

**Before**

{AI SKETCH BEFORE}

**After**

{AI SKETCH AFTER}

## Evidence

<!--
**Before:** and **After:**, with proof for each claim in the summary: annotated screenshots, a recording,
command output, or a test that fails on the base and passes on the head.
Cite only runs that happened. Name each path that did not run, with the reason.
Leave out what CI already checks: test, lint and typecheck runs.
When only a person can prove a claim, write "Needs a person:", the claim, and the exact step to run.
A docs-only or tooling change with no runtime path can say "No runtime path:" and why.
-->

{AI EVIDENCE}

## Review Instructions

<!--
2–4 numbered steps that use the change as its user does, each with the result to expect.
Name a command, screen or skill, never a file or line to read: the diff covers the code. Drop steps that CI runs.
-->

{AI REVIEW INSTRUCTIONS}

## Quiz

<!--
3 multiple-choice questions on the change's purpose, its main behaviour change and its biggest risk. No trivia.
Keep the options of a question about the same length. In at least one question, make a wrong option the longest.
Spread the correct letters across A, B and C. Leave the quiz empty for a one-line or docs-only change.
Format each question as a bold numbered line, then "- A) …", "- B) …", "- C) …" bullets,
then `<details><summary>Answer</summary>` with "**B**: <why, and why the best distractor is wrong>" and `</details>`.
-->

{AI QUIZ}
