#!/usr/bin/env bash
# Gathers a ticket's Publish media into OUT_DIR as <TICKET>-<scene key>.png (and .webm with --video),
# then builds <TICKET>-playwright.zip there with bundle.sh. Prints every file it wrote.
# Images are the composed side-by-sides when before-after.sh made them, else the plain run's shots.
# Usage: collect.sh <TICKET> <OUT_DIR> [--video]   (from the repo root, after a run)
set -euo pipefail

ticket="${1:?usage: collect.sh <TICKET> <OUT_DIR> [--video]}"
out="$(mkdir -p "${2:?usage: collect.sh <TICKET> <OUT_DIR> [--video]}" && cd "$2" && pwd)"
skill="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
frontend="$(git rev-parse --show-toplevel)/app/frontend/app"
spec_dir="$frontend/tests/pr/$ticket"

images="$spec_dir/side-by-side"
compgen -G "$images/*.png" >/dev/null || images="$spec_dir/shots/plain"
compgen -G "$images/*.png" >/dev/null || { echo "no screenshots under $spec_dir: run the specs first" >&2; exit 1; }
for png in "$images"/*.png; do
    cp "$png" "$out/$ticket-$(basename "$png")"
    echo "$out/$ticket-$(basename "$png")"
done

if [[ "${3:-}" == "--video" ]]; then
    # shoot() records where the runner saves each test's video.
    jq -r '.[] | select(.video) | "\(.key)\t\(.video)"' "$spec_dir/shots/scenes.json" |
        while IFS=$'\t' read -r key video; do
            if [[ -f "$video" ]]; then
                cp "$video" "$out/$ticket-$key.webm"
                echo "$out/$ticket-$key.webm"
            else
                echo "missing video for $key: $video" >&2
            fi
        done
fi

"$skill/bundle.sh" "$ticket" "$out"
