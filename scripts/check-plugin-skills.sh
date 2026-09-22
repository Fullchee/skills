#!/usr/bin/env bash
# Keep .claude-plugin/marketplace.json and README.md in sync with the skills on
# disk (a skill = any directory containing a SKILL.md).
#
#   check-plugin-skills.sh          report drift and offer to fix it (default)
#   check-plugin-skills.sh --check  report only, non-zero exit, never prompts
#   check-plugin-skills.sh --fix    same as the default, but fails without a tty
#
# Runs as a lefthook pre-commit command. Without a tty (CI, a piped hook) it
# falls back to --check. Anything it rewrites inside a git hook gets staged, so
# the fix lands in the commit that triggered it.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

PLUGIN=".claude-plugin/marketplace.json"
README="README.md"
MARKET="$(jq -r '.name' "$PLUGIN")"

mode=ask
case "${1:-}" in
  --check) mode=check ;;
  --fix)   mode=fix ;;
  "")      ;;
  *) echo "usage: $(basename "$0") [--check|--fix]" >&2; exit 2 ;;
esac

if [ "$mode" != check ] && ! { : >/dev/tty; } 2>/dev/null; then
  [ "$mode" = fix ] && { echo "❌ --fix needs a terminal to prompt on" >&2; exit 2; }
  mode=check
fi

# ---------------------------------------------------------------- prompting --

say()  { printf '%s\n' "$*" > /dev/tty; }

confirm() { # $1=question  -> 0 on yes
  local reply
  printf '%s [y/N] ' "$1" > /dev/tty
  IFS= read -r reply < /dev/tty || reply=n
  [[ "$reply" =~ ^[Yy] ]]
}

ask_with_default() { # $1=label $2=default -> chosen value on stdout
  local reply
  printf '  %s\n' "$1" > /dev/tty
  if [ "${BASH_VERSINFO[0]}" -ge 4 ]; then
    printf '  > ' > /dev/tty
    IFS= read -r -e -i "$2" reply < /dev/tty || reply=""
  else                                  # bash 3.2 has no `read -e -i`
    printf '  [%s]\n  > ' "$2" > /dev/tty
    IFS= read -r reply < /dev/tty || reply=""
  fi
  printf '%s' "${reply:-$2}"
}

# ------------------------------------------------------------------ reading --

skill_field() { # $1=./skills/<group>/<name>  $2=frontmatter key
  awk -v key="$2" '
    NR == 1 && $0 == "---" { fm = 1; next }
    fm && $0 == "---"      { exit }
    fm && index($0, key ": ") == 1 {
      sub("^" key ": *", ""); gsub(/^"|"$/, ""); print; exit
    }
  ' "$1/SKILL.md"
}

first_sentence() { printf '%s' "$1" | sed -E 's/([.!?]) +[A-Z].*/\1/'; }

# Matches the existing entries: "Citylitics skills for Fullchee Zhang".
default_plugin_desc() { # group
  printf '%s%s skills for %s' \
    "$(printf '%s' "${1:0:1}" | tr '[:lower:]' '[:upper:]')" "${1:1}" \
    "$(jq -r '.owner.name' "$PLUGIN")"
}

group_of() { local p="${1#./skills/}"; printf '%s' "${p%%/*}"; }
name_of()  { printf '%s' "${1##*/}"; }

on_disk() {
  find skills -name SKILL.md -print0 \
    | xargs -0 -n1 dirname \
    | while IFS= read -r dir; do git check-ignore -q "$dir" || echo "./$dir"; done \
    | LC_ALL=C sort
}
declared()   { jq -r '.plugins[].skills[]' "$PLUGIN" | LC_ALL=C sort; }
documented() {
  grep -o '](\./skills/[^)]*/SKILL\.md)' "$README" \
    | sed 's|^](\.|.|; s|/SKILL\.md)$||' | LC_ALL=C sort -u || true
}

# ------------------------------------------------------- marketplace writes --

jq_write() { # $@ = jq args; edits $PLUGIN in place
  local tmp; tmp="$(mktemp)"
  jq "$@" "$PLUGIN" > "$tmp" && mv "$tmp" "$PLUGIN"
}

plugin_has_group() { jq -e --arg g "$1" 'any(.plugins[]; .name == $g)' "$PLUGIN" >/dev/null; }

plugin_add_group() { # group description
  jq_write --arg g "$1" --arg d "$2" \
    '.plugins += [{name: $g, source: "./", description: $d, skills: []}]'
}

plugin_add_skill() { # path
  jq_write --arg g "$(group_of "$1")" --arg p "$1" \
    '.plugins |= map(if .name == $g then .skills = ((.skills + [$p]) | unique) else . end)'
}

plugin_del_skill() { # path
  jq_write --arg p "$1" '.plugins |= map(.skills |= map(select(. != $p)))'
}

plugin_empty_groups() { jq -r '.plugins[] | select(.skills | length == 0) | .name' "$PLUGIN"; }
plugin_del_group()    { jq_write --arg g "$1" '.plugins |= map(select(.name != $g))'; }

# ------------------------------------------------------------ README writes --

readme_rows() { grep -E '^\| \[`' "$README" || true; }

readme_row_for() { # path -> the table row, or empty
  readme_rows | grep -F "](${1}/SKILL.md)" || true
}

readme_blurb_of() { # path -> the "What it does" cell of its existing row
  readme_row_for "$1" | sed -E 's/^.*\| *[^|]* *\| *(.*[^ ]) *\|$/\1/'
}

# Rewrite the table body from the rows on stdin, sorted by group then skill.
readme_put_rows() {
  local rowsfile tmp path group name
  rowsfile="$(mktemp)"; tmp="$(mktemp)"
  while IFS= read -r row; do
    [ -n "$row" ] || continue
    path="$(printf '%s' "$row" | sed -E 's|^.*\]\(\.(/skills/[^)]*)/SKILL\.md\).*$|\1|')"
    group="$(group_of ".$path")"; name="$(name_of "$path")"
    printf '%s\t%s\t%s\n' "$group" "$name" "$row"
  done | LC_ALL=C sort -t"$(printf '\t')" -k1,1 -k2,2 | cut -f3- > "$rowsfile"
  # awk -v cannot carry newlines, so the rows come in via a file.
  awk -v rowsfile="$rowsfile" '
    /^\| --- \| --- \| --- \|$/ {
      print
      while ((getline row < rowsfile) > 0) print row
      close(rowsfile)
      body = 1; next
    }
    body && /^\| / { next }
    body           { body = 0 }
    { print }
  ' "$README" > "$tmp" && mv "$tmp" "$README"
  rm -f "$rowsfile"
}

readme_add_row() { # path blurb
  local group name blurb
  group="$(group_of "$1")"; name="$(name_of "$1")"
  blurb="${2//|/\\|}"
  { readme_rows
    printf '| [`%s`](./skills/%s/%s/SKILL.md) | %s | %s |\n' "$name" "$group" "$name" "$group" "$blurb"
  } | readme_put_rows
}

readme_del_row() { # path
  readme_rows | grep -vF "](${1}/SKILL.md)" | readme_put_rows
}

readme_add_install() { # group
  local line="/plugin install $1@$MARKET" tmp
  grep -qF "$line" "$README" && return 0
  tmp="$(mktemp)"
  awk -v new="$line" '
    { line[NR] = $0; if ($0 ~ /^\/plugin install /) last = NR }
    END { for (i = 1; i <= NR; i++) { print line[i]; if (i == last) print new } }
  ' "$README" > "$tmp" && mv "$tmp" "$README"
}

readme_del_install() { # group
  local tmp; tmp="$(mktemp)"
  grep -vF "/plugin install $1@$MARKET" "$README" > "$tmp" && mv "$tmp" "$README"
}

# --------------------------------------------------------------- diff state --

disk="$(on_disk)"
missing_plugin="$(comm -23 <(echo "$disk") <(declared))"
missing_readme="$(comm -23 <(echo "$disk") <(documented))"
stale_plugin="$(comm -13 <(echo "$disk") <(declared))"
stale_readme="$(comm -13 <(echo "$disk") <(documented))"

adds="$(printf '%s\n%s\n' "$missing_plugin" "$missing_readme" | grep -v '^$' | LC_ALL=C sort -u || true)"
dels="$(printf '%s\n%s\n' "$stale_plugin" "$stale_readme"   | grep -v '^$' | LC_ALL=C sort -u || true)"

# A skill that moved groups shows up as one add and one delete of the same name.
renames=""
if [ -n "$adds" ] && [ -n "$dels" ]; then
  while IFS= read -r new; do
    [ -n "$new" ] || continue
    old="$(printf '%s\n' "$dels" | grep -x ".*/$(name_of "$new")" | head -n1 || true)"
    [ -n "$old" ] || continue
    renames+="$old	$new"$'\n'
    adds="$(printf '%s\n' "$adds" | grep -vxF "$new" || true)"
    dels="$(printf '%s\n' "$dels" | grep -vxF "$old" || true)"
  done <<< "$adds"
fi

if [ -z "$adds$dels$renames" ]; then
  echo "✅ marketplace.json and README.md skills in sync"
  exit 0
fi

# ------------------------------------------------------------------ report ---

report() {
  if [ -n "$renames" ]; then
    echo "↔️  Moved:"
    printf '%s' "$renames" | awk -F'\t' 'NF { print "   " $1 " → " $2 }'
  fi
  if [ -n "$adds" ]; then
    echo "➕ On disk but not listed:"
    printf '%s\n' "$adds" | sed 's/^/   /'
  fi
  if [ -n "$dels" ]; then
    echo "➖ Listed but no SKILL.md on disk:"
    printf '%s\n' "$dels" | sed 's/^/   /'
  fi
}

if [ "$mode" = check ]; then
  report
  echo
  echo "Run ./scripts/check-plugin-skills.sh to fix these interactively."
  exit 1
fi

report > /dev/tty
say ""

# ------------------------------------------------------------------- apply ---

changed=0
declined=0

while IFS=$'\t' read -r old new; do
  [ -n "${old:-}" ] || continue
  if confirm "Move $old → $new in marketplace.json and README.md?"; then
    blurb="$(readme_blurb_of "$old")"
    group="$(group_of "$new")"
    if ! plugin_has_group "$group"; then
      desc="$(ask_with_default "Description for the new \"$group\" plugin:" "$(default_plugin_desc "$group")")"
      plugin_add_group "$group" "$desc"
      readme_add_install "$group"
    fi
    plugin_del_skill "$old"; plugin_add_skill "$new"
    readme_del_row "$old"; readme_add_row "$new" "${blurb:-$(first_sentence "$(skill_field "$new" description)")}"
    changed=1
  else
    declined=1
  fi
done <<< "$renames"

while IFS= read -r path; do
  [ -n "$path" ] || continue
  group="$(group_of "$path")"
  say ""
  say "➕ $path"
  say "   $(skill_field "$path" description)"
  if ! confirm "   Add it to marketplace.json and README.md?"; then declined=1; continue; fi

  if ! plugin_has_group "$group"; then
    say "   \"$group\" is a new plugin group."
    desc="$(ask_with_default "Description for the \"$group\" plugin:" "$(default_plugin_desc "$group")")"
    plugin_add_group "$group" "$desc"
    readme_add_install "$group"
  fi

  printf '%s\n' "$missing_plugin" | grep -qxF "$path" && plugin_add_skill "$path"
  if printf '%s\n' "$missing_readme" | grep -qxF "$path"; then
    blurb="$(ask_with_default "README \"What it does\" cell:" "$(first_sentence "$(skill_field "$path" description)")")"
    readme_add_row "$path" "$blurb"
  fi
  changed=1
done <<< "$adds"

while IFS= read -r path; do
  [ -n "$path" ] || continue
  say ""
  say "➖ $path has no SKILL.md on disk."
  if ! confirm "   Remove it from marketplace.json and README.md?"; then declined=1; continue; fi
  plugin_del_skill "$path"
  readme_del_row "$path"
  changed=1
done <<< "$dels"

while IFS= read -r group; do
  [ -n "$group" ] || continue
  say ""
  if confirm "Plugin \"$group\" has no skills left. Drop the plugin entry too?"; then
    plugin_del_group "$group"
    readme_del_install "$group"
  else
    declined=1
  fi
done <<< "$(plugin_empty_groups)"

# ------------------------------------------------------------------- finish --

if [ "$changed" = 1 ] && { [ -n "${LEFTHOOK:-}" ] || [ -n "${GIT_INDEX_FILE:-}" ]; }; then
  git add "$PLUGIN" "$README"
  say "📝 Staged $PLUGIN and $README."
fi

if [ "$declined" = 1 ]; then
  echo "❌ Still out of sync — you declined one or more changes."
  exit 1
fi

echo "✅ marketplace.json and README.md skills in sync"
