#!/usr/bin/env python3
"""Build or serve the Astro site in headless Chrome (SwiftShader WebGL) and capture 18 visual-audit PNGs."""

from __future__ import annotations

import argparse
import contextlib
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.astro_test_helpers import (
    CHROME_BIN,
    build_astro,
    load_published_articles,
    load_published_projects,
    start_static_server,
)

OUTPUT_NAMES = (
    "home_desktop.png",
    "home_slats_culm.png",
    "egg_revealed.png",
    "home_mobile.png",
    "article_desktop.png",
    "article_mobile.png",
    "articles_archive_desktop.png",
    "project_desktop.png",
    "projects_archive_desktop.png",
    "not_found_desktop.png",
    "not_found_mobile.png",
    "go_desktop.png",
    "go_reader.png",
    "admin_preview_article_split.png",
    "admin_preview_project_wide.png",
    "admin_preview_rich_media.png",
    "admin_preview_project_tool_desktop.png",
    "admin_preview_project_tool_mobile.png",
)


def _pick_sample_article_slug() -> str | None:
    published = load_published_articles()
    if not published:
        return None
    for entry in published:
        md_text = (ROOT / "src" / "content" / "articles" / f"{entry['slug']}.md").read_text(encoding="utf-8")
        if "[^1]" in md_text:
            return entry["slug"]
    return published[0]["slug"]


def _pick_sample_project_slug() -> str | None:
    published = load_published_projects()
    return published[0]["slug"] if published else None


def _load_content_entry(collection: str, slug: str) -> dict:
    md_text = (ROOT / "src" / "content" / collection / f"{slug}.md").read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", md_text, re.S)
    assert match, f"Missing frontmatter in {collection}/{slug}.md"
    data = yaml.safe_load(match.group(1))
    if hasattr(data.get("date"), "isoformat"):
        data["date"] = data["date"].isoformat()[:10]
    data["body"] = match.group(2)
    return data


def _attach_listeners(page, base_url: str, errors: list[str], label: str, offline: bool) -> None:
    if offline:
        page.route(
            "https://cdn.staticfile.net/**",
            lambda route: route.fulfill(
                status=200,
                content_type="text/css",
                body="/* offline mock for external CJK font */",
            ),
        )

    page.on("pageerror", lambda e: errors.append(f"{label} pageerror: {e}"))

    def on_console(msg) -> None:
        if msg.type != "error":
            return
        loc_url = (msg.location or {}).get("url", "")
        if loc_url and not loc_url.startswith(base_url) and "cdn.staticfile.net" in loc_url:
            return
        if "cdn.staticfile.net" in msg.text:
            return
        errors.append(f"{label} console.{msg.type}: {msg.text}")

    def on_response(resp) -> None:
        if resp.url.startswith(base_url) and resp.status >= 400:
            errors.append(f"{label} http {resp.status}: {resp.url}")

    def on_request_failed(req) -> None:
        if not req.url.startswith(base_url):
            return
        failure = str(req.failure or "")
        if urlparse(req.url).path == "/favicon.svg" and "ERR_ABORTED" in failure:
            return
        errors.append(f"{label} requestfailed: {req.url} ({req.failure})")

    page.on("console", on_console)
    page.on("response", on_response)
    page.on("requestfailed", on_request_failed)


def _wait_fonts(page) -> None:
    page.evaluate(
        """() => Promise.race([
            document.fonts.ready,
            new Promise((resolve) => setTimeout(resolve, 2500))
        ])"""
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture 18 production visual-audit screenshots across Bamboo Grove, archives, 404, /go/, and /admin/.")
    parser.add_argument(
        "--out",
        default="/tmp/524070-visual-audit",
        help="Output directory for PNG screenshots (default: /tmp/524070-visual-audit)",
    )
    parser.add_argument(
        "--dist",
        default="",
        help="Optional pre-built Astro dist/ directory to serve instead of running astro build",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Mock external cdn.staticfile.net font requests for offline runs",
    )
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed.", file=sys.stderr)
        return 1

    chrome = CHROME_BIN
    if not chrome:
        print("Chrome/Chromium not found on PATH or Playwright cache.", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    with contextlib.ExitStack() as stack:
        if args.dist:
            dist_dir = Path(args.dist).resolve()
            if not dist_dir.is_dir():
                print(f"--dist directory does not exist: {dist_dir}", file=sys.stderr)
                return 1
        else:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="524070-visual-"))
            dist_dir = build_astro(Path(tmp) / "dist")

        server, base_url = start_static_server(dist_dir)
        stack.callback(server.server_close)
        stack.callback(server.shutdown)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=chrome,
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ],
            )
            try:
                # 1-3, 5, 7: Desktop Bamboo Grove & Content Pages (1280x800)
                desktop = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
                _attach_listeners(desktop, base_url, errors, "desktop", args.offline)

                desktop.goto(f"{base_url}/", wait_until="networkidle")
                _wait_fonts(desktop)
                desktop.wait_for_timeout(450)
                desktop.screenshot(path=str(out_dir / "home_desktop.png"))

                # Scroll through slats and culm so animations sprout cleanly, then frame Slats + Culm
                desktop.locator("#works").scroll_into_view_if_needed()
                desktop.wait_for_timeout(350)
                desktop.locator("#notes").scroll_into_view_if_needed()
                desktop.wait_for_timeout(350)
                desktop.evaluate(
                    """() => {
                        const works = document.getElementById('works');
                        const notes = document.getElementById('notes');
                        if (works && notes) {
                            const worksTop = works.getBoundingClientRect().top + window.scrollY;
                            const notesTop = notes.getBoundingClientRect().top + window.scrollY;
                            const targetY = Math.max(0, Math.min(worksTop + 210, notesTop - 360));
                            window.scrollTo({ top: targetY, behavior: 'instant' });
                        }
                    }"""
                )
                desktop.wait_for_timeout(600)
                desktop.screenshot(path=str(out_dir / "home_slats_culm.png"))

                # Frame #works + .works-egg-bar and reveal #go-board-egg via real mouse hover
                desktop.evaluate(
                    """() => {
                        const works = document.getElementById('works');
                        if (works) {
                            const top = works.getBoundingClientRect().top + window.scrollY;
                            const headerH = document.getElementById('site-header')?.getBoundingClientRect().height || 0;
                            window.scrollTo({ top: Math.max(0, top - headerH - 24), behavior: 'instant' });
                        }
                    }"""
                )
                egg = desktop.locator("#go-board-egg")
                egg.scroll_into_view_if_needed()
                box = egg.bounding_box()
                if not box:
                    errors.append("desktop: #go-board-egg bounding box unavailable")
                else:
                    desktop.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                    desktop.wait_for_function(
                        """() => {
                            const el = document.getElementById('go-board-egg');
                            const w = el?.querySelector('.egg-whisper');
                            return el?.dataset.eggState === 'revealed' && w && parseFloat(getComputedStyle(w).opacity) > 0.95;
                        }""",
                        timeout=4000,
                    )
                    desktop.wait_for_timeout(500)
                desktop.screenshot(path=str(out_dir / "egg_revealed.png"))

                sample_article_slug = _pick_sample_article_slug()
                sample_project_slug = _pick_sample_project_slug()

                # Article desktop: frame TOC, sidenotes, and code block cleanly
                if sample_article_slug:
                    desktop.goto(f"{base_url}/articles/{sample_article_slug}/", wait_until="networkidle")
                    _wait_fonts(desktop)
                    desktop.evaluate(
                        """() => {
                            const code = document.querySelector('.code-block');
                            if (code) {
                                const top = code.getBoundingClientRect().top + window.scrollY;
                                window.scrollTo({ top: Math.max(0, top - 280), behavior: 'instant' });
                            }
                        }"""
                    )
                    desktop.wait_for_timeout(400)
                    desktop.screenshot(path=str(out_dir / "article_desktop.png"))

                # Articles archive desktop
                desktop.goto(f"{base_url}/articles/", wait_until="networkidle")
                _wait_fonts(desktop)
                desktop.wait_for_timeout(300)
                desktop.screenshot(path=str(out_dir / "articles_archive_desktop.png"))

                # Project desktop: show dedicated project layout
                if sample_project_slug:
                    desktop.goto(f"{base_url}/projects/{sample_project_slug}/", wait_until="networkidle")
                    _wait_fonts(desktop)
                    desktop.wait_for_timeout(400)
                    desktop.screenshot(path=str(out_dir / "project_desktop.png"))

                # Projects archive desktop
                desktop.goto(f"{base_url}/projects/", wait_until="networkidle")
                _wait_fonts(desktop)
                desktop.wait_for_timeout(300)
                desktop.screenshot(path=str(out_dir / "projects_archive_desktop.png"))

                # Custom 404 desktop
                desktop.goto(f"{base_url}/404.html", wait_until="networkidle")
                _wait_fonts(desktop)
                desktop.wait_for_timeout(300)
                desktop.screenshot(path=str(out_dir / "not_found_desktop.png"))
                desktop.close()

                # 4, 6: Mobile Bamboo Grove Home & Article Sidenote Expansion (390x844)
                mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                _attach_listeners(mobile, base_url, errors, "mobile", args.offline)

                mobile.goto(f"{base_url}/", wait_until="networkidle")
                _wait_fonts(mobile)
                mobile.wait_for_timeout(450)
                if mobile.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                    errors.append("mobile: / has horizontal overflow")
                mobile.screenshot(path=str(out_dir / "home_mobile.png"))

                if sample_article_slug:
                    mobile.goto(f"{base_url}/articles/{sample_article_slug}/", wait_until="networkidle")
                    _wait_fonts(mobile)
                    sn_ref = mobile.locator('.sn-ref[data-sn="1"]')
                    if sn_ref.count() > 0:
                        sn_ref.scroll_into_view_if_needed()
                        sn_ref.click()
                        mobile.wait_for_selector("#sn-inline-1.open", timeout=4000)
                        mobile.evaluate(
                            """() => {
                                const inline = document.getElementById('sn-inline-1');
                                if (inline) {
                                    inline.scrollIntoView({ behavior: 'instant', block: 'center' });
                                }
                            }"""
                        )
                    mobile.wait_for_timeout(350)
                    if mobile.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                        errors.append(f"mobile: /articles/{sample_article_slug}/ has horizontal overflow")
                    mobile.screenshot(path=str(out_dir / "article_mobile.png"))

                # Custom 404 mobile (also assert zero horizontal overflow)
                mobile.goto(f"{base_url}/404.html", wait_until="networkidle")
                _wait_fonts(mobile)
                mobile.wait_for_timeout(250)
                if mobile.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                    errors.append("mobile: /404.html has horizontal overflow")
                mobile.screenshot(path=str(out_dir / "not_found_mobile.png"))
                mobile.close()

                # 8, 9: /go/ Glass-Moss Desktop & Inline Reader (1024x640)
                go_page = browser.new_page(viewport={"width": 1024, "height": 640}, device_scale_factor=1)
                _attach_listeners(go_page, base_url, errors, "go", args.offline)

                go_page.goto(f"{base_url}/go/", wait_until="networkidle")
                go_page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)
                go_page.wait_for_timeout(700)
                go_page.screenshot(path=str(out_dir / "go_desktop.png"))

                go_page.locator('#stones-nav button[data-stone="notes"]').focus()
                go_page.keyboard.press("Enter")
                go_page.wait_for_selector("#panel.open", timeout=5000)
                go_page.locator("#panel-list a").first.click()
                go_page.wait_for_selector("#panel.reading", timeout=5000)
                go_page.wait_for_timeout(450)
                go_page.screenshot(path=str(out_dir / "go_reader.png"))
                go_page.close()

                # 10, 11: /admin/ CMS live preview (split 720x800 article with draft banner + wide 1280x800 project)
                admin_page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
                _attach_listeners(admin_page, base_url, errors, "admin_preview", args.offline)
                admin_page.route("https://api.github.com/**", lambda r: r.abort())
                admin_page.route(
                    "https://cdn.jsdelivr.net/fontsource/**",
                    lambda r: r.fulfill(status=200, content_type="text/css", body=""),
                )
                if args.offline:
                    stub_cms = (
                        "window.CMS = { React: { createElement: () => null, useMemo: (f) => f(),"
                        " useState: (init) => [typeof init === 'function' ? init() : init, () => {}],"
                        " useEffect: () => {} },"
                        " registerPreviewStyle() {}, registerPreviewTemplate() {} };"
                    )
                    admin_page.route(
                        f"{base_url}/admin/",
                        lambda r: r.fulfill(
                            status=200,
                            content_type="text/html; charset=utf-8",
                            body=re.sub(r'\s+integrity="[^"]+"', "", (dist_dir / "admin" / "index.html").read_text(encoding="utf-8")),
                        ),
                    )
                    admin_page.route(
                        "https://cdn.jsdelivr.net/npm/@sveltia/**",
                        lambda r: r.fulfill(status=200, content_type="application/javascript", body=stub_cms),
                    )
                    admin_page.route(
                        "https://unpkg.com/@sveltia/**",
                        lambda r: r.fulfill(status=200, content_type="application/javascript", body=stub_cms),
                    )

                admin_page.goto(f"{base_url}/admin/", wait_until="domcontentloaded")
                admin_page.wait_for_function(
                    "() => Boolean(window.__bambooPreview && window.__bambooPreview.registered.length === 2)",
                    timeout=30000,
                )

                article_entry = (
                    _load_content_entry("articles", sample_article_slug)
                    if sample_article_slug
                    else {
                        "title": "示例随笔",
                        "date": "2026-12-12",
                        "category": "NOTE · 随笔",
                        "summary": "用于预览验证的示例随笔。",
                        "readingTime": "约 1 分钟",
                        "body": "## 概览\n\n示例正文。\n",
                    }
                )
                article_entry["draft"] = True
                admin_page.set_viewport_size({"width": 720, "height": 800})
                admin_page.evaluate(
                    """(entry) => {
                        const bp = window.__bambooPreview;
                        const html = bp.render('articles', entry);
                        document.documentElement.innerHTML = `<head><meta charset="utf-8"><style>${bp.css}</style></head><body><div class="bamboo-preview">${html}</div></body>`;
                    }""",
                    article_entry,
                )
                _wait_fonts(admin_page)
                admin_page.wait_for_timeout(400)
                admin_page.screenshot(path=str(out_dir / "admin_preview_article_split.png"))

                project_entry = (
                    _load_content_entry("projects", sample_project_slug)
                    if sample_project_slug
                    else {
                        "title": "示例作品",
                        "subtitle": "用于预览验证的示例作品",
                        "foldedTitle": "示例作品",
                        "summary": "用于预览验证的示例作品简介。",
                        "year": "2026",
                        "role": "设计与开发",
                        "stack": "Astro · CSS",
                        "status": "运行中",
                        "body": "## 概览\n\n示例项目正文。\n",
                    }
                )
                admin_page.set_viewport_size({"width": 1280, "height": 800})
                admin_page.evaluate(
                    """(entry) => {
                        const bp = window.__bambooPreview;
                        const html = bp.render('projects', entry);
                        document.documentElement.innerHTML = `<head><meta charset="utf-8"><style>${bp.css}</style></head><body><div class="bamboo-preview">${html}</div></body>`;
                    }""",
                    project_entry,
                )
                _wait_fonts(admin_page)
                admin_page.wait_for_timeout(400)
                admin_page.screenshot(path=str(out_dir / "admin_preview_project_wide.png"))

                rich_media_entry = {
                    "title": "正文富媒体排版验收",
                    "date": "2026-12-12",
                    "category": "DESIGN · 排版",
                    "summary": "验证正文配图、图注与宽表格横向滚动容器。",
                    "readingTime": "约 2 分钟",
                    "draft": False,
                    "body": (
                        "## 配图与图注\n\n"
                        '<figure><img src="/og-cover.png" alt="竹林封面">'
                        "<figcaption>图 1：竹林清风封面图</figcaption></figure>\n\n"
                        "## 宽表格横向滚动\n\n"
                        "| 路径 | 缓存策略 | 安全头 | 作用范围 | 生效层 | 备注 |\n"
                        "| --- | --- | --- | --- | --- | --- |\n"
                        "| `/_astro/*` | `max-age=31536000, immutable` | 全站继承 | 哈希静态资源 | Cloudflare Assets | 零回源 |\n"
                        "| `/*` | 默认协商 | `nosniff` / `SAMEORIGIN` | 全站 HTML 与资源 | Cloudflare Assets | 兼容同源 iframe |\n"
                    ),
                }
                admin_page.set_viewport_size({"width": 720, "height": 900})
                admin_page.evaluate(
                    """(entry) => {
                        const bp = window.__bambooPreview;
                        const html = bp.render('articles', entry);
                        document.documentElement.innerHTML = `<head><meta charset="utf-8"><style>${bp.css}</style></head><body><div class="bamboo-preview">${html}</div></body>`;
                    }""",
                    rich_media_entry,
                )
                _wait_fonts(admin_page)
                admin_page.wait_for_timeout(400)
                if admin_page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                    errors.append("admin_preview: rich media split preview has horizontal overflow")
                admin_page.screenshot(path=str(out_dir / "admin_preview_rich_media.png"))

                tool_project_entry = {
                    "title": "Memory Optimizer",
                    "foldedTitle": "内存整理",
                    "summary": "面向 Windows 桌面的轻量常驻内存清理小工具，支持低开销托盘运行与一键释放工作集。",
                    "githubRepo": "huiyeo/memory-optimizer",
                    "role": "独立设计与开发",
                    "stack": "C# · .NET · Win32",
                    "pros": [
                        "单文件轻量部署，常驻托盘内存占用极低",
                        "支持自定义定时整理阈值与开机静默启动",
                        "开源透明，无后台遥测或捆绑服务",
                    ],
                    "cons": [
                        "仅面向 Windows 桌面环境，暂不支持 macOS / Linux",
                        "清理工作集可能短暂触发前台应用重新换入内存页",
                    ],
                    "draft": False,
                    "body": (
                        "## 使用说明\n\n"
                        "下载最新安装包后即可在系统托盘直接运行，无需额外配置外部运行时。\n"
                    ),
                }
                tool_project_snapshot = {
                    "schemaVersion": 1,
                    "syncedAt": "2026-12-20T02:17:00Z",
                    "repos": {
                        "huiyeo/memory-optimizer": {
                            "repo": "huiyeo/Memory-Optimizer",
                            "htmlUrl": "https://github.com/huiyeo/Memory-Optimizer",
                            "primaryLanguage": "C#",
                            "licenseSpdx": "MIT",
                            "isArchived": False,
                            "pushedAt": "2026-12-18",
                            "latestRelease": {
                                "tagName": "v1.4.0",
                                "publishedAt": "2026-12-18",
                                "htmlUrl": "https://github.com/huiyeo/Memory-Optimizer/releases/tag/v1.4.0",
                                "assets": [
                                    {
                                        "name": "MemoryOptimizer-1.4.0-x64.exe",
                                        "downloadUrl": "https://github.com/huiyeo/Memory-Optimizer/releases/download/v1.4.0/MemoryOptimizer-1.4.0-x64.exe",
                                        "size": 2_480_128,
                                        "kind": "installer",
                                    },
                                    {
                                        "name": "MemoryOptimizer-1.4.0-portable.zip",
                                        "downloadUrl": "https://github.com/huiyeo/Memory-Optimizer/releases/download/v1.4.0/MemoryOptimizer-1.4.0-portable.zip",
                                        "size": 1_842_000,
                                        "kind": "archive",
                                    },
                                ],
                            },
                        }
                    },
                }
                admin_page.set_viewport_size({"width": 1280, "height": 800})
                admin_page.evaluate(
                    """({ entry, snapshot }) => {
                        const bp = window.__bambooPreview;
                        const html = bp.render('projects', entry, snapshot);
                        document.documentElement.innerHTML = `<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>${bp.css}</style></head><body><div class="bamboo-preview">${html}</div></body>`;
                    }""",
                    {"entry": tool_project_entry, "snapshot": tool_project_snapshot},
                )
                _wait_fonts(admin_page)
                admin_page.wait_for_timeout(400)
                tool_dom = admin_page.evaluate(
                    """() => {
                        const primary = document.querySelector('a.project-btn.project-btn-primary');
                        const ver = primary ? primary.querySelector('.project-btn-ver') : null;
                        const verdict = document.querySelector('.project-verdict');
                        const bodyText = document.body ? document.body.innerText : '';
                        return {
                            hasPrimaryDownload: Boolean(primary && primary.textContent.includes('下载最新版本')),
                            versionText: ver ? ver.textContent.trim() : '',
                            hasPros: Boolean(verdict && verdict.querySelector('.verdict-pros')),
                            hasCons: Boolean(verdict && verdict.querySelector('.verdict-cons')),
                            hasPendingPlaceholder: bodyText.includes('发布并同步后自动加载最新 Release 下载'),
                        };
                    }"""
                )
                if not tool_dom["hasPrimaryDownload"]:
                    errors.append("admin_preview: tool project preview missing primary download button")
                if tool_dom["versionText"] != "v1.4.0":
                    errors.append(
                        f"admin_preview: tool project preview expected version badge 'v1.4.0', got {tool_dom['versionText']!r}"
                    )
                if not (tool_dom["hasPros"] and tool_dom["hasCons"]):
                    errors.append("admin_preview: tool project preview missing .project-verdict pros/cons cards")
                if tool_dom["hasPendingPlaceholder"]:
                    errors.append("admin_preview: tool project preview rendered unsynced placeholder unexpectedly")
                if admin_page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                    errors.append("admin_preview: tool project desktop preview has horizontal overflow")
                admin_page.screenshot(path=str(out_dir / "admin_preview_project_tool_desktop.png"))

                admin_page.set_viewport_size({"width": 390, "height": 844})
                admin_page.wait_for_timeout(300)
                if admin_page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"):
                    errors.append("admin_preview: tool project mobile preview has horizontal overflow")
                admin_page.screenshot(path=str(out_dir / "admin_preview_project_tool_mobile.png"))
                admin_page.close()
            finally:
                browser.close()

    for name in OUTPUT_NAMES:
        print(out_dir / name)

    if errors:
        print("ERRORS:\n" + "\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
