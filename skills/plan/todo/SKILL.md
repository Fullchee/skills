---
name: todo
description: Jot a passing idea into a Backlog.md task with the skills to run when it's picked up. Use when the user says "todo", "jot this down", "make a task for that", or wants an idea parked for later.
user-invocable: true
disable-model-invocation: true
argument-hint: "[the idea]"
---

# todo

Park an idea as a [Backlog.md](https://github.com/MrLesk/Backlog.md) task in one pass.

`backlog` below stands for the command `docs/agents/issue-tracker.md` gives (default: `bunx backlog.md`). That file's rules win over this one. When the CLI finds no Backlog.md project, reply with the finished task text and offer to run `backlog init`, so the idea is not lost.

**Jot, don't grill.** The interrogation belongs to the session that picks this up, not to this one — the task carries the skills that will do it. Ask the user nothing; whatever is still undecided goes in **Open questions** and waits there.

## Steps

### 1. Capture the idea

Take `$ARGUMENTS` if given, otherwise the thing just discussed. Sharpen the wording, keep the scope: a fragment stays a fragment, and every guess you would have to make to turn it into a plan is an open question instead.

Add a pointer to where the idea lands in the code only if you already know it — name the module or area, never file paths or line numbers, which go stale before the task is picked up. Skip the codebase exploration; that is the picking-up session's job.

### 2. Check for duplicates and related tasks

Search with two or three keyword sets — the idea's subject, and the area it touches. `search` skips archived tasks, which hold the rejected ideas, so list those too:

```
backlog search "<two or three keywords>" --type task --limit 20 --plain
backlog task list --archived --search "<two or three keywords>" --plain
```

Sort each hit into one of three piles from its title (open it with `backlog task view <id> --plain` only when the title is ambiguous):

- **Duplicate** — an open task already covering this → update it (below) instead of creating another, then go to step 5.
- **Related** — overlaps, touches the same area, would be informed by this, or is prior art (Done and archived count) → keep its ID and a half-line on how it relates.
- **Noise** — drop it.

No duplicate → continue, carrying the related list forward.

**Updating a duplicate.** Read its `description` from `backlog task view <id> --json` and diff the new idea against it. Nothing new → leave it untouched. Otherwise fold in only the delta, section by section: sharper wording in **Idea**, new questions under **Open questions**, a skill from step 3 the new angle calls for under **Recommended skills**, the other hits under **Related tasks**, and this conversation under **Context**. Never drop or reword what's already there beyond tightening **Idea** — someone may have answered or acted on it. Write the whole description back with `backlog task edit <id> -d`, then commit it as in step 4.

If the description doesn't follow the template below (a human wrote it), don't restructure it — add the new angle with `backlog task edit <id> --comment "<text>"` instead.

### 3. Pick the recommended skills

The task's payload: the run list for the day this gets picked up.

`/grill-with-docs` is always first — the idea arrives unexamined by construction, and that skill both sharpens it and writes the ADRs and glossary entries the work produces. Then add up to three more, in the order they'd run:

| The idea's shape | Skill |
| --- | --- |
| State model or UI shape in doubt | `/prototype` |
| Design settled, needs writing down | `/to-spec` |
| Bigger than one context window | `/to-tickets` |
| Behaviour change with a clear seam to test at | `/tdd` |
| Something broken, flaky, or slow | `/diagnosing-bugs` |
| A module's interface is the thing that's wrong | `/codebase-design` |

Name only skills that exist for this repo — check your available skills, or `find .claude/skills .agents/skills -maxdepth 1`. Give each one a half-line saying what it's there to settle.

### 4. Create and commit

```
backlog task create "<short imperative phrase>" -a "" -l needs-triage [--dep <blocker ID>] -d "$(cat <<'EOF' … EOF)"
```

Use the body below. The label marks the idea as unexamined, not ready for an agent; use the repo's own name for it when `docs/agents/triage-labels.md` gives one. Pass `--dep` only for a related task that must land before this one can start; plain overlap stays a mention.

Commit only the task's file, whose path the CLI prints: `git add <file>`, then `git commit -m "docs(backlog): add <ID>" -- <file>`. Push it when the repo's rules let you push the current branch. The rest of the working tree belongs to whatever was in flight.

<task-template>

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

## Related tasks

- <ID> — how it relates. Omit the section when step 2 found none.

## Context

Links, the area of the codebase, a quote from the conversation that started it — whatever a cold session needs to restart from.

</task-template>

### 5. Hand back

Reply with the task's ID, its file path and the IDs it links to in one line — for a duplicate, say whether it was updated, commented on, or already covered it — and return to whatever was in flight. Capturing the idea is the whole job; the work on it starts in its own session.
