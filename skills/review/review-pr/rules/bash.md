---
paths: "**/*.{sh,bash}"
---

# Bash

ShellCheck's default checks already cover quoting, `local x=$(cmd)`, `cd` without `|| exit` and `read` without `-r`; skip those. These rules cover what it misses.

## Strict mode (Strictly Enforced)
- A script that runs (not one that is only sourced) starts with `#!/usr/bin/env bash` and, right after its header comment, `set -euo pipefail`. Flag `#!/bin/bash` (macOS ships bash 3.2), `#!/bin/sh`, zsh, and a missing or partial `set` line.
- Flag `shopt -s inherit_errexit`: bash 3.2 rejects the option, so under `set -e` the script dies on that line.
- A file that is only sourced sets no shell options and never calls `exit`: both change the caller's shell. Its functions `return` non-zero instead.

## Failures strict mode hides
- Flag a function called as a condition (`if build; then`, `build && x`, `build || y`, `! build`): `set -e` is off for every command inside it, so a failed step keeps running. Call it on its own line and check `$?` after, or make the function `return` on each failure.
- Flag a `$(...)` used inside another command (`echo "$(fetch)"`, `[[ $(fetch) == x ]]`, `cmd --id "$(lookup)"`): its failure is lost. Assign it to a variable on its own line first (`id=$(lookup)`), so `set -e` sees the exit code.
- Flag `((i++))` and `((count += n))` as a statement: it returns 1 when the result is 0, so `set -e` exits. Write `i=$((i + 1))`.
- Flag `grep`, `diff` and `cmp` in `x=$(...)` or a pipeline where no match is a normal case: exit code 1 ends the script. Add `|| true` to that command only, or test it in an `if`.
- Flag `"${arr[@]}"` on an array that can be empty: bash 3.2 with `set -u` errors "unbound variable". Write `${arr[@]+"${arr[@]}"}`.
- Flag `cmd | while read …; do … done` that sets a variable used after the loop: the pipe runs the loop in a subshell, so the value is lost. Write `while read …; do … done < <(cmd)`.

## Remote code and eval
- Flag `curl … | sh`, `| bash`, `bash <(curl …)`, `sh -c "$(curl …)"` and the `wget` forms. A dropped connection runs a cut-off script, and the pipe hides a failed download. Download to a `mktemp` file with `curl -fsSL`, then run that file.
- Flag `eval` on anything but a trusted tool's setup output (`eval "$(brew shellenv)"`). Build the command as an array and run `"${cmd[@]}"`.

## macOS and Linux
- The same script runs on macOS (bash 3.2, BSD tools) and Linux CI (bash 5, GNU tools). Flag bash 4+ features (`mapfile`, `readarray`, `declare -A`, `${x,,}`, `${x^^}`, `&>>`) and GNU-only flags (`sed -i` with no suffix argument, `readlink -f`, `date -d`, `grep -P`, `stat -c`) unless the script checks for them. Fix with a portable form (`sed -i.bak … && rm …`, `tr '[:upper:]' '[:lower:]'`, a `while read` loop).
- In a sourced file, flag a variable named `path`, `status`, `argv` or `options`, even as `local`: zsh ties `path` to `PATH` and makes `status` read-only, so a zsh caller breaks.

## Structure
- Name a function in a sourced library `<file>::<name>` (`jira_api::create_issue` in `jira-api.sh`), so each call site shows which file defines it. Functions private to one script keep plain `snake_case` names.
- A script with more than one function puts its top-level steps in `main` and ends with `main "$@"`.
- A new script file has git mode `100755` (the diff shows `new file mode 100755`). Flag `100644` on a file with a shebang; fix with `git update-index --chmod=+x <file>`.
- Make temp files with `mktemp` and remove them with `trap 'rm -rf "$tmp"' EXIT`. Flag a fixed path under `/tmp`: parallel runs overwrite each other.
- Error messages go to stderr (`echo "…" >&2`) and the script exits non-zero.
- Keep a list of flags in an array (`opts=(--a --b)`; `cmd "${opts[@]}"`), not a string expanded unquoted.
- Flag a `case` on input or config with no `*)` branch: an unknown value does nothing silently. Add `*) echo "unknown: $x" >&2; return 1 ;;`.
- In a bash file, use `[[ … ]]`, not `[ … ]` or `test`.
- Flag a new script that fakes data structures (parallel arrays, records packed into strings) or grows past ~100 lines of logic: suggest a stdlib Python script instead.
