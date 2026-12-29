from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING, cast

import pytest

from tests.script_loader import REPO, load_script

if TYPE_CHECKING:
    from pathlib import Path

SCRIPT = "skills/review/review-pr/scripts/route-rules.py"
route_rules = load_script(SCRIPT)


@pytest.mark.parametrize(
    ("pattern", "file", "expected"),
    [
        pytest.param("**", "a/b.py", True, id="double_star_matches_all"),
        pytest.param("**/*.py", "x.py", True, id="double_star_slash_matches_root"),
        pytest.param("**/*.py", "a/b/x.py", True, id="double_star_slash_matches_nested"),
        pytest.param("*.py", "a/x.py", False, id="star_stops_at_slash"),
        pytest.param("**/*.{ts,tsx}", "a/x.tsx", True, id="braces"),
        pytest.param("app/{api/{auth/**,x.py},y.py}", "app/api/auth/z.py", True, id="nested_braces"),
        pytest.param("app/{api/{auth/**,x.py},y.py}", "app/api/z.py", False, id="nested_braces_miss"),
        pytest.param("**/tests/**", "app/tests/a/test_b.py", True, id="dir_anywhere"),
    ],
)
def test_glob_match(pattern: str, file: str, expected: bool) -> None:
    assert route_rules.glob_match(pattern, file) is expected


def run_route(cwd: Path, *files: str, args: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python3", str(REPO / SCRIPT), *args],
        input="\n".join(files),
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
    )


def route(cwd: Path, *files: str, args: tuple[str, ...] = ()) -> dict[str, route_rules.Bucket]:
    result = run_route(cwd, *files, args=args)
    assert result.returncode == 0, result.stderr
    return cast("dict[str, route_rules.Bucket]", json.loads(result.stdout))


def repo_rules(buckets: dict[str, route_rules.Bucket]) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for bucket in buckets.values():
        for rule, files in bucket["rules"].items():
            if not rule.startswith("rules/"):
                merged.setdefault(rule, []).extend(files)
    return merged


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True
    )


def test_routes_each_domain_to_its_own_rules(tmp_path: Path) -> None:
    buckets = route(
        tmp_path,
        "app/x/services.py",
        "app/tests/x/test_services.py",
        "app/frontend/app/src/reactQuery/useX.tsx",
        "app/x/templates/x.html",
        "app/frontend/app/package.json",
    )

    assert buckets == {
        "backend": {
            "files": ["app/x/services.py", "app/tests/x/test_services.py"],
            "rules": {
                "rules/django.md": ["app/x/services.py"],
                "rules/general.md": ["app/x/services.py", "app/tests/x/test_services.py"],
                "rules/python.md": ["app/x/services.py", "app/tests/x/test_services.py"],
                "rules/pytest.md": ["app/tests/x/test_services.py"],
                "rules/tests.md": ["app/tests/x/test_services.py"],
            },
        },
        "frontend": {
            "files": ["app/frontend/app/src/reactQuery/useX.tsx"],
            "rules": {
                "rules/antd.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "rules/general.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "rules/html.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "rules/react.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "rules/styling.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "rules/typescript.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
            },
        },
        "general": {
            "files": ["app/x/templates/x.html", "app/frontend/app/package.json"],
            "rules": {
                "rules/general.md": ["app/x/templates/x.html", "app/frontend/app/package.json"],
                "rules/html.md": ["app/x/templates/x.html"],
                "rules/dependencies.md": ["app/frontend/app/package.json"],
            },
        },
    }


def test_shell_scripts_get_bash_rules(tmp_path: Path) -> None:
    buckets = route(tmp_path, "scripts/deploy.sh", "lib/helpers.bash")

    assert buckets["general"]["rules"]["rules/bash.md"] == ["scripts/deploy.sh", "lib/helpers.bash"]


def test_reads_the_current_repos_rules(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    rules = tmp_path / ".claude" / "rules"
    (rules / "local").mkdir(parents=True)
    (rules / "local" / "backend.md").write_text('---\npaths: "app/**/*.py"\n---\n')
    (rules / "block-list.md").write_text('---\npaths:\n  - "docs/**"\n  - "app/**"\n---\n')
    (rules / "elsewhere.md").write_text('---\npaths: "web/**"\n---\n')
    (rules / "always-on.md").write_text("# Loaded into every session\n")

    buckets = route(tmp_path, "app/x.py")

    assert set(repo_rules(buckets)) == {
        str(rules / "always-on.md"),
        str(rules / "block-list.md"),
        str(rules / "local" / "backend.md"),
    }


def test_reads_agent_files_and_copilot_instructions(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    for path, text in {
        "AGENTS.md": "root",
        "app/REVIEW.md": "review only",
        "web/CLAUDE.md": "web only",
        ".github/instructions/ts.instructions.md": '---\napplyTo: "**/*.{ts,tsx},app/**/*.py"\n---\n',
        ".github/instructions/skip.instructions.md": "---\napplyTo: '**'\nexcludeAgent: code-review\n---\n",
        ".github/instructions/unscoped.instructions.md": "# no applyTo\n",
    }.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)

    rules = repo_rules(route(tmp_path, "app/x.py", "web/y.tsx"))

    assert rules == {
        str(tmp_path / ".github/instructions/ts.instructions.md"): ["app/x.py", "web/y.tsx"],
        str(tmp_path / "AGENTS.md"): ["app/x.py", "web/y.tsx"],
        str(tmp_path / "app/REVIEW.md"): ["app/x.py"],
        str(tmp_path / "web/CLAUDE.md"): ["web/y.tsx"],
    }


def test_base_reads_rules_from_the_ref_not_the_checkout(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    rules = tmp_path / ".claude" / "rules"
    rules.mkdir(parents=True)
    (rules / "strict.md").write_text('---\npaths: "app/**"\n---\n')
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "rules")
    git(tmp_path, "branch", "base")
    (rules / "strict.md").write_text('---\npaths: "nothing/**"\n---\n')
    (rules / "loose.md").write_text('---\npaths: "app/**"\n---\n')

    assert repo_rules(route(tmp_path, "app/x.py", args=("--base", "base"))) == {
        "base:.claude/rules/strict.md": ["app/x.py"]
    }


def test_missing_base_is_an_error(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")

    result = run_route(tmp_path, "app/x.py", args=("--base", "origin/main"))

    assert result.returncode != 0
    assert "git ls-tree" in result.stderr


@pytest.mark.parametrize(
    ("value", "globs"),
    [
        ("a/**", ["a/**"]),
        ("**/*.{ts,tsx}, b/**", ["**/*.{ts,tsx}", "b/**"]),
        ("a,,b", ["a", "b"]),
    ],
)
def test_split_globs(value: str, globs: list[str]) -> None:
    assert route_rules.split_globs(value) == globs


def test_rule_without_paths_fails(tmp_path: Path) -> None:
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "bad.md").write_text("---\ndomain: x\n---\n")

    with pytest.raises(ValueError, match="needs `paths`"):
        route_rules.load_rules(tmp_path, None)


def test_empty_domain_is_ignored() -> None:
    rules = [route_rules.Rule("rules/a.md", ("**",), (), ""), route_rules.Rule("rules/b.md", ("**",), (), "backend")]

    assert list(route_rules.route(["x.py"], rules)) == ["backend"]


@pytest.mark.parametrize(
    ("text", "fields"),
    [
        pytest.param("---\npaths: 'a/**'\n---\n", {"paths": "a/**"}, id="single_quotes"),
        pytest.param("---\n\nA thematic break, not frontmatter\n", {}, id="unclosed"),
    ],
)
def test_parse_frontmatter(text: str, fields: dict[str, str]) -> None:
    assert route_rules.parse_frontmatter(text) == fields
