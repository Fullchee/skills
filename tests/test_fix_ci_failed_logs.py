from __future__ import annotations

import json
import runpy
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from collections.abc import Callable

fl = load_script("skills/review/fix-ci/scripts/failed_logs.py")
FIXTURES = REPO / "tests/fixtures/fix-ci"
CHECKS = json.loads((FIXTURES / "checks.json").read_text())
CB_REGIONAL, CB_GLOBAL, GHA_JOB, GHA_RUN, TRIGGER, OTHER, OK = CHECKS
BUILD_REGIONAL = "0a1b2c3d-1111-2222-3333-444455556666"
BUILD_GLOBAL = "9f8e7d6c-1111-2222-3333-444455556666"
PR_CHECKS = ("gh", "pr", "checks", "--json", "name,state,link,workflow")
AUTH = ("gcloud", "auth", "print-access-token")
PROJECT = ("gcloud", "projects", "describe", "123456", "--format=value(projectId)")
DESCRIBE: dict[str, object] = {
    "status": "FAILURE",
    "failureInfo": {"detail": "Build step failure"},
    "steps": [{"id": "setup", "status": "SUCCESS"}, {"id": "test", "status": "FAILURE"}],
}


Cmd = tuple[str, ...]
Answer = tuple[int, str, str]
Table = dict[Cmd, Answer]


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def describe_cmd(build: str, *scope: str) -> Cmd:
    return ("gcloud", "builds", "describe", build, "--project=proj", *scope, "--format=json")


def log_cmd(build: str, *scope: str) -> Cmd:
    return ("gcloud", "builds", "log", build, "--project=proj", *scope)


class FakeRun:
    """Answers commands from a table; (code, stdout, stderr) per command tuple."""

    def __init__(self, table: Table) -> None:
        self.table = table
        self.calls: list[Cmd] = []

    def __call__(self, cmd: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(cmd))
        code, out, err = self.table[tuple(cmd)]
        return subprocess.CompletedProcess(cmd, code, out, err)


def ok(out: str = "") -> Answer:
    return (0, out, "")


def fail(err: str) -> Answer:
    return (1, "", err)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Callable[[Table], FakeRun]:
    def install(table: Table) -> FakeRun:
        f = FakeRun(table)
        monkeypatch.setattr(fl, "run", f)
        return f

    return install


@pytest.mark.parametrize(
    ("check", "expected"),
    [
        (
            CB_REGIONAL,
            {"kind": "cloud_build", "build_id": BUILD_REGIONAL, "project_number": "123456", "region": "us-central1"},
        ),
        (CB_GLOBAL, {"kind": "cloud_build", "build_id": BUILD_GLOBAL, "project_number": "123456", "region": None}),
        (
            {"link": "https://x/cloud-build/builds;region=global/b1?a=1&project=9"},
            {"kind": "cloud_build", "build_id": "b1", "project_number": "9", "region": None},
        ),
        (GHA_JOB, {"kind": "github_actions", "run_id": "42", "job_id": "777"}),
        (GHA_RUN, {"kind": "github_actions", "run_id": "43", "job_id": None}),
        (TRIGGER, {"kind": "trigger"}),
        ({"link": "https://app.circleci.com/workflow/8540dd05/job/84d3ecc2"}, {"kind": "circleci"}),
        # Some CircleCI statuses, such as serial-group locks, link to the workflow.
        ({"link": "https://app.circleci.com/workflow/8540dd05"}, {"kind": "circleci"}),
        (OTHER, {"kind": "unknown"}),
    ],
)
def test_classify(check: dict[str, str], expected: dict[str, str | None]) -> None:
    assert fl.classify(check["link"]) == expected


def test_failed_checks_keeps_failure_and_error() -> None:
    assert OK not in fl.failed_checks(CHECKS)
    assert len(fl.failed_checks(CHECKS)) == len(CHECKS) - 1


@pytest.mark.parametrize(
    ("log", "anchor", "absent"),
    [
        # Vitest: skip the stderr "Error:" noise and anchor on FAIL.
        ("vitest.log", "FAIL src/Button.test.tsx", "RUN"),
        ("cloud-build.log", "Traceback (most recent call last)", "setup 0"),
        ("actions.log", "FAILED tests/test_x.py", None),
        # pytest: skip ERROR logs and tracebacks from passing tests and anchor on the summary.
        ("pytest.log", "short test summary info", "Signup link rejected"),
    ],
)
def test_excerpt_anchors_on_first_real_error(log: str, anchor: str, absent: str | None) -> None:
    text, index = fl.excerpt(fixture(log))
    assert index is not None
    lines = text.splitlines()
    assert "\x1b" not in text
    assert anchor in lines[min(index, fl.CONTEXT_BEFORE)]
    assert len(lines) <= fl.CONTEXT_BEFORE + fl.CONTEXT_AFTER + 1
    if absent is not None:
        assert absent not in text


@pytest.mark.parametrize(
    ("lines", "anchor"),
    [
        (["vitest run", "x", " Failed Tests 2 ", " FAIL a.test.ts"], 2),
        (["Test Files  1 failed (1)"], 0),
    ],
)
def test_vitest_anchor_order(lines: list[str], anchor: int) -> None:
    assert fl.anchor_line(lines) == anchor


@pytest.mark.parametrize(
    ("lines", "anchor"),
    [
        (["ERROR noise", "x FAILED [ 4%]", "=== short test summary info ===", "FAILED t.py::x"], 2),
        (["ERROR noise", "tests/t.py::x FAILED [ 4%]", "===== 1 failed, 2 passed in 1s ====="], 1),
    ],
)
def test_pytest_anchor_order(lines: list[str], anchor: int) -> None:
    assert fl.anchor_line(lines) == anchor


def test_excerpt_without_error_returns_tail() -> None:
    log = "\n".join(f"line {i}" for i in range(50))
    text, index = fl.excerpt(log)
    assert index is None
    assert text.splitlines() == [f"line {i}" for i in range(30, 50)]


@pytest.mark.parametrize(
    ("describe", "step"),
    [
        (DESCRIBE, "test"),
        ({"steps": [{"name": "gcr.io/x", "status": "TIMEOUT"}]}, "gcr.io/x"),
        ({"steps": [{"id": "a", "status": "SUCCESS"}]}, None),
        ({}, None),
    ],
)
def test_failed_build_step(describe: dict[str, object], step: str | None) -> None:
    assert fl.failed_build_step(describe) == step


@pytest.mark.parametrize(
    ("log", "index", "step"),
    [
        ("job\tstep\tline\n", None, "job / step"),
        ("a\tb\tx\nc\td\ty\n", 1, "c / d"),
        ("no tabs\n", 0, None),
        ("", None, None),
    ],
)
def test_actions_step(log: str, index: int | None, step: str | None) -> None:
    assert fl.actions_step(log, index) == step


def test_project_id_is_cached_per_number(fake: Callable[[Table], FakeRun]) -> None:
    f = fake({PROJECT: ok("proj\n")})
    cache: dict[str, tuple[str | None, str | None]] = {}
    assert fl.project_id("123456", cache) == ("proj", None)
    assert fl.project_id("123456", cache) == ("proj", None)
    assert f.calls == [PROJECT]


def test_all_kinds_end_to_end(fake: Callable[[Table], FakeRun], tmp_path: Path) -> None:
    f = fake(
        {
            PR_CHECKS: (1, json.dumps(CHECKS), ""),
            AUTH: ok("token"),
            PROJECT: ok("proj\n"),
            describe_cmd(BUILD_REGIONAL, "--region=us-central1"): ok(json.dumps(DESCRIBE)),
            log_cmd(BUILD_REGIONAL, "--region=us-central1"): ok(fixture("vitest.log")),
            describe_cmd(BUILD_GLOBAL): ok(json.dumps({"status": "FAILURE", "steps": []})),
            log_cmd(BUILD_GLOBAL): ok(fixture("cloud-build.log")),
            ("gh", "run", "view", "--job", "777", "--log-failed"): ok(fixture("actions.log")),
            ("gh", "run", "view", "43", "--log-failed"): fail("HTTP 404"),
        }
    )
    result, code = fl.collect(None, tmp_path / "logs")
    assert code == 0
    assert result["status"] == "failures"
    assert result["skipped"] == ["cb-pending"]
    by_name = {e["name"]: e for e in result["checks"]}
    assert set(by_name) == {"cb-test", "cb-lint", "gha-test", "gha-run", "other"}

    cb = by_name["cb-test"]
    assert (cb["kind"], cb["build_status"], cb["detail"], cb["failed_step"]) == (
        "cloud_build",
        "FAILURE",
        "Build step failure",
        "test",
    )
    assert Path(cb["log_file"]) == tmp_path / "logs" / f"build-{BUILD_REGIONAL}.log"
    assert Path(cb["log_file"]).read_text() == fixture("vitest.log")
    assert "FAIL src/Button.test.tsx" in cb["error_excerpt"]

    assert by_name["cb-lint"]["detail"] is None
    assert "Traceback" in by_name["cb-lint"]["error_excerpt"]

    gha = by_name["gha-test"]
    assert gha["failed_step"] == "test / Run pytest"
    assert gha["log_file"].endswith("job-777.log")

    assert by_name["gha-run"]["fetch_error"] == "HTTP 404"
    assert by_name["gha-run"]["log_file"] is None
    assert by_name["other"]["kind"] == "unknown"
    assert f.calls.count(PROJECT) == 1


@pytest.mark.parametrize(
    "table",
    [
        {PROJECT: fail("PERMISSION_DENIED: project")},
        {PROJECT: ok("proj"), describe_cmd(BUILD_GLOBAL): fail("PERMISSION_DENIED: describe")},
        {
            PROJECT: ok("proj"),
            describe_cmd(BUILD_GLOBAL): ok(json.dumps(DESCRIBE)),
            log_cmd(BUILD_GLOBAL): fail("PERMISSION_DENIED: log"),
        },
    ],
    ids=["project", "describe", "log"],
)
def test_gcloud_errors_are_reported_per_check(fake: Callable[[Table], FakeRun], tmp_path: Path, table: Table) -> None:
    fake({PR_CHECKS: ok(json.dumps([CB_GLOBAL])), AUTH: ok(), **table})
    result, code = fl.collect(None, tmp_path)
    assert code == 0
    assert result["checks"][0]["fetch_error"].startswith("PERMISSION_DENIED")


def test_no_failures(fake: Callable[[Table], FakeRun], tmp_path: Path) -> None:
    f = fake({PR_CHECKS: ok(json.dumps([OK, TRIGGER]))})
    assert fl.collect(None, tmp_path) == ({"status": "no_failures", "pending": [], "skipped": ["cb-pending"]}, 0)
    assert AUTH not in f.calls


def test_no_failures_names_running_checks(fake: Callable[[Table], FakeRun], tmp_path: Path) -> None:
    running = [{**OK, "name": "build", "state": "IN_PROGRESS"}, {**OK, "name": "lint", "state": "QUEUED"}]
    fake({PR_CHECKS: (8, json.dumps([OK, *running]), "")})
    result, _ = fl.collect(None, tmp_path)
    assert result["pending"] == ["build", "lint"]


def test_auth_required_runs_nothing_else(fake: Callable[[Table], FakeRun], tmp_path: Path) -> None:
    f = fake({PR_CHECKS: ok(json.dumps([CB_GLOBAL])), AUTH: fail("not logged in")})
    result, code = fl.collect(None, tmp_path)
    assert code == fl.EXIT_AUTH
    assert result["status"] == "gcloud_auth_required"
    assert "! gcloud auth login" in result["message"]
    assert f.calls == [PR_CHECKS, AUTH]


def test_actions_only_skips_gcloud_auth(fake: Callable[[Table], FakeRun], tmp_path: Path) -> None:
    f = fake(
        {
            ("gh", "pr", "checks", "12", "--json", "name,state,link,workflow"): ok(json.dumps([GHA_RUN])),
            ("gh", "run", "view", "43", "--log-failed"): ok(fixture("actions.log")),
        }
    )
    result, _ = fl.collect("12", tmp_path)
    assert result["checks"][0]["log_file"] == str(tmp_path / "run-43.log")
    assert AUTH not in f.calls


@pytest.mark.parametrize(
    ("out", "err", "status"),
    [
        ("", 'no pull requests found for branch "x"', "no_pr"),
        ("", "HTTP 502", "gh_error"),
        ("not json", "", "gh_error"),
    ],
)
def test_gh_error(fake: Callable[[Table], FakeRun], tmp_path: Path, out: str, err: str, status: str) -> None:
    fake({PR_CHECKS: (1, out, err)})
    result, code = fl.collect(None, tmp_path)
    assert code == fl.EXIT_GH_ERROR
    assert result == {"status": status, "message": err or out}


@pytest.mark.parametrize(
    ("env", "argv", "expected"),
    [
        ({"TMPDIR": "ENV"}, [], "ENV"),
        ({}, [], "/tmp"),
        ({}, ["--out-dir", "ARG"], "ARG"),
    ],
)
def test_main_prints_json_and_returns_code(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    env: dict[str, str],
    argv: list[str],
    expected: str,
) -> None:
    monkeypatch.delenv("TMPDIR", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, str(tmp_path / v))
    seen: dict[str, tuple[str | None, Path]] = {}

    def collect(pr: str | None, out_dir: Path) -> tuple[dict[str, object], int]:
        seen["args"] = (pr, out_dir)
        return {"status": "no_failures", "skipped": []}, 0

    monkeypatch.setattr(fl, "collect", collect)
    argv = [a if a != "ARG" else str(tmp_path / "ARG") for a in argv]
    assert fl.main(["7", *argv]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "no_failures"
    want = Path("/tmp") if expected == "/tmp" else tmp_path / expected
    assert seen["args"] == ("7", want)


def test_run_calls_subprocess() -> None:
    assert fl.run(["true"]).returncode == 0


def test_script_runs_as_executable() -> None:
    path = REPO / "skills/review/fix-ci/scripts/failed_logs.py"
    r = subprocess.run([str(path), "--help"], check=False, capture_output=True, text=True)
    assert r.returncode == 0
    assert "gcloud auth login" in r.stdout


def test_dunder_main_exits_with_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["failed_logs.py", "--help"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO / "skills/review/fix-ci/scripts/failed_logs.py"), run_name="__main__")
    assert exc.value.code == 0
