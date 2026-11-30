"""Tests for playwright's publish-jira.sh: each stop prints why on the JIRA= line, with no network."""

import os
import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def skills(tmp_path: Path) -> Path:
    """Build the installed layout, where playwright/ and jira/ sit side by side."""
    root = tmp_path / "skills"
    shutil.copytree(REPO / "skills/verify/playwright", root / "playwright")
    shutil.copytree(REPO / "skills/plan/jira", root / "jira")
    return root


def fake_curl(tmp_path: Path, script: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(f"#!/bin/sh\n{script}\n")
    curl.chmod(0o755)
    return bin_dir


def publish_jira(skills: Path, tmp_path: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(skills / "playwright/publish/publish-jira.sh"), "DEV-1", str(tmp_path)],
        check=False,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )


def auth_env(bin_dir: Path) -> dict[str, str]:
    return {
        **os.environ,
        "ATLASSIAN_API_TOKEN": "token",
        "ATLASSIAN_EMAIL": "me@example.com",
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
    }


def test_skips_without_a_token(skills: Path, tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "ATLASSIAN_API_TOKEN"}

    result = publish_jira(skills, tmp_path, env)

    assert result.returncode == 1
    assert result.stdout.splitlines() == ["JIRA=skipped: ATLASSIAN_API_TOKEN is not set", "ATTACHED=none", "ZIP_ID="]


def test_reports_the_step_that_failed(skills: Path, tmp_path: Path) -> None:
    bin_dir = fake_curl(tmp_path, "exit 7")

    result = publish_jira(skills, tmp_path, auth_env(bin_dir))

    assert result.returncode == 1
    assert result.stdout.splitlines()[0] == "JIRA=skipped: couldn't read DEV-1"


def test_reports_a_later_step_once_reading_works(skills: Path, tmp_path: Path) -> None:
    bin_dir = fake_curl(tmp_path, 'printf \'{"fields":{"attachment":[]}}\\n200\'')

    result = publish_jira(skills, tmp_path, auth_env(bin_dir))

    assert result.returncode == 1
    assert result.stdout.splitlines()[0] == "JIRA=failed: writeup.ts or pandoc"
