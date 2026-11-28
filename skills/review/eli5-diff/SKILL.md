---
name: eli5-diff
description: Explain a diff, branch or PR like I'm five in an 8-line chat overview, then dig deeper one layer at a time on request. Use for "eli5", a quick or high-level overview of a change, or when explain-diff is too long.
argument-hint: "[PR number, PR URL or branch (default: this branch)]"
---

# ELI5 a diff

Give the reader the gist of a change in 30 seconds. Depth comes later, only when they ask for it. The reader skims, so every line earns its place.

## Steps

1. **Find the change.**
   - PR number or URL: `gh pr view <pr> --json title,body,baseRefName,url` and `gh pr diff <pr>`.
   - Branch, or nothing (this branch): `git diff $(git merge-base HEAD origin/main)...<branch>` plus the PR, if one exists.

2. **Understand it.** Read the PR body, any linked ticket, the diff and the code that calls the changed code. Done when you can say, without code names, what someone using the app or system sees differently afterwards.

3. **Write the overview** in chat, in this shape and nothing else:

   ```markdown
   **In one line:** <what changed, ≤15 words, plain words>

   **Like:** <one everyday analogy, one sentence>

   **Before:** <toy example of the old behaviour>
   **After:** <the same example with the new behaviour>

   **Why:** <the problem it fixes, one sentence>

   **Where:** <1–3 parts, in plain names, each with its real name in backticks once>
   ```

   Done when it fits in 8 lines and a non-engineer could repeat the one line back.

4. **Offer the next layer** as a numbered menu, one line each, then stop and wait:

   1. Walk me through it, one step at a time
   2. Zoom into one part (name it)
   3. What could break?
   4. Full HTML explainer (`/explain-diff`)

## Digging deeper

Each reply goes one layer down and keeps the overview's style: plain words, toy examples, at most 10 lines.

- **Walkthrough:** order the steps the way data flows through the change, one idea per step. Show at most one short code snippet per step. End each step with "Next?" and wait.
- **Zoom:** explain that part's before and after, then the one detail a reviewer most needs.
- **What could break:** 2–4 bullets, most likely first, each naming the case that triggers it.
- **New words:** define a technical term in five words or fewer the first time it appears.
