---
paths: "**/*.{sh,bash,zsh}"
---

# Shell scripts

## Setup

- **Bash 5**: write new scripts in bash, not zsh, because ShellCheck cannot lint zsh. Use bash 5 features (`mapfile`, associative arrays, `${var@Q}`) and skip bash 3.2 workarounds. A bootstrap script that runs before Homebrew installs bash targets 3.2.
- **Version guard**: if Homebrew is not on `PATH` (git hooks, GUI apps, cron), `env bash` finds macOS's `/bin/bash` 3.2. Start each script with this header:

  ```bash
  #!/usr/bin/env bash
  if ((BASH_VERSINFO[0] < 5)); then
    echo "${0} needs bash 5: brew install bash" >&2
    exit 1
  fi
  set -euo pipefail
  shopt -s inherit_errexit
  ```

- **Strict mode**: leave out `set -euo pipefail` only in a file that other scripts source, because it changes the caller's shell.
- **ShellCheck**: every script passes ShellCheck with the repo's `.shellcheckrc`. Fix the code it flags. Suppress only on the line before the command, with a reason: `# shellcheck disable=SC2016 # the $ is literal`.
- **shfmt**: format with the repo's shfmt hook, if it has one. Do not add your own style flags, because they make shfmt ignore `.editorconfig`.
- **macOS and Linux**: macOS has BSD tools and Linux CI has GNU tools. Use `sed -i.bak` then `rm`, not `sed -i`. Use `$EPOCHSECONDS`, not `date -d`. Use `grep -E`, not `grep -P`. Do not use `stat -c`.
- **New tools**: add each new CLI that a script needs to the repo's setup script.

## Where `set -e` does not stop the script

- **Functions in conditions**: call a function that must fail fast on its own line. In `if`, `while`, `&&`, `||` or `!`, `set -e` is off for the whole function body.
- **Command substitution**: assign `out=$(cmd)` on its own line. In `echo "$(cmd)"` or `local x=$(cmd)`, the outer command succeeds and hides the failure.
- **Process substitution**: never read from `< <(cmd)`, because it drops `cmd`'s exit status. Use `out=$(cmd)`, then `mapfile -t lines <<<"${out}"`.
- **Early-exit readers**: do not pipe into `head`, `grep -q` or `sed q`. With `pipefail`, large output makes the writer exit 141 (SIGPIPE), but small test output passes. Capture the output first, then test it.
- **Arithmetic**: write `i=$((i + 1))`, not `((i++))`. When `i` is 0, `((i++))` returns 1 and the script exits.
- **Last line of a function**: end a function with `if cond; then cmd; fi`, not `[[ cond ]] && cmd`. A false condition makes the function return 1 and the caller exits.
