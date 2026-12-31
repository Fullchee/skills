#!/usr/bin/env bash
# Refuses a check or test command piped to a filter: a filtered run hides failures, and the Bash tool already spools long output to a file.
# jq, not python3: this runs before every Bash call, and Python's startup pushed it past its timeout on a loaded machine.
# Claude Code passes a socket as stdin, and Linux cannot open a socket through /dev/stdin.
input=$(cat)
# Starting jq takes seconds on a loaded machine, and only a command that has a pipe and names a check tool can match.
# Any text up to an unescaped quote, so a word in the folder or the description never counts.
in_command='"command":[[:space:]]*"([^"]|\\")*'
# Every tool in the patterns below must be in this list too.
[[ ${input} =~ ${in_command}\| && ${input} =~ ${in_command}(bun|npm|npx|make|mise|uv|node|jest|pytest|vitest|vp|tsc|oxlint|oxfmt|fallow|stryker|check\.sh) ]] || exit 0
# The text that a search looks for can name a tool or hold a pipe, such as `rg "jest|tsc"`, and it runs nothing.
drop_search_text='gsub("(?<search>(^|[;&|(\\n]|\\s-exec)\\s*((do|then)\\s+|xargs\\s+(-\\S+\\s+)*)?(rg|grep|awk|sed|jq|git\\s+(-C\\s+\\S+\\s+|-\\S+\\s+)*(grep|log|diff))\\s)(\\\\.|[^\\\\\"\u0027|;&)\\n]|\"(\\\\.|[^\"\\\\])*\"|\u0027[^\u0027]*\u0027)*"; .search)'
# A folder or package can be called `test-utils`, which is not the script that runs.
drop_flag_values='gsub("\\s(--filter|--cwd|--prefix|--workspace|-F|-w)\\s+[^\\s|;&]+"; "")'
# A filter counts only in the check's own pipeline, so end each pipeline with \u001e.
# A piped group, such as `(cd web && make check) | tail`, is one pipeline: join its commands with "(", which also starts a command.
# shellcheck disable=SC2016 # jq reads the $, not the shell
split_pipelines='"&&|\\|\\||[;&\\n]" as $end
	| "(?=\\s*\\|([^|]|$))" as $piped
	| def join_group: .group | gsub($end; " ( ");
	gsub("\\\\\\n"; " ") | gsub("\\d*>&[\\d-]+|&>+"; " ") | gsub("\\|&"; "|")
	| gsub("(?<group>\\((?:[^()]|\\([^()]*\\))*\\))" + $piped; join_group)
	| gsub("(?<group>\\{\\s[^{}]*\\})" + $piped; join_group)
	| gsub("(?<group>\\b(for|while|until)\\s((?!\\bdone\\b)[\\s\\S])*\\bdone\\b)" + $piped; join_group)
	| gsub($end; "\u001e")'
# A mise shim makes jq about 10 times slower, so look in the system folders first.
command=$(PATH="/opt/homebrew/bin:/usr/bin:${PATH}" jq -r ".tool_input.command // \"\" | ${drop_search_text} | ${drop_flag_values} | ${split_pipelines}" <<<"${input}")

flags='(-[^[:space:]]+[[:space:]]+([^-[:space:]][^[:space:]]*[[:space:]]+)?)*'
frontend_tool='jest|vitest|tsc|oxlint|oxfmt|fallow|stryker|vp[[:space:]]+(run[[:space:]]+)?(test|check|lint|fmt)[^[:space:]]*'
# These phrases are distinctive enough to match anywhere in the command.
phrase="(bun|npm)[[:space:]]+${flags}(run[[:space:]]+${flags})?(check|test|typecheck|lint|fallow|coverage)[^[:space:]]*|(bunx|npx|bun([[:space:]]+(run|x))?)[[:space:]]+${flags}(${frontend_tool})|make[[:space:]]+(check|test|lint)[^[:space:]]*|mise[[:space:]]+run[[:space:]]+check|uv[[:space:]]+run[[:space:]]+${flags}(pytest|ruff|ty)"
# These names are also file arguments, so they count only where a command starts.
name="([^[:space:]]*node_modules/\.bin/)?(${frontend_tool})|pytest|node[[:space:]]+${flags}--test|(\./)?scripts/check\.sh"
command_start=$'(^|[;&|(\n])[[:space:]]*(([A-Za-z_][A-Za-z0-9_]*=("[^"]*"|[^[:space:]]*)|time|env|if|then|do|!|\{|timeout[[:space:]]+[^[:space:]]+|(ba)?sh([[:space:]]+-[^[:space:]]+)*|node([[:space:]]+-[^[:space:]]+)*)[[:space:]]+)*'
check_re="((^|[[:space:];&|(])(${phrase})|${command_start}(${name}))([[:space:];&|)]|\$)"
filter_re='(^|[^|])\|&?[[:space:]]*(head|tail|grep|rg)([[:space:]]|$)'

while IFS= read -r -d $'\x1e' pipeline || [[ -n ${pipeline} ]]; do
	[[ ${pipeline} =~ ${check_re} && ${pipeline} =~ ${filter_re} ]] || continue
	cat >&2 <<'MSG'
Run checks and tests without piping them to head, tail or grep.
The Bash tool saves long output to a file and names it in <persisted-output>. Read or grep that file instead.
MSG
	exit 2
done <<<"${command}"
exit 0
