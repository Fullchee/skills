import subprocess
from pathlib import Path

TEMPLATE = Path("skills/build/wizard/template.sh")


def test_template_passes_shellcheck() -> None:
    subprocess.run(["shellcheck", TEMPLATE], check=True)


def test_template_is_shfmt_formatted() -> None:
    # Repos that commit a wizard run shfmt with 2-space indents; a clean template keeps their lint green.
    subprocess.run(["shfmt", "-i", "2", "--diff", TEMPLATE], check=True)
