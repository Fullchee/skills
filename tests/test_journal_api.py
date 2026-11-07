"""Tests for the journal skill's API script, with fake cloudflared and curl so nothing reaches the network."""

import os
import subprocess
from pathlib import Path

import pytest

from tests.script_loader import REPO

SCRIPT = REPO / "skills/plan/journal/scripts/journal-api.sh"

FAKE_CLOUDFLARED = """#!/usr/bin/env bash
echo "$@" >> "$CALLS"
[[ "$1 $2" == "access token" && ! -f "$LOGGED_OUT" ]] && echo tok && exit 0
[[ "$1 $2" == "access login" ]] && rm -f "$LOGGED_OUT" && exit 0
exit 1
"""

# Mimics curl's `-w` trailer: the body, then a line with the status and content type.
FAKE_CURL = """#!/usr/bin/env bash
echo "$@" >> "$CALLS"
printf '%s\\n%s' "$BODY" "$TRAILER"
"""


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in [("cloudflared", FAKE_CLOUDFLARED), ("curl", FAKE_CURL)]:
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    return {
        **os.environ,
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CALLS": str(tmp_path / "calls"),
        "LOGGED_OUT": str(tmp_path / "logged-out"),
        "BODY": '{"id":1}',
        "TRAILER": "201 application/json",
    }


def run(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True
    )


def test_wrong_argument_count_prints_usage():
    result = run(dict(os.environ))
    assert (result.returncode, "Usage:" in result.stderr) == (2, True)


def test_success_prints_status_and_body_and_sends_the_token(env):
    result = run(env, "POST", "/api/check-ins", '{"score": 5}')
    assert (result.returncode, result.stdout) == (0, 'HTTP 201\n{"id":1}\n')
    assert "cf-access-token: tok" in Path(env["CALLS"]).read_text()


@pytest.mark.parametrize(
    ("trailer", "message"),
    [
        pytest.param("400 application/json", "", id="api_error"),
        pytest.param("200 text/html", "Access rejected the token", id="access_login_page"),
    ],
)
def test_failure_exits_nonzero(env, trailer, message):
    result = run({**env, "TRAILER": trailer}, "GET", "/api/habits")
    assert (result.returncode, message in result.stderr) == (1, True)


def test_expired_session_logs_in_before_calling(env):
    Path(env["LOGGED_OUT"]).touch()
    result = run(env, "GET", "/api/habits")
    assert result.returncode == 0, result.stderr
    assert "access login --quiet" in Path(env["CALLS"]).read_text()
