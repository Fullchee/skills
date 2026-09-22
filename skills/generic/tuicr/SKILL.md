---
name: tuicr
description: Read and add comments in tuicr review sessions with `tuicr review`, and launch a tuicr pane in cmux. Use when the user mentions tuicr or wants an interactive review pane.
---

# tuicr Review Workflow

The TUI is where the human reviews; `tuicr review` is how you find sessions, read
their comments, and write your own.

## Pick the workflow

- **User-led** — they review your patch. Find or open the session, then read their
  comments. Leave the commenting to them.
- **Agent review** — they ask you to critique a patch. Reconstruct the diff and add
  findings with `tuicr review add --username`.

Ambiguous intent, or ambiguous session → ask.

## Attach to a session

```bash
tuicr review list --repo /path/to/repo   # checkout, plus its origin's PR sessions
tuicr review list --repo owner/repo      # every session for a forge repo
tuicr review list --all                  # every session everywhere
```

Attach to the single row with `"active": true`; with several, ask which `slug` — one
repo can hold a worktree and a commit-range session at once, and adding to the wrong
one exits 0. PR slugs (`gh:owner/repo/pr/N`) are self-contained: pass `--session` with
no `--repo`.

`[]` with exit 0 also means "not a repo root", so a subdirectory returns it too. Try
the root, then `--all`, before concluding nothing is open. If slug resolution fails,
ask the user for the slug or repo path. Attaching works outside cmux.

## Start a session

When the user needs a review pane and none is active:

```bash
<skill-dir>/tuicr-wrapper-cmux.sh /path/to/repo -- <scope>
```

Always pass a `<scope>` — `-w` for uncommitted changes or `-r <revset>` for a commit
range — so the user is never left picking one in the TUI. Let the wrapper validate the
repo: tuicr supports jj, whose workspaces may have no `.git` directory for
`git rev-parse` to find.

This needs `$CMUX_WORKSPACE_ID` (cmux hosts Ghostty, so check that, not
`$TERM_PROGRAM`). Unset → say you are waiting for them to start `tuicr`, then
`tuicr review list`.

The wrapper returns once the pane is up and prints a surface ref between
`=== TUICR SURFACE ===` markers; keep it for `cmux close-surface --surface <ref>`.
Other controls: `cmux list-panes`, `cmux focus-pane --pane <ref>`,
`cmux read-screen --surface <ref>`. The user closes tuicr with `q`.

Once the TUI is up, `tuicr review list --repo /path/to/repo` gives you the slug.

## Reconstruct the diff

To review the patch yourself, rebuild what the user sees. The slug's source segment
says which:

| Slug segment | Diff |
|--------------|------|
| `worktree/<head>`, `staged-and-unstaged/<head>` | `git diff HEAD` |
| `staged/<head>` | `git diff --cached` |
| `unstaged/<head>` | `git diff` |
| `commits/<base>..<head>` | `git diff <base>~1..<head>` |
| `pr/<n>` | `gh pr diff <n>` |
| `pristine` | none; every tracked file shown in full |

Range endpoints are inclusive and printed oldest-first, so `<base>` without `~1` drops
the first commit. Check your file count against the row's `file_count` — a mismatch
means every line number you derive is wrong.

## Read comments

Nothing is pushed to you; read on demand:

```bash
tuicr review comments --repo /path/to/repo --session <slug>
```

Run it when the user says comments are ready or the TUI exits. While waiting through
an active review, poll every ~30s and diff the `id`s against the last result. Rerun
once more before claiming completion, in case the review continued while you worked.

Act on `comment_type`: `issue` blocks, `suggestion` is implement-or-explain, `note`
wants an answer, `praise` wants nothing.

Zero comments is often a real "nothing to flag". Compare `reviewed_count` to
`file_count` in `tuicr review list` (tuicr also prints `tuicr-summary: reviewed 3/3
files, 0 comments added` to stderr on exit). Equal counts mean the review is complete
— treat it as done. Ask whether the right session was used only when `reviewed_count`
is lower, or no summary line exists.

## Add comments

Only in the agent-review workflow, and only after the user approves writing into
tuicr. Prefer line comments; use file comments for file-scoped feedback and
review-level comments (omit `--target-file`) for whole-review summaries. Always pass
`--username` so your comments are visually distinct.

```bash
tuicr review add --repo /path/to/repo --session <slug> \
  --target-file src/main.rs --line 42 --side new \
  --type issue --username "Claude" "Handle the empty case here."
```

`--side new` covers added and unchanged lines, `--side old` removed ones; add
`--end-line` for a range. `--type` defaults to `issue` for problems; the available
types come from the `comment_types` config.

`--input` takes literal JSON, `@path/to/file.json`, or `-`. One object per call — an
array is a parse error — and the file key is `file`, not `path`; `target.type`
(`review`, `file`, `line`, `line_range`) is inferred from the fields present:

```bash
tuicr review add --session <slug> --username "Claude" --input \
  '{"file":"src/main.rs","line":42,"side":"new","comment_type":"issue","content":"Handle the empty case."}'
```

Then verify. A line outside the diff stores, prints back, and exits 0, but never
renders — invisible to the user, successful-looking to you. Re-read `tuicr review
comments`, confirm each `start_line` exists on the side you gave, and keep the
returned `id`s to identify your comments later.

## When not to use

The user asked for raw `git diff`, named a non-tuicr review workflow, or wants a
remote PR review with no tuicr PR session.
