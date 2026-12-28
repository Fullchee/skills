---
name: hex-vocabulary
description: Add a "replace <misheard> with <term>" rule to Hex's dictation vocabulary and commit it to the chezmoi dotfiles repo. Use when Hex keeps mishearing a word, or the user says "replace <misheard> with <term>".
argument-hint: "replace <misheard> with <term>"
---

# hex-vocabulary

Teach Hex a term, then record it in dotfiles.

- **Repo file**: `$(chezmoi source-path)/private_Library/private_Application Support/hex/tracked-settings.json`. It holds the Hex settings the repo tracks, vocabulary included.
- **Live file**: `~/Library/Application Support/hex/settings.json`. A chezmoi `modify_` script merges the repo vocabulary into it on `chezmoi apply` and leaves Hex's other settings alone.

## Steps

### 1. Quit Hex

Hex keeps its settings in memory and saves them over the file, which drops rules added while it runs.

```bash
osascript -e 'quit app "Hex"'
```

### 2. Add the rule to the repo file

`$ARGUMENTS` reads `replace <misheard> with <term>`. `replace work tree with worktree` gives the rule `work tree -> worktree`: Hex types `worktree` when it hears "work tree". Join several rules with `and`: `replace claw.md with CLAUDE.md and agents.md with AGENTS.md`.

`$SKILL_DIR` is this skill's base directory. Pass `$ARGUMENTS` through unchanged, as one quoted argument:

```bash
src="$(chezmoi source-path)"
vocab="$src/private_Library/private_Application Support/hex/tracked-settings.json"
live="$HOME/Library/Application Support/hex/settings.json"
python3 $SKILL_DIR/scripts/add_vocabulary.py "$vocab" "$ARGUMENTS"
python3 "$src/tools/hex_settings.py" pull "$vocab" "$live"
```

The first command prints one line per rule: `added`, `updated` or `unchanged`, then the rule. If it exits 2, show the user the expected form, relaunch Hex and stop. The second merges in rules added in the Hex app and puts the file in its sorted form.

### 3. Commit, apply, relaunch

Always commit when the diff is non-empty, even when step 2 said `unchanged`: an earlier run or the Hex app may have added rules.

```bash
f="private_Library/private_Application Support/hex/tracked-settings.json"
git -C "$src" diff --stat -- "$f"
git -C "$src" commit -m "feat(hex): add <misheard> -> <term> vocabulary" -- "$f"
CHEZMOI_SKIP_READD=1 chezmoi apply "$live"
open -a Hex
git -C "$src" log --oneline @{u}..
```

- **Path**: commit only this path; the source repo may hold other sessions' staged work.
- **Hook timeout**: if the commit fails with "timeout obtaining persistent state lock", rerun the same `git commit`.
- **`CHEZMOI_SKIP_READD`**: skips the pre-apply hook, which would re-add and push unrelated app settings. Step 2 already ran its Hex pull.
- **Push**: push with `git -C "$src" push` when `log @{u}..` lists only your commit; otherwise ask first.

### 4. Report

Lead with the step 2 lines:

- **Added** `work tree -> worktree`.

Then the commit hash and whether it was pushed. List any rules the pull brought in from the Hex app.
