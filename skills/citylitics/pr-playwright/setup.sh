#!/usr/bin/env bash
# Preflight for pr-playwright: checks the local stack serves this checkout, then installs
# the harness into tests/pr/ and prints the ticket, diff base, and spec dir.
# Usage: setup.sh [TICKET-ID]   (any other argument text is ignored; the ticket defaults to the branch's)
set -euo pipefail

skill="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(git rev-parse --show-toplevel)"
frontend="$repo/app/frontend/app"
problems=()

curl -sf -o /dev/null --max-time 10 http://localhost:3000 ||
    problems+=("dev server not answering on :3000 (start it: cd app/frontend/app && pnpm start)")
curl -sf -o /dev/null --max-time 10 http://localhost/api/feature_flags/ ||
    problems+=("Django not answering on :80 (start it: make start-backend)")

mount="$(docker inspect local-dev-django-1 \
    --format '{{range .Mounts}}{{if eq .Destination "/usr/src/app"}}{{.Source}}{{end}}{{end}}' 2>/dev/null || true)"
[[ "$mount" == "$repo/app" ]] ||
    problems+=("local-dev-django-1 serves '${mount:-nothing}', not $repo/app (restart the stack from this checkout)")

dev_pid="$(lsof -tiTCP:3000 -sTCP:LISTEN 2>/dev/null | head -1 || true)"
if [[ -n "$dev_pid" ]]; then
    dev_cwd="$(lsof -a -p "$dev_pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | tail -1)"
    [[ "$dev_cwd" == "$frontend" ]] ||
        problems+=(":3000 dev server runs from '$dev_cwd', not $frontend")
fi

if ((${#problems[@]})); then
    printf 'pr-playwright preflight failed:\n' >&2
    printf '  - %s\n' "${problems[@]}" >&2
    exit 1
fi

exclude="$(git rev-parse --git-path info/exclude)"
grep -qxF "/app/frontend/app/tests/pr/" "$exclude" 2>/dev/null ||
    echo "/app/frontend/app/tests/pr/" >>"$exclude"

ticket_pattern='[A-Z][A-Z0-9]+-[0-9]+'
ticket="$(grep -oE "$ticket_pattern" <<<"$*" | head -1 || true)"
[[ -n "$ticket" ]] || ticket="$(grep -oE "$ticket_pattern" <<<"$(git rev-parse --abbrev-ref HEAD)" | head -1 || true)"
[[ -n "$ticket" ]] || { echo "no ticket in branch name; pass one: setup.sh DEV-1234" >&2; exit 1; }
base="$(gh pr view --json baseRefName -q .baseRefName 2>/dev/null || echo main)"

mkdir -p "$frontend/tests/pr/$ticket"
cp "$skill/support.ts" "$skill/compose.ts" "$frontend/tests/pr/"
cp "$skill/reset-local-password.sh" "$skill/before-after.sh" "$frontend/tests/pr/"
chmod +x "$frontend/tests/pr/reset-local-password.sh" "$frontend/tests/pr/before-after.sh"

echo "TICKET=$ticket"
echo "BASE=$base"
echo "SPEC_DIR=app/frontend/app/tests/pr/$ticket"
