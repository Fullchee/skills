---
name: todo
description: Jot a passing idea into a GitHub issue with the skills to run when it's picked up. Use when the user says "todo", "jot this down", "make an issue for that", or wants an idea parked for later.
user-invocable: true
argument-hint: "[the idea]"
---

# todo

Park an idea as a GitHub issue in one pass.

**Jot, don't grill.** The interrogation belongs to the session that picks this up, not to this one — the issue carries the skills that will do it. Ask the user nothing; whatever is still undecided goes in **Open questions** and waits there.

## Steps

### 1. Capture the idea

Take `$ARGUMENTS` if given, otherwise the thing just discussed. Sharpen the wording, keep the scope: a fragment stays a fragment, and every guess you would have to make to turn it into a plan is an open question instead.

Add a pointer to where the idea lands in the code only if you already know it — name the module or area, never file paths or line numbers, which go stale before the issue is picked up. Skip the codebase exploration; that is the picking-up session's job.

### 2. Check for a near-duplicate

```
gh issue list --state open --search "<two or three keywords>" --json number,title,url
```

An open issue already covering this → `gh issue comment <n>` with the new angle, report that URL, done. Otherwise continue.

### 3. Pick the recommended skills

The issue's payload: the run list for the day this gets picked up.

`/grill-with-docs` is always first — the idea arrives unexamined by construction, and that skill both sharpens it and writes the ADRs and glossary entries the work produces. Then add up to three more, in the order they'd run:

| The idea's shape | Skill |
| --- | --- |
| Unknown API, library, or prior art to read up on | `/research` |
| State model or UI shape in doubt | `/prototype` |
| Design settled, needs writing down | `/to-spec` |
| Bigger than one context window | `/to-tickets` |
| Behaviour change with a clear seam to test at | `/tdd` |
| Something broken, flaky, or slow | `/diagnosing-bugs` |
| A module's interface is the thing that's wrong | `/codebase-design` |

Name only skills that exist for this repo — check your available skills, or `find .claude/skills .agents/skills -maxdepth 1`. Give each one a half-line saying what it's there to settle.

### 4. Publish

`gh issue create --title "<short imperative phrase>" --body "$(cat <<'EOF' … EOF)"`, using this body. Follow `docs/agents/issue-tracker.md` instead if the repo has one, and apply the `needs-triage` label when the repo defines it (`gh label list`) — a jotted idea is unexamined, not ready for an agent.

<issue-template>

## Idea

One or two sentences, from the user's words.

## Why

The itch it scratches. One line, omitted when the idea speaks for itself.

## Open questions

- Every decision left undecided, as a question.

## Recommended skills

Run these when you pick this up, in order:

1. `/grill-with-docs` — what it's here to settle
2. `/<skill>` — …

## Context

Links, related issues, the area of the codebase, a quote from the conversation that started it — whatever a cold session needs to restart from.

</issue-template>

### 5. Hand back

Reply with the issue URL in one line and return to whatever was in flight. Capturing the idea is the whole job; the work on it starts in its own session.
