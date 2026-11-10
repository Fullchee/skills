---
name: hex-vocabulary
description: Add words to Hex's dictation vocabulary and commit them to the chezmoi dotfiles repo. Use when the user wants Hex to recognise a term, name or spelling, says Hex keeps mishearing a word, or says "replace <misheard> with <term>".
argument-hint: "<term> [sounds like ...]"
---

# hex-vocabulary

Teach Hex a term, then record it in dotfiles.

- **Live file**: `~/Library/Application Support/hex/settings.json`
- **Source file**: `$(chezmoi source-path)/private_Library/private_Application Support/hex/settings.json`

## Steps

### 1. Collect the terms

Take each term from `$ARGUMENTS`, or the words just discussed. A term is the exact spelling Hex should type (`/grill-me`, `Justfile`). Its **sounds like** list holds how Hex mis-hears it (`grill me`, `just file`); leave it empty when you have no guess.

Input usually reads as a correction: "replace Fulci with Fullchee" means term `Fullchee`, sounds like `Fulci`. "Replace A and B with C" gives one term with two sounds-like spellings.

### 2. Add each term

Run once per term, quoting each argument:

```bash
python3 ~/.agents/skills/hex-vocabulary/scripts/add_vocabulary.py \
  "$HOME/Library/Application Support/hex/settings.json" "<term>" "<sounds like>" ...
```

Keep each printed line (`added`, `updated` or `unchanged`) for step 4. Done when every term printed one line.

### 3. Commit in chezmoi

Skip this step when every line says `unchanged`.

```bash
src="$(chezmoi source-path)"
f="private_Library/private_Application Support/hex/settings.json"
chezmoi re-add "$HOME/Library/Application Support/hex/settings.json"
git -C "$src" diff -- "$f"
git -C "$src" commit -m "feat(hex): add <terms> vocabulary" -- "$f"
git -C "$src" log --oneline @{u}..
```

- **Diff**: must show only vocabulary lines. Hex rewrites other settings too; stop and ask if the diff holds more.
- **Commit**: commit only this path; the source repo may hold other sessions' staged work.
- **Push**: push with `git -C "$src" push` when `log @{u}..` lists only your commit; otherwise ask first.

### 4. Report

Lead with what changed, one bullet per term, from the step 2 lines:

- **Added** `herdr`, sounds like "herder".
- **Updated** `Justfile`: new sounds like "just file".
- **Unchanged** `chezmoi`: already present.

Then the commit hash and whether it was pushed. If Hex still mishears a new term, restart Hex so it reloads the file.
