from __future__ import annotations

import os
import sys
from collections.abc import Callable
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


Calls = list[list[str]]
Responses = dict[str, tuple[int, str]]
FakeRunState = tuple[Responses, Calls]
MakeFakeRun = Callable[[ModuleType], FakeRunState]

# These cover code that only this repo's own Python runs. The other tests also run on 3.9: see `mise run test-python39`.
if sys.version_info < (3, 15):
    collect_ignore = [
        "test_check_plugin_skills.py",
        "test_install_workflows.py",
        "test_update_playbooks.py",
        "test_update_skills.py",
        "test_wizard_template.py",
        "test_workflow_deepen_modules.py",
        "test_workflow_implement_tickets.py",
        "test_workflow_wayfinder_build.py",
    ]


@pytest.fixture(autouse=True)
def isolate_git(monkeypatch: pytest.MonkeyPatch) -> None:
    # A git hook exports GIT_DIR and GIT_INDEX_FILE: tests that build temp repos would commit into this one.
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)


@pytest.fixture
def make_fake_run(monkeypatch: pytest.MonkeyPatch) -> MakeFakeRun:
    """Replace module.run(): `responses` maps a command prefix to (code, stdout); the longest prefix wins."""

    def make(module: ModuleType) -> FakeRunState:
        responses: Responses = {}
        calls: Calls = []

        def run(cmd: list[str], *, cwd: Path | str | None = None) -> tuple[int, str]:
            calls.append(cmd)
            joined = " ".join(cmd)
            matches = [prefix for prefix in responses if joined.startswith(prefix)]
            return responses[max(matches, key=len)] if matches else (1, "")

        monkeypatch.setattr(module, "run", run)
        return responses, calls

    return make
