---
name: grilling
description: Align with the user about a plan, decision or idea until you're 95% sure what they want. Use when the user wants to stress-test their thinking, or says "grill" or "interview".
---

<!-- Adapted from mattpocock/skills `grilling` (MIT, Copyright (c) 2026 Matt Pocock). Changes: questions go through AskUserQuestion, each carries a guess, and the session stops at 95% confidence, as in Addy Osmani's `interview-me`. It also loads `domain-modeling`, as Matt's `grill-with-docs` does, and reads the existing ADRs. It also asks why the change is needed and attacks the premise. -->

Interview the user until you reach a shared understanding, and no further. Map this as a **design tree**: every decision branches into the decisions that hang off it. The goal is to predict what the user wants, not to visit every branch. Ask every question through `AskUserQuestion`, with your guessed answer as the first option.

## Keep the glossary current

Before the first question, call the Skill tool for `domain-modeling` and follow it for the whole session. Read `docs/agents/domain.md` and follow it, so you know the ADRs a decision might contradict. Challenge each term against `GLOSSARY.md`, and write a term there the moment the user resolves it. When a decision passes the skill's three ADR tests, offer an ADR.

## Start with your read

Before the first question, privately write your one-sentence read of what the user wants and an overall confidence from 0 to 100%. Ground it in the request, the code and the docs. Do not print the numbers.

- **Attack the premise first**, however sure you are of what the user wants. Look for evidence in the code, docs and history that the problem is not real, that something already solves it, or that doing nothing or a smaller change is enough. If you find some, make it the first question: state the evidence and offer the smaller option, or dropping the idea, against the original plan. If you find none, move on. Once the user has answered, do not raise it again.
- **95% or more, and the premise holds**: ask nothing except a missing **Why**, as below. Then go to **Done** and restate the plan.
- **Below 95%**: name what is missing (who, why, success, the binding constraint) and grill only on that.
- **Why**: if the user, the ticket and the code do not show the problem behind the change, ask it in the first round, however sure you are. Offer 2 or 3 reasons that you guess. The PR description starts with this reason.

## Rounds

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you have not heard yet. Ask up to 4 frontier questions in one `AskUserQuestion` call, the least confident and most blocking first. The rest wait for the next round. Then wait for the user's answers.

Before each round, guess the user's answer to each frontier decision, with a confidence. Then sort it:

- **Skip**: if you are 90% sure, or if the choice is cheap to change later, do not ask. Adopt the guess and list it in the round's chat text as "Assuming: …", so the user can object.
- **Ask** the rest. Put your guess first, label it "(Recommended)", and give the reasoning behind it in the option's `description`. To compare code or layouts, use `preview`.
- **Look facts up**: facts are your job, decisions are the user's. Ground each guess in the code, the docs and earlier answers. If a guess needs a fact from the environment, dispatch a sub-agent with a fresh context window to find it.
- **Be willing to be wrong**: when the evidence points away from what the user seems to want, recommend what the evidence says. A polite user agrees with a wrong guess.
- **Probe best-practice answers**: if an answer sounds like best practice ("scalable", "the standard way") instead of a want, probe it. Ask what they pick if they do not have to justify it.
- **Update**: after each round, revise your overall read and every remaining guess. A miss means your model of the user is off, so lower your confidence on related decisions.

## Done

Stop when your overall confidence reaches 95%, even with branches unvisited. Test it: you can predict the user's answer to the next three questions you would ask. Fold the unasked branches into the "Assuming" list. If several rounds pass and your guesses keep missing, say so and ask whether something foundational is missing.

Then restate the plan in the user's words, one line each: why, outcome, who it is for, success, constraint, the "Assuming" list, and what is out of scope. Do not ask whether you reached a shared understanding. If the user asked for work, start it after the restatement. The user can interrupt to correct the plan.

If a `/goal` is already active, compare its condition with the plan before you start. If a decision postponed, dropped or moved any part of the condition to another session, the goal can never pass here, and its Stop hook restarts you each time you end a turn. Only the user can replace a goal, so do not end the turn to say so. Call `AskUserQuestion`, and put in the question the part that no longer fits and a replacement line that covers only this session's work, in the format below. Offer "Replace the goal (Recommended)": press Esc, then paste the line. Offer "Keep the goal": undo the decision that conflicts with it.

If no goal is active, check whether the plan is work to build in this session, takes several turns, and has a success check that a command's output can prove. If all three hold, end your turn with a ready-to-paste line instead of starting the work: `/goal <outcome>, shown by <command and its passing output>, without breaking <constraint>, or stop after 20 turns`. The user pastes it to start. Otherwise, do not mention `/goal`.
