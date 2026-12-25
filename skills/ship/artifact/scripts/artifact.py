#!/usr/bin/env python3
"""Set up and publish the artifacts site: MDX pages on Cloudflare Workers static assets.

Usage:
  artifact.py setup <folder> --name <worker-name> [--visibility private|public]
  artifact.py use <folder>       # point at an existing site
  artifact.py where              # prints SITE, VISIBILITY and URL
  artifact.py publish [<slug>]   # builds, deploys and prints URL=<page or home page>

The site's folder is saved in $XDG_CONFIG_HOME/artifacts/site (default ~/.config).
A failure prints its reason to stderr and exits 1.
"""

import argparse
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import IO, TypedDict, cast, override
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).resolve().parent.parent / "template"
SETTINGS = "artifacts.json"
WORKER_NAME = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
WORKERS_DEV_URL = re.compile(r"https://[\w.-]+\.workers\.dev")
ACCESS_DOMAIN = ".cloudflareaccess.com"
PAGE_FILES = (("src/pages/a", ".mdx"), ("src/pages/a", ".md"), ("src/pages/a", ".astro"), ("public/a", ".html"))


class Settings(TypedDict):
    visibility: str
    url: str | None


class ArtifactError(Exception):
    pass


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


def run(cmd: list[str], *, cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, check=True)


def deploy(site: Path) -> str:
    result = subprocess.run(
        ["bun", "run", "wrangler", "deploy"], cwd=site, check=False, stdout=subprocess.PIPE, text=True
    )
    print(result.stdout, file=sys.stderr)
    result.check_returncode()
    return result.stdout


def pointer() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config_home) / "artifacts" / "site"


def save_pointer(site: Path) -> None:
    pointer().parent.mkdir(parents=True, exist_ok=True)
    pointer().write_text(f"{site}\n")


def find_site() -> Path:
    if not pointer().is_file():
        raise ArtifactError("No artifacts site is set up. Run `artifact.py setup` first.")
    site = Path(pointer().read_text().strip())
    if not (site / SETTINGS).is_file():
        raise ArtifactError(f"No artifacts site at {site}. Run `artifact.py use <folder>` with its new folder.")
    return site


def read_settings(site: Path) -> Settings:
    settings = cast("Settings", json.loads((site / SETTINGS).read_text()))
    if settings["visibility"] not in {"private", "public"}:
        raise ArtifactError(f"visibility in {site / SETTINGS} must be private or public.")
    return settings


def write_settings(site: Path, settings: Settings) -> None:
    (site / SETTINGS).write_text(json.dumps(settings, indent=2) + "\n")


def setup(folder: Path, *, name: str, visibility: str) -> None:
    if not WORKER_NAME.fullmatch(name):
        raise ArtifactError(f"{name!r} is not a Worker name: use lowercase letters, digits and dashes.")
    site = folder.expanduser().resolve()
    if site.exists() and any(site.iterdir()):
        raise ArtifactError(f"{site} is not empty.")
    shutil.copytree(
        TEMPLATE, site, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "dist", ".astro", ".wrangler")
    )
    # The template stores it without the dot, so git applies it only in the new site.
    (site / "gitignore").rename(site / ".gitignore")
    config = site / "wrangler.jsonc"
    config.write_text(config.read_text().replace('"name": "artifacts"', f'"name": "{name}"'))
    write_settings(site, {"visibility": visibility, "url": None})
    run(["bun", "install"], cwd=site)
    run(["git", "init", "--quiet", "--initial-branch=main"], cwd=site)
    save_pointer(site)
    print(f"SITE={site}")


def asks_for_login(url: str) -> bool:
    """Report whether Cloudflare Access redirects an anonymous visitor to its login page."""
    # Cloudflare can reject urllib's default agent, which would look like a missing login.
    request = urllib.request.Request(url, headers={"User-Agent": "artifact-skill"})  # noqa: S310 - https URL from the user's own settings
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15):
            return False
    except urllib.error.HTTPError as error:
        host = urlsplit(error.headers.get("Location", "")).hostname or ""
        return host.endswith(ACCESS_DOMAIN)
    except (OSError, http.client.HTTPException) as error:
        raise ArtifactError(f"Could not check {url} for a login: {error}. Nothing was deployed.") from error


def has_pages(site: Path) -> bool:
    return any(True for root, ext in PAGE_FILES for _ in (site / root).rglob(f"*{ext}"))


def require_login(site: Path, settings: Settings) -> None:
    url = settings["url"]
    if url is None:
        if has_pages(site):
            raise ArtifactError(
                "This private site has pages but was never deployed, so nothing protects them yet. "
                "Move the pages out, publish the empty site, turn on Cloudflare Access, then publish them."
            )
        return
    if has_pages(site) and not asks_for_login(f"{url}/a/"):
        raise ArtifactError(f"{url} does not ask for a login. Turn on Cloudflare Access for it. Nothing was deployed.")


def publish(slug: str | None) -> None:
    site = find_site()
    settings = read_settings(site)
    if slug and not any((site / root / f"{slug}{ext}").is_file() for root, ext in PAGE_FILES):
        raise ArtifactError(f"No page {slug!r} in {site / 'src/pages/a'}.")
    if settings["visibility"] == "private":
        require_login(site, settings)
    run(["bun", "run", "build"], cwd=site)
    output = deploy(site)
    if settings["url"] is None:
        found = WORKERS_DEV_URL.search(output)
        if not found:
            raise ArtifactError(f"Deployed, but wrangler printed no workers.dev URL. Set url in {site / SETTINGS}.")
        settings["url"] = found.group()
        write_settings(site, settings)
    print(f"URL={settings['url']}/{f'a/{slug}' if slug else ''}")


def use(folder: Path) -> None:
    site = folder.expanduser().resolve()
    if not (site / SETTINGS).is_file():
        raise ArtifactError(f"{site} has no {SETTINGS}, so it is not an artifacts site.")
    save_pointer(site)
    print(f"SITE={site}")


def where() -> None:
    site = find_site()
    settings = read_settings(site)
    print(f"SITE={site}\nVISIBILITY={settings['visibility']}\nURL={settings['url'] or 'not deployed yet'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up and publish the artifacts site.")
    commands = parser.add_subparsers(dest="command", required=True)
    setup_parser = commands.add_parser("setup")
    setup_parser.add_argument("folder", type=Path)
    setup_parser.add_argument("--name", required=True)
    setup_parser.add_argument("--visibility", choices=["private", "public"], default="private")
    commands.add_parser("use").add_argument("folder", type=Path)
    commands.add_parser("where")
    commands.add_parser("publish").add_argument("slug", nargs="?")
    args = parser.parse_args(argv)
    try:
        if args.command == "setup":
            setup(args.folder, name=args.name, visibility=args.visibility)
        elif args.command == "use":
            use(args.folder)
        elif args.command == "where":
            where()
        else:
            publish(args.slug)
    except (ArtifactError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
