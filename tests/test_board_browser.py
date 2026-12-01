import functools
import http.server
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

from build import CONTENT_DIR, SRC_ASSETS, build_site

try:
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

CHROME_BIN = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser smoke seam requires Playwright and Chrome/Chromium",
)
class TestBoardBrowserSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dist_dir = Path(cls._tmp.name) / "dist"
        build_site(CONTENT_DIR, SRC_ASSETS, cls.dist_dir)

        handler = functools.partial(_QuietHandler, directory=str(cls.dist_dir))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        cls._pw = sync_playwright().start()
        cls.browser = cls._pw.chromium.launch(
            executable_path=CHROME_BIN,
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--no-sandbox",
            ],
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.browser.close()
        cls._pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()

    def test_board_loads_picks_up_stone_opens_inline_article_sound_and_plain_mode(self) -> None:
        errors: list[str] = []
        page = self.browser.new_page(viewport={"width": 640, "height": 400}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=10000)

            self.assertTrue(page.evaluate("document.documentElement.classList.contains('board-live')"))

            # Pick up center stone (Tianyuan) by clicking center of board
            page.mouse.click(320, 200)
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(page.locator("#panel-title").text_content(), "关于我")
            # Focus moved into panel and hint bar faded
            self.assertTrue(page.evaluate("document.getElementById('panel').contains(document.activeElement)"))
            self.assertTrue(page.evaluate("document.getElementById('hint-bar').classList.contains('faded')"))

            # Put stone down with Escape
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )

            # Open Notes stone via keyboard nav (focus reveals button, Enter picks up)
            notes_btn = page.locator('#stones-nav button[data-stone="notes"]')
            notes_btn.focus()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(page.locator("#panel-title").text_content(), "手谈录")

            page.locator("#panel-list a").first.click()
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertIn("/articles/", page.url)
            self.assertTrue(page.evaluate("document.getElementById('article-reader').contains(document.activeElement)"))

            # Escape closes article back to stone list and restores home URL
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertTrue(page.url.endswith("/"))
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )

            # Sound toggle starts muted, toggles on, and persists across reload
            sound_btn = page.locator("#sound-toggle")
            self.assertEqual(sound_btn.get_attribute("aria-pressed"), "false")
            self.assertEqual(sound_btn.text_content(), "声 · 静")
            sound_btn.click()
            self.assertEqual(sound_btn.get_attribute("aria-pressed"), "true")
            self.assertEqual(sound_btn.text_content(), "声 · 开")

            page.reload(wait_until="networkidle")
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=10000)
            self.assertEqual(page.locator("#sound-toggle").get_attribute("aria-pressed"), "true")
            self.assertEqual(page.locator("#sound-toggle").text_content(), "声 · 开")

            # Plain-view toggle hides canvas and reveals semantic fallback sections
            page.locator("#plain-toggle").click()
            self.assertFalse(page.evaluate("document.documentElement.classList.contains('board-live')"))
            self.assertTrue(page.locator("main.sections").is_visible())

            self.assertEqual(errors, [])
        finally:
            page.close()

    def test_script_load_failure_falls_back_to_readable_plain_html(self) -> None:
        page = self.browser.new_page(viewport={"width": 960, "height": 600}, device_scale_factor=1)
        try:
            page.route("**/assets/board.js", lambda route: route.abort())
            page.goto(f"{self.base_url}/", wait_until="domcontentloaded")
            page.wait_for_function("!document.documentElement.classList.contains('board-live')", timeout=5000)
            self.assertTrue(page.locator("main.sections").is_visible())
            self.assertIn("关于我", page.locator("main.sections").text_content() or "")
        finally:
            page.close()


if __name__ == "__main__":
    unittest.main()
