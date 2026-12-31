#!/usr/bin/env bash
# Refuses a command that changes git after a `cd` whose failure nothing catches: the change would run in the wrong repo.
# Python starts only for a command that names both, because this runs before every Bash call.
set -euo pipefail

input=$(cat)
[[ ${input} =~ cd[[:space:]] && ${input} =~ git[[:space:]] ]] || exit 0
exec python3 "$(dirname "$0")/unguarded_cd.py" <<<"${input}"
