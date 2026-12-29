from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from pathlib import Path

vocab = load_script("skills/build/hex-vocabulary/scripts/add_vocabulary.py")


def test_parses_replace_phrase() -> None:
    assert vocab.parse_rules("replace work tree with worktree") == [("work tree", "worktree")]


def test_parses_replace_phrase_case_insensitively() -> None:
    assert vocab.parse_rules("Replace Fulci with Fullchee") == [("Fulci", "Fullchee")]


def test_strips_quotes_around_phrases() -> None:
    assert vocab.parse_rules("""replace "quad hooks" with 'claude hooks'""") == [("quad hooks", "claude hooks")]


def test_rejects_phrase_without_replace_with() -> None:
    with pytest.raises(ValueError, match='expected "replace <misheard> with <term>"'):
        vocab.parse_rules("worktree")


def test_parses_rules_joined_by_and() -> None:
    assert vocab.parse_rules("replace claw.md with CLAUDE.md and agents.md with AGENTS.md") == [
        ("claw.md", "CLAUDE.md"),
        ("agents.md", "AGENTS.md"),
    ]


def test_parses_repeated_replace_after_and() -> None:
    assert vocab.parse_rules("replace herder with herdr and replace so foss with Sophos") == [
        ("herder", "herdr"),
        ("so foss", "Sophos"),
    ]


def test_keeps_and_inside_a_misheard_phrase() -> None:
    assert vocab.parse_rules("replace rock and roll with rock'n'roll") == [("rock and roll", "rock'n'roll")]


def test_keeps_and_inside_a_term() -> None:
    assert vocab.parse_rules("replace pb and j with PB and J") == [("pb and j", "PB and J")]


def test_rejects_phrase_without_leading_replace() -> None:
    with pytest.raises(ValueError, match='expected "replace <misheard> with <term>"'):
        vocab.parse_rules("herder with herdr")


def test_adds_new_rule() -> None:
    settings = {"vocabulary": [{"term": "chezmoi", "sounds_like": []}]}
    assert vocab.add_rule(settings, "work tree", "worktree") == "added work tree -> worktree"
    assert settings["vocabulary"][-1] == {"term": "worktree", "sounds_like": ["work tree"]}


def test_creates_vocabulary_list_when_missing() -> None:
    settings: dict[str, list[object]] = {}
    vocab.add_rule(settings, "herder", "herdr")
    assert settings["vocabulary"] == [{"term": "herdr", "sounds_like": ["herder"]}]


def test_merges_misheard_into_existing_term() -> None:
    settings = {"vocabulary": [{"term": "herdr", "sounds_like": ["herder"]}]}
    assert vocab.add_rule(settings, "hurdur", "herdr") == "updated hurdur -> herdr"
    assert settings["vocabulary"] == [{"term": "herdr", "sounds_like": ["herder", "hurdur"]}]


def test_upgrades_bare_string_term() -> None:
    settings = {"vocabulary": ["Sophos"]}
    assert vocab.add_rule(settings, "so foss", "Sophos") == "updated so foss -> Sophos"
    assert settings["vocabulary"] == [{"term": "Sophos", "sounds_like": ["so foss"]}]


def test_skips_other_bare_strings() -> None:
    settings = {"vocabulary": ["chezmoi"]}
    assert vocab.add_rule(settings, "work tree", "worktree") == "added work tree -> worktree"
    assert settings["vocabulary"][0] == "chezmoi"


def test_leaves_existing_rule_unchanged() -> None:
    settings = {"vocabulary": [{"term": "herdr", "sounds_like": ["herder"]}]}
    assert vocab.add_rule(settings, "herder", "herdr") == "unchanged herder -> herdr: already present"


def test_main_writes_hex_format(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"volume": 1.0, "vocabulary": []}, indent=2) + "\n")
    assert vocab.main(["x", str(path), "replace", "work", "tree", "with", "worktree"]) == 0
    assert capsys.readouterr().out == "added work tree -> worktree\n"
    expected = {"volume": 1.0, "vocabulary": [{"term": "worktree", "sounds_like": ["work tree"]}]}
    assert path.read_text() == json.dumps(expected, indent=2) + "\n"


def test_main_rejects_bad_phrase(tmp_path: Path) -> None:
    assert vocab.main(["x", str(tmp_path / "settings.json"), "worktree"]) == 2


def test_main_adds_each_joined_rule(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"vocabulary": []}, indent=2) + "\n")
    assert vocab.main(["x", str(path), "replace claw.md with CLAUDE.md and agents.md with AGENTS.md"]) == 0
    assert capsys.readouterr().out == "added claw.md -> CLAUDE.md\nadded agents.md -> AGENTS.md\n"
    assert json.loads(path.read_text())["vocabulary"] == [
        {"term": "CLAUDE.md", "sounds_like": ["claw.md"]},
        {"term": "AGENTS.md", "sounds_like": ["agents.md"]},
    ]
