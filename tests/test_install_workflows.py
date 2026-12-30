import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "install-workflows.sh"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_installs_only_committed_helper_scripts(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "workflows" / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, repo / "scripts")
    (repo / "workflows" / "deepen.js").write_text("committed")
    (repo / "workflows" / "scripts" / "queue.py").write_text("helper")
    (repo / "plugins" / "work" / "workflows" / "scripts").mkdir(parents=True)
    (repo / "plugins" / "work" / "workflows" / "scripts" / "work.py").write_text("work helper")
    git(repo, "init", "--quiet", "-b", "main")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet", "-m", "init")
    (repo / "workflows" / "scripts" / "queue.py").write_text("uncommitted")
    home = tmp_path / "home"
    (home / ".claude" / "workflows" / "scripts").mkdir(parents=True)
    (home / ".claude" / "workflows" / "scripts" / "queue.py").write_text("old")

    subprocess.run([repo / "scripts" / "install-workflows.sh"], check=True, env={**os.environ, "HOME": str(home)})

    installed = home / ".claude" / "workflows"
    assert not (installed / "deepen.js").exists()
    assert (installed / "scripts" / "queue.py").read_text() == "helper"
    assert (installed / "scripts" / "work.py").read_text() == "work helper"
