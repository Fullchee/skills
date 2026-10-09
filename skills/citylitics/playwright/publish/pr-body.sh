#!/usr/bin/env bash
# Puts SECTION.md into the current branch's PR description as the `## Playwright demo` section,
# uploads every `./<file>` it references from MEDIA_DIR, and links each image to its permanent URL.
# Usage: pr-body.sh SECTION.md MEDIA_DIR
#
# - Replaces the text between <!-- pr-playwright:start/end --> when present, else appends; the
#   author's text outside the markers is never touched.
# - `gh pr edit --attach` rewrites `![alt](./f)` and `[text](./f)` references to the uploaded asset.
# - In private repos GitHub wraps an image in a `private-user-images…?jwt=` link that expires after
#   5 minutes; wrapping it ourselves as [![alt](url)](url) keeps a link that re-signs on every click.
# Exits 3 when some references stayed local (an upload GitHub rejected, e.g. a zip) and prints them.
set -euo pipefail

section="$(cd "$(dirname "${1:?usage: pr-body.sh SECTION.md MEDIA_DIR}")" && pwd)/$(basename "$1")"
cd "${2:?usage: pr-body.sh SECTION.md MEDIA_DIR}"
number="$(gh pr view --json number -q .number)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Edits the body, falling back to REST when GraphQL fails ("Something went wrong"). Not with
# attachments: gh saves the body even when one upload fails, and REST would undo its rewrites.
save_body() {
    gh pr edit "$number" --body-file "$1" "${@:2}" >/dev/null && return
    (($# == 1)) || return 1
    echo "gh pr edit failed; retrying over REST" >&2
    jq -n --rawfile body "$1" '{body: $body}' >"$work/patch.json"
    gh api -X PATCH "repos/{owner}/{repo}/pulls/$number" --input "$work/patch.json" >/dev/null
}

local_refs() { grep -oE '\]\(\./[^)]+\)' "$1" | sed -E 's/^\]\(\.\/(.*)\)$/\1/' | sort -u || true; }

{
    echo "<!-- pr-playwright:start -->"
    echo "## Playwright demo"
    echo
    cat "$section"
    echo "<!-- pr-playwright:end -->"
} >"$work/section.md"
gh pr view "$number" --json body -q .body >"$work/old.md"
SECTION="$work/section.md" perl -0pe '
    BEGIN { local $/; open my $f, "<", $ENV{SECTION} or die; $s = <$f>; $s =~ s/\s+\z// }
    s{<!-- pr-playwright:start -->.*?<!-- pr-playwright:end -->}{$s}s or $_ = ($_ =~ s/\s*\z//r) . "\n\n$s\n";
' "$work/old.md" >"$work/body.md"

# Upload in batches of 50 files (gh's limit; 100 args as --attach pairs); each later batch edits
# the body the previous one rewrote.
attach=()
while IFS= read -r f; do
    if [[ -f "$f" ]]; then attach+=(--attach "./$f"); else echo "not in $(pwd): $f" >&2; fi
done < <(local_refs "$work/body.md")
save_body "$work/body.md" "${attach[@]:0:100}" || echo "some uploads failed" >&2
for ((i = 100; i < ${#attach[@]}; i += 100)); do
    gh pr view "$number" --json body -q .body >"$work/body.md"
    save_body "$work/body.md" "${attach[@]:i:100}" || echo "some uploads failed" >&2
done

gh pr view "$number" --json body -q .body >"$work/uploaded.md"
perl -0pe 's{(?<!\[)!\[([^\]]*)\]\((https://github\.com/user-attachments/assets/[^)\s]+)\)}{[![$1]($2)]($2)}g' \
    "$work/uploaded.md" >"$work/linked.md"
cmp -s "$work/uploaded.md" "$work/linked.md" || save_body "$work/linked.md"

expiring="$(gh api "repos/{owner}/{repo}/pulls/$number" -H "Accept: application/vnd.github.html+json" \
    -q .body_html | grep -c 'href="https://private-user-images' || true)"
((expiring == 0)) || echo "warning: $expiring image link(s) still point at expiring private-user-images URLs" >&2

gh pr view "$number" --json url -q .url
missing="$(local_refs "$work/linked.md")"
if [[ -n "$missing" ]]; then
    echo "not uploaded (still ./ references):" >&2
    sed 's/^/  /' <<<"$missing" >&2
    exit 3
fi
