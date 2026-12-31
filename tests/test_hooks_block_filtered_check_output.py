from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.script_loader import REPO

HOOK = REPO / "hooks" / "scripts" / "block-filtered-check-output.sh"


def real_binary(tool: str) -> str | None:
    """Find TOOL on PATH, skipping mise shims: a shim needs mise on PATH and an active tool."""
    for folder in os.environ["PATH"].split(os.pathsep):
        path = shutil.which(tool, path=folder)
        if path and Path(path).resolve().name != "mise":
            return path
    return None


def hook_exit_code(command: str) -> int:
    return subprocess.run(
        [HOOK],
        input=json.dumps({"tool_input": {"command": command}}),
        text=True,
        capture_output=True,
        check=False,
    ).returncode


@pytest.mark.parametrize(
    "command",
    [
        "bun run check | tail -20",
        "bun run check 2>&1 | grep FAIL",
        "bun run check |& tail",
        "bun run test:coverage | head",
        "bunx jest src/x.test.ts | grep fail",
        "jest src | tail",
        "cd /x && jest | head",
        "./scripts/check.sh 2>&1 | grep x",
        "mise run check | tail",
        "make check | tail",
        "make test-backend 2>&1 | grep FAILED",
        "uv run --locked pytest -q | tail",
        "pytest | grep FAIL",
        "time pytest | tail",
        "cd /x\npytest | tail",
        "bash scripts/check.sh | tail",
        "bash -x scripts/check.sh | tail",
        'echo "a b" && make check | tail',
        "bun run fallow:changed | rg unused",
        "bunx vp test run --project api | tail",
        "node_modules/.bin/oxfmt --check | head",
        "vp check | tail",
        "cd web && tsc --noEmit |& tail",
        "node --test scripts/x.test.ts | grep fail",
        "scripts/check.sh | tail",
        "cd x && ./scripts/check.sh | grep y",
        "cd x\n./scripts/check.sh | tail",
        "sh -x ./scripts/check.sh 2>&1 | grep x",
        "time ./scripts/check.sh | tail",
        "npm run test | tail",
        "uv run ruff check | tail",
        "bunx stryker run | tail",
        "vitest run | tail",
        "node --import tsx --test a.ts | grep fail",
        "oxfmt --check | head",
        "stryker run | tail",
        "vp run check | tail",
        "./node_modules/.bin/vitest run | tail",
        "web/node_modules/.bin/tsc | head",
        "npx vitest run | tail",
        "bunx --bun vitest run | tail",
        "bun run vitest | tail",
        "bun run --filter web test | tail",
        "CI=1 vitest run | tail",
        'NODE_OPTIONS="--a --b" vitest run | tail',
        "timeout 60 node_modules/.bin/vitest run | tail",
        "node --experimental-vm-modules node_modules/.bin/jest | tail",
        "# Don't stop\nmake check | grep -v 'warning'",
        "vitest run -t 'a b' | tail",
        "bash -c 'cd web && jest | tail -5'",
        "bash -euo pipefail -c 'cd web && make test | tail -5'",
        "git commit -m 'fix: a\n\nbody' && make test 2>&1 | grep 'FAIL'",
        "for f in a b; do node_modules/.bin/vitest run $f | tail -5; done",
        "rg 'a|b' src; make check | grep 'FAIL'",
        'git commit -m "fix: update log format" && make check | grep "FAIL"',
        'uv run pytest -k "grep or sed" | grep "FAILED"',
        'v="$(jq -r .version package.json)" && make check | grep "FAIL"',
        r"sed -i '' 's/it'\''s/its/' a.ts && make check | grep 'FAIL'",
        'out="$(bun run check | tail -5)"',
        "(cd web && make check) | tail",
        "(cd $(git rev-parse --show-toplevel) && make check) 2>&1 | tail",
        "{ make lint; make test; } | tail",
        "for d in a b; do cd $d; make check; done | tail",
        "make check \\\n  | tail",
    ],
)
def test_refuses_filtered_check(command: str) -> None:
    assert hook_exit_code(command) == 2


@pytest.mark.parametrize(
    "command",
    [
        "bun run check",
        "bun run check || tail log.txt",
        "git log --oneline | grep jest",
        "rg -l jest src | head",
        "ls node_modules | grep jest",
        "mise run check",
        "make check",
        "make help | grep check",
        "grep -n foo scripts/check.sh | head",
        "rg fallow package.json | head",
        "ls node_modules/.bin | grep vitest",
        "node scripts/report.ts | head",
        "grep -n x scripts/check.sh | head",
        "cat scripts/check.sh | grep x",
        "ls -la node_modules/.bin/tsc | head",
        "cat node_modules/.bin/vitest | head",
        "grep -E '(jest|vitest|tsc)' package.json | head",
        'rg "eslint|oxlint|tsc" . | head',
        'git log --grep "use bunx vitest" | head',
        'rg -c "eslint|jest|tsc" . | head',
        "git ls-files | xargs grep -nE 'jest|vitest|tsc' | head",
        "git -C ../web grep -nE 'jest|vitest|tsc' | head",
        "awk '/jest|vitest|tsc/' package.json | head",
        "bun run --filter test-utils build | tail",
        "npm --prefix tests/e2e install | tail",
        "git rebase --continue 2>&1 | tail -1\nuv run pytest -q",
        "sentry cli uninstall --yes | tail -20; make check",
        "make check > log 2>&1; git status | head -3",
        "make check && git log | head",
        "make check & ls | head",
        "(cd web && make check); git log | head",
    ],
)
def test_allows(command: str) -> None:
    assert hook_exit_code(command) == 0


def test_refuses_without_python_on_path(tmp_path: Path) -> None:
    for tool in ("bash", "cat", "jq"):
        tool_path = real_binary(tool)
        assert tool_path, f"{tool} must be installed"
        (tmp_path / tool).symlink_to(tool_path)
    result = subprocess.run(
        ["bash", HOOK],
        input=json.dumps({"tool_input": {"command": "make check | tail"}}),
        text=True,
        capture_output=True,
        check=False,
        env={"PATH": str(tmp_path)},
    )
    assert result.returncode == 2


@pytest.mark.parametrize(
    ("command", "starts"),
    [
        pytest.param("make check", False, id="no_pipe"),
        pytest.param("git log | head", False, id="no_check"),
        pytest.param("make check | tail", True, id="piped_check"),
    ],
)
def test_starts_jq_only_for_a_piped_check(command: str, *, starts: bool) -> None:
    # The folder and the description name a check tool and hold a pipe, and neither is part of the command.
    hook = {"cwd": "/repos/bun-app", "tool_input": {"command": command, "description": "make a | b list"}}
    result = subprocess.run(["bash", "-x", HOOK], input=json.dumps(hook), text=True, capture_output=True, check=False)
    assert bool(re.search(r"^\++ (PATH=\S+ )?jq ", result.stderr, re.MULTILINE)) is starts
