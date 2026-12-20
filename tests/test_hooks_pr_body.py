import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.script_loader import load_script

pr_body = load_script("plugins/hooks/scripts/pr_body.py")

# Answers the REST repo lookup, `gh api user` and the pulls query from files, and records the body a PATCH sends.
GH_STUB = """#!/usr/bin/env bash
state={state}
case "$1 $2 $3" in
  "api repos/{{owner}}/{{repo}} --jq")
    [[ $4 == *default_branch* ]] && echo "owner/x $(cat "$state/default")" || echo owner/x ;;
  "api user --jq") echo me ;;
  "api -X GET") cat "$state/pulls.json" ;;
  "api -X PATCH") echo "$4" >"$state/patched-path"; cat >"$state/patched.json" ;;
  api\\ repos/*) cat "$state/body.md" ;;
  *) exit 1 ;;
esac
"""


class Repo:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.state = root / "state"
        self.clone = root / "clone"
        self.state.mkdir()
        (self.state / "default").write_text("main")
        self.git(root, "init", "-q", "--bare", "remote.git")
        self.git(root, "init", "-q", "-b", "feature-x", "clone")
        self.git(self.clone, "remote", "add", "origin", str(root / "remote.git"))
        self.git(self.clone, "commit", "-q", "--allow-empty", "-m", "x")
        self.git(self.clone, "push", "-q", "origin", "feature-x")
        self.open_pulls("me")

    @staticmethod
    def git(cwd: Path, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()

    def head(self, cwd: Path | None = None) -> str:
        return self.git(cwd or self.clone, "rev-parse", "HEAD")

    def open_pulls(self, login: str, body: str | None = None) -> None:
        pull = {"number": 7, "html_url": "https://github.com/owner/x/pull/7", "title": "feat: x"}
        (self.state / "pulls.json").write_text(json.dumps([{**pull, "user": {"login": login}, "body": body}]))

    def stamp(self, sha: str) -> None:
        self.open_pulls("me", f"## Summary\n\n- x\n\n<!-- body-sha: {sha} -->\n")

    def push_files(self, *files: str) -> None:
        for file in files:
            (self.clone / file).parent.mkdir(parents=True, exist_ok=True)
            (self.clone / file).write_text(file)
        self.git(self.clone, "add", ".")
        self.git(self.clone, "commit", "-q", "--allow-empty", "-m", f"push {len(files)} files")
        self.git(self.clone, "push", "-q", "origin", "feature-x")

    def reason(self, command: str, cwd: Path | None = None) -> str | None:
        output = pr_body.post_push({"cwd": str(cwd or self.clone), "tool_input": {"command": command}})
        return None if output is None else str(output["reason"])


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    for key, value in {
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "HOME": str(tmp_path),
        "CLAUDE_PLUGIN_ROOT": "/plugin",
    }.items():
        monkeypatch.setenv(key, value)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH_STUB.format(state=tmp_path / "state"))
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{Path(sys.executable).parent}:/usr/bin:/bin:/opt/homebrew/bin")
    return Repo(tmp_path)


def test_push_to_my_open_pr_asks_to_check_the_title_and_body(repo: Repo) -> None:
    reason = repo.reason("git push")

    assert reason is not None
    assert "PR #7 (https://github.com/owner/x/pull/7)" in reason
    assert "git diff origin/main...HEAD" in reason
    assert "gh api -X PATCH repos/owner/x/pulls/7 -F body=@<file>`" in reason
    stamp = "uv run --no-project --python 3.15 --quiet /plugin/scripts/pr_body.py"
    assert f"`{stamp} stamp https://github.com/owner/x/pull/7 {repo.head()}`" in reason


def test_repo_with_a_create_pr_skill_asks_for_create_pr(repo: Repo) -> None:
    skill = repo.clone / ".claude" / "skills" / "create-pr" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("x")

    assert "run /create-pr" in (repo.reason("git push") or "")


def test_diffs_against_the_remote_default_branch(repo: Repo) -> None:
    (repo.state / "default").write_text("trunk")

    assert "git diff origin/trunk...HEAD" in (repo.reason("git push") or "")


def test_body_stamped_with_an_earlier_commit_names_only_the_newer_commits(repo: Repo) -> None:
    stamped = repo.head()
    repo.stamp(stamped)
    repo.push_files("src/feature.ts")

    assert f"git log --first-parent --no-merges --stat {stamped}..HEAD" in (repo.reason("git push") or "")


@pytest.mark.parametrize(
    "files",
    [
        pytest.param([], id="empty_commit"),
        pytest.param(
            ["src/x-test.tsx", "src/y.test.ts", "scripts/test_y.py", "tests/fake.py", ".plans/z.md"],
            id="tests_and_plans",
        ),
    ],
)
def test_only_tests_and_plans_after_the_stamp_stays_silent(repo: Repo, files: list[str]) -> None:
    repo.stamp(repo.head())
    repo.push_files(*files)

    assert repo.reason("git push") is None


def test_only_a_merge_from_main_after_the_stamp_stays_silent(repo: Repo) -> None:
    repo.stamp(repo.head())
    repo.git(repo.clone, "checkout", "-q", "-b", "main")
    (repo.clone / "from-main.ts").write_text("x")
    repo.git(repo.clone, "add", ".")
    repo.git(repo.clone, "commit", "-q", "-m", "main work")
    repo.git(repo.clone, "checkout", "-q", "feature-x")
    repo.git(repo.clone, "merge", "-q", "--no-ff", "-m", "merge main", "main")
    repo.git(repo.clone, "push", "-q", "origin", "feature-x")

    assert repo.reason("git push") is None


def test_source_file_moved_into_a_test_folder_names_the_newer_commits(repo: Repo) -> None:
    repo.push_files("src/feature.ts")
    stamped = repo.head()
    repo.stamp(stamped)
    (repo.clone / "src" / "__tests__").mkdir()
    repo.git(repo.clone, "mv", "src/feature.ts", "src/__tests__/feature-test.ts")
    repo.push_files()

    assert f"{stamped}..HEAD" in (repo.reason("git push") or "")


def test_stamped_commit_not_in_the_branch_names_the_whole_diff(repo: Repo) -> None:
    repo.stamp("0" * 40)
    repo.push_files("src/test-data.ts")

    assert "git diff origin/main...HEAD" in (repo.reason("git push") or "")


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("cd {wt} && git push", id="cd_then_push"),
        pytest.param("git -C {wt} push", id="git_C"),
        pytest.param("cd {parent} && ls; cd {wt} || exit 1; git push", id="several_cds"),
        pytest.param("(cd {wt} && git push)", id="subshell"),
        pytest.param("cd {wt}; git push; echo ok", id="push_then_semicolon"),
        pytest.param("ls\ncd {wt}\ngit push", id="cd_on_earlier_line"),
        pytest.param("cd {wt} && git push; cd /tmp && git commit -m push", id="cd_and_push_text_after"),
        pytest.param("cd clone && git push", id="relative_cd"),
        pytest.param("cd '{wt}' && git push", id="quoted_cd"),
    ],
)
def test_push_into_another_worktree_checks_and_names_it(repo: Repo, command: str) -> None:
    command = command.format(wt=repo.clone, parent=repo.root)

    assert f"In `{repo.clone}`" in (repo.reason(command, cwd=repo.root) or "")


def test_push_from_another_worktree_stamps_its_own_head(repo: Repo) -> None:
    worktree = repo.root / "older"
    repo.git(repo.clone, "worktree", "add", "-q", "-b", "feature-older", str(worktree))
    repo.git(worktree, "commit", "-q", "--allow-empty", "-m", "older")
    repo.git(worktree, "push", "-q", "origin", "feature-older")

    assert f"pull/7 {repo.head(worktree)}`" in (repo.reason(f"cd {worktree} && git push", cwd=repo.root) or "")


def test_push_from_the_default_branch_stays_silent(repo: Repo) -> None:
    repo.git(repo.clone, "checkout", "-q", "-b", "main")
    repo.git(repo.clone, "push", "-q", "origin", "main")

    assert repo.reason("git push") is None


def test_push_to_someone_elses_pr_stays_silent(repo: Repo) -> None:
    repo.open_pulls("someone-else")

    assert repo.reason("git push") is None


def test_rejected_push_stays_silent(repo: Repo) -> None:
    repo.git(repo.clone, "commit", "-q", "--allow-empty", "-m", "y")

    assert repo.reason("git push") is None


@pytest.mark.parametrize("command", ["git push-status; git status", "git status", "echo git push"])
def test_a_command_that_is_not_a_push_stays_silent(repo: Repo, command: str) -> None:
    assert repo.reason(command) is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("## Summary\n\n- x\n", id="unstamped"),
        pytest.param("## Summary\n\n- x\n\n<!-- body-sha: 0123abc -->\n", id="stamped"),
    ],
)
def test_stamp_body_ends_with_one_stamp_for_the_new_sha(body: str) -> None:
    assert pr_body.stamp_body(body, "def456") == "## Summary\n\n- x\n\n<!-- body-sha: def456 -->\n"


@pytest.mark.parametrize(
    ("pr", "cwd_has_repo"),
    [
        pytest.param("https://github.com/owner/x/pull/7", False, id="url"),
        pytest.param("7", True, id="number"),
    ],
)
def test_stamp_patches_the_open_body_with_the_new_sha(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, pr: str, cwd_has_repo: bool
) -> None:
    (repo.state / "body.md").write_text("## Summary\n\n- x\n\n<!-- body-sha: 0123abc -->\n")
    monkeypatch.chdir(repo.clone if cwd_has_repo else repo.root)

    pr_body.main(["stamp", pr, "def456"])

    assert (repo.state / "patched-path").read_text().strip() == "repos/owner/x/pulls/7"
    patched = json.loads((repo.state / "patched.json").read_text())
    assert patched == {"body": "## Summary\n\n- x\n\n<!-- body-sha: def456 -->\n"}


def test_stamp_that_cannot_reach_the_pr_fails(repo: Repo) -> None:
    (repo.state / "body.md").unlink(missing_ok=True)

    with pytest.raises(SystemExit, match="could not update owner/x#7"):
        pr_body.stamp("owner/x", 7, "def456")


def test_post_push_prints_the_block_decision(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hook = {"cwd": str(repo.clone), "tool_input": {"command": "git push"}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(hook)))

    pr_body.main(["post-push"])

    assert json.loads(capsys.readouterr().out)["decision"] == "block"
