#!/usr/bin/env python3
"""Fetch the logs of a PR's failed checks and cut the first real error out of each.

Usage:
  failed_logs.py [PR] [--out-dir DIR]   # PR: number or URL; default: this branch's PR

Prints one JSON object to stdout:
  {"status": "no_failures", "pending": [...], "skipped": [...]}
  {"status": "failures", "checks": [ENTRY, ...], "skipped": [...]}
  {"status": "gcloud_auth_required", "message": "..."}   # exit 3
  {"status": "no_pr", "message": "..."}                  # exit 2
  {"status": "gh_error", "message": "..."}               # exit 2

ENTRY keys: name, link, kind (cloud_build | github_actions | circleci | unknown), failed_step,
build_status, detail, error_excerpt, log_file, fetch_error. Keys that don't apply are null.
A circleci entry carries no log: the circleci:fix-run skill reads it from the link.
skipped lists failed checks whose link is a trigger page (/triggers/edit/), not a build.
pending lists checks that are still running.

Logs are saved to DIR (default ${TMPDIR:-/tmp}) as build-<BUILD_ID>.log, run-<RUN_ID>.log
or job-<JOB_ID>.log. A gcloud or gh error on one check, such as PERMISSION_DENIED, lands
in that entry's fetch_error; the other checks still run.

A regional build link (builds;region=R/) adds --region=R to the gcloud calls. gcloud auth is
checked only when a Cloud Build check failed.

Never runs `gcloud auth login`: it opens a browser, so only a human can finish it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional, cast

EXIT_GH_ERROR = 2
EXIT_AUTH = 3
AUTH_MESSAGE = "gcloud is not logged in. Ask the human to run `! gcloud auth login`, then rerun this script."
FAILED_STATES = {"FAILURE", "ERROR"}
PENDING_STATES = {"PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED", "EXPECTED"}
NO_PR_RE = re.compile(r"no pull requests? found", re.IGNORECASE)
CONTEXT_BEFORE = 5
CONTEXT_AFTER = 15

CLOUD_BUILD_RE = re.compile(r"/cloud-build/builds(?:;region=([\w-]+))?/([\w-]+)\?(?:[^#]*&)?project=(\d+)")
ACTIONS_RE = re.compile(r"/actions/runs/(\d+)(?:/job/(\d+))?")
CIRCLECI_RE = re.compile(r"^https://(?:app\.)?circleci\.com/")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
VITEST_SIGNS_RE = re.compile(r"\bvitest\b|Test Files\s+\d+ failed|Failed Tests \d+", re.IGNORECASE)
VITEST_ANCHORS = (re.compile(r"Failed Tests"), re.compile(r"\bFAIL\b"), re.compile(r"Test Files"))
PYTEST_SIGNS_RE = re.compile(r"short test summary info|test session starts|=+ .*\b\d+ (failed|passed)\b")
PYTEST_ANCHORS = (re.compile(r"short test summary info"), re.compile(r"\bFAILED\b"))
ERROR_RE = re.compile(
    r"Traceback \(most recent call last\)|\bERROR\b|\b\w*Error:|\berror:|\bFAILED\b|exit status [1-9]|exit code [1-9]"
)


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True)


def classify(link: str) -> dict[str, Any]:
    """Return the check kind and the ids its link carries."""
    if "/triggers/edit/" in link:
        return {"kind": "trigger"}
    if m := CLOUD_BUILD_RE.search(link):
        region = m.group(1) if m.group(1) not in (None, "global") else None
        return {"kind": "cloud_build", "build_id": m.group(2), "project_number": m.group(3), "region": region}
    if m := ACTIONS_RE.search(link):
        return {"kind": "github_actions", "run_id": m.group(1), "job_id": m.group(2)}
    if CIRCLECI_RE.search(link):
        return {"kind": "circleci"}
    return {"kind": "unknown"}


def failed_checks(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for c in checks if c.get("state") in FAILED_STATES]


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def anchors(lines: list[str]) -> tuple[re.Pattern[str], ...]:
    """Test runners log `ERROR` and tracebacks from passing tests, so anchor on their failure summary."""
    if any(VITEST_SIGNS_RE.search(line) for line in lines):
        return VITEST_ANCHORS
    if any(PYTEST_SIGNS_RE.search(line) for line in lines):
        return PYTEST_ANCHORS
    return (ERROR_RE,)


def anchor_line(lines: list[str]) -> int | None:
    """Index of the first real error line, or None when nothing looks like one."""
    patterns = anchors(lines)
    for pattern in patterns:
        for i, line in enumerate(lines):
            if pattern.search(line):
                return i
    return None


def excerpt(log: str) -> tuple[str, int | None]:
    """About 20 lines around the first real error; the log's tail when none is found."""
    lines = strip_ansi(log).splitlines()
    i = anchor_line(lines)
    if i is None:
        return "\n".join(lines[-(CONTEXT_BEFORE + CONTEXT_AFTER) :]), None
    return "\n".join(lines[max(0, i - CONTEXT_BEFORE) : i + CONTEXT_AFTER + 1]), i


def failed_build_step(describe: dict[str, Any]) -> str | None:
    for step in describe.get("steps") or []:
        if step.get("status") in {"FAILURE", "TIMEOUT", "CANCELLED", "INTERNAL_ERROR"}:
            return cast("str | None", step.get("id") or step.get("name"))
    return None


def actions_step(log: str, index: int | None) -> str | None:
    """`gh run view --log-failed` prefixes each line with `job<TAB>step<TAB>`."""
    prefixed_fields = 3
    lines = strip_ansi(log).splitlines()
    if not lines:
        return None
    parts = lines[index if index is not None else 0].split("\t")
    return " / ".join(parts[:2]) if len(parts) >= prefixed_fields else None


def new_entry(check: dict[str, Any], kind: str) -> dict[str, Any]:
    return {
        "name": check.get("name"),
        "link": check.get("link"),
        "kind": kind,
        "failed_step": None,
        "build_status": None,
        "detail": None,
        "error_excerpt": None,
        "log_file": None,
        "fetch_error": None,
    }


ProjectCache = dict[str, tuple[Optional[str], Optional[str]]]


def gcloud_logged_in() -> bool:
    return run(["gcloud", "auth", "print-access-token"]).returncode == 0


def project_id(number: str, cache: ProjectCache) -> tuple[str | None, str | None]:
    """Return (project id, error); `gcloud builds` rejects a numeric project."""
    if number not in cache:
        r = run(["gcloud", "projects", "describe", number, "--format=value(projectId)"])
        cache[number] = (r.stdout.strip(), None) if r.returncode == 0 else (None, r.stderr.strip())
    return cache[number]


def save_log(out_dir: Path, name: str, log: str) -> str:
    path = out_dir / name
    path.write_text(log)
    return str(path)


def fetch_cloud_build(entry: dict[str, Any], ids: dict[str, Any], out_dir: Path, cache: ProjectCache) -> None:
    build_id = ids["build_id"]
    project, err = project_id(ids["project_number"], cache)
    if err is not None:
        entry["fetch_error"] = err
        return
    scope = [f"--project={project}", *([f"--region={ids['region']}"] if ids["region"] else [])]
    # Never `gcloud builds list --filter`: the filter runs client-side and pages forever.
    r = run(["gcloud", "builds", "describe", build_id, *scope, "--format=json"])
    if r.returncode != 0:
        entry["fetch_error"] = r.stderr.strip()
        return
    describe = json.loads(r.stdout)
    entry["build_status"] = describe.get("status")
    entry["detail"] = (describe.get("failureInfo") or {}).get("detail")
    entry["failed_step"] = failed_build_step(describe)
    r = run(["gcloud", "builds", "log", build_id, *scope])
    if r.returncode != 0:
        entry["fetch_error"] = r.stderr.strip()
        return
    entry["log_file"] = save_log(out_dir, f"build-{build_id}.log", r.stdout)
    entry["error_excerpt"], _ = excerpt(r.stdout)


def fetch_actions(entry: dict[str, Any], ids: dict[str, Any], out_dir: Path) -> None:
    if ids["job_id"]:
        cmd, name = ["gh", "run", "view", "--job", ids["job_id"], "--log-failed"], f"job-{ids['job_id']}.log"
    else:
        cmd, name = ["gh", "run", "view", ids["run_id"], "--log-failed"], f"run-{ids['run_id']}.log"
    r = run(cmd)
    if r.returncode != 0:
        entry["fetch_error"] = r.stderr.strip()
        return
    entry["log_file"] = save_log(out_dir, name, r.stdout)
    entry["error_excerpt"], index = excerpt(r.stdout)
    entry["failed_step"] = actions_step(r.stdout, index)


def collect(pr: str | None, out_dir: Path) -> tuple[dict[str, Any], int]:
    r = run(["gh", "pr", "checks", *([pr] if pr is not None else []), "--json", "name,state,link,workflow"])
    # gh exits non-zero when checks fail or are pending, so trust parseable JSON over the exit code.
    try:
        checks = json.loads(r.stdout)
    except json.JSONDecodeError:
        message = (r.stderr or r.stdout).strip()
        status = "no_pr" if NO_PR_RE.search(message) else "gh_error"
        return {"status": status, "message": message}, EXIT_GH_ERROR

    targets, skipped = [], []
    for check in failed_checks(checks):
        ids = classify(check.get("link") or "")
        if ids["kind"] == "trigger":
            skipped.append(check.get("name"))
        else:
            targets.append((check, ids))
    if not targets:
        pending = [c.get("name") for c in checks if c.get("state") in PENDING_STATES]
        return {"status": "no_failures", "pending": pending, "skipped": skipped}, 0
    if any(ids["kind"] == "cloud_build" for _, ids in targets) and not gcloud_logged_in():
        return {"status": "gcloud_auth_required", "message": AUTH_MESSAGE}, EXIT_AUTH

    out_dir.mkdir(parents=True, exist_ok=True)
    cache: ProjectCache = {}
    entries = []
    for check, ids in targets:
        entry = new_entry(check, ids["kind"])
        if ids["kind"] == "cloud_build":
            fetch_cloud_build(entry, ids, out_dir, cache)
        elif ids["kind"] == "github_actions":
            fetch_actions(entry, ids, out_dir)
        entries.append(entry)
    return {"status": "failures", "checks": entries, "skipped": skipped}, 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pr", nargs="?", help="PR number or URL (default: this branch's PR)")
    tmp = os.environ.get("TMPDIR") or "/tmp"  # noqa: S108 -- matches the documented ${TMPDIR:-/tmp} default
    parser.add_argument("--out-dir", type=Path, default=Path(tmp))
    args = parser.parse_args(argv)
    result, code = collect(args.pr, args.out_dir)
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
