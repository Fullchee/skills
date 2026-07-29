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

If it **already exists**: diff branch (`git diff <base>...HEAD`), compare against plan content.
Plan stale (missing/wrong vs current diff) → update plan file to match. Continue to Step 4.
Plan matches diff already → no change needed, skip to Step 5.

### 4. Create/update the plan file

If plan didn't exist: diff the branch (`git diff <base>...HEAD`), write a concise plan to `.plans/<TICKET>-<branch-slug>.md` with a TLDR section, the goal of the PR and a high level of the PR so that the PR can be understood more quickly.

Commit and push it:
```
git add .plans/<TICKET>-<branch-slug>.md
git commit -m "Update plan for <TICKET>"
git push
```

If plan was updated or created (not "no change needed" from Step 3), print the diff of the plan file's commit (`git show <commit-sha>` or `git diff HEAD~1 -- .plans/<TICKET>-<branch-slug>.md`) so the user sees what changed.

### 5. Check for an existing PR

```
gh pr view --json number
```

If **no PR exists**: invoke the `create-pr` skill (no argument) to create one from the current diff and the plan file, then exit.

### 6. Run create-pr in update mode

If a PR **already exists**, invoke the `create-pr` skill with the argument `update` to regenerate the PR title and body from the current diff and the plan file.
