#!/usr/bin/env bash
# Publish a throwaway questionnaire on the live site, answer it as the recipient would, collect it and delete it.
set -euo pipefail

script="$(cd "$(dirname "$0")/../.." && pwd)/scripts/questionnaire.py"
repo="$(mktemp -d)"
trap 'rm -rf "${repo}"' EXIT
cd "${repo}"
git init --quiet
mkdir -p docs/questionnaires
file=docs/questionnaires/live-check.md
cat >"${file}" <<'MD'
---
title: Live check
to: Sam
from: Alex
---

## Check

### Does an answer save? {#saves}

Type: one

- Yes — The site works. (source: decision)
- No — The site is broken. (source: decision)
MD

# Runs the command after the first two arguments and looks for the wanted text in its output.
expect() {
    local name="$1" want="$2" got
    got="$("${@:3}")"
    if [[ "${got}" != *"${want}"* ]]; then
        echo "FAIL ${name}: expected ${want}, got ${got}" >&2
        exit 1
    fi
    echo "PASS ${name}"
}

status() { curl --silent --output /dev/null --write-out '%{http_code}' "$1"; }

url="$(python3 "${script}" publish live-check)"
url="${url#URL=}"
expect "a secret link opens" 200 status "${url}"
expect "the questions load" "Does an answer save?" curl --silent "${url}/questionnaire"
expect "a wrong link gets 404" 404 status "${url}x"
curl --silent --fail --request PUT --data '{"value":"Yes"}' "${url}/answers/saves" >/dev/null
expect "an answer survives a reload" '"value":"Yes"' curl --silent "${url}/answers"
expect "the daily check reports it" "1 new answer" python3 "${script}" check
expect "collect prints the answer" "Answer: Yes" python3 "${script}" collect live-check
expect "collect writes it to the Markdown" "Answer: Yes" cat "${file}"
expect "delete turns the link off" "Deleted" python3 "${script}" delete live-check
expect "a deleted link gets 404" 404 status "${url}"
