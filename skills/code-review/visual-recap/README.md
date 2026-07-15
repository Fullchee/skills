# /visual-recap

Turn a branch, commit, or PR diff into an interactive visual recap with
annotated diffs, diagrams, API/schema summaries, file maps, UI state summaries,
and focused review notes.

`/visual-recap` is the reverse of `/visual-plan`: instead of planning a future
change, it summarizes a diff, branch, commit, or PR after the work exists. The
goal is to help reviewers understand the shape of a change before they dive into
raw line-by-line diffs.

It solves for diffs that hide the shape of the change. Reviewers can understand
contracts, architecture moves, schema changes, and UI impact before diving into
raw line-by-line review.

The recap is a human-optimized MDX document with custom components for the
things raw diffs are bad at explaining: annotated diffs, diagrams, visual schema
maps, OpenAPI-style API diffs, file maps, UI state summaries, and focused review
notes.

Visual recaps are MDX, customizable with your own components, written and
previewed entirely locally.

<picture>
  <img alt="Visual recap review surface animation" src="../../media/visual-recap.gif">
</picture>

## What It Does

- Reads the actual changed files and diff.
- Writes an interactive recap with file maps, diagrams, visual schema maps,
  API diffs, annotated diffs, UI state summaries, and focused key changes.
- Keeps recaps substantial enough for real review without dumping every line.
- Makes large changes consumable before a reviewer opens raw GitHub diff view.

## When To Use It

Use it for PRs or work units that are large, multi-file, UI-heavy, or touch
schema, API contracts, permissions, architecture, or review-critical behavior.

Skip it for tiny, obvious diffs that review faster directly in GitHub.

## What Reviewers Get

Reviewers get the shape of the change first: what moved, which contracts
changed, what data or API surfaces were touched, how UI states differ, and where
the risky lines are. Then they can review the raw diff with a map in their head.

## Local Files

`/visual-recap` writes a local MDX folder — `plans/<slug>/` when the recap
should be checked into the repo, or a scratch/ignored folder when it should
not be — and previews it locally. No sharing, no external service, and no
recap content leaves the machine.

Use `plans/<slug>/` when you want the recap checked into source control
alongside the change it describes. Use a temp/ignored folder when you do not.
See `references/local-files.md` for the full folder layout and preview flow.
