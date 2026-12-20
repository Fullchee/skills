#!/usr/bin/env python3
"""Keep .claude-plugin/marketplace.json and README.md in sync with the skills on disk.

A skill is any directory containing a SKILL.md.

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
from typing import Annotated, NamedTuple, NotRequired, TextIO, TypedDict, cast

import typer

app = typer.Typer(add_completion=False)

PLUGIN_PATH = Path(".claude-plugin/marketplace.json")
README_PATH = Path("README.md")
DEV_TTY = Path("/dev/tty")

# Lifecycle order for README rows; unknown groups sort last.
PHASE_ORDER = ["plan", "build", "verify", "review", "ship", "meta"]

SEPARATOR_LINE = "| --- | --- | --- |"
BLURB_CELL = 2  # README columns: skill link, group, "What it does"
ROW_LINK_RE = re.compile(r"\]\(\.(/skills/[^)]*)/SKILL\.md\)")
SENTENCE_RE = re.compile(r"([.!?]) +[A-Z].*", re.DOTALL)


class Plugin(TypedDict):
    name: str
    # Absent on plugins that ship no skills, such as hooks-only plugins.
    skills: NotRequired[list[str]]
    source: NotRequired[str]
    description: NotRequired[str]


class Owner(TypedDict):
    name: str
    url: NotRequired[str]


class Marketplace(TypedDict):
    name: str
    owner: Owner
    plugins: list[Plugin]


# --------------------------------------------------------------- tty I/O --


class Tty:
    """Talks to /dev/tty directly, like the bash script did.

    Prompts still work when stdout is being captured by lefthook.
    """

    def __init__(self) -> None:
        try:
            # Tty owns the handles; close() releases them.
            self._streams: tuple[TextIO, TextIO] | None = (DEV_TTY.open(), DEV_TTY.open("w"))
        except OSError:
            self._streams = None

    @property
    def available(self) -> bool:
        return self._streams is not None

    def _io(self) -> tuple[TextIO, TextIO]:
        if self._streams is None:
            raise RuntimeError("/dev/tty is not available")
        return self._streams

    def close(self) -> None:
        if self._streams:
            for stream in self._streams:
                stream.close()

    def say(self, msg: str = "") -> None:
        print(msg, file=self._io()[1])

    def _ask(self, prompt: str) -> str:
        tty_in, tty_out = self._io()
        tty_out.write(prompt)
        tty_out.flush()
        return tty_in.readline().strip()

    def confirm(self, question: str) -> bool:
        return self._ask(f"{question} [y/N] ")[:1].lower() == "y"

    def ask_with_default(self, label: str, default: str) -> str:
        return self._ask(f"  {label}\n  [{default}]\n  > ") or default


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
            return line.removeprefix(prefix).lstrip(" ").removeprefix('"').removesuffix('"')
    return ""


def first_sentence(text: str) -> str:
    return SENTENCE_RE.sub(r"\1", text)


def generate_blurb(path: str, readme_text: str) -> str:
    """Ask `claude -p` for a one-line README "What it does" cell in the style of the existing rows.

    Falls back to the description's first sentence if
    claude is missing, fails, or returns nothing usable.
    """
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


def declared(plugin_data: Marketplace) -> list[str]:
    skills = [s for p in plugin_data["plugins"] for s in p.get("skills", [])]
    return sorted(skills)


def documented(readme_text: str) -> list[str]:
    return sorted({f".{m}" for m in ROW_LINK_RE.findall(readme_text)})


# ------------------------------------------------------- marketplace writes --


def plugin_has_group(plugin_data: Marketplace, group: str) -> bool:
    return any(p["name"] == group for p in plugin_data["plugins"])


def plugin_add_group(plugin_data: Marketplace, group: str, desc: str) -> None:
    plugin_data["plugins"].append({"name": group, "source": "./", "description": desc, "skills": []})


def plugin_add_skill(plugin_data: Marketplace, path: str) -> None:
    group = group_of(path)
    for p in plugin_data["plugins"]:
        if p["name"] == group and "skills" in p:
            if path not in p["skills"]:
                p["skills"].append(path)
                p["skills"].sort()
            break


def plugin_del_skill(plugin_data: Marketplace, path: str) -> None:
    for p in plugin_data["plugins"]:
        if "skills" in p:
            p["skills"] = [s for s in p["skills"] if s != path]


def plugin_empty_groups(plugin_data: Marketplace) -> list[str]:
    return [p["name"] for p in plugin_data["plugins"] if "skills" in p and not p["skills"]]


def plugin_del_group(plugin_data: Marketplace, group: str) -> None:
    plugin_data["plugins"] = [p for p in plugin_data["plugins"] if p["name"] != group]


def write_plugin(plugin_data: Marketplace) -> None:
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
    return cells[BLURB_CELL].replace("\\|", "|") if len(cells) > BLURB_CELL else ""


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
    rows = [*readme_rows(readme_text), new_row]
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
    for i, line_text in enumerate(lines):
        if line_text.startswith("/plugin install "):
            last_idx = i
    if last_idx is None:
        return readme_text
    lines.insert(last_idx + 1, line + "\n")
    return "".join(lines)


def readme_del_install(readme_text: str, group: str, market: str) -> str:
    target = f"/plugin install {group}@{market}"
    return "".join(line for line in readme_text.splitlines(keepends=True) if target not in line)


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


class _Drift(NamedTuple):
    adds: list[str]
    dels: list[str]
    renames: list[tuple[str, str]]
    missing_plugin: list[str]
    missing_readme: list[str]


def _find_drift(plugin_data: Marketplace, readme_text: str) -> _Drift:
    disk = set(on_disk())
    plugin, readme = set(declared(plugin_data)), set(documented(readme_text))
    adds, dels, renames = detect_renames(sorted((disk - plugin) | (disk - readme)), sorted((plugin | readme) - disk))
    return _Drift(adds, dels, renames, sorted(disk - plugin), sorted(disk - readme))


def _prompt_tty(*, check: bool, fix: bool) -> Tty | None:
    """Return the terminal to prompt on, or None to only report."""
    if check and fix:
        typer.echo("usage: check_plugin_skills.py [--check|--fix]", err=True)
        raise typer.Exit(2)
    if check:
        return None
    tty = Tty()
    if tty.available:
        return tty
    if fix:
        typer.echo("❌ --fix needs a terminal to prompt on", err=True)
        raise typer.Exit(2)
    tty.close()
    return None


class _Sync:
    """Applies the fixes the user confirms; `declined` records any they turn down."""

    def __init__(self, tty: Tty, plugin_data: Marketplace, readme_text: str) -> None:
        self.tty = tty
        self.plugin_data = plugin_data
        self.readme_text = readme_text
        self.market: str = plugin_data["name"]
        self.owner_name: str = plugin_data["owner"]["name"]
        self.changed = False
        self.declined = False

    def _ensure_group(self, group: str, label: str, *, announce: bool = False) -> None:
        if plugin_has_group(self.plugin_data, group):
            return
        if announce:
            self.tty.say(f'   "{group}" is a new plugin group.')
        desc = self.tty.ask_with_default(label, default_plugin_desc(group, self.owner_name))
        plugin_add_group(self.plugin_data, group, desc)
        self.readme_text = readme_add_install(self.readme_text, group, self.market)

    def move_renamed(self, renames: list[tuple[str, str]]) -> None:
        for old, new in renames:
            if not self.tty.confirm(f"Move {old} → {new} in marketplace.json and README.md?"):
                self.declined = True
                continue
            blurb = readme_blurb_of(self.readme_text, old)
            group = group_of(new)
            self._ensure_group(group, f'Description for the new "{group}" plugin:')
            plugin_del_skill(self.plugin_data, old)
            plugin_add_skill(self.plugin_data, new)
            self.readme_text = readme_del_row(self.readme_text, old)
            if not readme_row_for(self.readme_text, new):
                final_blurb = blurb or first_sentence(skill_field(new, "description"))
                self.readme_text = readme_add_row(self.readme_text, new, final_blurb)
            self.changed = True

    def add_missing(self, drift: _Drift) -> None:
        for path in drift.adds:
            group = group_of(path)
            self.tty.say("")
            self.tty.say(f"➕ {path}")
            self.tty.say(f"   {skill_field(path, 'description')}")
            if not self.tty.confirm("   Add it to marketplace.json and README.md?"):
                self.declined = True
                continue
            self._ensure_group(group, f'Description for the "{group}" plugin:', announce=True)
            if path in drift.missing_plugin:
                plugin_add_skill(self.plugin_data, path)
            if path in drift.missing_readme:
                self.tty.say('   Generating README "What it does" cell with claude…')
                blurb = generate_blurb(path, self.readme_text)
                self.tty.say(f"   {blurb}")
                self.readme_text = readme_add_row(self.readme_text, path, blurb)
            self.changed = True

    def remove_stale(self, dels: list[str]) -> None:
        for path in dels:
            self.tty.say("")
            self.tty.say(f"➖ {path} has no SKILL.md on disk.")
            if not self.tty.confirm("   Remove it from marketplace.json and README.md?"):
                self.declined = True
                continue
            plugin_del_skill(self.plugin_data, path)
            self.readme_text = readme_del_row(self.readme_text, path)
            self.changed = True

    def drop_empty_groups(self) -> None:
        for group in plugin_empty_groups(self.plugin_data):
            self.tty.say("")
            if not self.tty.confirm(f'Plugin "{group}" has no skills left. Drop the plugin entry too?'):
                self.declined = True
                continue
            plugin_del_group(self.plugin_data, group)
            self.changed = True
            self.readme_text = readme_del_install(self.readme_text, group, self.market)

    def write_and_stage(self) -> None:
        if not self.changed:
            return
        write_plugin(self.plugin_data)
        README_PATH.write_text(self.readme_text)
        if os.environ.get("LEFTHOOK", "") or os.environ.get("GIT_INDEX_FILE", ""):
            subprocess.run(["git", "add", str(PLUGIN_PATH), str(README_PATH)], check=True)
            self.tty.say(f"\U0001f4dd Staged {PLUGIN_PATH} and {README_PATH}.")


@app.command()
def main(
    *,
    check: Annotated[bool, typer.Option("--check", help="report only, never prompts")] = False,
    fix: Annotated[bool, typer.Option("--fix", help="same as default, but fails without a tty")] = False,
) -> None:
    tty = _prompt_tty(check=check, fix=fix)

    repo_root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
    ).stdout.strip()
    os.chdir(repo_root)

    plugin_data = cast("Marketplace", json.loads(PLUGIN_PATH.read_text()))
    readme_text = README_PATH.read_text()
    drift = _find_drift(plugin_data, readme_text)

    if not drift.adds and not drift.dels and not drift.renames:
        typer.echo("✅ marketplace.json and README.md skills in sync")
        raise typer.Exit(0)

    report = report_lines(drift.renames, drift.adds, drift.dels)
    if tty is None:
        for line in report:
            typer.echo(line)
        typer.echo()
        typer.echo("Run ./scripts/check_plugin_skills.py to fix these interactively.")
        raise typer.Exit(1)

    for line in report:
        tty.say(line)
    tty.say("")

    sync = _Sync(tty, plugin_data, readme_text)
    sync.move_renamed(drift.renames)
    sync.add_missing(drift)
    sync.remove_stale(drift.dels)
    sync.drop_empty_groups()
    sync.write_and_stage()
    tty.close()

    if sync.declined:
        typer.echo("❌ Still out of sync — you declined one or more changes.")
        raise typer.Exit(1)

    typer.echo("✅ marketplace.json and README.md skills in sync")


if __name__ == "__main__":
    app()
