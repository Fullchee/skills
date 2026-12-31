---
name: prototype
description: Build a throwaway prototype that answers one design question. Use when the user wants to try whether a state model or logic feels right, compare UI directions before building one, or settle a wayfinder `prototype` ticket.
argument-hint: "<the question to answer>"
---

<!-- Adapted from mattpocock/skills `prototype` (MIT, Copyright (c) 2026 Matt Pocock). Changes: one file, trimmed to the rules a model does not follow by default, and the result goes on the ticket. -->

A prototype is **throwaway code that answers one question**. Write the question at the top of the prototype, where the user sees it.

Work in a fresh worktree on a branch named `prototype/<slug>`. The branch is never merged. Keep state in memory and stub every write, unless the question is about storage. Skip tests and polish.

Pick the shape by the question:

- **"Does this logic feel right?"** → a logic demo.
- **"What should this look like?"** → UI variants.

If it could be either and the user is away, pick the one that fits the surrounding code, and state that assumption beside the question.

## Logic demo

One self-contained HTML file that opens with a double-click, so a non-developer can try it.

- **Pure module**: put the logic in its own `<script>` block, as a reducer, state machine or plain functions that never touch the DOM. The page calls it. This block is the part that can move into the real code.
- **State panel**: show the full state as labelled fields after each action, and mark what changed.
- **Free play**: one button per action, always enabled, so the user can try an illegal move and see what the model does.
- **Scenarios**: one tab each for the normal path, a tricky edge case and an illegal action. Each resets to a known state, says what to watch for, and lists its buttons in order.
- **Domain language**: label everything with the terms in `GLOSSARY.md`, not the names in the code.

## UI variants

Three variants on one route, chosen by `?variant=A`, `B` or `C`.

- **Structurally different**: each variant has its own layout, information hierarchy and main action. If two differ only in color, copy or spacing, redo one.
- **Inside the real page**: render them in the existing page that would hold the feature, with its real header, data and density. Make a new route, with `prototype` in its path, only when no page could hold it.
- **Switcher**: a fixed bar at the bottom center with previous, next and the variant's name. It updates the URL, and the left and right arrow keys work outside text fields.

For an app without URLs, switch variants with the same bar and local state.

## Finish

1. Run the prototype and try every scenario or variant yourself. Then commit and push the branch.
2. Open it for the user, and ask for the verdict. They often want parts of several variants.
3. Record the question, the verdict, the reason and a link to the branch on the ticket. With no ticket, put them in your reply. If the user is away, record the link and leave the verdict open.
4. When the user asks to build it, write it again to production standard on a new branch. Only the pure module is copied over.
