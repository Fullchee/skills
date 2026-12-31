from __future__ import annotations

import os
import sys

import pytest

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
    # The user's own config can sign commits or run hooks, and CI has no identity.
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")
