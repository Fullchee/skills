#!/usr/bin/env bash
# Runs tests/pr/<TICKET>/ with the flags it always needs, then prints one line per test (plus the first
# lines of the error, ANSI-stripped, for each failure).
# Usage: run.sh <TICKET> [playwright args, e.g. -g "Scenario 2" or --ui]   (from anywhere in the checkout)
# Honours PR_PHASE (before-after.sh sets it). Writes the HTML report to playwright-report/, the JSON
# results to tests/pr/<TICKET>/results[-<PR_PHASE>].json, and artifacts to test-results/<TICKET>[-<PR_PHASE>]/.
# A run with extra args (e.g. -g) merges into the previous results, so tests it skipped keep their outcome.
set -euo pipefail

ticket="${1:?usage: run.sh <TICKET> [playwright args]}"
shift
repo="$(git rev-parse --show-toplevel)"
cd "${repo}/app/frontend/app"
spec_dir="tests/pr/${ticket}"
suffix="${PR_PHASE:+-${PR_PHASE}}"
results="${spec_dir}/results${suffix}.json"
prev="${spec_dir}/results${suffix}.prev.json"

# PW_DISABLE_TS_ESM: Playwright hangs without it.
if [[ " $* " == *" --ui "* ]]; then
    PW_DISABLE_TS_ESM=1 exec pnpm exec playwright test -c tests/pr/playwright.config.ts "${spec_dir}/" \
        --project=chromium "$@"
fi

# HTML_REPORT_OPEN=never: a failure would otherwise
# serve the report and block. JSON_OUTPUT_FILE, not _NAME: _NAME resolves against the config's dir (tests/pr/),
# nesting the file under tests/pr/tests/pr/. `line` alone would replace the config's html reporter, so list all three.
# The log is ANSI-coloured; strip it for anything printed from it.
tail_log() { tail -40 "${spec_dir}/run${suffix}.log" | sed $'s/\x1b\\[[0-9;]*[A-Za-z]//g'; }

rm -f "${prev}"
if (($#)) && [[ -f "${results}" ]]; then mv "${results}" "${prev}"; else rm -f "${results}"; fi
status=0
PW_DISABLE_TS_ESM=1 PW_TEST_HTML_REPORT_OPEN=never PLAYWRIGHT_JSON_OUTPUT_FILE="${PWD}/${results}" \
    pnpm exec playwright test -c tests/pr/playwright.config.ts "${spec_dir}/" --project=chromium \
    --reporter=line,html,json --output "test-results/${ticket}${suffix}" "$@" >"${spec_dir}/run${suffix}.log" 2>&1 ||
    status=$?

if [[ -f "${prev}" && ! -f "${results}" ]]; then
    mv "${prev}" "${results}" # the run crashed before reporting: keep the earlier outcomes
    tail_log
    echo "log: app/frontend/app/${spec_dir}/run${suffix}.log"
    exit "${status}"
fi
if [[ -f "${prev}" ]]; then
    PW_DISABLE_TS_ESM=1 PLAYWRIGHT_JSON_OUTPUT_FILE="${PWD}/${spec_dir}/list.json" pnpm exec playwright test \
        -c tests/pr/playwright.config.ts "${spec_dir}/" --project=chromium --list --reporter=json >/dev/null &&
        node tests/pr/results.ts --merge "${prev}" "${results}" "${spec_dir}/list.json" ||
        echo "couldn't merge with the earlier results; showing this run's tests only" >&2
fi
if [[ -f "${results}" ]]; then
    node tests/pr/results.ts "${results}"
else
    tail_log
fi
echo "log: app/frontend/app/${spec_dir}/run${suffix}.log"
exit "${status}"
