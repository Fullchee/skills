"""Tests for repro's publish.sh: each stop prints why on the JIRA= line, with no network."""

import os
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path

SCRIPT = REPO / "skills/plan/repro/publish.sh"


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "repro.md").write_text("# Repro\n")
    return tmp_path


def publish(checkout: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPT), "DEV-1", "repro.md"], check=False, cwd=checkout, env=env, capture_output=True, text=True
    )


def test_skips_without_a_token(checkout: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "ATLASSIAN_API_TOKEN"}

    result = publish(checkout, env)

    assert result.returncode != 0
    assert result.stdout.splitlines() == ["JIRA=skipped: ATLASSIAN_API_TOKEN is not set", "ATTACHED=none"]


def test_reports_the_step_that_failed(checkout: Path) -> None:
    bin_dir = checkout / "bin"
    bin_dir.mkdir()
    (bin_dir / "pandoc").write_text("#!/bin/sh\nexit 7\n")
    (bin_dir / "pandoc").chmod(0o755)
    env = {
        **os.environ,
        "ATLASSIAN_API_TOKEN": "token",
        "ATLASSIAN_EMAIL": "me@example.com",
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
    }

    result = publish(checkout, env)

    assert result.returncode != 0
    assert result.stdout.splitlines() == ["JIRA=failed: pandoc", "ATTACHED=none"]


def test_stops_on_a_linked_image_that_is_missing(checkout: Path) -> None:
    (checkout / "repro.md").write_text("![shot](./1-a.png)\n")
    env = {**os.environ, "ATLASSIAN_API_TOKEN": "token", "ATLASSIAN_EMAIL": "me@example.com"}

    result = publish(checkout, env)

    assert result.stdout.splitlines()[0].startswith("JIRA=failed: the write-up links ./1-a.png")
