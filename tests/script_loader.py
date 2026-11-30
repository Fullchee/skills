"""Import skill scripts by path: they live in hyphenated skill folders, not packages."""

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

REPO = Path(__file__).resolve().parent.parent


def load_script(rel_path: str) -> ModuleType:
    path = REPO / rel_path
    name = "script_" + path.stem.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec, path
    assert spec.loader, path
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_bash(rel_path: str, snippet: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    """Source a bash script, then run `snippet` in the same shell."""
    return subprocess.run(
        ["bash", "-c", f'source "$1"\n{snippet}', "bash", str(REPO / rel_path)],
        check=False,
        input=stdin,
        capture_output=True,
        text=True,
    )
