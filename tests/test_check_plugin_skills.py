"""Tests for scripts/check_plugin_skills.py."""

import io
import json
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn, cast, override

import pytest
from typer.testing import CliRunner, Result

from tests.script_loader import load_script

if TYPE_CHECKING:
    from collections.abc import Callable

    from scripts.check_plugin_skills import Marketplace, Plugin

mod = load_script("scripts/check_plugin_skills.py")

FIXTURES = Path(__file__).parent / "fixtures" / "check_plugin_skills"
runner = CliRunner()


# ---------------------------------------------------------------- helpers --


def write_skill(root: Path, path: str, description: str = "Does a thing. More detail.") -> None:
    skill_dir = root / path.removeprefix("./")
    skill_dir.mkdir(parents=True, exist_ok=True)
    name = mod.name_of(path)
    (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\nBody.\n")


class FakeGit:
    """Stands in for subprocess.run: git rev-parse, check-ignore, add, and claude."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls: list[list[str]] = []
        self.ignored: set[str] = set()
        self.claude_stdout = "Generated blurb."

    def __call__(self, cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(cmd)
        if cmd[:2] == ["git", "rev-parse"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{self.root}\n")
        if cmd[:2] == ["git", "check-ignore"]:
            return subprocess.CompletedProcess(cmd, 0 if cmd[-1] in self.ignored else 1)
        if cmd[0] == "claude":
            return subprocess.CompletedProcess(cmd, 0, stdout=self.claude_stdout)
        return subprocess.CompletedProcess(cmd, 0)

    def ran(self, prefix: list[str]) -> bool:
        return any(c[: len(prefix)] == prefix for c in self.calls)


class FakeTty:
    def __init__(self, answers: list[bool] | None = None, available: bool = True) -> None:
        self.answers: list[bool] = list(answers or [])
        self.available = available
        self.said: list[str] = []
        self.questions: list[str] = []
        self.asked: list[tuple[str, str]] = []
        self.closed = False

    def close(self) -> None:
        self.closed = True

    def say(self, msg: str = "") -> None:
        self.said.append(msg)

    def confirm(self, question: str) -> bool:
        self.questions.append(question)
        return self.answers.pop(0)

    def ask_with_default(self, label: str, default: str) -> str:
        self.asked.append((label, default))
        return default


class Repo:
    def __init__(self, root: Path, git: FakeGit) -> None:
        self.root = root
        self.git = git
        self.plugin_path = root / ".claude-plugin" / "marketplace.json"
        self.readme_path = root / "README.md"

    @property
    def plugin(self) -> Marketplace:
        return cast("Marketplace", json.loads(self.plugin_path.read_text()))

    @property
    def readme(self) -> str:
        return self.readme_path.read_text()

    def skills_of(self, group: str) -> list[str] | None:
        for p in self.plugin["plugins"]:
            if p["name"] == group:
                return p["skills"]
        return None

    def edit_readme(self, old: str, new: str) -> None:
        text = self.readme
        assert old in text
        self.readme_path.write_text(text.replace(old, new))

    def set_plugin(self, data: Marketplace) -> None:
        self.plugin_path.write_text(json.dumps(data, indent=2) + "\n")

    def move(self, old: str, new: str) -> None:
        src, dst = self.root / old.removeprefix("./"), self.root / new.removeprefix("./")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(src, dst)

    def remove(self, path: str) -> None:
        shutil.rmtree(self.root / path.removeprefix("./"))


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    (tmp_path / ".claude-plugin").mkdir()
    shutil.copy(FIXTURES / "marketplace.json", tmp_path / ".claude-plugin" / "marketplace.json")
    shutil.copy(FIXTURES / "README.md", tmp_path / "README.md")
    for path in ("./skills/plan/jira", "./skills/plan/todo", "./skills/review/fix-ci"):
        write_skill(tmp_path, path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LEFTHOOK", raising=False)
    monkeypatch.delenv("GIT_INDEX_FILE", raising=False)
    git = FakeGit(tmp_path)
    monkeypatch.setattr(mod.subprocess, "run", git)
    return Repo(tmp_path, git)


def use_tty(monkeypatch: pytest.MonkeyPatch, tty: FakeTty) -> FakeTty:
    monkeypatch.setattr(mod, "Tty", lambda: tty)
    return tty


def invoke(*args: str) -> Result:
    return runner.invoke(mod.app, list(args))


# --------------------------------------------------------------------- Tty --


class FakeDevTty(io.StringIO):
    was_closed = False

    @override
    def close(self) -> None:
        self.was_closed = True


def test_tty_unavailable_when_dev_tty_cannot_open(monkeypatch: pytest.MonkeyPatch) -> None:
    class MissingDevTty:
        def open(self, *_a: object) -> NoReturn:
            raise OSError("no tty")

    monkeypatch.setattr(mod, "DEV_TTY", MissingDevTty())
    tty = mod.Tty()
    assert tty.available is False
    tty.close()
    with pytest.raises(RuntimeError, match="not available"):
        tty.say("hi")


@pytest.fixture
def dev_tty(monkeypatch: pytest.MonkeyPatch) -> dict[str, FakeDevTty]:
    streams: dict[str, FakeDevTty] = {"r": FakeDevTty(), "w": FakeDevTty()}

    class FakeDevTtyPath:
        def open(self, mode: str = "r") -> FakeDevTty:
            return streams[mode]

    monkeypatch.setattr(mod, "DEV_TTY", FakeDevTtyPath())
    return streams


@pytest.mark.parametrize(
    ("reply", "expected"),
    [("y\n", True), ("Yes\n", True), ("  YES  \n", True), ("n\n", False), ("\n", False), ("", False)],
)
def test_tty_confirm(dev_tty: dict[str, FakeDevTty], reply: str, expected: bool) -> None:
    dev_tty["r"].write(reply)
    dev_tty["r"].seek(0)
    tty = mod.Tty()
    assert tty.available
    assert tty.confirm("Go?") is expected
    assert dev_tty["w"].getvalue() == "Go? [y/N] "


@pytest.mark.parametrize(("reply", "expected"), [("custom\n", "custom"), ("\n", "dflt"), ("", "dflt")])
def test_tty_ask_with_default(dev_tty: dict[str, FakeDevTty], reply: str, expected: str) -> None:
    dev_tty["r"].write(reply)
    dev_tty["r"].seek(0)
    tty = mod.Tty()
    assert tty.ask_with_default("Label:", "dflt") == expected
    assert dev_tty["w"].getvalue() == "  Label:\n  [dflt]\n  > "


def test_tty_say_and_close(dev_tty: dict[str, FakeDevTty]) -> None:
    tty = mod.Tty()
    tty.say("hello")
    tty.say()
    assert dev_tty["w"].getvalue() == "hello\n\n"
    tty.close()
    assert dev_tty["r"].was_closed
    assert dev_tty["w"].was_closed


# ---------------------------------------------------------------- reading --


@pytest.mark.parametrize(
    ("content", "key", "expected"),
    [
        (None, "name", ""),
        ("", "name", ""),
        ("no frontmatter\nname: x\n", "name", ""),
        ("---\nname: jira\n---\n", "name", "jira"),
        ("---\nname: jira\ndescription: Does it.\n---\n", "description", "Does it."),
        ('---\nhint: "<a> b"\n---\n', "hint", "<a> b"),
        ('---\nhint: a b"\n---\n', "hint", "a b"),
        ("---\nname:    spaced\n---\n", "name", "spaced"),
        ("---\nfoo: 1\n---\nname: late\n", "name", ""),
        ("---\nfoo: 1\n", "name", ""),
        ("---\nnamespace: x\n---\n", "name", ""),
    ],
    ids=[
        "no-file",
        "empty",
        "no-frontmatter",
        "simple",
        "other-key",
        "quoted",
        "trailing-quote",
        "extra-spaces",
        "after-frontmatter",
        "unterminated",
        "prefix-only",
    ],
)
def test_skill_field(tmp_path: Path, content: str | None, key: str, expected: str) -> None:
    if content is not None:
        (tmp_path / "SKILL.md").write_text(content)
    assert mod.skill_field(str(tmp_path), key) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("One. Two.", "One."),
        ("No period", "No period"),
        ("e.g. lowercase continues", "e.g. lowercase continues"),
        ("Hi! There", "Hi!"),
        ("What? Yes. No.", "What?"),
        ("Multi.  Spaces\nand lines", "Multi."),
        ("", ""),
    ],
)
def test_first_sentence(text: str, expected: str) -> None:
    assert mod.first_sentence(text) == expected


README_SNIPPET = "| [`jira`](./skills/plan/jira/SKILL.md) | plan | Create tickets. |\n"


class FakeClaude:
    """Stands in for subprocess.run: returns (code, stdout) or raises, and keeps the stdin it got."""

    def __init__(self, behaviour: tuple[int, str] | BaseException) -> None:
        self.behaviour = behaviour
        self.input = ""

    def __call__(
        self,
        cmd: list[str],
        *,
        input: str,  # noqa: A002 -- mirrors subprocess.run's keyword
        **_kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        self.input = input
        if isinstance(self.behaviour, BaseException):
            raise self.behaviour
        return subprocess.CompletedProcess(cmd, self.behaviour[0], stdout=self.behaviour[1])


@pytest.mark.parametrize(
    ("behaviour", "expected"),
    [
        ((0, "  Does\n a | b.  \n"), "Does a / b."),
        ((1, "Ignored."), "First line."),
        ((0, "   \n"), "First line."),
        (OSError("no claude"), "First line."),
        (subprocess.TimeoutExpired("claude", 120), "First line."),
    ],
    ids=["ok", "nonzero", "blank", "missing", "timeout"],
)
def test_generate_blurb(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, behaviour: tuple[int, str] | BaseException, expected: str
) -> None:
    write_skill(tmp_path, "skills/plan/x", "First line. Second line.")
    run = FakeClaude(behaviour)
    monkeypatch.setattr(mod.subprocess, "run", run)
    assert mod.generate_blurb(str(tmp_path / "skills/plan/x"), README_SNIPPET) == expected
    assert README_SNIPPET.strip() in run.input


def test_generate_blurb_without_skill_md_skips_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_a: object, **_k: object) -> NoReturn:
        raise AssertionError("claude should not run")

    monkeypatch.setattr(mod.subprocess, "run", fail)
    assert mod.generate_blurb(str(tmp_path / "missing"), "") == ""


@pytest.mark.parametrize(
    ("group", "expected"),
    [("ship", "Ship skills for Owner"), ("Meta", "Meta skills for Owner"), ("", " skills for Owner")],
)
def test_default_plugin_desc(group: str, expected: str) -> None:
    assert mod.default_plugin_desc(group, "Owner") == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [("./skills/plan/jira", "plan"), ("./skills/plan", "plan"), ("skills/plan/jira", "skills"), ("", "")],
)
def test_group_of(path: str, expected: str) -> None:
    assert mod.group_of(path) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [("./skills/plan/jira", "jira"), ("./skills/plan/jira/", "jira"), ("jira", "jira"), ("", "")],
)
def test_name_of(path: str, expected: str) -> None:
    assert mod.name_of(path) == expected


@pytest.mark.parametrize(("returncode", "expected"), [(0, True), (1, False), (128, False)])
def test_git_check_ignore(monkeypatch: pytest.MonkeyPatch, returncode: int, expected: bool) -> None:
    calls: list[list[str]] = []

    def run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, returncode)

    monkeypatch.setattr(mod.subprocess, "run", run)
    assert mod.git_check_ignore(Path("skills/x")) is expected
    assert calls == [["git", "check-ignore", "-q", "skills/x"]]


def test_on_disk_finds_nested_skills_and_skips_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for path in ("skills/b/y", "skills/a/x", "skills/a/x/sub", "skills/b/ignored"):
        write_skill(tmp_path, path)
    (tmp_path / "skills/a/empty").mkdir()
    monkeypatch.chdir(tmp_path)
    git = FakeGit(tmp_path)
    git.ignored = {"skills/b/ignored"}
    monkeypatch.setattr(mod.subprocess, "run", git)
    assert mod.on_disk() == ["./skills/a/x", "./skills/a/x/sub", "./skills/b/y"]


def test_declared_flattens_and_sorts() -> None:
    data = {"plugins": [{"skills": ["./skills/b/z", "./skills/b/a"]}, {"skills": []}, {"skills": ["./skills/a/m"]}]}
    assert mod.declared(data) == ["./skills/a/m", "./skills/b/a", "./skills/b/z"]


def test_documented_dedupes_and_ignores_other_links() -> None:
    text = (
        "| [`b`](./skills/x/b/SKILL.md) | x | B. |\n"
        "| [`a`](./skills/x/a/SKILL.md) | x | A. |\n"
        "dup [`a`](./skills/x/a/SKILL.md)\n"
        "[other](./docs/SKILL.md) [abs](/skills/x/c/SKILL.md) [readme](./skills/x/d/README.md)\n"
    )
    assert mod.documented(text) == ["./skills/x/a", "./skills/x/b"]


# ------------------------------------------------------- marketplace writes --


def _plugins() -> Marketplace:
    return {
        "name": "fullchee",
        "owner": {"name": "Fullchee Zhang"},
        "plugins": [
            {"name": "plan", "skills": ["./skills/plan/b", "./skills/plan/d"]},
            {"name": "ship", "skills": []},
        ],
    }


@pytest.mark.parametrize(("group", "expected"), [("plan", True), ("ship", True), ("meta", False)])
def test_plugin_has_group(group: str, expected: bool) -> None:
    assert mod.plugin_has_group(_plugins(), group) is expected


def test_plugin_add_group() -> None:
    data = _plugins()
    mod.plugin_add_group(data, "meta", "Meta desc")
    assert data["plugins"][-1] == {"name": "meta", "source": "./", "description": "Meta desc", "skills": []}


@pytest.mark.parametrize(
    ("path", "plan", "ship"),
    [
        ("./skills/plan/c", ["./skills/plan/b", "./skills/plan/c", "./skills/plan/d"], []),
        ("./skills/plan/b", ["./skills/plan/b", "./skills/plan/d"], []),
        ("./skills/ship/a", ["./skills/plan/b", "./skills/plan/d"], ["./skills/ship/a"]),
        ("./skills/meta/a", ["./skills/plan/b", "./skills/plan/d"], []),
    ],
    ids=["insert-sorted", "already-present", "empty-group", "unknown-group"],
)
def test_plugin_add_skill(path: str, plan: list[str], ship: list[str]) -> None:
    data = _plugins()
    mod.plugin_add_skill(data, path)
    assert [p["skills"] for p in data["plugins"]] == [plan, ship]


@pytest.mark.parametrize(
    ("path", "plan"),
    [("./skills/plan/b", ["./skills/plan/d"]), ("./skills/plan/zz", ["./skills/plan/b", "./skills/plan/d"])],
)
def test_plugin_del_skill(path: str, plan: list[str]) -> None:
    data = _plugins()
    mod.plugin_del_skill(data, path)
    assert data["plugins"][0]["skills"] == plan


def test_plugin_empty_groups() -> None:
    assert mod.plugin_empty_groups(_plugins()) == ["ship"]


HOOKS_PLUGIN: Plugin = {"name": "hooks", "source": "./plugins/hooks", "description": "Hooks: worktree create and prune"}


def test_skill_list_helpers_leave_skill_less_plugin_alone() -> None:
    data = _plugins()
    data["plugins"].append(HOOKS_PLUGIN.copy())
    assert mod.declared(data) == ["./skills/plan/b", "./skills/plan/d"]
    assert mod.plugin_empty_groups(data) == ["ship"]
    mod.plugin_del_skill(data, "./skills/plan/b")
    mod.plugin_add_skill(data, "./skills/hooks/x")
    assert data["plugins"][-1] == HOOKS_PLUGIN


@pytest.mark.parametrize(("group", "left"), [("ship", ["plan"]), ("meta", ["plan", "ship"])])
def test_plugin_del_group(group: str, left: list[str]) -> None:
    data = _plugins()
    mod.plugin_del_group(data, group)
    assert [p["name"] for p in data["plugins"]] == left


def test_write_plugin_keeps_unicode_and_trailing_newline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".claude-plugin").mkdir()
    mod.write_plugin({"name": "café"})
    assert (tmp_path / ".claude-plugin/marketplace.json").read_text() == '{\n  "name": "café"\n}\n'


# ------------------------------------------------------------ README writes --

TABLE = (
    "# t\n"
    "\n"
    "| Skill | Phase | What it does |\n"
    "| --- | --- | --- |\n"
    "| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot. |\n"
    "| [`fix-ci`](./skills/review/fix-ci/SKILL.md) | review | Fix \\| CI. |\n"
    "| [`jira`](./skills/plan/jira/SKILL.md) | plan | Tickets. |\n"
    "\n"
    "## Install\n"
    "\n"
    "/plugin install plan@m\n"
    "/plugin install review@m\n"
)
SORTED_ROWS = [
    "| [`jira`](./skills/plan/jira/SKILL.md) | plan | Tickets. |",
    "| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot. |",
    "| [`fix-ci`](./skills/review/fix-ci/SKILL.md) | review | Fix \\| CI. |",
]


def test_readme_rows() -> None:
    assert mod.readme_rows(TABLE) == [SORTED_ROWS[1], SORTED_ROWS[2], SORTED_ROWS[0]]


@pytest.mark.parametrize(
    ("path", "expected"),
    [("./skills/plan/jira", SORTED_ROWS[0]), ("./skills/plan/nope", ""), ("./skills/plan/ji", "")],
)
def test_readme_row_for(path: str, expected: str) -> None:
    assert mod.readme_row_for(TABLE, path) == expected


@pytest.mark.parametrize(
    ("text", "path", "expected"),
    [
        (TABLE, "./skills/plan/jira", "Tickets."),
        (TABLE, "./skills/review/fix-ci", "Fix | CI."),
        (TABLE, "./skills/plan/nope", ""),
        ("| [`a`](./skills/x/a/SKILL.md) | x |\n", "./skills/x/a", ""),
    ],
    ids=["plain", "escaped-pipe", "missing", "too-few-cells"],
)
def test_readme_blurb_of(text: str, path: str, expected: str) -> None:
    assert mod.readme_blurb_of(text, path) == expected


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ("| [`jira`](./skills/plan/jira/SKILL.md) | plan | x |", ("00plan", "jira")),
        ("| [`u`](./skills/meta/u/SKILL.md) | meta | x |", ("05meta", "u")),
        ("| [`z`](./skills/zzz/z/SKILL.md) | zzz | x |", ("06zzz", "z")),
        ("| no link |", ("06", "")),
    ],
)
def test_row_sort_key(row: str, expected: tuple[str, str]) -> None:
    assert mod.row_sort_key(row) == expected


def test_readme_put_rows_sorts_and_keeps_surrounding_text() -> None:
    out = mod.readme_put_rows(TABLE, mod.readme_rows(TABLE))
    head, _, _ = TABLE.partition("| [`todo`")
    assert out.startswith(head)
    assert "\n".join(SORTED_ROWS) + "\n\n## Install" in out
    assert out.endswith("/plugin install review@m\n")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("no table here\n", "no table here\n"),
        ("| --- | --- | --- |\n", "| --- | --- | --- |\n| [`a`](./skills/x/a/SKILL.md) | x | A. |\n"),
        ("| --- | --- | --- |", "| --- | --- | --- || [`a`](./skills/x/a/SKILL.md) | x | A. |\n"),
    ],
    ids=["no-separator", "separator-at-eof", "separator-no-newline"],
)
def test_readme_put_rows_edges(text: str, expected: str) -> None:
    assert mod.readme_put_rows(text, ["| [`a`](./skills/x/a/SKILL.md) | x | A. |"]) == expected


def test_readme_add_row_escapes_pipes_and_sorts() -> None:
    out = mod.readme_add_row(TABLE, "./skills/plan/repro", "Repro a | b.")
    rows = mod.readme_rows(out)
    assert rows[1] == "| [`repro`](./skills/plan/repro/SKILL.md) | plan | Repro a \\| b. |"
    assert len(rows) == 4


@pytest.mark.parametrize(("path", "count"), [("./skills/plan/todo", 2), ("./skills/plan/nope", 3)])
def test_readme_del_row(path: str, count: int) -> None:
    rows = mod.readme_rows(mod.readme_del_row(TABLE, path))
    assert len(rows) == count
    assert all(f"]({path}/SKILL.md)" not in r for r in rows)


@pytest.mark.parametrize(
    ("text", "group", "expected"),
    [
        (TABLE, "plan", TABLE),
        (TABLE, "ship", TABLE + "/plugin install ship@m\n"),
        ("no installs\n", "ship", "no installs\n"),
        (
            "/plugin install a@m\nafter\n",
            "b",
            "/plugin install a@m\n/plugin install b@m\nafter\n",
        ),
    ],
    ids=["already-present", "append-after-last", "no-install-lines", "insert-mid-file"],
)
def test_readme_add_install(text: str, group: str, expected: str) -> None:
    assert mod.readme_add_install(text, group, "m") == expected


@pytest.mark.parametrize(
    ("group", "expected"),
    [("plan", TABLE.replace("/plugin install plan@m\n", "")), ("ship", TABLE)],
)
def test_readme_del_install(group: str, expected: str) -> None:
    assert mod.readme_del_install(TABLE, group, "m") == expected


# --------------------------------------------------------------- diff state --


@pytest.mark.parametrize(
    ("adds", "dels", "expected"),
    [
        ([], ["./skills/a/x"], ([], ["./skills/a/x"], [])),
        (["./skills/a/x"], [], (["./skills/a/x"], [], [])),
        (["./skills/b/x"], ["./skills/a/x"], ([], [], [("./skills/a/x", "./skills/b/x")])),
        (["./skills/b/y"], ["./skills/a/x"], (["./skills/b/y"], ["./skills/a/x"], [])),
        (
            ["./skills/c/x", "./skills/c/new"],
            ["./skills/a/x", "./skills/b/x", "./skills/a/old"],
            (["./skills/c/new"], ["./skills/b/x", "./skills/a/old"], [("./skills/a/x", "./skills/c/x")]),
        ),
    ],
    ids=["no-adds", "no-dels", "rename", "different-names", "partial-first-candidate"],
)
def test_detect_renames(
    adds: list[str], dels: list[str], expected: tuple[list[str], list[str], list[tuple[str, str]]]
) -> None:
    adds_in, dels_in = list(adds), list(dels)
    assert mod.detect_renames(adds, dels) == expected
    assert (adds, dels) == (adds_in, dels_in)  # inputs untouched


@pytest.mark.parametrize(
    ("renames", "adds", "dels", "expected"),
    [
        ([], [], [], []),
        (
            [("o", "n")],
            ["a1", "a2"],
            ["d"],
            [
                "↔️  Moved:",
                "   o → n",
                "➕ On disk but not listed:",
                "   a1",
                "   a2",
                "➖ Listed but no SKILL.md on disk:",
                "   d",
            ],
        ),
        ([], [], ["d"], ["➖ Listed but no SKILL.md on disk:", "   d"]),
    ],
    ids=["empty", "all", "dels-only"],
)
def test_report_lines(renames: list[tuple[str, str]], adds: list[str], dels: list[str], expected: list[str]) -> None:
    assert mod.report_lines(renames, adds, dels) == expected


# -------------------------------------------------------- main: check mode --

IN_SYNC = "✅ marketplace.json and README.md skills in sync"
HINT = "Run ./scripts/check_plugin_skills.py to fix these interactively."


def _add_repro(r: Repo) -> None:
    write_skill(r.root, "./skills/plan/repro")


def _hooks_only_plugin(r: Repo) -> None:
    data = r.plugin
    data["plugins"].append(HOOKS_PLUGIN.copy())
    r.set_plugin(data)
    for folder in ("plugins/hooks/hooks", "workflows/scripts"):
        (r.root / folder).mkdir(parents=True)
        (r.root / folder / "run.py").write_text("")


def _ignored_skill(r: Repo) -> None:
    write_skill(r.root, "./skills/plan/scratch")
    r.git.ignored = {"skills/plan/scratch"}


@pytest.mark.parametrize(
    ("setup", "code", "expected"),
    [
        (lambda r: None, 0, IN_SYNC),
        (_ignored_skill, 0, IN_SYNC),
        (_hooks_only_plugin, 0, IN_SYNC),
        (_add_repro, 1, "➕ On disk but not listed:\n   ./skills/plan/repro\n\n" + HINT),
        (
            lambda r: r.remove("./skills/review/fix-ci"),
            1,
            "➖ Listed but no SKILL.md on disk:\n   ./skills/review/fix-ci\n\n" + HINT,
        ),
        (
            lambda r: r.move("./skills/plan/todo", "./skills/build/todo"),
            1,
            "↔️  Moved:\n   ./skills/plan/todo → ./skills/build/todo\n\n" + HINT,
        ),
        (
            lambda r: r.edit_readme(
                "| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot an idea into a GitHub issue. |\n", ""
            ),
            1,
            "➕ On disk but not listed:\n   ./skills/plan/todo\n\n" + HINT,
        ),
    ],
    ids=["in-sync", "ignored-skill", "hooks-only-plugin", "missing", "stale", "renamed", "missing-readme-row"],
)
def test_check_mode(repo: Repo, setup: Callable[[Repo], None], code: int, expected: str) -> None:
    setup(repo)
    before = (repo.plugin_path.read_text(), repo.readme)
    result = invoke("--check")
    assert result.exit_code == code
    assert result.output.strip() == expected
    assert (repo.plugin_path.read_text(), repo.readme) == before


def test_check_and_fix_together_is_usage_error(repo: Repo) -> None:
    result = invoke("--check", "--fix")
    assert result.exit_code == 2
    assert "usage:" in result.output


def test_fix_without_tty_fails(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    tty = use_tty(monkeypatch, FakeTty(available=False))
    result = invoke("--fix")
    assert result.exit_code == 2
    assert "--fix needs a terminal" in result.output
    assert not tty.closed


def test_default_without_tty_falls_back_to_check(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _add_repro(repo)
    tty = use_tty(monkeypatch, FakeTty(available=False))
    result = invoke()
    assert result.exit_code == 1
    assert HINT in result.output
    assert tty.closed


# ------------------------------------------------- main: interactive mode --


@pytest.mark.parametrize("args", [(), ("--fix",)])
def test_interactive_in_sync_does_not_prompt(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, args: tuple[str, ...]
) -> None:
    tty = use_tty(monkeypatch, FakeTty())
    result = invoke(*args)
    assert result.exit_code == 0
    assert result.output.strip() == IN_SYNC
    assert tty.questions == []


@pytest.mark.parametrize(
    ("env", "staged"),
    [({}, False), ({"LEFTHOOK": "1"}, True), ({"GIT_INDEX_FILE": ".git/index"}, True)],
    ids=["no-hook", "lefthook", "git-index-file"],
)
def test_interactive_add_to_existing_group(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, env: dict[str, str], staged: bool
) -> None:
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    _add_repro(repo)
    repo.git.claude_stdout = "Reproduce | a bug.\n"
    tty = use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert result.output.strip() == IN_SYNC
    assert repo.skills_of("plan") == ["./skills/plan/jira", "./skills/plan/repro", "./skills/plan/todo"]
    assert mod.readme_rows(repo.readme)[1] == "| [`repro`](./skills/plan/repro/SKILL.md) | plan | Reproduce / a bug. |"
    assert repo.git.ran(["claude"])
    assert repo.git.ran(["git", "add"]) is staged
    assert (any("Staged" in s for s in tty.said)) is staged
    assert tty.asked == []
    assert tty.closed
    assert tty.answers == []


def test_interactive_add_new_group(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    write_skill(repo.root, "./skills/ship/sync-pr")
    tty = use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert repo.plugin["plugins"][-1] == {
        "name": "ship",
        "source": "./",
        "description": "Ship skills for Fullchee Zhang",
        "skills": ["./skills/ship/sync-pr"],
    }
    assert '   "ship" is a new plugin group.' in tty.said
    assert tty.asked == [('Description for the "ship" plugin:', "Ship skills for Fullchee Zhang")]
    assert "/plugin install review@fullchee\n/plugin install ship@fullchee\n" in repo.readme
    assert mod.readme_rows(repo.readme)[-1].startswith("| [`sync-pr`](./skills/ship/sync-pr/SKILL.md) | ship |")


def _drop_from_plugin(r: Repo) -> None:
    data = r.plugin
    data["plugins"][0]["skills"].remove("./skills/plan/todo")
    r.set_plugin(data)


def _drop_from_readme(r: Repo) -> None:
    r.edit_readme("| [`todo`](./skills/plan/todo/SKILL.md) | plan | Jot an idea into a GitHub issue. |\n", "")


@pytest.mark.parametrize(
    ("setup", "claude_runs"),
    [(_drop_from_plugin, False), (_drop_from_readme, True)],
    ids=["missing-from-plugin-only", "missing-from-readme-only"],
)
def test_interactive_add_fills_only_the_missing_side(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, setup: Callable[[Repo], None], claude_runs: bool
) -> None:
    original_readme = FIXTURES.joinpath("README.md").read_text()
    setup(repo)
    use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert repo.skills_of("plan") == ["./skills/plan/jira", "./skills/plan/todo"]
    assert mod.documented(repo.readme) == ["./skills/plan/jira", "./skills/plan/todo", "./skills/review/fix-ci"]
    assert repo.git.ran(["claude"]) is claude_runs
    if not claude_runs:
        assert repo.readme == original_readme


@pytest.mark.parametrize(
    "setup",
    [
        _add_repro,
        lambda r: r.remove("./skills/review/fix-ci"),
        lambda r: r.move("./skills/plan/todo", "./skills/review/todo"),
    ],
    ids=["add", "delete", "rename"],
)
def test_interactive_decline_fails_without_writing(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, setup: Callable[[Repo], None]
) -> None:
    setup(repo)
    before = (repo.plugin_path.read_text(), repo.readme)
    tty = use_tty(monkeypatch, FakeTty([False]))

    result = invoke()

    assert result.exit_code == 1
    assert "Still out of sync" in result.output
    assert (repo.plugin_path.read_text(), repo.readme) == before
    assert tty.answers == []
    assert tty.closed


@pytest.mark.parametrize(
    ("answers", "code", "review_left"),
    [([True, True], 0, None), ([True, False], 1, [])],
    ids=["drop-group", "keep-empty-group"],
)
def test_interactive_delete_last_skill_in_group(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, answers: list[bool], code: int, review_left: list[str] | None
) -> None:
    repo.remove("./skills/review/fix-ci")
    tty = use_tty(monkeypatch, FakeTty(answers))

    result = invoke()

    assert result.exit_code == code, result.output
    assert repo.skills_of("review") == review_left
    assert ("/plugin install review@fullchee" in repo.readme) is (review_left is not None)
    assert "fix-ci" not in repo.readme
    assert tty.questions[-1] == 'Plugin "review" has no skills left. Drop the plugin entry too?'
    assert tty.answers == []


def test_interactive_never_offers_to_drop_skill_less_plugin(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _hooks_only_plugin(repo)
    repo.remove("./skills/review/fix-ci")
    tty = use_tty(monkeypatch, FakeTty([True, True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert not any("hooks" in q for q in tty.questions)
    assert repo.plugin["plugins"][-1] == HOOKS_PLUGIN


def test_interactive_drop_empty_group_is_saved(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    data = repo.plugin
    data["plugins"].append({"name": "ship", "skills": []})
    repo.set_plugin(data)
    _add_repro(repo)
    use_tty(monkeypatch, FakeTty([False, True]))

    invoke()

    assert repo.skills_of("ship") is None


@pytest.mark.parametrize(
    ("new", "asked", "install_added"),
    [
        ("./skills/review/todo", [], False),
        (
            "./skills/build/todo",
            [('Description for the new "build" plugin:', "Build skills for Fullchee Zhang")],
            True,
        ),
    ],
    ids=["existing-group", "new-group"],
)
def test_interactive_rename_keeps_blurb(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, new: str, asked: list[tuple[str, str]], install_added: bool
) -> None:
    repo.move("./skills/plan/todo", new)
    tty = use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    group = mod.group_of(new)
    assert repo.skills_of("plan") == ["./skills/plan/jira"]
    group_skills = repo.skills_of(group)
    assert group_skills is not None
    assert new in group_skills
    assert mod.readme_blurb_of(repo.readme, new) == "Jot an idea into a GitHub issue."
    assert mod.readme_row_for(repo.readme, "./skills/plan/todo") == ""
    assert tty.asked == asked
    assert (f"/plugin install {group}@fullchee" in repo.readme) is (install_added or group == "review")
    assert not repo.git.ran(["claude"])


def test_interactive_rename_without_readme_row_uses_description(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _drop_from_readme(repo)
    repo.move("./skills/plan/todo", "./skills/review/todo")
    write_skill(repo.root, "./skills/review/todo", "Jot it down. Then more.")
    use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert mod.readme_blurb_of(repo.readme, "./skills/review/todo") == "Jot it down."


def test_interactive_rename_does_not_double_escape_pipes(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bug: the reused blurb came back escaped and readme_add_row escaped it again."""
    repo.edit_readme("Jot an idea into a GitHub issue.", "Jot \\| track.")
    repo.move("./skills/plan/todo", "./skills/review/todo")
    use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    assert "| review | Jot \\| track. |" in mod.readme_row_for(repo.readme, "./skills/review/todo")


def test_interactive_rename_when_readme_already_moved(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bug: a rename whose new path already had a README row added a second row."""
    repo.edit_readme("./skills/plan/todo/SKILL.md) | plan |", "./skills/review/todo/SKILL.md) | review |")
    repo.move("./skills/plan/todo", "./skills/review/todo")
    use_tty(monkeypatch, FakeTty([True]))

    result = invoke()

    assert result.exit_code == 0, result.output
    rows = [r for r in mod.readme_rows(repo.readme) if "/todo/" in r]
    assert rows == ["| [`todo`](./skills/review/todo/SKILL.md) | review | Jot an idea into a GitHub issue. |"]
    assert repo.skills_of("review") == ["./skills/review/fix-ci", "./skills/review/todo"]
