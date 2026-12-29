from __future__ import annotations

import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import TYPE_CHECKING

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

artifact = load_script("skills/ship/artifact/scripts/artifact.py")


def git(folder: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null"]
    subprocess.run(["git", *identity, *args], cwd=folder, check=True, capture_output=True)


class FakeHosts:
    """A git repo on disk, with GitHub, Cloudflare and the site build faked."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.visibility = "private"
        self.has_login = True
        self.has_pages_site = False
        self.deployed: list[Path | None] = []

    def add_page(self, name: str = "sleep.mdx") -> None:
        page = self.root / "docs/artifacts" / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Hello\n")

    def gh_api(self, _owner: str, *args: str) -> subprocess.CompletedProcess[str]:
        if args[-1] == ".visibility":
            is_known = self.visibility != "unknown"
            return subprocess.CompletedProcess(args, 0 if is_known else 1, f"{self.visibility}\n", "Not Found")
        is_found = "POST" in args or self.has_pages_site
        return subprocess.CompletedProcess(args, 0 if is_found else 1, "", "")

    def deploy(self, _repo: object, *, pages: Path | None) -> None:
        self.deployed.append(pages)


@pytest.fixture
def hosts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeHosts:
    root = tmp_path / "checkout"
    root.mkdir()
    git(root, "init", "--quiet", "--initial-branch=main")
    git(root, "remote", "add", "origin", "git@github.com:Someone/My.Notes.git")
    fake = FakeHosts(root.resolve())
    monkeypatch.chdir(root)
    monkeypatch.setattr(artifact, "gh_api", fake.gh_api)
    monkeypatch.setattr(artifact, "deploy", fake.deploy)
    monkeypatch.setattr(artifact, "require_latest_main", lambda _repo: None)
    monkeypatch.setattr(artifact, "asks_for_login", lambda _url: fake.has_login)
    return fake


@pytest.mark.parametrize(
    ("visibility", "expected"),
    [
        ("public", "HOST=github-pages\nURL=https://someone.github.io/My.Notes/a/\n"),
        ("private", "HOST=cloudflare\nURL=https://my-notes-artifacts.fullchee.workers.dev/a/\n"),
        ("internal", "HOST=cloudflare\nURL=https://my-notes-artifacts.fullchee.workers.dev/a/\n"),
    ],
)
def test_visibility_picks_the_host(
    hosts: FakeHosts, capsys: pytest.CaptureFixture[str], visibility: str, expected: str
) -> None:
    hosts.visibility = visibility

    assert artifact.main(["where"]) == 0
    assert capsys.readouterr().out.endswith(expected)


def test_repo_without_a_github_remote_is_private(hosts: FakeHosts, capsys: pytest.CaptureFixture[str]) -> None:
    git(hosts.root, "remote", "remove", "origin")

    assert artifact.main(["where"]) == 0
    assert "HOST=cloudflare\nURL=https://checkout-artifacts." in capsys.readouterr().out


def test_unknown_visibility_publishes_nothing(hosts: FakeHosts, capsys: pytest.CaptureFixture[str]) -> None:
    hosts.visibility = "unknown"
    hosts.add_page()

    assert artifact.main(["publish", "sleep"]) == 1
    assert "Could not read the visibility" in capsys.readouterr().err
    assert hosts.deployed == []


@pytest.mark.parametrize("page", ["sleep.mdx", "sleep.html"])
def test_private_publish_uploads_the_pages(hosts: FakeHosts, capsys: pytest.CaptureFixture[str], page: str) -> None:
    hosts.add_page(page)

    assert artifact.main(["publish", "sleep"]) == 0
    assert hosts.deployed == [hosts.root / "docs/artifacts"]
    assert capsys.readouterr().out == "URL=https://my-notes-artifacts.fullchee.workers.dev/a/sleep\n"


def test_private_publish_without_a_login_uploads_only_an_empty_site(
    hosts: FakeHosts, capsys: pytest.CaptureFixture[str]
) -> None:
    hosts.add_page()
    hosts.has_login = False

    assert artifact.main(["publish", "sleep"]) == 1
    assert hosts.deployed == [None]
    assert "does not ask for a login yet" in capsys.readouterr().err


def test_misspelled_page_publishes_nothing(hosts: FakeHosts, capsys: pytest.CaptureFixture[str]) -> None:
    hosts.add_page()

    assert artifact.main(["publish", "slep"]) == 1
    assert "No page 'slep'" in capsys.readouterr().err
    assert hosts.deployed == []


def test_first_public_publish_adds_the_workflow_once(hosts: FakeHosts, capsys: pytest.CaptureFixture[str]) -> None:
    hosts.visibility = "public"
    hosts.add_page()

    assert artifact.main(["publish", "sleep"]) == 0
    assert "CREATED=.github/workflows/artifacts.yml\n" in capsys.readouterr().out
    hosts.has_pages_site = True
    assert artifact.main(["publish", "sleep"]) == 0
    assert capsys.readouterr().out == "URL=https://someone.github.io/My.Notes/a/sleep\n"
    assert hosts.deployed == []


def test_public_publish_keeps_an_existing_pages_site(hosts: FakeHosts, capsys: pytest.CaptureFixture[str]) -> None:
    hosts.visibility = "public"
    hosts.has_pages_site = True
    hosts.add_page()

    assert artifact.main(["publish", "sleep"]) == 1
    assert "already has a GitHub Pages site" in capsys.readouterr().err
    assert not (hosts.root / ".github").exists()


def test_checkout_missing_newer_pages_is_refused(tmp_path: Path) -> None:
    upstream, clone = tmp_path / "upstream", tmp_path / "clone"
    upstream.mkdir()
    git(upstream, "init", "--quiet", "--initial-branch=main")
    git(upstream, "commit", "--quiet", "--allow-empty", "-m", "start")
    git(tmp_path, "clone", "--quiet", str(upstream), str(clone))
    repo = artifact.Repo(clone, "notes", "Someone", is_public=False)
    artifact.require_latest_main(repo)

    (upstream / "docs/artifacts").mkdir(parents=True)
    (upstream / "docs/artifacts/new.mdx").write_text("# New\n")
    git(upstream, "add", ".")
    git(upstream, "commit", "--quiet", "-m", "add a page")

    with pytest.raises(artifact.ArtifactError, match="missing pages"):
        artifact.require_latest_main(repo)


def test_build_keeps_the_home_page_of_an_existing_site(
    hosts: FakeHosts, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dist, out = tmp_path / "dist", tmp_path / "out"
    (dist / "a").mkdir(parents=True)
    (dist / "index.html").write_text("artifacts")
    (dist / "a/sleep.html").write_text("sleep")
    out.mkdir()
    (out / "index.html").write_text("skill map")
    monkeypatch.setattr(artifact, "prepare_site", lambda _key, _pages: tmp_path)
    monkeypatch.setattr(artifact, "build_site", lambda _site, *, base: dist)

    assert artifact.main(["build", "--out", str(out)]) == 0
    assert (out / "index.html").read_text() == "skill map"
    assert (out / "a/sleep.html").read_text() == "sleep"


@pytest.fixture
def server() -> Iterator[HTTPServer]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, _, location = self.path.strip("/").partition("/")
            self.send_response(int(status))
            if location:
                self.send_header("Location", f"https://{location}")
            self.end_headers()

        # typing has @override only since Python 3.12.
        def log_message(self, *_args: object) -> None:  # ty: ignore[missing-override-decorator, incompatible-method-override]
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as http:
        threading.Thread(target=http.serve_forever, args=(0.01,), daemon=True).start()
        yield http
        http.shutdown()


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        pytest.param("302/team.cloudflareaccess.com/login", True, id="Access login"),
        pytest.param("302/example.com/login", False, id="redirect elsewhere"),
        pytest.param("302/evilcloudflareaccess.com/login", False, id="lookalike domain"),
        pytest.param("200", False, id="open page"),
        pytest.param("404", False, id="open site, missing page"),
    ],
)
def test_asks_for_login(server: HTTPServer, response: str, expected: bool) -> None:
    assert artifact.asks_for_login(f"http://127.0.0.1:{server.server_port}/{response}") is expected


def test_unreachable_site_stops_the_publish() -> None:
    with pytest.raises(artifact.ArtifactError, match="Nothing was deployed"):
        artifact.asks_for_login("http://127.0.0.1:1/")
