---
name: wayfinder
description: Plan work too big for one session as a map of decision tickets on the issue tracker, and settle them one at a time until the way is clear.
disable-model-invocation: true
argument-hint: "<loose idea> | <map id> [ticket id]"
---

<!-- Adapted from mattpocock/skills `wayfinder` (MIT, Copyright (c) 2026 Matt Pocock). Changes: other skills and the tracker doc carry the detail, decisions live only in the map's notes, questions can wait on a ticket, and a clear map hands off to build tasks. -->

A **map** is a parent task that finds the way to a **destination**: a spec, a decision or a change. Its child **tickets** each settle one question. The map produces decisions; building starts after it, unless its Notes say otherwise.

Read "Wayfinding operations" in `docs/agents/issue-tracker.md` for every tracker command. If it is missing, call the Skill tool for `setup-repo`. Call maps and tickets by title, with the id beside it.

## Chart a map

1. Call the Skill tool for `grilling` to settle the destination, which fixes the scope. Then grill breadth-first for the open decisions. If one session can hold them all, stop and say that no map is needed.
2. Create the map with this body:

   ```markdown
   ## Destination
   <one or two lines>

   ## Notes
   <domain, skills to use, standing preferences>

   ## Not yet specified
   <fog: questions in scope that you cannot phrase sharply yet>

   ## Out of scope
   <what is ruled out, and why>
   ```

3. Create a ticket for each question you can phrase sharply now, even a blocked one. The body is `## Question` and the question. Add the blockers once every ticket has an id.
4. Resolve the `research` tickets in parallel, one subagent each. Commit and push the tracker changes, then stop.

## Work a map

Settle one ticket per session; `research` tickets are free.

1. Read the map and its notes. Take the named ticket, or the first on the frontier, and claim it.
2. Resolve it by its label:
   - **`grilling`**: call the Skill tool for `grilling`.
   - **`prototype`**: call the Skill tool for `prototype`, and link the result.
   - **`research`**: a subagent answers from primary sources and returns the answer with links. You record it.
   - **`task`**: work that a decision waits on, such as an account or sample data. Do what you can, and call the Skill tool for `wizard` for the user's steps.
3. The user's answers come only from the user. If they are away, ask each question on the ticket with your recommendation, release it and stop. If someone else holds the answer, call the Skill tool for `questionnaire`.
4. Record the answer and close the ticket, as the tracker doc says.
5. Redraw the map: turn fog that is now sharp into tickets, and fix or close tickets that the answer changes. Close a ticket past the destination and give it a line under Out of scope.
6. Commit and push the tracker changes. Name the next ticket on the frontier.

## Finish

The way is clear when no ticket is open and Not yet specified is empty. If only fog is left, call the Skill tool for `grilling` to sharpen it into tickets.

Then ask the user whether to split the destination into build tasks. If yes, create them under a new parent, link the map, and call the Skill tool for `triage` on them. Close the map, and give the user the `implement-tickets` workflow with `{parent: "<new parent id>"}` to run.
