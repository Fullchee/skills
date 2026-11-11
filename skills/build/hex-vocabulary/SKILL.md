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

`$ARGUMENTS` reads `replace <misheard> with <term>`. `replace work tree with worktree` gives the rule `work tree -> worktree`: Hex types `worktree` when it hears "work tree".

Pass `$ARGUMENTS` through unchanged, as one quoted argument:

```bash
python3 ~/.agents/skills/hex-vocabulary/scripts/add_vocabulary.py \
  "$HOME/Library/Application Support/hex/settings.json" "$ARGUMENTS"
```

It prints one line: `added`, `updated` or `unchanged`, then the rule. If it exits 2, show the user the expected form and stop.

### 2. Commit in chezmoi

Skip this step when the line says `unchanged`.

```bash
src="$(chezmoi source-path)"
f="private_Library/private_Application Support/hex/settings.json"
chezmoi re-add "$HOME/Library/Application Support/hex/settings.json"
git -C "$src" diff -- "$f"
git -C "$src" commit -m "feat(hex): add <misheard> -> <term> vocabulary" -- "$f"
git -C "$src" log --oneline @{u}..
```

- **Diff**: must show only vocabulary lines. Hex rewrites other settings too; stop and ask if the diff holds more.
- **Commit**: commit only this path; the source repo may hold other sessions' staged work.
- **Push**: push with `git -C "$src" push` when `log @{u}..` lists only your commit; otherwise ask first.

### 3. Report

Lead with the step 1 line:

- **Added** `work tree -> worktree`.

Then the commit hash and whether it was pushed. If Hex still mishears the word, restart Hex so it reloads the file.
