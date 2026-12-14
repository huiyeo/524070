"""Shared Astro build, static server, and strict Playwright listeners for Seam 1 & Seam 2 tests."""

from __future__ import annotations

import atexit
import functools
import http.server
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlparse

import yaml

try:
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except ImportError:
    sync_playwright = None
    HAS_PLAYWRIGHT = False

def _find_chrome_bin() -> str | None:
    system_bin = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if system_bin:
        return system_bin
    cache_root = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or (Path.home() / ".cache" / "ms-playwright"))
    if cache_root.is_dir():
        for pattern in ("chromium-*/chrome-linux/chrome", "chromium-*/chrome-linux64/chrome"):
            matches = sorted(cache_root.glob(pattern))
            if matches:
                return str(matches[-1])
    return None


CHROME_BIN = _find_chrome_bin()
ROOT = Path(__file__).resolve().parent.parent
HOME_CULM_LIMIT = 5
HOME_SLATS_LIMIT = 5


def load_published_articles(articles_dir: Path | None = None) -> list[dict]:
    """Read non-draft articles sorted identically to src/data/content.ts."""
    target_dir = articles_dir or (ROOT / "src" / "content" / "articles")
    articles: list[dict] = []
    for md_path in sorted(target_dir.glob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
        meta = yaml.safe_load(match.group(1)) if match else {}
        if meta.get("draft"):
            continue
        date_val = meta.get("date", "")
        date_str = date_val.isoformat()[:10] if hasattr(date_val, "isoformat") else str(date_val)
        articles.append(
            {
                "slug": md_path.stem,
                "title": str(meta.get("title", "")),
                "date": date_str,
                "category": str(meta.get("category", "")),
                "order": meta.get("order"),
            }
        )
    articles.sort(key=lambda a: a["slug"])
    articles.sort(key=lambda a: a["date"], reverse=True)
    articles.sort(key=lambda a: a["order"] if a["order"] is not None else math.inf)
    return articles


def load_published_projects(projects_dir: Path | None = None) -> list[dict]:
    """Read non-draft projects sorted identically to src/data/content.ts."""
    target_dir = projects_dir or (ROOT / "src" / "content" / "projects")
    projects: list[dict] = []
    for md_path in sorted(target_dir.glob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
        meta = yaml.safe_load(match.group(1)) if match else {}
        if meta.get("draft"):
            continue
        projects.append(
            {
                "slug": md_path.stem,
                "title": str(meta.get("title", "")),
                "year": str(meta.get("year", "")),
                "order": meta.get("order"),
            }
        )
    projects.sort(key=lambda p: p["slug"])
    projects.sort(key=lambda p: p["year"], reverse=True)
    projects.sort(key=lambda p: p["order"] if p["order"] is not None else math.inf)
    return projects

_SHARED_DIST_DIR: Path | None = None
_SHARED_TMP_DIR: tempfile.TemporaryDirectory[str] | None = None


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def build_astro(out_dir: Path) -> Path:
    proc = subprocess.run(
        ["npx", "--no-install", "astro", "build", "--outDir", str(out_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "ASTRO_TELEMETRY_DISABLED": "1"},
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"astro build failed (exit {proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return out_dir


def _cleanup_shared_tmp() -> None:
    global _SHARED_TMP_DIR
    if _SHARED_TMP_DIR is not None:
        _SHARED_TMP_DIR.cleanup()
        _SHARED_TMP_DIR = None


def get_shared_astro_dist() -> Path:
    """Return a single cached Astro dist/ directory per test process.

    Reuses ASTRO_TEST_DIST when set by scripts/check.sh after `npm run build`,
    otherwise builds once into a temporary directory cleaned up at process exit.
    """
    global _SHARED_DIST_DIR, _SHARED_TMP_DIR

    env_dist = os.environ.get("ASTRO_TEST_DIST")
    if env_dist:
        candidate = Path(env_dist).resolve()
        if not candidate.is_dir():
            raise AssertionError(f"ASTRO_TEST_DIST does not point to an existing directory: {candidate}")
        return candidate

    if _SHARED_DIST_DIR is not None and _SHARED_DIST_DIR.is_dir():
        return _SHARED_DIST_DIR

    _SHARED_TMP_DIR = tempfile.TemporaryDirectory(prefix="524070-astro-test-")
    atexit.register(_cleanup_shared_tmp)
    _SHARED_DIST_DIR = build_astro(Path(_SHARED_TMP_DIR.name) / "dist")
    return _SHARED_DIST_DIR


def start_static_server(dist_dir: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    handler = functools.partial(QuietHTTPRequestHandler, directory=str(dist_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def attach_strict_listeners(
    page,
    base_url: str,
    *,
    loaded_fonts: list[str] | None = None,
) -> list[str]:
    """Attach strict pageerror/console/network checks and mock external CJK font CDN."""
    errors: list[str] = []

    page.route(
        "https://cdn.staticfile.net/**",
        lambda route: route.fulfill(
            status=200,
            content_type="text/css",
            body="/* mocked external CJK font */",
        ),
    )
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on(
        "console",
        lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None,
    )

    def on_response(resp) -> None:
        url = resp.url
        if not url.startswith(base_url):
            return
        if resp.status >= 400:
            errors.append(f"http {resp.status}: {url}")
        elif loaded_fonts is not None and ".woff2" in url and resp.status == 200:
            loaded_fonts.append(url)

    def on_request_failed(req) -> None:
        if not req.url.startswith(base_url):
            return
        failure = str(req.failure or "")
        # Chromium may cancel an in-flight /favicon.svg fetch during reload/navigation races.
        if urlparse(req.url).path == "/favicon.svg" and "ERR_ABORTED" in failure:
            return
        errors.append(f"requestfailed: {req.url} ({req.failure})")

    page.on("response", on_response)
    page.on("requestfailed", on_request_failed)
    return errors


def assert_zero_broken_root_relative_links(testcase, dist_dir: Path) -> None:
    """Verify every root-relative href/src across built HTML files resolves to a file in dist_dir."""
    for html_file in sorted(dist_dir.rglob("*.html")):
        text = html_file.read_text(encoding="utf-8")
        for m in re.finditer(r'(?:href|src)="(/[^"]*)"', text):
            target = m.group(1).split("#", 1)[0].split("?", 1)[0]
            resolved = (
                dist_dir / "index.html"
                if target == "/"
                else dist_dir / target.lstrip("/") / "index.html"
                if target.endswith("/")
                else dist_dir / target.lstrip("/")
            )
            testcase.assertTrue(resolved.is_file(), f"Broken link {target} in {html_file.relative_to(dist_dir)}")


class CompactTestCase(unittest.TestCase):
    """TestCase base that prevents huge minified HTML/CSS dumps on assertion failures."""

    maxDiff = 400
    _MAX_HAYSTACK_REPR = 240

    @classmethod
    def _clip(cls, value: object) -> str:
        text = repr(value)
        if len(text) <= cls._MAX_HAYSTACK_REPR:
            return text
        return f"{text[:cls._MAX_HAYSTACK_REPR]}... <truncated, {len(text)} chars>"

    def assertIn(self, member, container, msg=None) -> None:
        if member not in container:
            standard = f"{member!r} not found in {self._clip(container)}"
            self.fail(self._formatMessage(msg, standard))

    def assertNotIn(self, member, container, msg=None) -> None:
        if member in container:
            standard = f"{member!r} unexpectedly found in {self._clip(container)}"
            self.fail(self._formatMessage(msg, standard))

    def assertRegex(self, text, expected_regex, msg=None) -> None:
        pattern = re.compile(expected_regex) if isinstance(expected_regex, (str, bytes)) else expected_regex
        if not pattern.search(text):
            standard = f"Regex didn't match: {pattern.pattern!r} not found in {self._clip(text)}"
            self.fail(self._formatMessage(msg, standard))

    def assertNotRegex(self, text, unexpected_regex, msg=None) -> None:
        pattern = re.compile(unexpected_regex) if isinstance(unexpected_regex, (str, bytes)) else unexpected_regex
        match = pattern.search(text)
        if match:
            standard = f"Regex matched: {pattern.pattern!r} matches {match.group(0)!r} in {self._clip(text)}"
            self.fail(self._formatMessage(msg, standard))
