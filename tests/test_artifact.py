import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import TYPE_CHECKING, override

import pytest

from tests.script_loader import load_script

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

artifact = load_script("skills/ship/artifact/scripts/artifact.py")

LIVE_URL = "https://demo.someone.workers.dev"


class Site:
    """A site on disk, with bun, wrangler and the login check faked."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.is_deployed = False
        self.has_login = True

    def configure(self, visibility: str, url: str | None) -> None:
        self.folder.mkdir(exist_ok=True)
        (self.folder / "artifacts.json").write_text(json.dumps({"visibility": visibility, "url": url}))
        artifact.save_pointer(self.folder)

    def add_page(self, path: str) -> None:
        page = self.folder / path
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Hello\n")

    def deploy(self, _folder: Path) -> str:
        self.is_deployed = True
        return f"Deployed demo triggers\n  {LIVE_URL}\n"


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Site:
    fake = Site(tmp_path / "site")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(artifact, "run", lambda _cmd, *, cwd: None)
    monkeypatch.setattr(artifact, "deploy", fake.deploy)
    monkeypatch.setattr(artifact, "asks_for_login", lambda _url: fake.has_login)
    return fake


def test_setup_creates_a_private_site_that_where_finds(site: Site, capsys: pytest.CaptureFixture[str]) -> None:
    assert artifact.main(["setup", str(site.folder), "--name", "my-pages"]) == 0
    assert artifact.main(["where"]) == 0

    assert f"SITE={site.folder}\nVISIBILITY=private\nURL=not deployed yet\n" in capsys.readouterr().out
    assert '"name": "my-pages"' in (site.folder / "wrangler.jsonc").read_text()
    assert "node_modules/" in (site.folder / ".gitignore").read_text()


@pytest.mark.parametrize(
    ("name", "existing_file", "error"),
    [
        pytest.param("My Pages", None, "is not a Worker name", id="bad worker name"),
        pytest.param("my-pages", "notes.txt", "is not empty", id="folder already in use"),
    ],
)
def test_setup_refuses(
    site: Site, capsys: pytest.CaptureFixture[str], name: str, existing_file: str | None, error: str
) -> None:
    if existing_file:
        site.add_page(existing_file)

    assert artifact.main(["setup", str(site.folder), "--name", name]) == 1
    assert error in capsys.readouterr().err


def test_first_publish_saves_the_url(site: Site, capsys: pytest.CaptureFixture[str]) -> None:
    site.configure("private", None)

    assert artifact.main(["publish"]) == 0
    assert capsys.readouterr().out == f"URL={LIVE_URL}/\n"
    assert artifact.read_settings(site.folder)["url"] == LIVE_URL


@pytest.mark.parametrize("page", ["src/pages/a/sleep.mdx", "public/a/sleep.html"])
def test_publish_prints_the_page_url(site: Site, capsys: pytest.CaptureFixture[str], page: str) -> None:
    site.configure("private", LIVE_URL)
    site.add_page(page)

    assert artifact.main(["publish", "sleep"]) == 0
    assert capsys.readouterr().out == f"URL={LIVE_URL}/a/sleep\n"


@pytest.mark.parametrize(
    ("url", "slug", "error"),
    [
        pytest.param(LIVE_URL, "sleep", "does not ask for a login", id="login is off"),
        pytest.param(None, "sleep", "was never deployed", id="first deploy would expose the page"),
        pytest.param(LIVE_URL, "slep", "No page 'slep'", id="misspelled page"),
    ],
)
def test_private_publish_deploys_nothing(
    site: Site, capsys: pytest.CaptureFixture[str], url: str | None, slug: str, error: str
) -> None:
    site.configure("private", url)
    site.add_page("src/pages/a/sleep.mdx")
    site.has_login = False

    assert artifact.main(["publish", slug]) == 1
    assert error in capsys.readouterr().err
    assert not site.is_deployed


def test_public_publish_needs_no_login(site: Site) -> None:
    site.configure("public", LIVE_URL)
    site.add_page("src/pages/a/sleep.mdx")
    site.has_login = False

    assert artifact.main(["publish", "sleep"]) == 0
    assert site.is_deployed


def test_use_refuses_a_folder_that_is_not_a_site(
    site: Site, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert artifact.main(["use", str(tmp_path)]) == 1
    assert "is not an artifacts site" in capsys.readouterr().err


@pytest.fixture
def server() -> Iterator[HTTPServer]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, _, location = self.path.strip("/").partition("/")
            self.send_response(int(status))
            if location:
                self.send_header("Location", f"https://{location}")
            self.end_headers()

        @override
        def log_message(self, format: str, *args: object) -> None:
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
