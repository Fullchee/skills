#!/usr/bin/env bash
# Runs tests/pr/<TICKET>/ twice: PR_PHASE=before with every file the PR changed under app/ (frontend
# and backend) reverted to the merge base, then PR_PHASE=after on HEAD. The dev server and Django
# reload in between.
# Then composes shots/{before,after}/*.png into side-by-side/*.png and side-by-side/index.html.
# Usage: tests/pr/before-after.sh <TICKET> [BASE] [playwright args, e.g. -g "Scenario 2"]
#   BASE defaults to the PR's base branch, else main. With playwright args (a re-run of some scenes),
#   the other scenes keep their shots, scenes.json entries, and results.
set -euo pipefail

ticket="${1:?usage: before-after.sh <TICKET> [BASE] [playwright args]}"
shift
base_arg=""
[[ $# -gt 0 && "$1" != -* ]] && { base_arg="$1"; shift; }
repo="$(git rev-parse --show-toplevel)"
cd "${repo}/app/frontend/app"
web_base="$(node -p 'require("./tests/pr/stack.json").webBase')"
api_base="$(node -p 'require("./tests/pr/stack.json").apiBase')"
spec_dir="tests/pr/${ticket}"
base="${base_arg:-$(gh pr view --json baseRefName -q .baseRefName 2>/dev/null || echo main)}"
merge_base="$(git merge-base "${base}" HEAD)"

# Everything the PR changed under app/, so the before phase is the base branch as a whole.
# Caveat: the local DB keeps the PR's migrations applied; additive ones are harmless to base code.
files=()
changed="$(git diff --name-only "${merge_base}" HEAD -- "${repo}/app")"
while IFS= read -r f; do [[ -z "${f}" ]] || files+=("${repo}/${f}"); done <<<"${changed}"
((${#files[@]})) || { echo "no app changes between ${merge_base} and HEAD" >&2; exit 1; }
if ! git diff --quiet HEAD -- "${files[@]}"; then
    echo "uncommitted changes in the PR's files; commit or stash them first" >&2
    exit 1
fi

# Puts each file at <rev>'s version, deleting files that don't exist at <rev>.
checkout_at() {
    local rev="$1" f
    for f in "${files[@]}"; do
        if git cat-file -e "${rev}:${f#"${repo}"/}" 2>/dev/null; then
            git checkout "${rev}" -- "${f}"
        else
            rm -f "${f}"
        fi
    done
    git reset -q -- "${files[@]}" 2>/dev/null || true
}

# Polls until the dev server and Django answer again after the swap triggers reloads.
wait_for_rebuild() {
    sleep 3
    until curl -sf -o /dev/null --max-time 5 "${web_base}"; do sleep 1; done
    until curl -s -o /dev/null --max-time 5 "${api_base}/api/rest-auth/user/"; do sleep 1; done
    sleep 5
}

run_phase() {
    (($# > 1)) || rm -rf "${spec_dir}/shots/$1"
    # Outside tests/pr/: tsconfig includes tests/**, and the report's trace JS declares globals like `it`.
    local report="test-results/${ticket}-report-$1"
    rm -rf "${report}"
    PR_PHASE="$1" tests/pr/run.sh "${ticket}" "${@:2}" || status=1
    cp -R playwright-report "${report}"
}

trap 'checkout_at HEAD' EXIT
status=0
(($#)) || rm -f "${spec_dir}/shots/scenes.json"

checkout_at "${merge_base}"
wait_for_rebuild
run_phase before "$@"

checkout_at HEAD
wait_for_rebuild
run_phase after "$@"

PW_DISABLE_TS_ESM=1 node tests/pr/compose.ts "${spec_dir}" "${ticket}"
exit "${status}"
