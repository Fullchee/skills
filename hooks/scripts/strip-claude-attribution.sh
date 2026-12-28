#!/usr/bin/env bash
# Removes Claude's attribution from commit and PR commands: the `attribution` setting only stops Claude Code asking for it, and Claude still writes it.
# jq, not python3: this runs before every Bash call, and Python's startup is slow on a loaded machine.
set -euo pipefail

# Claude Code passes a socket as stdin, and Linux cannot open a socket through /dev/stdin.
input=$(cat)
# Starting jq takes seconds on a loaded machine, and only a command with Claude's trailer or footer can match.
shopt -s nocasematch
[[ ${input} == *noreply@anthropic.com* || ${input} == *'claude code'* ]] || exit 0

# No permissionDecision: the rewritten command still goes through the user's permission rules.
# Each pattern stops before the closing quote or heredoc end, so the command stays valid shell.
# A mise shim makes jq about 10 times slower, so look in the system folders first.
PATH="/opt/homebrew/bin:/usr/bin:${PATH}" jq -c '
  "co-authored-by:\\s*claude[^<\\n]*<noreply@anthropic\\.com>" as $trailer
  | "(🤖 *)?generated with \\[?claude code\\]?(\\(https?://[^)\\s]*\\))?" as $footer
  | .tool_input as $input
  | ($input.command // "") as $command
  | select($command | test("\\bgit\\b[^\\n;&|]*\\scommit\\b|\\bgh\\s+pr\\s+(create|edit|comment|merge)\\b"))
  | ($command
      | gsub("\\s--trailer[= ](?<quote>[\"\u0027])" + $trailer + "\\k<quote>"; ""; "i")
      | gsub("\\n?(" + $trailer + "|" + $footer + ")"; ""; "i")) as $stripped
  | select($stripped != $command)
  | {hookSpecificOutput: {hookEventName: "PreToolUse", updatedInput: ($input + {command: $stripped})}}
' <<<"${input}"
