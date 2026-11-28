#!/usr/bin/env bash
# Gathers a ticket's Publish media into OUT_DIR as <TICKET>-<scene key>.png,
# then builds <TICKET>-playwright.zip there with bundle.sh. Prints every file it wrote.
# Images are the composed side-by-sides when before-after.sh made them, else the plain run's shots.
# A run of only evidence() scenes has no images, just the zip.
# Usage: collect.sh <TICKET> <OUT_DIR>   (from the repo root, after a run)
set -euo pipefail

ticket="${1:?usage: collect.sh <TICKET> <OUT_DIR>}"
out="$(mkdir -p "${2:?usage: collect.sh <TICKET> <OUT_DIR>}" && cd "$2" && pwd)"
skill="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
frontend="$(git rev-parse --show-toplevel)/app/frontend/app"
spec_dir="${frontend}/tests/pr/${ticket}"

images="${spec_dir}/side-by-side"
compgen -G "${images}/*.png" >/dev/null || images="${spec_dir}/shots/plain"
[[ -f "${spec_dir}/shots/scenes.json" ]] || { echo "no scenes under ${spec_dir}: run the specs first" >&2; exit 1; }
for png in "${images}"/*.png; do
    [[ -f "${png}" ]] || continue
    cp "${png}" "${out}/${ticket}-$(basename "${png}")"
    echo "${out}/${ticket}-$(basename "${png}")"
done

"${skill}/../../playwright-harness/bundle.sh" "${ticket}" "${out}"
