#!/usr/bin/env bash
# Puts SECTION.md into the current branch's PR description as the `## Playwright demo` section,
# uploads every `./<file>` it references from MEDIA_DIR, and links each image to its permanent URL.
# Usage: pr-body.sh SECTION.md MEDIA_DIR [CACHE.json]
#
# - Replaces the text between <!-- pr-playwright:start/end --> when present, else appends; the
#   author's text outside the markers is never touched.
# - `gh pr edit --attach` rewrites `![alt](./f)` and `[text](./f)` references to the uploaded asset.
# - In private repos GitHub wraps an image in a `private-user-images…?jwt=` link that expires after
#   5 minutes; wrapping it ourselves as [![alt](url)](url) keeps a link that re-signs on every click.
# - CACHE.json maps each uploaded file's sha256 to its URL; a file whose bytes were uploaded before
#   (a scene a re-run didn't reshoot) gets its earlier URL instead of a new upload.
# Exits 3 when some references stayed local (an upload GitHub rejected) and prints them.
set -euo pipefail

section="$(realpath "${1:?usage: pr-body.sh SECTION.md MEDIA_DIR [CACHE.json]}")"
cache=""
if [[ -n "${3:-}" ]]; then
    [[ -f "$3" ]] || echo '{}' >"$3"
    cache="$(realpath "$3")"
fi
# Before the cd: MEDIA_DIR is usually a temp dir, outside the repo gh reads the PR and repo from.
number="$(gh pr view --json number -q .number)"
export GH_REPO="${GH_REPO:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"
cd "${2:?usage: pr-body.sh SECTION.md MEDIA_DIR [CACHE.json]}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Edits the body, falling back to REST when GraphQL fails ("Something went wrong"). Uploads call
# gh pr edit directly: gh saves the body even when one upload fails, and REST would undo its rewrites.
save_body() {
    gh pr edit "${number}" --body-file "$1" >/dev/null && return
    echo "gh pr edit failed; retrying over REST" >&2
    jq -n --rawfile body "$1" '{body: $body}' >"${work}/patch.json"
    gh api -X PATCH "repos/{owner}/{repo}/pulls/${number}" --input "${work}/patch.json" >/dev/null
}

local_refs() { grep -oE '\]\(\./[^)]+\)' "$1" | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u || true; }
# Every link target that is a local file or an uploaded asset, in order, one per line.
targets() { grep -oE '\]\((\./[^)]+|https://github\.com/user-attachments/assets/[^)[:space:]]+)\)' "$1" | sed -E 's/^\]\((.*)\)$/\1/' || true; }
sha256() { shasum -a 256 "$1" | cut -d' ' -f1; }

{
    echo "<!-- pr-playwright:start -->"
    echo "## Playwright demo"
    echo
    cat "${section}"
    echo "<!-- pr-playwright:end -->"
} >"${work}/section.md"
gh pr view "${number}" --json body -q .body >"${work}/old.md"
SECTION="${work}/section.md" perl -0pe '
    BEGIN { local $/; open my $f, "<", $ENV{SECTION} or die; $s = <$f>; $s =~ s/\s+\z// }
    s{<!-- pr-playwright:start -->.*?<!-- pr-playwright:end -->}{$s}s or $_ = ($_ =~ s/\s*\z//r) . "\n\n$s\n";
' "${work}/old.md" >"${work}/body.md"

if [[ -n "${cache}" ]]; then
    refs="$(local_refs "${work}/body.md")"
    while IFS= read -r f; do
        [[ -f "${f}" ]] || continue
        sum="$(sha256 "${f}")"
        url="$(jq -r --arg h "${sum}" '.[$h] // empty' "${cache}")"
        if [[ -n "${url}" ]]; then
            FROM="](./${f})" TO="](${url})" perl -0pi -e 's/\Q$ENV{FROM}\E/$ENV{TO}/g' "${work}/body.md"
        fi
    done <<<"${refs}"
fi
cp "${work}/body.md" "${work}/before-upload.md"

# Upload in batches of 50 files (gh's limit; 100 args as --attach pairs); each later batch edits
# the body the previous one rewrote.
attach=()
refs="$(local_refs "${work}/body.md")"
while IFS= read -r f; do
    [[ -n "${f}" ]] || continue
    if [[ -f "${f}" ]]; then attach+=(--attach "./${f}"); else echo "not in ${PWD}: ${f}" >&2; fi
done <<<"${refs}"
if ((${#attach[@]})); then
    gh pr edit "${number}" --body-file "${work}/body.md" "${attach[@]:0:100}" >/dev/null || echo "some uploads failed" >&2
else
    save_body "${work}/body.md" # every file was in the cache
fi
for ((i = 100; i < ${#attach[@]}; i += 100)); do
    gh pr view "${number}" --json body -q .body >"${work}/body.md"
    gh pr edit "${number}" --body-file "${work}/body.md" "${attach[@]:i:100}" >/dev/null || echo "some uploads failed" >&2
done

gh pr view "${number}" --json body -q .body >"${work}/uploaded.md"
# gh rewrites each ./ reference in place, so the Nth link target before and after the upload pair up.
if [[ -n "${cache}" ]]; then
    targets "${work}/before-upload.md" >"${work}/before.txt"
    targets "${work}/uploaded.md" >"${work}/after.txt"
    before_count="$(wc -l <"${work}/before.txt")"
    after_count="$(wc -l <"${work}/after.txt")"
    if [[ "${before_count}" == "${after_count}" ]]; then
        paste "${work}/before.txt" "${work}/after.txt" >"${work}/pairs.tsv"
        while IFS=$'\t' read -r from to; do
            [[ "${from}" == ./* && "${to}" == https://* && -f "${from}" ]] || continue
            sum="$(sha256 "${from}")"
            jq --arg h "${sum}" --arg u "${to}" '.[$h] = $u' "${cache}" >"${work}/cache.json"
            mv "${work}/cache.json" "${cache}"
        done <"${work}/pairs.tsv"
    else
        echo "warning: link count changed during upload; upload cache not updated" >&2
    fi
fi
perl -0pe 's{(?<!\[)!\[([^\]]*)\]\((https://github\.com/user-attachments/assets/[^)\s]+)\)}{[![$1]($2)]($2)}g' \
    "${work}/uploaded.md" >"${work}/linked.md"
cmp -s "${work}/uploaded.md" "${work}/linked.md" || save_body "${work}/linked.md"

expiring="$(gh api "repos/{owner}/{repo}/pulls/${number}" -H "Accept: application/vnd.github.html+json" \
    -q .body_html | grep -c 'href="https://private-user-images' || true)"
((expiring == 0)) || echo "warning: ${expiring} image link(s) still point at expiring private-user-images URLs" >&2

gh pr view "${number}" --json url -q .url
missing="$(local_refs "${work}/linked.md")"
if [[ -n "${missing}" ]]; then
    echo "not uploaded (still ./ references):" >&2
    # shellcheck disable=SC2001 # indents every line; ${var//} can't anchor to each line start
    sed 's/^/  /' <<<"${missing}" >&2
    exit 3
fi
