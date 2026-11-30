import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO, run_bash

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

SCRIPT = "skills/build/handoff-zed/scripts/open-zed.sh"
DOC = "/tmp/handoff 1.md"
URL = "zed://agent?prompt=Read%20%2Ftmp%2Fhandoff%201.md%20and%20continue%20the%20work%20it%20describes."


def fake(bin_dir: Path, name: str, exit_code: int = 0, output: str = "") -> None:
    """Log argv and stdin to <bin>/<name>.log, then exit. Builtins only: PATH holds just the fakes."""
    tool = bin_dir / name
    tool.write_text(
        "#!/bin/bash\n"
        'IFS= read -r -d "" stdin\n'
        f'{{ printf "%s\\n" "$*"; printf %s "$stdin"; }} > "{bin_dir}/{name}.log"\n'
        f"printf %s '{output}'\n"
        f"exit {exit_code}\n"
    )
    tool.chmod(0o755)


def run(
    bin_dir: Path, *args: str, cwd: Path | None = None, env: Mapping[str, str] = {}
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/bash", str(REPO / SCRIPT), *args],
        check=False,
        env={"PATH": str(bin_dir), **env},
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def bin_dir(tmp_path: Path) -> Path:
    d = tmp_path / "bin"
    d.mkdir()
    return d


@pytest.mark.parametrize(
    ("env", "opener", "copier", "copier_args"),
    [
        ({"HANDOFF_OS": "Darwin"}, "open", "pbcopy", ""),
        ({"HANDOFF_OS": "Linux", "WAYLAND_DISPLAY": "wayland-0"}, "xdg-open", "wl-copy", ""),
        ({"HANDOFF_OS": "Linux"}, "xdg-open", "xclip", "-selection clipboard"),
    ],
)
def test_opens_url_and_copies_path(
    bin_dir: Path, env: dict[str, str], opener: str, copier: str, copier_args: str
) -> None:
    fake(bin_dir, opener)
    fake(bin_dir, copier)

    result = run(bin_dir, DOC, env=env)

    assert result.returncode == 0
    assert result.stdout.splitlines() == [DOC, "OPENED=yes", "COPIED=yes"]
    assert (bin_dir / f"{opener}.log").read_text() == URL + "\n"
    assert (bin_dir / f"{copier}.log").read_text() == f"{copier_args}\n{DOC}"


def test_detects_os_with_uname(bin_dir: Path) -> None:
    fake(bin_dir, "uname", output="Darwin")
    fake(bin_dir, "open")
    fake(bin_dir, "pbcopy")

    assert run(bin_dir, DOC).stdout.splitlines() == [DOC, "OPENED=yes", "COPIED=yes"]


@pytest.mark.parametrize(
    ("os_name", "tools", "expected"),
    [
        ("Darwin", {}, ["OPENED=no (open not found)", "COPIED=no (pbcopy not found)"]),
        ("Darwin", {"open": 1, "pbcopy": 1}, ["OPENED=no (open failed)", "COPIED=no (pbcopy failed)"]),
        ("Plan9", {}, ["OPENED=no (unsupported OS)", "COPIED=no (unsupported OS)"]),
    ],
)
def test_reports_missing_or_failing_tools_and_keeps_going(
    bin_dir: Path, os_name: str, tools: dict[str, int], expected: list[str]
) -> None:
    for name, code in tools.items():
        fake(bin_dir, name, exit_code=code)

    result = run(bin_dir, DOC, env={"HANDOFF_OS": os_name})

    assert result.returncode == 0
    assert result.stdout.splitlines() == [DOC, *expected]


def test_resolves_relative_path(bin_dir: Path, tmp_path: Path) -> None:
    result = run(bin_dir, "notes.md", cwd=tmp_path, env={"HANDOFF_OS": "Plan9"})

    assert result.stdout.splitlines()[0] == f"{tmp_path}/notes.md"


def test_requires_doc_path(bin_dir: Path) -> None:
    result = run(bin_dir)

    assert result.returncode != 0
    assert "usage: open-zed.sh <DOC_PATH>" in result.stderr


def test_url_encodes_multibyte_as_utf8_bytes() -> None:
    result = run_bash(SCRIPT, 'zed_url "/tmp/é~a_b-c.md"')

    assert result.stdout == (
        "zed://agent?prompt=Read%20%2Ftmp%2F%C3%A9~a_b-c.md%20and%20continue%20the%20work%20it%20describes."
    )
