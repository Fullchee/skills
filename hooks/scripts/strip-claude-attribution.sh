#!/usr/bin/env bash
# Removes Claude's attribution from commit and PR commands: the `attribution` setting only stops Claude Code asking for it, and Claude still writes it.
# jq, not python3: this runs before every Bash call, and Python's startup is slow on a loaded machine.
set -euo pipefail

# No permissionDecision: the rewritten command still goes through the user's permission rules.
# Each pattern stops before the closing quote or heredoc end, so the command stays valid shell.
jq -c '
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
'
