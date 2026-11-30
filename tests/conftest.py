from collections.abc import Callable
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


class Calls(list[list[str]]):
    """Each command a fake run() got, with the GH_TOKEN it was given in `tokens`."""

    def __init__(self) -> None:
        super().__init__()
        self.tokens: list[str | None] = []


MakeFakeRun = Callable[[ModuleType], tuple[dict[str, tuple[int, str]], Calls]]


@pytest.fixture
def make_fake_run(monkeypatch: pytest.MonkeyPatch) -> MakeFakeRun:
    """Replace module.run(): `responses` maps a command prefix to (code, stdout); the longest prefix wins."""

    def make(module: ModuleType) -> tuple[dict[str, tuple[int, str]], Calls]:
        responses: dict[str, tuple[int, str]] = {}
        calls = Calls()

        def run(cmd: list[str], *, cwd: Path | str | None = None, token: str | None = None) -> tuple[int, str]:
            calls.append(cmd)
            calls.tokens.append(token)
            joined = " ".join(cmd)
            matches = [prefix for prefix in responses if joined.startswith(prefix)]
            return responses[max(matches, key=len)] if matches else (1, "")

        monkeypatch.setattr(module, "run", run)
        return responses, calls

    return make
