---
name: hex-vocabulary
description: Add a "replace <misheard> with <term>" rule to Hex's dictation vocabulary and commit it to the chezmoi dotfiles repo. Use when Hex keeps mishearing a word, or the user says "replace <misheard> with <term>".
argument-hint: "replace <misheard> with <term>"
---

# hex-vocabulary

Teach Hex a term, then record it in dotfiles.

- **Live file**: `~/Library/Application Support/hex/settings.json`
- **Source file**: `$(chezmoi source-path)/private_Library/private_Application Support/hex/settings.json`

## Steps

### 1. Add the rule

`$ARGUMENTS` reads `replace <misheard> with <term>`. `replace work tree with worktree` gives the rule `work tree -> worktree`: Hex types `worktree` when it hears "work tree". Join several rules with `and`: `replace claw.md with CLAUDE.md and agents.md with AGENTS.md`.

Pass `$ARGUMENTS` through unchanged, as one quoted argument. `$SKILL_DIR` is this skill's base directory:

```bash
python3 "$SKILL_DIR/scripts/add_vocabulary.py" \
  "$HOME/Library/Application Support/hex/settings.json" "$ARGUMENTS"
```

It prints one line per rule: `added`, `updated` or `unchanged`, then the rule. If it exits 2, show the user the expected form and stop.

### 2. Commit in chezmoi

Always run this step, even when the line says `unchanged`: an earlier run may have left the rule uncommitted.

```bash
src="$(chezmoi source-path)"
f="private_Library/private_Application Support/hex/settings.json"
chezmoi re-add "$HOME/Library/Application Support/hex/settings.json"
git -C "$src" diff --stat -- "$f"
git -C "$src" commit -m "feat(hex): add <misheard> -> <term> vocabulary" -- "$f"
git -C "$src" log --oneline @{u}..
```

- **Commit**: always commit when the diff is non-empty. Hex rewrites other settings too; commit those with the rule and list them in the report.
- **Path**: commit only this path; the source repo may hold other sessions' staged work.
- **Hook timeout**: if the commit fails with "timeout obtaining persistent state lock", rerun the same `git commit`.
- **Push**: push with `git -C "$src" push` when `log @{u}..` lists only your commit; otherwise ask first.

### 3. Report

Lead with the step 1 lines:

- **Added** `work tree -> worktree`.

Then the commit hash, any non-vocabulary settings it included, and whether it was pushed. If Hex still mishears the word, restart Hex so it reloads the file.
