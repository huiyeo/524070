#!/usr/bin/env python3
"""Render the built site in headless Chrome (SwiftShader WebGL) and capture visual-audit PNGs."""

from __future__ import annotations

import argparse
import functools
import http.server
import shutil
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from build import CONTENT_DIR, SRC_ASSETS, build_site  # noqa: E402


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture 4 production visual-audit screenshots.")
    parser.add_argument(
        "--out",
        default="/tmp/524070-visual-audit",
        help="Output directory for PNG screenshots (default: /tmp/524070-visual-audit)",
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

    with tempfile.TemporaryDirectory() as tmp:
        dist_dir = Path(tmp) / "dist"
        build_site(CONTENT_DIR, SRC_ASSETS, dist_dir)

        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0),
            functools.partial(_QuietHandler, directory=str(dist_dir)),
        )
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()

        try:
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
                    page = browser.new_page(viewport={"width": 1024, "height": 640}, device_scale_factor=1)
                    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
                    page.on(
                        "console",
                        lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None,
                    )

                    page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                    page.wait_for_function("() => window.__boardReady === true", timeout=10000)
                    page.wait_for_timeout(700)
                    page.screenshot(path=str(out_dir / "zh_home.png"))

                    page.locator('#stones-nav button[data-stone="notes"]').focus()
                    page.keyboard.press("Enter")
                    page.wait_for_selector("#panel.open", timeout=5000)
                    page.locator("#panel-list a").first.click()
                    page.wait_for_selector("#panel.reading", timeout=5000)
                    page.wait_for_timeout(450)
                    page.screenshot(path=str(out_dir / "article_reader.png"))

                    page.goto(f"http://127.0.0.1:{port}/en/", wait_until="networkidle")
                    page.wait_for_function("() => window.__boardReady === true", timeout=10000)
                    page.wait_for_timeout(600)
                    page.screenshot(path=str(out_dir / "en_home.png"))
                    page.close()

                    mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                    mobile.on("pageerror", lambda e: errors.append(f"mobile pageerror: {e}"))
                    mobile.on(
                        "console",
                        lambda m: errors.append(f"mobile console.{m.type}: {m.text}") if m.type == "error" else None,
                    )
                    mobile.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                    mobile.wait_for_function("() => window.__boardReady === true", timeout=10000)
                    mobile.wait_for_timeout(600)
                    mobile.mouse.click(195, 422)
                    mobile.wait_for_selector("#panel.open", timeout=5000)
                    mobile.wait_for_timeout(450)
                    mobile.screenshot(path=str(out_dir / "mobile_open.png"))
                    mobile.close()
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()

    for name in ("zh_home.png", "en_home.png", "article_reader.png", "mobile_open.png"):
        print(out_dir / name)

    if errors:
        print("ERRORS:", "\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
