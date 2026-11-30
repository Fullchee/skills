import io
import subprocess
import sys

import pytest

from tests.script_loader import REPO, load_script

SCRIPT = "skills/plan/repro/scripts/verdict.py"
verdict = load_script(SCRIPT)


@pytest.mark.parametrize(
    ("verdicts", "expected"),
    [
        (["✅", "⚠️", "🐞"], "🐞"),
        (["🐞", "⏭️"], "🐞"),
        (["✅", "✅"], "✅"),
        (["✅", "⏭️"], "✅"),
        (["✅", "⚠️"], "⚠️"),
        (["⚠️", "⏭️"], "⚠️"),
        (["⏭️", "⏭️"], "⏭️"),
    ],
)
def test_overall(verdicts: list[str], expected: str) -> None:
    assert verdict.overall(verdicts) == expected


def test_overall_rejects_empty() -> None:
    with pytest.raises(ValueError, match="no verdicts"):
        verdict.overall([])


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("🐞", "🐞"),
        (" ⚠ ", "⚠️"),
        ("⏭", "⏭️"),
        ("Not-Reproduced", "✅"),
        ("skipped", "⏭️"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert verdict.normalize(raw) == expected


@pytest.mark.parametrize(
    ("argv", "stdin", "expected"),
    [
        (["✅", "reproduced"], "", "VERDICT=🐞\nLABEL=Reproduced\nPUBLISH=yes\n"),
        (["-"], '["✅", {"verdict": "⏭️"}]', "VERDICT=✅\nLABEL=Not reproduced\nPUBLISH=yes\n"),
        (["-"], '[{"verdict": "⚠️"}]', "VERDICT=⚠️\nLABEL=Inconclusive\nPUBLISH=yes\n"),
        (["⏭️"], "", "VERDICT=⏭️\nLABEL=Skipped\nPUBLISH=no\n"),
    ],
)
def test_main_prints_verdict(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str], stdin: str, expected: str
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))

    assert verdict.main(argv) == 0
    assert capsys.readouterr().out == expected


@pytest.mark.parametrize(
    ("argv", "stdin", "error"),
    [
        (["maybe"], "", "unknown verdict: 'maybe'"),
        (["-"], "[]", "no verdicts given"),
        (["-"], "not json", "Expecting value"),
        (["-"], '{"verdict": "✅"}', "JSON input must be a list"),
        (["-"], '[{"status": "✅"}]', "'verdict'"),
        (["-"], "[3]", "'int' object has no attribute 'strip'"),
    ],
)
def test_main_rejects_bad_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str], stdin: str, error: str
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))

    assert verdict.main(argv) == 2
    assert error in capsys.readouterr().err


def test_runs_as_script() -> None:
    result = subprocess.run([sys.executable, str(REPO / SCRIPT), "✅", "⏭️"], capture_output=True, text=True, check=True)

    assert result.stdout.splitlines()[0] == "VERDICT=✅"
