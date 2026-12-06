#!/usr/bin/env python3
"""Build or serve the Astro site in headless Chrome (SwiftShader WebGL) and capture 9 visual-audit PNGs."""

from __future__ import annotations

import argparse
import contextlib
import functools
import http.server
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

OUTPUT_NAMES = (
    "home_desktop.png",
    "home_slats_culm.png",
    "egg_revealed.png",
    "home_mobile.png",
    "article_desktop.png",
    "article_mobile.png",
    "project_desktop.png",
    "go_desktop.png",
    "go_reader.png",
)


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _build_astro(out_dir: Path) -> Path:
    proc = subprocess.run(
        ["npx", "--no-install", "astro", "build", "--outDir", str(out_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"astro build failed (exit {proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return out_dir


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
    parser = argparse.ArgumentParser(description="Capture 9 production visual-audit screenshots across Bamboo Grove and /go/.")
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

    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print("Chrome/Chromium not found on PATH.", file=sys.stderr)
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
            dist_dir = _build_astro(Path(tmp) / "dist")

        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0),
            functools.partial(_QuietHandler, directory=str(dist_dir)),
        )
        port = server.server_address[1]
        base_url = f"http://127.0.0.1:{port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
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

                # Scroll through steps, slats, and culm so animations sprout cleanly, then frame Slats + Culm
                desktop.locator("#path").scroll_into_view_if_needed()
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
                            window.scrollTo({ top: Math.max(0, top - 32), behavior: 'instant' });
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

                # Article desktop: frame TOC, sidenotes, and code block cleanly
                desktop.goto(f"{base_url}/articles/bamboo-home-notes/", wait_until="networkidle")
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

                # Project desktop: show header, 4-column specs, and Bamboo Spine TOC
                desktop.goto(f"{base_url}/projects/site-524070/", wait_until="networkidle")
                _wait_fonts(desktop)
                desktop.wait_for_timeout(400)
                desktop.screenshot(path=str(out_dir / "project_desktop.png"))
                desktop.close()

                # 4, 6: Mobile Bamboo Grove Home & Article Sidenote Expansion (390x844)
                mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                _attach_listeners(mobile, base_url, errors, "mobile", args.offline)

                mobile.goto(f"{base_url}/", wait_until="networkidle")
                _wait_fonts(mobile)
                mobile.wait_for_timeout(450)
                mobile.screenshot(path=str(out_dir / "home_mobile.png"))

                mobile.goto(f"{base_url}/articles/bamboo-home-notes/", wait_until="networkidle")
                _wait_fonts(mobile)
                sn_ref = mobile.locator('.sn-ref[data-sn="1"]')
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
                mobile.screenshot(path=str(out_dir / "article_mobile.png"))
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
