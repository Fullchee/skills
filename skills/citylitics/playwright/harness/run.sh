#!/usr/bin/env bash
# Runs tests/pr/<TICKET>/ with the flags it always needs, then prints one line per test.
# Usage: run.sh <TICKET> [playwright args, e.g. -g "Scenario 2" or --ui]   (from anywhere in the checkout)
# Honours PR_PHASE (before-after.sh sets it). Writes the HTML report to playwright-report/, the JSON
# results to tests/pr/<TICKET>/results[-<PR_PHASE>].json, and artifacts to test-results/<TICKET>[-<PR_PHASE>]/.
set -euo pipefail

ticket="${1:?usage: run.sh <TICKET> [playwright args]}"
shift
cd "$(git rev-parse --show-toplevel)/app/frontend/app"
spec_dir="tests/pr/$ticket"
suffix="${PR_PHASE:+-$PR_PHASE}"
results="$spec_dir/results$suffix.json"
rm -f "$results"

# PW_DISABLE_TS_ESM: Playwright hangs without it.
if [[ " $* " == *" --ui "* ]]; then
    PW_DISABLE_TS_ESM=1 exec pnpm exec playwright test -c tests/pr/playwright.config.ts "$spec_dir/" \
        --project=chromium "$@"
fi

# HTML_REPORT_OPEN=never: a failure would otherwise
# serve the report and block. JSON_OUTPUT_FILE, not _NAME: _NAME resolves against the config's dir (tests/pr/),
# nesting the file under tests/pr/tests/pr/. `line` alone would replace the config's html reporter, so list all three.
status=0
PW_DISABLE_TS_ESM=1 PW_TEST_HTML_REPORT_OPEN=never PLAYWRIGHT_JSON_OUTPUT_FILE="$PWD/$results" \
    pnpm exec playwright test -c tests/pr/playwright.config.ts "$spec_dir/" --project=chromium \
    --reporter=line,html,json --output "test-results/$ticket$suffix" "$@" >"$spec_dir/run$suffix.log" 2>&1 ||
    status=$?

if [[ -f "$results" ]]; then
    node tests/pr/results.ts "$results"
else
    tail -40 "$spec_dir/run$suffix.log"
fi
echo "log: app/frontend/app/$spec_dir/run$suffix.log"
exit "$status"
