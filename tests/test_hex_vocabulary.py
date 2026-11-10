import json

from tests.script_loader import load_script

vocab = load_script("skills/build/hex-vocabulary/scripts/add_vocabulary.py")


def test_adds_new_term():
    settings = {"vocabulary": [{"term": "chezmoi", "sounds_like": []}]}
    assert vocab.add_term(settings, "herdr", ["herder"]) == "added herdr: sounds like herder"
    assert settings["vocabulary"][-1] == {"term": "herdr", "sounds_like": ["herder"]}


def test_adds_term_without_sounds_like():
    settings = {"vocabulary": []}
    assert vocab.add_term(settings, "Sophos", []) == "added Sophos"


def test_creates_vocabulary_list_when_missing():
    settings = {}
    vocab.add_term(settings, "Sophos", [])
    assert settings["vocabulary"] == [{"term": "Sophos", "sounds_like": []}]


def test_merges_new_sounds_like_into_existing_term():
    settings = {"vocabulary": [{"term": "herdr", "sounds_like": ["herder"]}]}
    msg = vocab.add_term(settings, "herdr", ["herder", "hurdur"])
    assert msg == "updated herdr: sounds like hurdur"
    assert settings["vocabulary"] == [{"term": "herdr", "sounds_like": ["herder", "hurdur"]}]


def test_leaves_existing_term_unchanged():
    settings = {"vocabulary": [{"term": "herdr", "sounds_like": ["herder"]}]}
    assert vocab.add_term(settings, "herdr", ["herder"]) == "unchanged herdr: already present"


def test_main_writes_hex_format(tmp_path, capsys):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"volume": 1.0, "vocabulary": []}, indent=2) + "\n")
    assert vocab.main(["x", str(path), "Justfile", "just file"]) == 0
    assert capsys.readouterr().out == "added Justfile: sounds like just file\n"
    expected = {"volume": 1.0, "vocabulary": [{"term": "Justfile", "sounds_like": ["just file"]}]}
    assert path.read_text() == json.dumps(expected, indent=2) + "\n"


def test_main_rejects_missing_term(tmp_path):
    assert vocab.main(["x", str(tmp_path / "settings.json")]) == 2
