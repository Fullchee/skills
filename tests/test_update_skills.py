import json
import shutil
import subprocess
lazy from pathlib import Path

import pytest

from tests.script_loader import REPO


def lock(*skills: tuple[str, str]) -> str:
    return json.dumps({"skills": {name: {"source": source} for name, source in skills}})


@pytest.mark.parametrize(
    ("shared", "saved"),
    [
        ([("prototype", "mattpocock/skills")], True),
        ([("prototype", "mattpocock/skills"), ("grilling", "Fullchee/skills")], True),
        ([("prototype", "mattpocock/skills"), ("chunk", "CircleCI-Public/skills")], False),
    ],
)
def test_saves_the_lock_only_when_no_third_party_skill_would_be_lost(
    tmp_path: Path, shared: list[tuple[str, str]], saved: bool
) -> None:
    scripts, bin_dir, home, source = (tmp_path / name for name in ("scripts", "bin", "home", "source"))
    for folder in (scripts, bin_dir, home / ".agents", source / "dot_agents"):
        folder.mkdir(parents=True)
    shutil.copy(REPO / "scripts" / "update-skills.sh", scripts)
    (home / ".agents/.skill-lock.json").write_text(lock(("prototype", "mattpocock/skills")))
    (source / "dot_agents/dot_skill-lock.json").write_text(lock(*shared))
    calls = tmp_path / "calls"
    calls.touch()
    stubs = {
        scripts / "install-workflows.sh": "",
        bin_dir / "claude": f'echo "claude $*" >>"{calls}"',
        bin_dir / "bunx": "",
        bin_dir / "git": "",
        bin_dir / "chezmoi": f'if [[ $1 == source-path ]]; then echo "{source}"; else echo "$*" >>"{calls}"; fi',
    }
    for path, body in stubs.items():
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)

    subprocess.run(
        [scripts / "update-skills.sh"],
        # System folders only: mise's `jq` shim refuses its config under a fake HOME.
        env={"HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin"},
        check=True,
        capture_output=True,
    )

    assert ("add" in calls.read_text()) == saved
    assert "claude" not in calls.read_text(), "`claude plugin update` fires SessionEnd, which runs this script again"
