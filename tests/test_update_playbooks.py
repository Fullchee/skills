import os
import shutil
import subprocess
lazy from pathlib import Path

import pytest

from tests.script_loader import REPO

PAGES = "skills/plan/playbook/playbooks"
PAGE = f"{PAGES}/pwa.md"


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def run_with_agent(tmp_path: Path, agent: str, *args: str) -> tuple[subprocess.CompletedProcess[str], Path]:
    """Run the script in a throwaway repo, with `agent` as the body of the `claude` stub."""
    origin, repo, bin_dir = (tmp_path / name for name in ("origin.git", "repo", "bin"))
    subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(origin)], check=True)
    (repo / "scripts").mkdir(parents=True)
    (repo / PAGES).mkdir(parents=True)
    bin_dir.mkdir()
    shutil.copy(REPO / "scripts" / "update-playbooks.sh", repo / "scripts")
    (repo / PAGE).write_text("old (proven in prices at `a.ts`) scripts/x\n")
    git(repo, "init", "--quiet", "-b", "main")
    for key, value in {"user.name": "t", "user.email": "t@t", "core.hooksPath": "/dev/null"}.items():
        git(repo, "config", key, value)
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "init")
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "push", "--quiet", "origin", "main")

    (tmp_path / "prices").mkdir()
    (tmp_path / "prices" / "a.ts").touch()
    repos = '[{"name": "prices", "isEmpty": false}, {"name": "scripts", "isEmpty": true}]'
    gh = f"""case "$1 $2" in
        auth*) echo token ;;
        repo*) echo '{repos}' | jq -r "${{@: -1}}" ;;
        *prices*) tar cz -C "{tmp_path}" prices ;;
        *) echo "gh: HTTP 404" >&2; exit 1 ;;
    esac"""
    stubs = {
        "gh": gh,
        "claude": f"{agent}\necho 'moved a path'",
        "mise": "",
    }
    for name, body in stubs.items():
        (bin_dir / name).write_text(f"#!/usr/bin/env bash\n{body}\n")
        (bin_dir / name).chmod(0o755)
    result = subprocess.run(
        [repo / "scripts" / "update-playbooks.sh", *args],
        check=False,
        env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert len(git(repo, "worktree", "list").splitlines()) == 1, "the temporary worktree is removed"
    return result, origin


def test_pushes_only_known_pages(tmp_path: Path) -> None:
    edit = "echo 'new (proven in prices at `b.ts`)' >playbooks/pwa.md"

    result, origin = run_with_agent(tmp_path, f"test -f repos/prices/a.ts && {edit}; touch playbooks/x.md")

    assert result.returncode == 0, result.stderr
    assert git(origin, "show", f"main:{PAGE}") == "new (proven in prices at `b.ts`)\n"
    assert git(origin, "diff", "--name-only", "main~1", "main").split() == [PAGE]
    assert "moved a path" in git(origin, "log", "-1", "--format=%B", "main")


@pytest.mark.parametrize(
    ("page", "after", "args", "code"),
    [
        pytest.param("(proven in secret-app)", "", (), 1, id="private-repo"),
        pytest.param("(proven in prices at `a`, secret-app at `b`)", "", (), 1, id="private-repo-second"),
        pytest.param("half", "exit 1", (), 1, id="agent-fails"),
        pytest.param("new", "", ("--dry-run",), 0, id="dry-run"),
        pytest.param("old (proven in prices at `a.ts`) scripts/x", "", (), 0, id="no-change"),
    ],
)
def test_pushes_nothing(tmp_path: Path, page: str, after: str, args: tuple[str, ...], code: int) -> None:
    result, origin = run_with_agent(tmp_path, f"echo '{page}' >playbooks/pwa.md\n{after}", *args)

    assert result.returncode == code, result.stderr
    assert git(origin, "log", "--format=%s", "main") == "init\n"
