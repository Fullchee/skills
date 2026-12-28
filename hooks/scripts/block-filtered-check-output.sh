#!/usr/bin/env bash
# Refuses a check or test command piped to a filter: a filtered run hides failures, and the Bash tool already spools long output to a file.
# jq, not python3: this runs before every Bash call, and Python's startup pushed it past its timeout on a loaded machine.
command=$(jq -r '.tool_input.command // ""')

# These phrases are distinctive enough to match anywhere in the command.
phrase='(bun|npm)[[:space:]]+(run[[:space:]]+)?(check|test|typecheck|lint)[^[:space:]]*|bunx[[:space:]]+(jest|tsc|oxlint)|make[[:space:]]+(check|test|lint)[^[:space:]]*|mise[[:space:]]+run[[:space:]]+check|uv[[:space:]]+run[[:space:]]+(--[^[:space:]]+[[:space:]]+)*(pytest|ruff|ty)'
# These names are also search terms and file arguments, so they count only where a command starts.
name='jest|pytest|(\./)?scripts/check\.sh'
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
