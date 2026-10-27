---
name: todo
description: Jot a passing idea into a GitHub issue with the skills to run when it's picked up. Use when the user says "todo", "jot this down", "make an issue for that", or wants an idea parked for later.
user-invocable: true
disable-model-invocation: true
argument-hint: "[the idea]"
---

# todo

Park an idea as a GitHub issue in one pass.

**Jot, don't grill.** The interrogation belongs to the session that picks this up, not to this one — the issue carries the skills that will do it. Ask the user nothing; whatever is still undecided goes in **Open questions** and waits there.

## Steps

### 1. Capture the idea

Take `$ARGUMENTS` if given, otherwise the thing just discussed. Sharpen the wording, keep the scope: a fragment stays a fragment, and every guess you would have to make to turn it into a plan is an open question instead.

Add a pointer to where the idea lands in the code only if you already know it — name the module or area, never file paths or line numbers, which go stale before the issue is picked up. Skip the codebase exploration; that is the picking-up session's job.

### 2. Check for duplicates and related issues

Search open and closed issues with two or three keyword sets — the idea's subject, and the area it touches:

```
gh issue list --state all --limit 20 --search "<two or three keywords>" --json number,title,state,url
```

Sort each hit into one of three piles from its title (open the body with `gh issue view` only when the title is ambiguous):

- **Duplicate** — an open issue already covering this → update it (below) instead of opening another, report that URL, done.
- **Related** — overlaps, touches the same area, would be informed by this, or is prior art (closed counts) → keep its number and a half-line on how it relates.
- **Noise** — drop it.

No duplicate → continue, carrying the related list forward.

**Updating a duplicate.** Read it with `gh issue view <n> --json body` and diff the new idea against it. Nothing new → leave it untouched. Otherwise fold in only the delta, section by section: sharper wording in **Idea**, new questions under **Open questions**, a skill from step 3 the new angle calls for under **Recommended skills**, the other hits under **Related issues**, and this conversation under **Context**. Never drop or reword what's already there beyond tightening **Idea** — someone may have answered or acted on it. Write it back with `gh issue edit <n> --body-file -`.

If the body doesn't follow the template below (a human wrote it), don't restructure it — `gh issue comment <n>` with the new angle instead.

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

Run `$SKILL_DIR/scripts/issue.py labels`, where `$SKILL_DIR` is this skill's base directory. It prints `NEEDS_TRIAGE=yes` or `no`. On `yes`, pass `--label needs-triage`: a jotted idea is unexamined, not ready for an agent.

`gh issue create --title "<short imperative phrase>" [--label needs-triage] --body "$(cat <<'EOF' … EOF)"`, using this body. Follow `docs/agents/issue-tracker.md` instead if the repo has one.

Link every related issue from step 2 in the body's **Related issues** section as `#<n>`. GitHub turns each mention into a cross-reference on the other issue's timeline, so the link shows up from both sides — no comment on the related issue needed. When a related issue must land before this one can start, also record it as a native dependency after creating the issue:

```
$SKILL_DIR/scripts/issue.py block <new> <blocker>
```

It prints `BLOCKED_BY=#<blocker>`, or the gh error and exits 1. Only for a real blocker; plain overlap stays a mention.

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

## Related issues

- #<n> — how it relates. Omit the section when step 2 found none.

## Context

Links, the area of the codebase, a quote from the conversation that started it — whatever a cold session needs to restart from.

</issue-template>

### 5. Hand back

Reply with the issue URL and the numbers it links to in one line — for a duplicate, say whether it was updated, commented on, or already covered it — and return to whatever was in flight. Capturing the idea is the whole job; the work on it starts in its own session.

## Next

End the reply with one recommended next step. Infer it from what just happened and the skills available (name it as a slash command), or say "Done".
