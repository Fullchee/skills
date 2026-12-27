#!/usr/bin/env python3
"""Build and publish the MDX pages in the current repo's docs/artifacts/.

Usage:
  artifact.py where                         # prints REPO, HOST and URL
  artifact.py preview                       # serves the pages locally and follows edits
  artifact.py build --out <dir> [--base /]  # writes the built site into <dir>
  artifact.py publish [<slug>]              # prints URL=<page or list of pages>

A public GitHub repo publishes to GitHub Pages, through a workflow that runs on push.
Any other repo publishes to its own Cloudflare Worker, behind a Cloudflare Access login.
A failure prints its reason to stderr and exits 1.
"""

import argparse
import http.client
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import IO, override
from urllib.parse import urlsplit

RENDERER = Path(__file__).resolve().parent.parent / "renderer"
PAGES = Path("docs/artifacts")
PAGE_SUFFIXES = (".mdx", ".md", ".html")
GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$")
WORKERS_DOMAIN = "fullchee.workers.dev"
ACCESS_DOMAIN = ".cloudflareaccess.com"
WORKFLOW = Path(".github/workflows/artifacts.yml")
WORKFLOW_TEXT = """\
name: Artifacts

on:
  push:
    branches: [main]
    paths: ["docs/artifacts/**", ".github/workflows/artifacts.yml"]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

jobs:
  publish:
    uses: Fullchee/skills/.github/workflows/publish-artifacts.yml@main
"""


class ArtifactError(Exception):
    pass


@dataclass(frozen=True)
class Repo:
    root: Path
    name: str
    owner: str | None
    is_public: bool

    @property
    def pages(self) -> Path:
        return self.root / PAGES

    @property
    def worker(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-")
        return f"{slug}-artifacts"

    @property
    def url(self) -> str:
        if self.is_public and self.owner:
            return f"https://{self.owner.lower()}.github.io/{self.name}"
        return f"https://{self.worker}.{WORKERS_DOMAIN}"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    @override
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: http.client.HTTPMessage,
        newurl: str,
    ) -> None:
        return None


def run(cmd: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> None:
    # stdout holds only this script's KEY=value lines.
    subprocess.run(cmd, cwd=cwd, check=True, stdout=sys.stderr, env={**os.environ, **(env or {})})


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def gh_api(owner: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    # The active gh account may not be the one that owns the repo.
    token = subprocess.run(["gh", "auth", "token", "--user", owner], check=False, capture_output=True, text=True)
    if token.returncode == 0:
        env["GH_TOKEN"] = token.stdout.strip()
    return subprocess.run(["gh", "api", *args], check=False, capture_output=True, text=True, env=env)


def is_public_on_github(owner: str, name: str) -> bool:
    result = gh_api(owner, f"repos/{owner}/{name}", "--jq", ".visibility")
    if result.returncode != 0:
        raise ArtifactError(f"Could not read the visibility of {owner}/{name}: {result.stderr.strip()}")
    return result.stdout.strip() == "public"


def find_repo(folder: Path) -> Repo:
    root = Path(git("rev-parse", "--show-toplevel", cwd=folder))
    remotes = git("remote", cwd=root).splitlines()
    remote = GITHUB_REMOTE.search(git("remote", "get-url", "origin", cwd=root)) if "origin" in remotes else None
    if remote is None:
        main_checkout = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root)).parent
        return Repo(root, main_checkout.name, None, is_public=False)
    owner, name = remote["owner"], remote["name"]
    return Repo(root, name, owner, is_public=is_public_on_github(owner, name))


def sync_pages(pages: Path, site: Path) -> None:
    ignore = shutil.ignore_patterns("*.html")
    for target in (site / "src/artifacts", site / "public/a"):
        shutil.rmtree(target, ignore_errors=True)
    if not pages.is_dir():
        return
    shutil.copytree(pages, site / "src/artifacts", ignore=ignore)
    for page in pages.rglob("*.html"):
        copy = site / "public/a" / page.relative_to(pages)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(page, copy)


def prepare_site(key: str, pages: Path | None) -> Path:
    """Copy the renderer and the pages into a cache folder, because the installed plugin is replaced on update."""
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    site = cache / "artifact" / key
    site.mkdir(parents=True, exist_ok=True)
    for old in site.iterdir():
        if old.name != "node_modules":
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    shutil.copytree(
        RENDERER, site, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "dist", ".astro", ".wrangler")
    )
    if pages:
        sync_pages(pages, site)
    run(["bun", "install", "--frozen-lockfile"], cwd=site)
    return site


def build_site(site: Path, *, base: str) -> Path:
    run(["bun", "run", "build"], cwd=site, env={"ARTIFACT_BASE": base})
    return site / "dist"


def build(folder: Path, *, out: Path, base: str) -> None:
    root = Path(git("rev-parse", "--show-toplevel", cwd=folder))
    dist = build_site(prepare_site(f"{root.name}-build", root / PAGES), base=base)
    # A repo with its own site keeps its home page and 404 page.
    out.mkdir(parents=True, exist_ok=True)
    for item in dist.iterdir():
        target = out / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        elif not target.exists():
            shutil.copy2(item, target)


def page_times(pages: Path) -> dict[Path, int]:
    return {path: path.stat().st_mtime_ns for path in pages.rglob("*") if path.is_file()}


def preview(folder: Path) -> None:
    root = Path(git("rev-parse", "--show-toplevel", cwd=folder))
    pages = root / PAGES
    site = prepare_site(f"{root.name}-preview", pages)
    seen = page_times(pages)
    # Stopping a background task sends SIGTERM, which would leave the server running.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    # Without --ignore-lock, Astro sees an agent, moves itself to the background and ends this loop.
    with subprocess.Popen(["bun", "run", "dev", "--ignore-lock"], cwd=site) as server:
        try:
            while server.poll() is None:
                time.sleep(0.5)
                if (now := page_times(pages)) != seen:
                    seen = now
                    sync_pages(pages, site)
        except KeyboardInterrupt:
            server.terminate()


def asks_for_login(url: str) -> bool:
    """Report whether Cloudflare Access redirects an anonymous visitor to its login page."""
    # Cloudflare can reject urllib's default agent, which would look like a missing login.
    request = urllib.request.Request(url, headers={"User-Agent": "artifact-skill"})  # noqa: S310 - https URL built from WORKERS_DOMAIN
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15):
            return False
    except urllib.error.HTTPError as error:
        host = urlsplit(error.headers.get("Location", "")).hostname or ""
        return host.endswith(ACCESS_DOMAIN)
    except (OSError, http.client.HTTPException) as error:
        raise ArtifactError(f"Could not check {url} for a login: {error}. Nothing was deployed.") from error


def require_latest_main(repo: Repo) -> None:
    """Refuse an old checkout: a deploy replaces the whole site, so it would remove newer pages."""
    if repo.owner is None:
        return
    git("fetch", "--quiet", "origin", "HEAD", cwd=repo.root)
    behind = git("rev-list", "--count", "HEAD..FETCH_HEAD", "--", str(PAGES), cwd=repo.root)
    if behind != "0":
        raise ArtifactError("This checkout is missing pages from the default branch. Rebase onto it, then publish.")


def deploy(repo: Repo, *, pages: Path | None) -> None:
    site = prepare_site(repo.worker, pages)
    build_site(site, base="/")
    run(["bun", "run", "wrangler", "deploy", "--name", repo.worker], cwd=site)


def publish_to_cloudflare(repo: Repo) -> None:
    require_latest_main(repo)
    if not asks_for_login(f"{repo.url}/a/"):
        # An empty site must exist before its login can be turned on.
        deploy(repo, pages=None)
        raise ArtifactError(
            f"{repo.url} does not ask for a login yet, so only an empty site is there. "
            f"Turn on Cloudflare Access for the {repo.worker} Worker, then publish again."
        )
    deploy(repo, pages=repo.pages)


def publishes_artifacts(workflow: Path) -> bool:
    text = workflow.read_text()
    return "publish-artifacts.yml@" in text or "artifact.py build" in text


def publish_to_github_pages(repo: Repo, owner: str) -> None:
    if any(publishes_artifacts(path) for path in (repo.root / WORKFLOW).parent.glob("*.y*ml")):
        return
    pages_api = f"repos/{owner}/{repo.name}/pages"
    if gh_api(owner, pages_api).returncode == 0:
        raise ArtifactError(
            f"{repo.name} already has a GitHub Pages site. "
            "Add an `artifact.py build` step to the workflow that deploys it."
        )
    created = gh_api(owner, "--method", "POST", pages_api, "-f", "build_type=workflow")
    if created.returncode != 0:
        raise ArtifactError(f"Could not turn on GitHub Pages: {created.stderr.strip()}")
    (repo.root / WORKFLOW).parent.mkdir(parents=True, exist_ok=True)
    (repo.root / WORKFLOW).write_text(WORKFLOW_TEXT)
    print(f"CREATED={WORKFLOW}")


def publish(slug: str | None) -> None:
    repo = find_repo(Path.cwd())
    if slug and not any((repo.pages / f"{slug}{suffix}").is_file() for suffix in PAGE_SUFFIXES):
        raise ArtifactError(f"No page {slug!r} in {repo.pages}.")
    if repo.is_public and repo.owner:
        publish_to_github_pages(repo, repo.owner)
    else:
        publish_to_cloudflare(repo)
    print(f"URL={repo.url}/a/{slug or ''}")


def where() -> None:
    repo = find_repo(Path.cwd())
    host = "github-pages" if repo.is_public else "cloudflare"
    print(f"REPO={repo.root}\nHOST={host}\nURL={repo.url}/a/")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and publish the pages in docs/artifacts/.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("where")
    commands.add_parser("preview")
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--out", type=Path, required=True)
    build_parser.add_argument("--base", default="/")
    commands.add_parser("publish").add_argument("slug", nargs="?")
    args = parser.parse_args(argv)
    try:
        if args.command == "where":
            where()
        elif args.command == "preview":
            preview(Path.cwd())
        elif args.command == "build":
            build(Path.cwd(), out=args.out, base=args.base)
        else:
            publish(args.slug)
    except (ArtifactError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
