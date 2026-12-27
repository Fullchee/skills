import os
import pty
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path("skills/build/wizard/template.sh")
ANSWERS = b"\npk_test_1\nsk_test_1\n"


def read_until_closed(reader: int) -> bytes:
    output = b""
    while True:
        try:
            chunk = os.read(reader, 4096)
        except OSError:  # Linux reports a closed terminal as an I/O error, macOS as end of file
            return output
        if not chunk:
            return output
        output += chunk


@pytest.fixture
def wizard_env(tmp_path: Path) -> dict[str, str]:
    """Stand-ins for the browser opener and gh, so a run touches nothing real."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("wslview", "gh"):
        command = bin_dir / name
        command.write_text("#!/bin/sh\nexit 0\n")
        command.chmod(0o755)
    return {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "ENV_FILE": str(tmp_path / ".env"),
        "TERM": "xterm-256color",
    }


def test_template_passes_shellcheck() -> None:
    subprocess.run(["shellcheck", TEMPLATE], check=True)


def test_template_is_shfmt_formatted() -> None:
    # Repos that commit a wizard run shfmt with 2-space indents; a clean template keeps their lint green.
    subprocess.run(["shfmt", "-i", "2", "--diff", TEMPLATE], check=True)


def test_results_print_under_the_step_that_produced_them(
    wizard_env: dict[str, str],
) -> None:
    run = subprocess.run(["bash", TEMPLATE], input=ANSWERS, env=wizard_env, capture_output=True, check=True)
    output = run.stdout.decode()
    env_file = wizard_env["ENV_FILE"]
    expected_order = [
        "━━━ Stage 1/1 · Stripe: API keys ━━━",
        "\n  1. Copy the Publishable key",
        f"     ✓ wrote STRIPE_PUBLISHABLE_KEY → {env_file}\n",
        "\n  2. Click",
        "\n  3. Copy the Secret key",
        f"     ✓ wrote STRIPE_SECRET_KEY → {env_file}\n",
        "     ✓ set GitHub secret STRIPE_SECRET_KEY\n",
        "━━━ ✓ Setup complete ━━━",
    ]
    positions = [output.find(text) for text in expected_order]
    assert -1 not in positions, output
    assert positions == sorted(positions), output


# /bin/bash is 3.2 on macOS, where the quote used to come back with a backslash.
@pytest.mark.parametrize("bash", ["bash", "/bin/bash"])
def test_rerun_offers_a_saved_value_with_a_quote_unchanged(wizard_env: dict[str, str], bash: str) -> None:
    library = TEMPLATE.read_text().split("\nrun_wizard() {")[0]
    rerun = '\nwrite_env NAME "it\'s"\nNAME=\nask NAME Name:\nprintf \'kept=%s\\n\' "$NAME"\n'
    run = subprocess.run([bash, "-c", library + rerun], input=b"\n", env=wizard_env, capture_output=True, check=True)
    assert run.stdout.decode().endswith("kept=it's\n")


def test_step_numbers_restart_in_each_stage(wizard_env: dict[str, str]) -> None:
    library = TEMPLATE.read_text().split("\nrun_wizard() {")[0]
    stages = "\nTOTAL_STAGES=2\nstage One\nstep a\nstep b\nstage Two\nnote why\nstep c\n"
    run = subprocess.run(["bash", "-c", library + stages], env=wizard_env, capture_output=True, check=True)
    output = run.stdout.decode()
    assert "\n  2. b\n" in output
    assert "\n  why\n\n  1. c\n" in output


def test_terminal_run_never_clears_the_screen(wizard_env: dict[str, str], tmp_path: Path) -> None:
    answers = tmp_path / "answers"
    answers.write_bytes(ANSWERS)
    reader, terminal = pty.openpty()
    with answers.open("rb") as stdin:
        wizard = subprocess.Popen(["bash", TEMPLATE], stdin=stdin, stdout=terminal, env=wizard_env)
    os.close(terminal)
    # The terminal buffer is small: the wizard blocks unless its output is read as it runs.
    output = read_until_closed(reader)
    os.close(reader)
    assert wizard.wait(timeout=10) == 0
    assert b"\x1b[1m" in output, "colours are off, so this did not run as a terminal"
    for clear_code in (b"\x1b[2J", b"\x1b[3J", b"\x1b[H", b"\x1b[J"):
        assert clear_code not in output
