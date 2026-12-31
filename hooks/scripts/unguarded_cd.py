#!/usr/bin/env python3
"""Finds a git change that runs after a `cd` whose failure nothing catches.

After `cd "$dir"; git checkout --orphan n`, a missing folder leaves the shell where it was, so git changes that repo.
"""

from __future__ import annotations

import json
import re
import sys

MESSAGE = """This command changes git after a `cd` that can fail unnoticed, so git could change the repo you started in.
Write `cd <folder> || exit 1`, or put `set -e` first, then run it again.
In a function or a loop, `|| return` and `|| continue` work too."""

WRITES = {
    *("add", "am", "apply", "checkout", "cherry-pick", "clean", "commit", "init", "merge", "mv", "pull", "push"),
    *("rebase", "reset", "restore", "revert", "rm", "switch", "symbolic-ref", "update-ref"),
}
# `git branch` and `git tag` also list. They change something when they get a name or one of these flags.
NAME_OR_WRITE_FLAG = re.compile(r"[^-]|-[acdfmsuCDFM]$|--(annotate|copy|delete|force|message|move|sign)")
LIST_FLAGS = {"-a", "-l", "-n", "-r", "--contains", "--format", "--list", "--merged", "--no-merged", "--points-at"}
# Folders that are always there.
SAFE_TARGETS = {"-", ".", "..", "~", "/", "$HOME", '"$HOME"'}
LEADING_WORDS = {"do", "then", "else", "{", "time", "command", "builtin", "env"}
STOPS = {"exit", "return", "continue", "break"}
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
REDIRECT = re.compile(r"\d*[<>]|&>")
HEREDOC = re.compile(r"<<(-?)\s*(['\"]?)([\w.-]+)\2")
TOKEN = re.compile(
    r"""(?P<word>(?:\\.|'[^']*'|"(?:\\.|[^"\\])*"|\$\{[^}]*\}|[<>]+&?|&>+|[^\s;&|()<>'"\\])+)"""
    r"""|(?P<op>&&|\|\||\|&|;;|[;&|()\n])|(?P<skip>.)""",
    re.DOTALL,
)


def drop_heredocs(command: str) -> str:
    """Remove the body of each heredoc: it is data, such as a script or a commit message."""
    kept: list[str] = []
    ends: list[tuple[str, bool]] = []
    for line in command.split("\n"):
        if ends:
            word, strips_tabs = ends[0]
            if (line.lstrip("\t") if strips_tabs else line) == word:
                ends.pop(0)
            continue
        kept.append(line)
        ends = [(match[3], bool(match[1])) for match in HEREDOC.finditer(line.replace("<<<", ""))]
    return "\n".join(kept)


def tokens(command: str) -> list[tuple[str, str]]:
    """Split COMMAND into words and operators, without comments."""
    found: list[tuple[str, str]] = []
    command = command.replace("\\\n", " ")
    position = 0
    while match := TOKEN.match(command, position):
        kind = match.lastgroup or ""
        position = match.end()
        if kind == "word" and match[0].startswith("#"):
            newline = command.find("\n", match.start())
            position = len(command) if newline < 0 else newline
        elif kind != "skip":
            found.append((kind, match[0]))
    return found


def program(words: list[str]) -> list[str]:
    """Drop what is not the program or its arguments: leading keywords and variables, and redirects."""
    start = 0
    while start < len(words) and (words[start] in LEADING_WORDS or ASSIGNMENT.match(words[start])):
        start += 1
    kept: list[str] = []
    is_file = False
    for word in words[start:]:
        if REDIRECT.match(word):
            is_file = word.endswith((">", "<"))
        elif is_file:
            is_file = False
        else:
            kept.append(word)
    return kept


def can_fail_cd(words: list[str]) -> bool:
    """Whether this is a `cd` to a folder that may be missing."""
    target = next((word for word in words[1:] if word == "-" or not word.startswith("-")), "~")
    return words[:1] == ["cd"] and target not in SAFE_TARGETS


def changes_git(words: list[str]) -> bool:
    """Whether this git command changes the repo of the current folder."""
    if words[:1] != ["git"]:
        return False
    args = iter(words[1:])
    for arg in args:
        if arg == "-C" or arg.startswith(("--git-dir", "--work-tree")):
            return False
        if arg == "-c":
            next(args, None)
        elif not arg.startswith("-"):
            rest = list(args)
            if arg == "stash":
                return rest[:1] not in (["list"], ["show"])
            if arg in {"branch", "tag"}:
                lists = any(word.split("=")[0] in LIST_FLAGS for word in rest if arg == "branch" or word != "-a")
                return not lists and any(NAME_OR_WRITE_FLAG.match(word) for word in rest)
            return arg in WRITES
    return False


def sets_errexit(words: list[str]) -> bool:
    """Whether this is `set -e`, in any spelling."""
    return words[:1] == ["set"] and any(re.match(r"-[a-z]*e|errexit$", word) for word in words[1:])


class Scope:
    """What one shell or subshell knows about its folder."""

    def __init__(self, parent: Scope | None = None) -> None:
        """Start as a copy of PARENT, as a subshell does."""
        self.errexit = parent.errexit if parent else False
        # A `cd` in an earlier statement could have failed.
        self.lost = parent.lost if parent else False
        # A `cd` in this statement could have failed: `&&` still protects what follows it.
        self.pending = False
        self.after_or = False
        # Inside the braces of `cd x || { echo missing; exit 1; }`.
        self.in_handler = False

    def runs_after_failed_cd(self) -> bool:
        """Whether the next command runs when the `cd` failed."""
        # In `cd a; cd b && git commit`, git runs only when the second `cd` worked.
        if self.pending:
            return self.after_or or self.in_handler
        return self.lost

    def run(self, words: list[str]) -> bool:
        """Take in one command, and return whether it changes git after a `cd` that could have failed."""
        if self.pending and self.after_or and words[0] == "{":
            self.in_handler = True
        command = program(words)
        if changes_git(command) and self.runs_after_failed_cd():
            return True
        if sets_errexit(command):
            self.errexit = True
        elif command[:1] and command[0] in STOPS and self.pending and self.runs_after_failed_cd():
            self.pending = self.lost = False
        elif can_fail_cd(command) and not self.errexit:
            self.pending = True
        if words[0] == "}":
            self.in_handler = False
        self.after_or = False
        return False

    def end_statement(self) -> None:
        """Let go of the protection that `&&` gave, unless the statement goes on."""
        if not self.after_or and not self.in_handler:
            self.lost = self.lost or self.pending
            self.pending = False


def finds_unguarded_change(command: str) -> bool:
    """Whether COMMAND changes git after a `cd` whose failure nothing catches."""
    scopes = [Scope()]
    words: list[str] = []
    for kind, text in [*tokens(drop_heredocs(command)), ("op", "\n")]:
        if kind == "word":
            words.append(text)
            continue
        if words and scopes[-1].run(words):
            return True
        words = []
        if text == "(":
            scopes.append(Scope(scopes[-1]))
        elif text == ")" and len(scopes) > 1:
            scopes.pop()
        elif text == "||":
            scopes[-1].after_or = True
        elif text in {";", ";;", "&", "\n"}:
            scopes[-1].end_statement()
    return False


def main() -> int:
    """Read the hook's JSON on stdin, and refuse the command with exit code 2."""
    command = json.load(sys.stdin).get("tool_input", {}).get("command") or ""
    if not finds_unguarded_change(command):
        return 0
    print(MESSAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
