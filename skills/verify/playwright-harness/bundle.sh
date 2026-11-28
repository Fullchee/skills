#!/usr/bin/env bash
# Packs a ticket's spec with everything needed to run it into a zip that unpacks at app/frontend/app.
# Usage: bundle.sh TICKET OUT_DIR   (run from the repo root, after setup.sh)
# The zip holds tests/pr/{setup.sh,run.sh,support.ts,results.ts,reset-local-password.sh} and tests/pr/TICKET/TICKET.spec.ts.
# stack.json and playwright.config.ts are left out: they are per-checkout, and setup.sh regenerates them.
set -euo pipefail

ticket="$1"
out="$(cd "$2" && pwd)"
harness="$(cd "$(dirname "${BASH_SOURCE[0]}")/harness" && pwd)"
frontend="$(git rev-parse --show-toplevel)/app/frontend/app"
spec="${frontend}/tests/pr/${ticket}/${ticket}.spec.ts"
[[ -f "${spec}" ]] || { echo "no spec at ${spec}" >&2; exit 1; }

stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "${stage}/tests/pr/${ticket}"
cp "${harness}/setup.sh" "${harness}/run.sh" "${harness}/support.ts" "${harness}/results.ts" "${harness}/reset-local-password.sh" \
    "${stage}/tests/pr/"
cp "${spec}" "${stage}/tests/pr/${ticket}/"
chmod +x "${stage}/tests/pr/"*.sh
(cd "${stage}" && zip -qr "${out}/${ticket}-playwright.zip" tests)
echo "${out}/${ticket}-playwright.zip"
