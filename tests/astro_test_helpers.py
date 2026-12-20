"""Shared Astro build, static server, and strict Playwright listeners for Seam 1 & Seam 2 tests."""

from __future__ import annotations

import atexit
import functools
import http.server
import json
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

    HAS_PLAYWRIGHT = os.environ.get("SKIP_SEAM2") != "1"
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


def expected_home_slat_count(published_project_count: int) -> int:
    """Match BambooSlats.astro: real published projects capped at HOME_SLATS_LIMIT."""
    return min(published_project_count, HOME_SLATS_LIMIT)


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
    """Read non-draft projects normalized and sorted identically to src/data/content.ts."""
    target_dir = (projects_dir or (ROOT / "src" / "content" / "projects")).resolve()
    snapshot_path = target_dir.parents[1] / "data" / "github-projects.snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8")) if snapshot_path.is_file() else None

    raw_entries: list[dict] = []
    for md_path in sorted(target_dir.rglob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
        meta = yaml.safe_load(match.group(1)) if match else {}
        if not isinstance(meta, dict) or meta.get("draft"):
            continue
        body = match.group(2) if match else ""
        slug = md_path.relative_to(target_dir).with_suffix("").as_posix()
        raw_entries.append({"id": slug, "data": meta, "hasBody": bool(body.strip())})

    node_script = (
        "import { compareProjects, lookupRepoSnapshot, normalizeProject } from './src/data/projects-shared.mjs';"
        "const { entries, snapshot } = JSON.parse(process.argv[1]);"
        "const normalized = entries.map((item) => {"
        "  const repoSnap = lookupRepoSnapshot(snapshot, item.data.githubRepo);"
        "  const proj = normalizeProject(item.data, repoSnap);"
        "  return { ...proj, id: item.id, slug: item.id, hasBody: item.hasBody };"
        "}).sort(compareProjects);"
        "process.stdout.write(JSON.stringify(normalized));"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", node_script, json.dumps({"entries": raw_entries, "snapshot": snapshot})],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"load_published_projects failed:\n{proc.stderr}")
    return json.loads(proc.stdout)


_SHARED_DIST_DIR: Path | None = None
_SHARED_TMP_DIR: tempfile.TemporaryDirectory[str] | None = None
_SHARED_FIXTURE_SITE_DIR: Path | None = None
_SHARED_FIXTURE_DIST_DIR: Path | None = None
_SHARED_FIXTURE_TMP_DIR: tempfile.TemporaryDirectory[str] | None = None

FIXTURE_ARTICLE_NEWEST_SLUG = "fixture-newest"
FIXTURE_ARTICLE_PINNED_SLUG = "fixture-pinned"
FIXTURE_ARTICLE_OLDER_SLUG = "fixture-older"
FIXTURE_TOOL_RELEASED_SLUG = "fixture-tool-released"
FIXTURE_TOOL_NORELEASE_SLUG = "fixture-tool-norelease"
FIXTURE_PUBLISHED_ARTICLE_COUNT = 3
FIXTURE_SHOWCASE_PROJECT_COUNT = 5
FIXTURE_PUBLISHED_PROJECT_COUNT = 7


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
    global _SHARED_TMP_DIR, _SHARED_FIXTURE_TMP_DIR
    if _SHARED_TMP_DIR is not None:
        _SHARED_TMP_DIR.cleanup()
        _SHARED_TMP_DIR = None
    if _SHARED_FIXTURE_TMP_DIR is not None:
        _SHARED_FIXTURE_TMP_DIR.cleanup()
        _SHARED_FIXTURE_TMP_DIR = None


def get_shared_fixture_astro_site() -> tuple[Path, Path]:
    """Return a cached isolated Astro site + dist/ populated with rich fixture entries.

    Used for feature-level regression tests (draft filtering, pin/date ordering,
    GFM footnotes -> sidenotes, multi-category archive filter, prev/next pager,
    rich-media rehype parity, multi-project bamboo slats, and synced tool projects)
    so full coverage is preserved regardless of how many live CMS entries exist.
    """
    global _SHARED_FIXTURE_SITE_DIR, _SHARED_FIXTURE_DIST_DIR, _SHARED_FIXTURE_TMP_DIR

    if (
        _SHARED_FIXTURE_SITE_DIR is not None
        and _SHARED_FIXTURE_DIST_DIR is not None
        and _SHARED_FIXTURE_DIST_DIR.is_dir()
    ):
        return _SHARED_FIXTURE_SITE_DIR, _SHARED_FIXTURE_DIST_DIR

    _SHARED_FIXTURE_TMP_DIR = tempfile.TemporaryDirectory(prefix="524070-fixture-site-")
    atexit.register(_cleanup_shared_tmp)
    site = Path(_SHARED_FIXTURE_TMP_DIR.name) / "site"
    site.mkdir()
    for name in ("src", "public"):
        shutil.copytree(ROOT / name, site / name)
    for name in ("astro.config.mjs", "package.json", "tsconfig.json"):
        shutil.copy2(ROOT / name, site / name)
    (site / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)

    articles = site / "src" / "content" / "articles"
    (articles / "fixture-draft.md").write_text(
        "---\n"
        "title: 草稿夹具文章\n"
        "date: 2999-01-01\n"
        "category: TEST · 草稿\n"
        "summary: 不应发布\n"
        "readingTime: ''\n"
        "order: null\n"
        "draft: true\n"
        "---\n\n"
        "草稿正文。\n",
        encoding="utf-8",
    )
    (articles / f"{FIXTURE_ARTICLE_NEWEST_SLUG}.md").write_text(
        "---\n"
        "title: 最新夹具文章\n"
        "date: 2999-01-02\n"
        "category: TEST · 富媒体\n"
        "summary: 覆盖边注、目录、代码块、图片懒加载与宽表格的夹具文章。\n"
        "readingTime: ''\n"
        "order: null\n"
        "draft: false\n"
        "---\n\n"
        "## 一、竹林阅读布局\n\n"
        "最新正文采用独立路由承载长文阅读体验。[^1]\n\n"
        "## 二、色彩与对比度\n\n"
        "正文字色在宣纸底色上保持高可读性。[^2]\n\n"
        "```css\n"
        ":root {\n"
        "  --ink: #1f2a22;\n"
        "}\n"
        "```\n\n"
        "## 三、富媒体排版\n\n"
        "![竹林封面](/og-cover.png)\n\n"
        "| 字段 | 说明 | 备注 |\n"
        "| --- | --- | --- |\n"
        "| image | 懒加载 | 自动注入 |\n\n"
        "## 四、收束\n\n"
        "夹具文章收尾段落。\n\n"
        "[^1]: 独立路由让阅读器与交互空间彼此隔离。\n"
        "[^2]: 主墨色与宣纸底对比度约 13.9:1。\n",
        encoding="utf-8",
    )
    (articles / f"{FIXTURE_ARTICLE_PINNED_SLUG}.md").write_text(
        '---\n'
        'title: "置顶夹具文章"\n'
        'date: "2000-01-01"\n'
        'category: "TEST · 置顶"\n'
        'summary: "置顶"\n'
        'order: 1\n'
        '---\n\n'
        '## 置顶章节\n\n'
        '置顶正文。\n',
        encoding="utf-8",
    )
    (articles / f"{FIXTURE_ARTICLE_OLDER_SLUG}.md").write_text(
        "---\n"
        "title: 归档夹具文章\n"
        "date: 2025-01-01\n"
        "category: TEST · 归档\n"
        "summary: 用于验证日期降序与翻页器。\n"
        "readingTime: ''\n"
        "order: null\n"
        "draft: false\n"
        "---\n\n"
        "## 归档章节\n\n"
        "归档夹具正文。\n",
        encoding="utf-8",
    )

    projects = site / "src" / "content" / "projects"
    (projects / "fixture-draft-project.md").write_text(
        "---\n"
        "title: 草稿夹具项目\n"
        "subtitle: 不应发布\n"
        "foldedTitle: 草稿\n"
        "summary: 不应发布\n"
        "year: 2999\n"
        "role: TEST\n"
        "stack: TEST\n"
        "status: TEST\n"
        "linkUrl: ''\n"
        "linkLabel: ''\n"
        "order: null\n"
        "draft: true\n"
        "---\n\n"
        "草稿项目正文。\n",
        encoding="utf-8",
    )
    for idx in range(1, FIXTURE_SHOWCASE_PROJECT_COUNT + 1):
        footnote_ref = "[^1]" if idx == 1 else ""
        footnote_def = "\n[^1]: 项目正文脚注在单栏布局中支持点击行内展开。\n" if idx == 1 else ""
        (projects / f"fixture-proj-{idx}.md").write_text(
            f"---\n"
            f"title: 夹具项目 {idx}\n"
            f"subtitle: 副标题 {idx}\n"
            f"foldedTitle: 夹具{idx}\n"
            f"summary: 夹具项目简介 {idx}\n"
            f"year: {2020 + idx}\n"
            f"role: TEST\n"
            f"stack: Astro · CSS\n"
            f"status: 运行中\n"
            f"---\n\n"
            f"## 一、概览\n\n"
            f"夹具项目正文 {idx}。{footnote_ref}\n\n"
            f"## 二、实现\n\n"
            f"```bash\n"
            f"echo fixture-{idx}\n"
            f"```\n\n"
            f"## 三、结语\n\n"
            f"夹具项目结语 {idx}。\n"
            f"{footnote_def}",
            encoding="utf-8",
        )

    (projects / f"{FIXTURE_TOOL_RELEASED_SLUG}.md").write_text(
        "---\n"
        "title: 夹具桌面工具\n"
        "foldedTitle: 夹具工具\n"
        "summary: 面向桌面环境的轻量工具夹具，覆盖优缺点对照、主安装包直链与版本同步展示。\n"
        "githubRepo: huiyeo/Fixture-Tool-Released\n"
        "pros:\n"
        "  - 单文件轻量化部署，常驻内存占用极低\n"
        "  - 自动筛选 Windows 安装包主下载链接\n"
        "cons:\n"
        "  - 仅用于离线夹具测试，不执行系统操作\n"
        "  - 暂不提供多平台自动更新器\n"
        "---\n",
        encoding="utf-8",
    )
    (projects / f"{FIXTURE_TOOL_NORELEASE_SLUG}.md").write_text(
        "---\n"
        "title: 夹具无发行工具\n"
        "foldedTitle: 无发行版\n"
        "summary: 已同步公开仓库但尚无正式 Release 时的降级展示夹具。\n"
        "githubRepo: huiyeo/fixture-tool-norelease\n"
        "---\n",
        encoding="utf-8",
    )

    snapshot_file = site / "src" / "data" / "github-projects.snapshot.json"
    existing_snapshot = json.loads(snapshot_file.read_text(encoding="utf-8")) if snapshot_file.is_file() else {}
    repos = dict(existing_snapshot.get("repos") or {})
    repos["huiyeo/fixture-tool-released"] = {
        "repo": "huiyeo/Fixture-Tool-Released",
        "htmlUrl": "https://github.com/huiyeo/Fixture-Tool-Released",
        "primaryLanguage": "Rust",
        "licenseSpdx": "MIT",
        "isArchived": False,
        "pushedAt": "2026-12-18",
        "latestRelease": {
            "tagName": "v1.4.0",
            "publishedAt": "2026-12-18",
            "htmlUrl": "https://github.com/huiyeo/Fixture-Tool-Released/releases/tag/v1.4.0",
            "assets": [
                {
                    "name": "FixtureTool-1.4.0-x64.zip",
                    "downloadUrl": "https://github.com/huiyeo/Fixture-Tool-Released/releases/download/v1.4.0/FixtureTool-1.4.0-x64.zip",
                    "size": 2457600,
                    "kind": "archive",
                },
                {
                    "name": "FixtureTool-1.4.0-setup.exe",
                    "downloadUrl": "https://github.com/huiyeo/Fixture-Tool-Released/releases/download/v1.4.0/FixtureTool-1.4.0-setup.exe",
                    "size": 4404019,
                    "kind": "installer",
                },
            ],
        },
    }
    repos["huiyeo/fixture-tool-norelease"] = {
        "repo": "huiyeo/fixture-tool-norelease",
        "htmlUrl": "https://github.com/huiyeo/fixture-tool-norelease",
        "primaryLanguage": "Go",
        "licenseSpdx": "Apache-2.0",
        "isArchived": False,
        "pushedAt": "2026-11-01",
        "latestRelease": None,
    }
    fixture_snapshot = {
        "schemaVersion": 1,
        "syncedAt": "2026-12-18T12:00:00Z",
        "repos": repos,
    }
    snapshot_file.write_text(json.dumps(fixture_snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    proc = subprocess.run(
        ["npx", "--no-install", "astro", "build"],
        cwd=site,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "ASTRO_TELEMETRY_DISABLED": "1"},
    )
    if proc.returncode != 0:
        raise AssertionError(f"fixture astro build failed:\n{proc.stdout}\n{proc.stderr}")

    _SHARED_FIXTURE_SITE_DIR = site
    _SHARED_FIXTURE_DIST_DIR = site / "dist"
    return _SHARED_FIXTURE_SITE_DIR, _SHARED_FIXTURE_DIST_DIR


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
