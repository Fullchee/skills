---
name: sync-pr
description: Ensure a .plans/ file exists for the current branch, then create or update the PR description via create-pr. Use when the plan or PR description is missing/stale; creates the PR if none exists yet.
user-invocable: true
argument-hint: "[base-branch (default: main)]"
---

# Sync PR

Ensure a plan file exists for this branch, then refresh the PR description.

## Steps

### 1. Resolve base branch

Run `git fetch` first.

If `$ARGUMENTS` given, use it.

Else check for existing PR: `gh pr view --json baseRefName`.
PR found → use its `baseRefName`.
No PR → use `origin/main`.

### 2. Extract ticket ID

```
git rev-parse --abbrev-ref HEAD
```

Parse out the Jira ticket ID (pattern: `[A-Z]+-[0-9]+`). If none found, log an error and exit.

Derive the plan filename: `<TICKET>-<branch-slug>.md`
— sanitize the branch slug by replacing `/` and whitespace with `-`, removing other unsafe chars, collapsing repeated `-`.

### 3. Check for an existing plan file

Look for `.plans/<TICKET>-<branch-slug>.md`.

If it does **not exist**: go to Step 4.

If it **already exists**, check staleness with the cheap signals first — the plan is
high-level, so a file list and commit subjects are usually enough to judge it:

```
git diff --stat <base>...HEAD
git log --oneline <base>...HEAD
```

Plan already covers those files and commits → no change needed, skip to Step 5.
Plan stale, or you can't tell from the summary → pull the full `git diff <base>...HEAD`
once and continue to Step 4 with it.

### 4. Create/update the plan file

Ensure the plan file (`.plans/<TICKET>-<branch-slug>.md`) is concise and high-level with
a TLDR section. If Step 3 already pulled the full diff, reuse it — don't re-run `git diff`.
Only fetch it here if you arrived straight from Step 3's "does not exist" branch.

Commit and push it:
```
git add .plans/<TICKET>-<branch-slug>.md
git commit -m "Update plan for <TICKET>"
git push
```

### 5. Write the PR title

Format: `[<TICKET>] <type>(<scope>): <description>` — a conventional commit after the ticket ID.

- `<type>`: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `ci`, `build`, `chore`, or `style`, picked from what the diff actually changes.
- `<scope>`: the area touched (module, workflow, or script name), e.g. `update-changelog`. Omit the parens if no single scope fits.
- `<description>`: what the change does, imperative mood, no trailing period.
- Whole title **under 65 characters**. Shorten the description, not the ticket ID.

Base it on the plan TLDR and the diff, not the Jira summary.

- Bad: `[DEV-4903] Print deploy notes instead of posting to Slack`
- Good: `[DEV-4903] ci(update-changelog): Don't post changelog to Slack`

### 6. Create or update the PR

```
gh pr view --json number
```

If **no PR exists**, create a draft PR with the script in this skill's directory, passing
the base from Step 1 and the title from Step 5:

```
<this-skill-dir>/create-pr.sh <base> "<title>"
```

The script rejects titles that aren't `[<TICKET>] type(scope): ...` or are 65+ chars — fix the title and rerun.

If a PR exists, first save the current PR body (`gh pr view --json body -q .body`) and extract the Playwright demo section (the `pr-playwright` heading and everything under it, up to the next heading of the same or higher level). Then invoke the `create-pr` skill with the argument `update` to regenerate the PR body from the current diff and the plan file. The regenerated body must keep the Playwright demo section **exactly as it was** — never rewrite, reformat, or drop it. If the regenerated body lacks it, re-insert the saved section verbatim at its original position; if the PR had none, don't add one. Then set the title from Step 5, and make the body's first line `# <title>` to match:

```
gh pr edit --title "<title>"
```
