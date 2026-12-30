#!/usr/bin/env python3
"""Publish the questionnaires in the current repo's docs/questionnaires/ and bring the answers back.

Usage:
  questionnaire.py lint <slug>      # prints every problem in docs/questionnaires/<slug>.md
  questionnaire.py publish <slug>   # prints URL=<the recipient's secret link>; the link never changes
  questionnaire.py collect <slug>   # writes the answers into the Markdown and prints what is new
  questionnaire.py list             # every questionnaire in every repo, with its link and state
  questionnaire.py check [--notify] # answers nobody collected yet, in every repo
  questionnaire.py schedule         # runs `check --notify` on this Mac every day at 9:00
  questionnaire.py delete <slug>    # turns the link off and deletes the answers on the site

It needs a Cloudflare login (`bunx wrangler login`). A failure prints its reason to stderr and exits 1.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import plistlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Union, cast

SKILL = Path(__file__).resolve().parent.parent
WRANGLER_CONFIG = SKILL / "site/wrangler.jsonc"
LOCK = SKILL / "site/bun.lock"
PACKAGE = SKILL / "site/package.json"
SITE_URL = "https://questionnaires.fullchee.workers.dev"
FOLDER = Path("docs/questionnaires")
INSTALLED = Path.home() / ".local/share/questionnaire"
CACHE = Path.home() / ".cache/questionnaire"
JOB = "com.fullchee.questionnaire-check"

ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
RESERVED_ID = "review"
TYPES = ("one", "many", "number", "text")
PICK_TYPES = ("one", "many")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
IMAGE_SIZES = ("wide", "phone")
MAX_OPTIONS = 4
PRESETS = {
    "not-sure": ("Not sure", "We keep the question open and ask again later."),
    "discuss": ("Let's discuss", "We talk it through on a call."),
    "not-mine": ("Not mine", "Name who owns it in the note, and we'll ask them."),
}

QUESTION = re.compile(r"### (.+?)\s*(?:\{#([^}]*)\})?")
OPTION = re.compile(r"- (.+?) — (.*?)\s*\((?:source: (.+)|(guess))\)")
FIELD = re.compile(r"(Why|Image|Type|Note): (.*)")
ANSWER = re.compile(r"Answer( note)?: ")
GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<repo>[^/]+/[^/]+?)(?:\.git)?/?$")

Value = Union[str, float, list[str], None]


class QuestionnaireError(Exception):
    pass


@dataclass
class Option:
    label: str
    impact: str
    source: str | None


@dataclass
class Image:
    src: str
    size: str
    caption: str


@dataclass
class Question:
    id: str
    title: str
    type: str = "one"
    why: str = ""
    note: str = ""
    image: Image | None = None
    options: list[Option] = field(default_factory=list)


@dataclass
class Section:
    title: str
    questions: list[Question] = field(default_factory=list)


@dataclass
class Questionnaire:
    title: str = ""
    to: str = ""
    # The page reads this as `from`, a Python keyword.
    from_: str = ""
    lede: str = ""
    howto: list[str] = field(default_factory=list)
    terms: dict[str, str] = field(default_factory=dict)
    presets: list[Option] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)

    @property
    def questions(self) -> list[Question]:
        return [question for section in self.sections for question in section.questions]

    def to_json(self) -> str:
        data = asdict(self)
        data["from"] = data.pop("from_")
        return json.dumps(data, ensure_ascii=False)


@dataclass(frozen=True)
class Answer:
    value: Value
    note: str
    at: str

    def lines(self) -> list[str]:
        shown = ", ".join(self.value) if isinstance(self.value, list) else self.value
        lines = [] if shown in {None, ""} else [f"Answer: {on_one_line(str(shown))} ({self.at[:10]})"]
        if self.note:
            lines.append(f"Answer note: {on_one_line(self.note)} ({self.at[:10]})")
        return lines


@dataclass(frozen=True)
class Published:
    """A questionnaire's row in the site's database."""

    token: str
    repo: str
    slug: str
    recipient: str
    done_at: str | None
    collected_at: str
    new_answers: int

    @property
    def url(self) -> str:
        return f"{SITE_URL}/q/{self.token}"

    @property
    def is_newly_done(self) -> bool:
        return self.done_at is not None and self.done_at > self.collected_at

    @property
    def news(self) -> str:
        """What the recipient did since the last collect, or "" when nothing is new."""
        parts = []
        if self.new_answers:
            parts.append(f"{self.new_answers} new answer{'' if self.new_answers == 1 else 's'}")
        if self.is_newly_done:
            parts.append("marked done")
        return f"{self.repo} {self.slug}: {self.recipient}, {', '.join(parts)}" if parts else ""


def on_one_line(text: str) -> str:
    """Keep a recipient's text on its own Markdown line, and out of the terminal's and HTML's control.

    A new line could pass for a question, an escape code can rewrite the terminal, and `<!--` hides what follows.
    Half of a surrogate pair cannot be written as UTF-8: the write fails after it has emptied the file.
    """
    line = " / ".join(line.strip() for line in text.splitlines() if line.strip())
    printable = "".join(char for char in line.replace("\t", " ") if unicodedata.category(char) not in {"Cc", "Cs"})
    return printable.replace("<!--", "&lt;!--")


class Reader:
    """Reads the Markdown and collects every problem instead of stopping at the first."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.problems: list[tuple[int, str]] = []
        self.result = Questionnaire()

    def read(self) -> Questionnaire:
        start = self.read_front_matter()
        for number, line in enumerate(self.lines[start:], start + 1):
            if line.strip():
                self.read_line(number, line.rstrip())
        self.check_questions()
        return self.result

    def problem(self, line: int, message: str) -> None:
        self.problems.append((line, message))

    def read_front_matter(self) -> int:
        """Store the front matter and return the index of the first line after it."""
        if "---" not in self.lines[1:] or self.lines[0] != "---":
            self.problem(1, "the file must start with front matter between two --- lines")
            return 0
        end = self.lines.index("---", 1)
        values: dict[str, str] = {}
        for number, line in enumerate(self.lines[1:end], 2):
            key, colon, value = (part.strip() for part in line.partition(":"))
            if line.startswith(" ") and colon:
                self.result.terms[key] = value
            elif key in {"title", "to", "from", "presets", "terms"} and colon:
                values[key] = value
            elif line.strip():
                self.problem(number, f"unknown front matter line: {line}")
        for key in ("title", "to", "from"):
            if not values.get(key):
                self.problem(1, f"front matter needs `{key}:`")
        self.result.title = values.get("title", "")
        self.result.to = values.get("to", "")
        self.result.from_ = values.get("from", "")
        for name in filter(None, re.split(r"[\[\],\s]+", values.get("presets", ""))):
            if name in PRESETS:
                self.result.presets.append(Option(*PRESETS[name], source="decision"))
            else:
                self.problem(1, f'unknown preset "{name}" (use {", ".join(PRESETS)})')
        return end + 1

    def read_line(self, number: int, line: str) -> None:
        sections = self.result.sections
        if line.startswith("## "):
            sections.append(Section(line.removeprefix("## ").strip()))
        elif heading := QUESTION.fullmatch(line):
            self.read_question(number, heading[1], heading[2] or "")
        elif not sections:
            self.read_intro(line)
        elif not sections[-1].questions:
            self.problem(number, f"text between a section and its first question: {line}")
        else:
            self.read_question_line(number, line, sections[-1].questions[-1])

    def read_intro(self, line: str) -> None:
        if line.startswith("- "):
            self.result.howto.append(line.removeprefix("- "))
        else:
            self.result.lede = f"{self.result.lede} {line.strip()}".strip()

    def read_question(self, number: int, title: str, question_id: str) -> None:
        if not self.result.sections:
            self.problem(number, "put a `## Section` heading before the first question")
            self.result.sections.append(Section(""))
        if not ID.fullmatch(question_id):
            self.problem(number, "end the heading with an id such as {#first-release}: lowercase, digits, hyphens")
        elif question_id == RESERVED_ID:
            self.problem(number, f'id "{question_id}" is reserved for the review screen')
        elif question_id in {question.id for question in self.result.questions}:
            self.problem(number, f'id "{question_id}" is already used')
        if title.count("?") > 1:
            self.problem(number, "the title asks more than one question; split it")
        self.result.sections[-1].questions.append(Question(question_id, title))

    def read_question_line(self, number: int, line: str, question: Question) -> None:
        if ANSWER.match(line):
            return
        if line.startswith("- "):
            if option := OPTION.fullmatch(line):
                question.options.append(Option(option[1], option[2], option[3]))
            else:
                self.problem(number, "an option must look like `- Label — Impact. (source: …)` or end in `(guess)`")
        elif attribute := FIELD.fullmatch(line):
            self.read_field(number, attribute[1], attribute[2], question)
        else:
            self.problem(number, f"unknown line: {line}")

    def read_field(self, number: int, name: str, value: str, question: Question) -> None:
        if name == "Why":
            question.why = value
        elif name == "Note":
            question.note = value
        elif name == "Type":
            question.type = value
            if value not in TYPES:
                self.problem(number, f'unknown type "{value}" (use {", ".join(TYPES)})')
        else:
            src, size, caption = (part.strip() for part in f"{value}||".split("|")[:3])
            question.image = Image(src, size or "wide", caption)
            if not re.fullmatch(r"img/[\w.-]+", src) or not src.lower().endswith(IMAGE_SUFFIXES):
                self.problem(number, f"an image must be img/<name> and end in {', '.join(IMAGE_SUFFIXES)}")
            if question.image.size not in IMAGE_SIZES:
                self.problem(number, f"an image size must be one of {', '.join(IMAGE_SIZES)}")

    def check_questions(self) -> None:
        if not self.result.questions:
            self.problem(1, "there are no questions")
        for question in self.result.questions:
            line = next(i for i, text in enumerate(self.lines, 1) if text.startswith(f"### {question.title}"))
            labels = [option.label for option in (*question.options, *self.result.presets)]
            if question.type in PICK_TYPES and len(question.options) < 2:  # noqa: PLR2004 - a pick needs a choice
                self.problem(line, "a pick question needs at least 2 options")
            if question.type not in PICK_TYPES and question.options:
                self.problem(line, f"a {question.type} question takes no options")
            if len(question.options) > MAX_OPTIONS:
                self.problem(line, f"more than {MAX_OPTIONS} options; split the question or cut some")
            if len(set(labels)) < len(labels):
                self.problem(line, "two choices share a label")


def parse(path: Path) -> Questionnaire:
    if not path.is_file():
        raise QuestionnaireError(f"There is no {path}.")
    reader = Reader(path.read_text())
    questionnaire = reader.read()
    for question in questionnaire.questions:
        if question.image and not (path.parent / question.image.src).is_file():
            reader.problem(1, f"{question.image.src} does not exist")
    if reader.problems:
        raise QuestionnaireError("\n".join(f"{path}:{line}: {text}" for line, text in sorted(reader.problems)))
    return questionnaire


def merge(text: str, answers: dict[str, Answer]) -> tuple[str, list[str]]:
    """Write each answer at the end of its question, replacing the last one there; also list the new lines."""
    blocks: list[list[str]] = [[]]
    for line in text.splitlines():
        if line.startswith(("## ", "### ")):
            blocks.append([])
        blocks[-1].append(line)

    changes: list[str] = []
    for block in blocks:
        heading = QUESTION.fullmatch(block[0].rstrip()) if block else None
        answer = answers.get(heading[2] or "") if heading else None
        if not heading or not answer:
            continue
        before = [line for line in block if ANSWER.match(line)]
        kept = [line for line in block if not ANSWER.match(line)]
        end = max(i for i, line in enumerate(kept) if line.strip()) + 1
        block[:] = [*kept[:end], *answer.lines(), *kept[end:]]
        if answer.lines() != before:
            changes.append("\n".join([heading[1], *(f"  {line}" for line in answer.lines() or ["Answer removed"])]))
    return "\n".join(line for block in blocks for line in block) + "\n", changes


def run(cmd: list[str], *, cwd: Path | None = None) -> str:
    result = subprocess.run(cmd, cwd=cwd, check=False, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise QuestionnaireError(f"`{' '.join(cmd[:8])}` failed:\n{(result.stderr + result.stdout).strip()}")
    return result.stdout


def locked_wrangler() -> str:
    """Return bun.lock's exact `wrangler@x.y.z`, so a new release never runs with the Cloudflare login unreviewed."""
    match = re.search(r'^    "wrangler": \["(wrangler@[^"]+)"', LOCK.read_text(), re.MULTILINE)
    if match is None:
        raise QuestionnaireError(f"No wrangler version in {LOCK}. Run `bun install` in its folder.")
    return str(match[1])


def wrangler(*args: str) -> str:
    os.environ.update(WRANGLER_HIDE_BANNER="true", WRANGLER_SEND_METRICS="false")
    # Wrangler leaves a .wrangler folder where it runs; one in the home folder hides the saved login.
    CACHE.mkdir(parents=True, exist_ok=True)
    # mise supplies bun, because a machine can set its bun version only inside repos.
    bunx = ["mise", "exec", json.loads(PACKAGE.read_text())["packageManager"], "--", "bunx"]
    return run([*bunx, locked_wrangler(), *args, "--remote", "--config", str(WRANGLER_CONFIG)], cwd=CACHE)


def quote(text: str) -> str:
    """Quote text for SQL, because `wrangler d1 execute` takes no parameters."""
    return "'" + text.replace("'", "''") + "'"


def query(sql: str) -> list[dict[str, str | int | None]]:
    output = json.loads(wrangler("d1", "execute", "questionnaires", "--json", "--command", sql))
    return cast("list[dict[str, str | int | None]]", output[0]["results"])


def find_published(where: str = "TRUE") -> list[Published]:
    rows = query(
        "SELECT q.token, q.repo, q.slug, q.recipient, q.done_at, q.collected_at, count(a.at) AS new_answers "  # noqa: S608 - callers build `where` with quote()
        "FROM questionnaires q LEFT JOIN answers a ON a.token = q.token AND a.at > q.collected_at "
        f"WHERE {where} GROUP BY q.token ORDER BY q.repo, q.slug"
    )
    return [Published(**row) for row in rows]  # ty: ignore[invalid-argument-type] - the SELECT names each field


def find_root() -> Path:
    return Path(run(["git", "rev-parse", "--show-toplevel"]).strip())


def repo_name(root: Path) -> str:
    """Name the repo the same way from every clone and worktree."""
    remotes = run(["git", "remote", "-v"], cwd=root).split()
    if remote := next(filter(None, map(GITHUB_REMOTE.search, remotes)), None):
        return str(remote["repo"])
    return Path(run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=root).strip()).parent.name


def find_one(root: Path, slug: str) -> Published | None:
    return next(iter(find_published(f"q.repo = {quote(repo_name(root))} AND q.slug = {quote(slug)}")), None)


def require_one(root: Path, slug: str) -> Published:
    if published := find_one(root, slug):
        return published
    raise QuestionnaireError(f"{slug} is not published from {repo_name(root)}.")


def upload(token: str, questionnaire: Questionnaire, folder: Path) -> None:
    entries = [{"key": f"{token}/questionnaire.json", "value": questionnaire.to_json(), "base64": False}]
    for src in {question.image.src for question in questionnaire.questions if question.image}:
        content = base64.b64encode((folder / src).read_bytes()).decode()
        entries.append({"key": f"{token}/{src}", "value": content, "base64": True})
    with tempfile.TemporaryDirectory() as temp:
        bulk = Path(temp) / "bulk.json"
        bulk.write_text(json.dumps(entries))
        wrangler("kv", "bulk", "put", str(bulk), "--binding", "CONTENT")


def lint(slug: str) -> None:
    parse(find_root() / FOLDER / f"{slug}.md")
    print("No problems.")


def publish(slug: str) -> None:
    if not ID.fullmatch(slug):
        raise QuestionnaireError("Name the file with lowercase letters, digits and hyphens.")
    root = find_root()
    questionnaire = parse(root / FOLDER / f"{slug}.md")
    published = find_one(root, slug)
    token = published.token if published else secrets.token_urlsafe(24)
    # The questions go first, so the link never opens an empty page.
    upload(token, questionnaire, root / FOLDER)
    values = ", ".join(map(quote, (token, repo_name(root), slug, questionnaire.title, questionnaire.to)))
    query(
        f"INSERT INTO questionnaires (token, repo, slug, title, recipient) VALUES ({values}) "  # noqa: S608 - quoted above
        "ON CONFLICT (token) DO UPDATE SET title = excluded.title, recipient = excluded.recipient"
    )
    print(f"URL={SITE_URL}/q/{token}")


def collect(slug: str) -> None:
    root = find_root()
    path = root / FOLDER / f"{slug}.md"
    published = require_one(root, slug)
    rows = query(f"SELECT question_id, value, note, at FROM answers WHERE token = {quote(published.token)}")  # noqa: S608 - quoted
    answers = {
        str(row["question_id"]): Answer(json.loads(str(row["value"])), str(row["note"]), str(row["at"])) for row in rows
    }
    text, changes = merge(path.read_text(), answers)
    path.write_text(text)
    # Only what this run read counts as collected; an answer that arrives meanwhile stays new.
    newest = max([published.collected_at, published.done_at or "", *(answer.at for answer in answers.values())])
    query(f"UPDATE questionnaires SET collected_at = {quote(newest)} WHERE token = {quote(published.token)}")  # noqa: S608 - quoted
    print("\n".join(changes) or "No new answers.")
    print(f"\n{published.recipient} {'marked it done' if published.done_at else 'has not marked it done yet'}.")


def delete(slug: str) -> None:
    published = require_one(find_root(), slug)
    if published.news:
        raise QuestionnaireError(f"Collect first, or these answers are lost: {published.news}")
    query(f"DELETE FROM questionnaires WHERE token = {quote(published.token)}")  # noqa: S608 - quoted
    listed = json.loads(wrangler("kv", "key", "list", "--binding", "CONTENT", "--prefix", f"{published.token}/"))
    with tempfile.TemporaryDirectory() as temp:
        keys = Path(temp) / "keys.json"
        keys.write_text(json.dumps([key["name"] for key in listed]))
        wrangler("kv", "bulk", "delete", str(keys), "--binding", "CONTENT", "--force")
    print(f"Deleted {slug}. Its link no longer works.")


def list_all() -> None:
    for published in find_published():
        state = "done" if published.done_at else "open"
        print(f"{published.repo} {published.slug}: {published.recipient}, {state}, {published.url}")


def notify(message: str) -> None:
    script = 'on run argv\ndisplay notification (item 1 of argv) with title "Questionnaires"\nend run'
    run(["osascript", "-e", script, message])


def check(*, should_notify: bool) -> None:
    try:
        news = [published.news for published in find_published() if published.news]
    except QuestionnaireError:
        if should_notify:
            notify("The daily check failed. Run `bunx wrangler login`.")
        raise
    if news and should_notify:
        notify("\n".join(news))
    print("\n".join(news) or "No new answers.")


def schedule() -> None:
    """Copy this script to a fixed path first: each plugin update moves the skill to a new folder."""
    for source in (Path(__file__).resolve(), WRANGLER_CONFIG, LOCK, PACKAGE):
        target = INSTALLED / source.relative_to(SKILL)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    home = Path.home()
    plist = home / f"Library/LaunchAgents/{JOB}.plist"
    log = str(INSTALLED / "check.log")
    job = {
        "Label": JOB,
        "ProgramArguments": [
            "/usr/bin/env",
            "python3",
            str(INSTALLED / "scripts/questionnaire.py"),
            "check",
            "--notify",
        ],
        "EnvironmentVariables": {"PATH": f"{home}/.local/share/mise/shims:/opt/homebrew/bin:/usr/bin:/bin"},
        "WorkingDirectory": str(home),
        "StartCalendarInterval": {"Hour": 9, "Minute": 0},
        "StandardOutPath": log,
        "StandardErrorPath": log,
    }
    plist.write_bytes(plistlib.dumps(job))
    domain = f"gui/{os.getuid()}"
    # Fails when the job was not loaded yet, which is fine.
    subprocess.run(["launchctl", "bootout", f"{domain}/{JOB}"], check=False, capture_output=True)
    run(["launchctl", "bootstrap", domain, str(plist)])
    print(f"Checks every day at 9:00. Test it with: launchctl kickstart {domain}/{JOB}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish questionnaires and bring the answers back.")
    commands = parser.add_subparsers(dest="command", required=True)
    by_slug = {"lint": lint, "publish": publish, "collect": collect, "delete": delete}
    for name in by_slug:
        commands.add_parser(name).add_argument("slug")
    commands.add_parser("list")
    commands.add_parser("check").add_argument("--notify", action="store_true")
    commands.add_parser("schedule")
    args = parser.parse_args(argv)
    try:
        if args.command in by_slug:
            by_slug[args.command](args.slug)
        elif args.command == "check":
            check(should_notify=args.notify)
        elif args.command == "list":
            list_all()
        else:
            schedule()
    except QuestionnaireError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
