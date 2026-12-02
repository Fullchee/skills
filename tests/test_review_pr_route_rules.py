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


def route(repo: str | None, *files: str) -> dict[str, route_rules.Bucket]:
    args = ["--repo", repo] if repo is not None else []
    result = subprocess.run(
        ["python3", str(REPO / SCRIPT), *args], input="\n".join(files), capture_output=True, text=True, check=True
    )
    return cast("dict[str, route_rules.Bucket]", json.loads(result.stdout))


def test_routes_each_domain_to_its_own_rules() -> None:
    buckets = route(
        "WatrHub-Django",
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
                "repos/watrhub-django/backend.md": ["app/x/services.py"],
                "rules/pytest.md": ["app/tests/x/test_services.py"],
                "rules/tests.md": ["app/tests/x/test_services.py"],
                "repos/watrhub-django/backend-tests.md": ["app/tests/x/test_services.py"],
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
                "repos/watrhub-django/frontend.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
                "repos/watrhub-django/react-query.md": ["app/frontend/app/src/reactQuery/useX.tsx"],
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


def test_shell_scripts_get_bash_rules() -> None:
    buckets = route(None, "scripts/deploy.sh", "lib/helpers.bash")

    assert buckets["general"]["rules"]["rules/bash.md"] == ["scripts/deploy.sh", "lib/helpers.bash"]


def test_rex_mobile_store_config_gets_store_review_rules() -> None:
    buckets = route("rex-mobile", "app.json", "src/app/index.tsx")

    assert buckets["general"]["rules"]["repos/rex-mobile/store-review.md"] == ["app.json"]


def test_unknown_repo_gets_generic_rules_only() -> None:
    buckets = route("other-repo", "src/reactQuery/useX.tsx")

    assert not any(rule.startswith("repos/") for rule in buckets["frontend"]["rules"])


def test_rule_without_paths_fails(tmp_path: Path) -> None:
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "bad.md").write_text("---\ndomain: x\n---\n")

    with pytest.raises(ValueError, match="needs `paths`"):
        route_rules.load_rules(tmp_path, None)


def test_empty_domain_is_ignored() -> None:
    rules = [route_rules.Rule("rules/a.md", ("**",), (), ""), route_rules.Rule("rules/b.md", ("**",), (), "backend")]

    assert list(route_rules.route(["x.py"], rules)) == ["backend"]
