#!/usr/bin/env bash
# Copy each skill's old version (at a git ref) and new version (in the working tree) side by side.
#
# Usage: skill_snapshot.sh REPO REF SKILL...
# Prints a new folder that holds old/<skill>/ and new/<skill>/.
set -euo pipefail

if (($# < 3)); then
    echo "Usage: skill_snapshot.sh REPO REF SKILL..." >&2
    exit 2
fi
cd "$1"
ref="$2"
shift 2

fail() {
    echo "$1" >&2
    exit 1
}

git rev-parse --quiet --verify "${ref}^{commit}" >/dev/null || fail "No commit ${ref} in ${PWD}"
dest="$(mktemp -d)"
mkdir "${dest}/old" "${dest}/new" "${dest}/tree"
git archive "${ref}" skills | tar -x -C "${dest}/tree"
for skill in "$@"; do
    # A skill can move to another group between the two versions.
    old="$(find "${dest}/tree/skills" -mindepth 2 -maxdepth 2 -type d -name "${skill}")"
    new="$(find skills -mindepth 2 -maxdepth 2 -type d -name "${skill}")"
    [[ -n "${old}" ]] || fail "No skill ${skill} at ${ref}"
    [[ -n "${new}" ]] || fail "No skill ${skill} in ${PWD}/skills"
    if diff -r "${old}" "${new}" >/dev/null; then
        fail "Skill ${skill} is the same now as at ${ref}"
    fi
    cp -R "${old}" "${dest}/old/${skill}"
    cp -R "${new}" "${dest}/new/${skill}"
done
rm -r "${dest}/tree"
echo "${dest}"
