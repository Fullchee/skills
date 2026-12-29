#!/usr/bin/env bash
# Refuses a check or test command piped to a filter: a filtered run hides failures, and the Bash tool already spools long output to a file.
# jq, not python3: this runs before every Bash call, and Python's startup pushed it past its timeout on a loaded machine.
# Claude Code passes a socket as stdin, and Linux cannot open a socket through /dev/stdin.
input=$(cat)
# Starting jq takes seconds on a loaded machine, and only a command that has a pipe and names a check tool can match.
# Any text up to an unescaped quote, so a word in the folder or the description never counts.
in_command='"command":[[:space:]]*"([^"]|\\")*'
# Every tool in the patterns below must be in this list too.
[[ ${input} =~ ${in_command}\| && ${input} =~ ${in_command}(bun|npm|make|mise|uv|node|jest|pytest|vitest|vp|tsc|oxlint|fallow|check\.sh) ]] || exit 0
# A mise shim makes jq about 10 times slower, so look in the system folders first.
command=$(PATH="/opt/homebrew/bin:/usr/bin:${PATH}" jq -r '.tool_input.command // ""' <<<"${input}")

# These phrases are distinctive enough to match anywhere in the command.
phrase='(bun|npm)[[:space:]]+(run[[:space:]]+)?(check|test|typecheck|lint|fallow|coverage)[^[:space:]]*|(bunx[[:space:]]+|node_modules/\.bin/)(jest|vitest|tsc|oxlint|oxfmt|fallow|stryker|vp[[:space:]]+(test|check|lint))|make[[:space:]]+(check|test|lint)[^[:space:]]*|mise[[:space:]]+run[[:space:]]+check|uv[[:space:]]+run[[:space:]]+(--[^[:space:]]+[[:space:]]+)*(pytest|ruff|ty)'
# These names are also search terms and file arguments, so they count only where a command starts.
name='jest|pytest|vitest|tsc|oxlint|fallow|vp[[:space:]]+(test|check|lint)|node[[:space:]]+--test|(\./)?scripts/check\.sh'
command_start=$'(^|[;&|(\n])[[:space:]]*((time|(ba)?sh([[:space:]]+-[^[:space:]]+)*)[[:space:]]+)?'
check_re="((^|[[:space:];&|(])(${phrase})|${command_start}(${name}))([[:space:];&|)]|\$)"
filter_re='(^|[^|])\|&?[[:space:]]*(head|tail|grep|rg)([[:space:]]|$)'

if [[ ${command} =~ ${check_re} ]] && [[ ${command} =~ ${filter_re} ]]; then
	cat >&2 <<'MSG'
Run checks and tests without piping them to head, tail or grep.
The Bash tool saves long output to a file and names it in <persisted-output>. Read or grep that file instead.
MSG
	exit 2
fi
exit 0
