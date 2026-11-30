#!/usr/bin/env python3
"""Keep .claude-plugin/marketplace.json and README.md in sync with the skills
on disk (a skill = any directory containing a SKILL.md).

  uv run scripts/check_plugin_skills.py          report drift and offer to fix it (default)
  uv run scripts/check_plugin_skills.py --check  report only, non-zero exit, never prompts
  uv run scripts/check_plugin_skills.py --fix    same as the default, but fails without a tty

Runs as a lefthook pre-commit command. Without a tty (CI, a piped hook) it
falls back to --check. Anything it rewrites inside a git hook gets staged, so
the fix lands in the commit that triggered it.
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import typer

app = typer.Typer(add_completion=False)

PLUGIN_PATH = Path(".claude-plugin/marketplace.json")
README_PATH = Path("README.md")

# Lifecycle order for README rows; unknown groups sort last.
PHASE_ORDER = ["plan", "build", "verify", "review", "ship", "meta"]

SEPARATOR_LINE = "| --- | --- | --- |"
ROW_LINK_RE = re.compile(r"\]\(\.(/skills/[^)]*)/SKILL\.md\)")
SENTENCE_RE = re.compile(r"([.!?]) +[A-Z].*", re.DOTALL)


# --------------------------------------------------------------- tty I/O --


class Tty:
    """Talks to /dev/tty directly, like the bash script did, so prompts
    still work when stdout is being captured by lefthook."""

    def __init__(self) -> None:
        try:
            self._in = open("/dev/tty")  # noqa: SIM115 -- Tty owns the handle; close() releases it
            self._out = open("/dev/tty", "w")  # noqa: SIM115 -- Tty owns the handle; close() releases it
        except OSError:
            self._in = None
            self._out = None

    @property
    def available(self) -> bool:
        return self._out is not None

    def close(self) -> None:
        if self._in:
            self._in.close()
        if self._out:
            self._out.close()

    def say(self, msg: str = "") -> None:
        assert self._out
        print(msg, file=self._out)

    def confirm(self, question: str) -> bool:
        assert self._out and self._in
        self._out.write(f"{question} [y/N] ")
        self._out.flush()
        reply = self._in.readline().strip()
        return reply[:1].lower() == "y"

    def ask_with_default(self, label: str, default: str) -> str:
        assert self._out and self._in
        self._out.write(f"  {label}\n  [{default}]\n  > ")
        self._out.flush()
        reply = self._in.readline().strip()
        return reply or default


# ------------------------------------------------------------------ reading --


def skill_field(skill_path: str, key: str) -> str:
    skill_md = Path(skill_path) / "SKILL.md"
    try:
        lines = skill_md.read_text().splitlines()
    except FileNotFoundError:
        return ""
    if not lines or lines[0] != "---":
        return ""
    prefix = f"{key}: "
    for line in lines[1:]:
        if line == "---":
            break
        if line.startswith(prefix):
            value = line[len(prefix) :].lstrip(" ")
            value = value.removeprefix('"')
            value = value.removesuffix('"')
            return value
    return ""


def first_sentence(text: str) -> str:
    return SENTENCE_RE.sub(r"\1", text)


def generate_blurb(path: str, readme_text: str) -> str:
    """Ask `claude -p` for a one-line README "What it does" cell in the style
    of the existing rows. Falls back to the description's first sentence if
    claude is missing, fails, or returns nothing usable."""
    fallback = first_sentence(skill_field(path, "description"))
    try:
        skill_md = (Path(path) / "SKILL.md").read_text()
    except FileNotFoundError:
        return fallback
    examples = "\n".join(readme_rows(readme_text))
    prompt = (
        'Write the "What it does" cell for a README table row describing the '
        "skill below. One sentence, under ~25 words, plain text (backticks ok), "
        "no pipes, no newlines, ending in a period. Match the tone of the "
        "existing rows. Output only the cell text.\n\n"
        f"Existing rows:\n{examples}\n\n"
        f"SKILL.md for {path}:\n{skill_md}"
    )
    try:
        result = subprocess.run(
            ["claude", "-p", "--model", "haiku"],
            check=False,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except OSError, subprocess.TimeoutExpired:
        return fallback
    blurb = " ".join(result.stdout.split()).replace("|", "/")
    if result.returncode != 0 or not blurb:
        return fallback
    return blurb


def default_plugin_desc(group: str, owner_name: str) -> str:
    return f"{group[:1].upper()}{group[1:]} skills for {owner_name}"


def group_of(path: str) -> str:
    return path.removeprefix("./skills/").split("/")[0]


def name_of(path: str) -> str:
    return path.rstrip("/").split("/")[-1]


def git_check_ignore(path: Path) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "-q", str(path)],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


def on_disk() -> list[str]:
    dirs = (p.parent for p in Path("skills").rglob("SKILL.md"))
    return sorted(f"./{d.as_posix()}" for d in dirs if not git_check_ignore(d))


def declared(plugin_data: dict[str, Any]) -> list[str]:
    skills = [s for p in plugin_data["plugins"] for s in p["skills"]]
    return sorted(skills)


def documented(readme_text: str) -> list[str]:
    return sorted({f".{m}" for m in ROW_LINK_RE.findall(readme_text)})


# ------------------------------------------------------- marketplace writes --


def plugin_has_group(plugin_data: dict[str, Any], group: str) -> bool:
    return any(p["name"] == group for p in plugin_data["plugins"])


def plugin_add_group(plugin_data: dict[str, Any], group: str, desc: str) -> None:
    plugin_data["plugins"].append({"name": group, "source": "./", "description": desc, "skills": []})


def plugin_add_skill(plugin_data: dict[str, Any], path: str) -> None:
    group = group_of(path)
    for p in plugin_data["plugins"]:
        if p["name"] == group:
            if path not in p["skills"]:
                p["skills"].append(path)
                p["skills"].sort()
            break


def plugin_del_skill(plugin_data: dict[str, Any], path: str) -> None:
    for p in plugin_data["plugins"]:
        p["skills"] = [s for s in p["skills"] if s != path]


def plugin_empty_groups(plugin_data: dict[str, Any]) -> list[str]:
    return [p["name"] for p in plugin_data["plugins"] if not p["skills"]]


def plugin_del_group(plugin_data: dict[str, Any], group: str) -> None:
    plugin_data["plugins"] = [p for p in plugin_data["plugins"] if p["name"] != group]


def write_plugin(plugin_data: dict[str, Any]) -> None:
    PLUGIN_PATH.write_text(json.dumps(plugin_data, indent=2, ensure_ascii=False) + "\n")


# ------------------------------------------------------------ README writes --


def readme_rows(readme_text: str) -> list[str]:
    return [line for line in readme_text.splitlines() if line.startswith("| [`")]


def readme_row_for(readme_text: str, path: str) -> str:
    needle = f"]({path}/SKILL.md)"
    for row in readme_rows(readme_text):
        if needle in row:
            return row
    return ""


def readme_blurb_of(readme_text: str, path: str) -> str:
    row = readme_row_for(readme_text, path)
    if not row:
        return ""
    cells = [c.strip() for c in row.strip().strip("|").split(" | ")]
    # Unescape: readme_add_row escapes pipes again when the blurb is reused.
    return cells[2].replace("\\|", "|") if len(cells) >= 3 else ""


def row_sort_key(row: str) -> tuple[str, str]:
    m = ROW_LINK_RE.search(row)
    path = f".{m.group(1)}" if m else ""
    group = group_of(path)
    rank = PHASE_ORDER.index(group) if group in PHASE_ORDER else len(PHASE_ORDER)
    return f"{rank:02d}{group}", name_of(path)


def readme_put_rows(readme_text: str, rows: list[str]) -> str:
    rows_sorted = sorted(rows, key=row_sort_key)
    lines = readme_text.splitlines(keepends=True)
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        out.append(line)
        if line.rstrip("\n") == SEPARATOR_LINE:
            i += 1
            while i < n and lines[i].startswith("| "):
                i += 1
            out.extend(f"{row}\n" for row in rows_sorted)
            continue
        i += 1
    return "".join(out)


def readme_add_row(readme_text: str, path: str, blurb: str) -> str:
    group, name = group_of(path), name_of(path)
    escaped_blurb = blurb.replace("|", "\\|")
    new_row = f"| [`{name}`](./skills/{group}/{name}/SKILL.md) | {group} | {escaped_blurb} |"
    rows = readme_rows(readme_text) + [new_row]
    return readme_put_rows(readme_text, rows)


def readme_del_row(readme_text: str, path: str) -> str:
    needle = f"]({path}/SKILL.md)"
    rows = [r for r in readme_rows(readme_text) if needle not in r]
    return readme_put_rows(readme_text, rows)


def readme_add_install(readme_text: str, group: str, market: str) -> str:
    line = f"/plugin install {group}@{market}"
    if line in readme_text.splitlines():
        return readme_text
    lines = readme_text.splitlines(keepends=True)
    last_idx = None
    for i, l in enumerate(lines):
        if l.startswith("/plugin install "):
            last_idx = i
    if last_idx is None:
        return readme_text
    lines.insert(last_idx + 1, line + "\n")
    return "".join(lines)


def readme_del_install(readme_text: str, group: str, market: str) -> str:
    target = f"/plugin install {group}@{market}"
    return "".join(l for l in readme_text.splitlines(keepends=True) if target not in l)


# --------------------------------------------------------------- diff state --


def detect_renames(adds: list[str], dels: list[str]) -> tuple[list[str], list[str], list[tuple[str, str]]]:
    adds, dels = list(adds), list(dels)
    renames: list[tuple[str, str]] = []
    if adds and dels:
        for new in list(adds):
            candidates = [d for d in dels if name_of(d) == name_of(new)]
            if not candidates:
                continue
            old = candidates[0]
            renames.append((old, new))
            adds.remove(new)
            dels.remove(old)
    return adds, dels, renames


def report_lines(renames: list[tuple[str, str]], adds: list[str], dels: list[str]) -> list[str]:
    lines: list[str] = []
    if renames:
        lines.append("↔️  Moved:")
        lines.extend(f"   {old} → {new}" for old, new in renames)
    if adds:
        lines.append("➕ On disk but not listed:")
        lines.extend(f"   {a}" for a in adds)
    if dels:
        lines.append("➖ Listed but no SKILL.md on disk:")
        lines.extend(f"   {d}" for d in dels)
    return lines


# ---------------------------------------------------------------------- cli --


@app.command()
def main(
    check: bool = typer.Option(False, "--check", help="report only, never prompts"),
    fix: bool = typer.Option(False, "--fix", help="same as default, but fails without a tty"),
) -> None:
    if check and fix:
        typer.echo("usage: check_plugin_skills.py [--check|--fix]", err=True)
        raise typer.Exit(2)
    mode = "check" if check else ("fix" if fix else "ask")

    tty = None
    if mode != "check":
        tty = Tty()
        if not tty.available:
            if mode == "fix":
                typer.echo("❌ --fix needs a terminal to prompt on", err=True)
                raise typer.Exit(2)
            mode = "check"
            tty.close()
            tty = None

    repo_root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
    ).stdout.strip()
    os.chdir(repo_root)

    plugin_data = json.loads(PLUGIN_PATH.read_text())
    readme_text = README_PATH.read_text()
    market = plugin_data["name"]
    owner_name = plugin_data["owner"]["name"]

    disk = on_disk()
    missing_plugin = sorted(set(disk) - set(declared(plugin_data)))
    missing_readme = sorted(set(disk) - set(documented(readme_text)))
    stale_plugin = sorted(set(declared(plugin_data)) - set(disk))
    stale_readme = sorted(set(documented(readme_text)) - set(disk))

    adds = sorted(set(missing_plugin) | set(missing_readme))
    dels = sorted(set(stale_plugin) | set(stale_readme))
    adds, dels, renames = detect_renames(adds, dels)

    if not adds and not dels and not renames:
        typer.echo("✅ marketplace.json and README.md skills in sync")
        raise typer.Exit(0)

    if mode == "check":
        for line in report_lines(renames, adds, dels):
            typer.echo(line)
        typer.echo()
        typer.echo("Run ./scripts/check_plugin_skills.py to fix these interactively.")
        raise typer.Exit(1)

    assert tty is not None
    for line in report_lines(renames, adds, dels):
        tty.say(line)
    tty.say("")

    changed = False
    declined = False

    for old, new in renames:
        if tty.confirm(f"Move {old} → {new} in marketplace.json and README.md?"):
            blurb = readme_blurb_of(readme_text, old)
            group = group_of(new)
            if not plugin_has_group(plugin_data, group):
                desc = tty.ask_with_default(
                    f'Description for the new "{group}" plugin:',
                    default_plugin_desc(group, owner_name),
                )
                plugin_add_group(plugin_data, group, desc)
                readme_text = readme_add_install(readme_text, group, market)
            plugin_del_skill(plugin_data, old)
            plugin_add_skill(plugin_data, new)
            readme_text = readme_del_row(readme_text, old)
            if not readme_row_for(readme_text, new):
                final_blurb = blurb or first_sentence(skill_field(new, "description"))
                readme_text = readme_add_row(readme_text, new, final_blurb)
            changed = True
        else:
            declined = True

    for path in adds:
        group = group_of(path)
        tty.say("")
        tty.say(f"➕ {path}")
        tty.say(f"   {skill_field(path, 'description')}")
        if not tty.confirm("   Add it to marketplace.json and README.md?"):
            declined = True
            continue

        if not plugin_has_group(plugin_data, group):
            tty.say(f'   "{group}" is a new plugin group.')
            desc = tty.ask_with_default(
                f'Description for the "{group}" plugin:',
                default_plugin_desc(group, owner_name),
            )
            plugin_add_group(plugin_data, group, desc)
            readme_text = readme_add_install(readme_text, group, market)

        if path in missing_plugin:
            plugin_add_skill(plugin_data, path)
        if path in missing_readme:
            tty.say('   Generating README "What it does" cell with claude…')
            blurb = generate_blurb(path, readme_text)
            tty.say(f"   {blurb}")
            readme_text = readme_add_row(readme_text, path, blurb)
        changed = True

    for path in dels:
        tty.say("")
        tty.say(f"➖ {path} has no SKILL.md on disk.")
        if not tty.confirm("   Remove it from marketplace.json and README.md?"):
            declined = True
            continue
        plugin_del_skill(plugin_data, path)
        readme_text = readme_del_row(readme_text, path)
        changed = True

    for group in plugin_empty_groups(plugin_data):
        tty.say("")
        if tty.confirm(f'Plugin "{group}" has no skills left. Drop the plugin entry too?'):
            plugin_del_group(plugin_data, group)
            readme_text = readme_del_install(readme_text, group, market)
        else:
            declined = True

    if changed:
        write_plugin(plugin_data)
        README_PATH.write_text(readme_text)
        if os.environ.get("LEFTHOOK", "") or os.environ.get("GIT_INDEX_FILE", ""):
            subprocess.run(["git", "add", str(PLUGIN_PATH), str(README_PATH)], check=True)
            tty.say(f"\U0001f4dd Staged {PLUGIN_PATH} and {README_PATH}.")

    tty.close()

    if declined:
        typer.echo("❌ Still out of sync — you declined one or more changes.")
        raise typer.Exit(1)

    typer.echo("✅ marketplace.json and README.md skills in sync")


if __name__ == "__main__":
    app()
