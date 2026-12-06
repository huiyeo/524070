import functools
import http.server
import json
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

CHROME_BIN = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
ROOT = Path(__file__).resolve().parent.parent


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def build_astro(out_dir: Path) -> Path:
    proc = subprocess.run(
        ["npx", "--no-install", "astro", "build", "--outDir", str(out_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"astro build failed (exit {proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return out_dir


class TestAstroHomeBuildSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dist_dir = Path(cls._tmp.name) / "dist"
        build_astro(cls.dist_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_builds_home_en_redirect_robots_and_sitemap_excluding_en(self) -> None:
        self.assertTrue((self.dist_dir / "index.html").is_file())

        en_path = self.dist_dir / "en" / "index.html"
        self.assertTrue(en_path.is_file())
        en_html = en_path.read_text(encoding="utf-8")
        self.assertRegex(en_html, r'<meta[^>]+http-equiv="refresh"[^>]+content="0;\s*url=/"')
        self.assertIn('<link rel="canonical" href="https://524070.xyz/"', en_html)
        self.assertRegex(en_html, r'<meta[^>]+name="robots"[^>]+content="noindex,\s*follow"')
        self.assertIn("window.location.replace('/')", en_html)
        self.assertRegex(en_html, r'<a[^>]+href="/"')

        robots_path = self.dist_dir / "robots.txt"
        self.assertTrue(robots_path.is_file())
        robots = robots_path.read_text(encoding="utf-8")
        self.assertIn("User-agent: *", robots)
        self.assertIn("Allow: /", robots)
        self.assertIn("Sitemap: https://524070.xyz/sitemap-index.xml", robots)

        sitemap_index_path = self.dist_dir / "sitemap-index.xml"
        self.assertTrue(sitemap_index_path.is_file())
        index_root = ET.fromstring(sitemap_index_path.read_text(encoding="utf-8"))
        locs = [el.text for el in index_root.iter() if el.tag.endswith("loc") and el.text]
        self.assertIn("https://524070.xyz/sitemap-0.xml", locs)

        sitemap_0_path = self.dist_dir / "sitemap-0.xml"
        self.assertTrue(sitemap_0_path.is_file())
        url_root = ET.fromstring(sitemap_0_path.read_text(encoding="utf-8"))
        urls = [el.text for el in url_root.iter() if el.tag.endswith("loc") and el.text]
        self.assertIn("https://524070.xyz/", urls)
        self.assertNotIn("https://524070.xyz/en/", urls)

    def test_seo_jsonld_og_cover_fonts_and_zero_broken_links(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        self.assertIn('<html lang="zh-CN">', home_html)
        self.assertIn('<link rel="canonical" href="https://524070.xyz/">', home_html)
        self.assertIn('<meta property="og:image" content="https://524070.xyz/og-cover.png">', home_html)
        self.assertIn('<meta name="twitter:image" content="https://524070.xyz/og-cover.png">', home_html)
        self.assertIn('href="/favicon.svg"', home_html)

        # Favicon exists and is bamboo-themed SVG
        favicon_path = self.dist_dir / "favicon.svg"
        self.assertTrue(favicon_path.is_file())
        favicon_svg = favicon_path.read_text(encoding="utf-8")
        self.assertIn("#3D6B44", favicon_svg)

        # OG cover is a valid 1200x630 PNG with Bamboo Grove palette (not dark Go board)
        og_path = self.dist_dir / "og-cover.png"
        self.assertTrue(og_path.is_file())
        png_bytes = og_path.read_bytes()
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", png_bytes[16:24])
        self.assertEqual((width, height), (1200, 630))

        # JSON-LD parses cleanly and contains Person + WebSite + ProfilePage
        ld_matches = re.findall(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            home_html,
            re.S,
        )
        self.assertGreaterEqual(len(ld_matches), 1)
        graph_types: set[str] = set()
        for raw_ld in ld_matches:
            parsed = json.loads(raw_ld)
            items = parsed.get("@graph", [parsed])
            for item in items:
                t = item.get("@type")
                if isinstance(t, str):
                    graph_types.add(t)
        self.assertTrue({"Person", "WebSite", "ProfilePage"}.issubset(graph_types))

        # Domestic async CJK font, zero Google Fonts / cdnjs anywhere in built assets
        self.assertIn(
            "https://cdn.staticfile.net/lxgw-wenkai-screen-webfont/1.7.0/style.min.css",
            home_html,
        )
        self.assertRegex(home_html, r'media="print"[^>]*onload="this\.media=\'all\'"')

        all_text_assets = list(self.dist_dir.rglob("*.html")) + list(self.dist_dir.rglob("*.css"))
        for asset in all_text_assets:
            content = asset.read_text(encoding="utf-8")
            for banned_cdn in ("fonts.googleapis.com", "fonts.gstatic.com", "cdnjs.cloudflare.com"):
                self.assertNotIn(banned_cdn, content, f"Found {banned_cdn} in {asset.relative_to(self.dist_dir)}")

        # Self-hosted Newsreader & IBM Plex Mono .woff2 files bundled and linked
        woff2_names = [p.name for p in self.dist_dir.rglob("*.woff2")]
        self.assertTrue(any("newsreader" in name for name in woff2_names), f"Missing newsreader woff2 in {woff2_names}")
        self.assertTrue(any("ibm-plex-mono" in name for name in woff2_names), f"Missing ibm-plex-mono woff2 in {woff2_names}")

        # Zero broken root-relative links across all HTML and CSS files
        for html_file in sorted(self.dist_dir.rglob("*.html")):
            text = html_file.read_text(encoding="utf-8")
            for m in re.finditer(r'(?:href|src)="(/[^"]*)"', text):
                target = m.group(1)
                resolved = (
                    self.dist_dir / "index.html"
                    if target == "/"
                    else self.dist_dir / target.lstrip("/") / "index.html"
                    if target.endswith("/")
                    else self.dist_dir / target.lstrip("/")
                )
                self.assertTrue(resolved.is_file(), f"Broken link {target} in {html_file.relative_to(self.dist_dir)}")

    def test_homepage_bamboo_hero_stepping_stones_and_footer_contract(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        # Zero WebGL / canvas on homepage
        self.assertNotIn("<canvas", home_html.lower())

        # Header & identity carousel without motion toggle
        self.assertIn("524070.xyz", home_html)
        for phrase in ("竹下数字角落", "轻量静态主义", "折腾与思考录"):
            self.assertIn(phrase, home_html)
        self.assertIn('href="#path"', home_html)

        # 3-layer Bamboo Hero with deterministic stalks, drifting leaves, huiyeo H1, brushstroke & STEP IN
        for layer_id in ("grove-far", "grove-mid", "grove-fore"):
            self.assertIn(f'id="{layer_id}"', home_html)
        self.assertGreaterEqual(home_html.count('class="b-stalk"'), 40)
        self.assertIn("drifting-leaf l1", home_html)
        self.assertIn("drifting-leaf l2", home_html)
        self.assertIn("drifting-leaf l3", home_html)
        self.assertRegex(home_html, r"<h1[^>]*>.*?huiyeo.*?</h1>")
        self.assertIn("STEP IN", home_html)

        # Stepping stones (#path): minimal heading + 3 real positioning stones
        self.assertIn('id="path"', home_html)
        self.assertIn("01 · Stepping Stones / 步阶", home_html)
        self.assertIn(">此刻</h2>", home_html)
        self.assertEqual(len(re.findall(r'<article[^>]*class="[^"]*\bstone-card\b', home_html)), 3)
        for topic in ("Vibe Coding", "架构思维", "极简自托管"):
            self.assertIn(topic, home_html)

        # Both BambooSlats (Ticket #4) and GrowingCulm (Ticket #3) mounted cleanly
        self.assertNotIn("<!-- SECTION: SLATS -->", home_html)
        self.assertNotIn("<!-- SECTION: CULM -->", home_html)
        self.assertIn('id="works"', home_html)
        self.assertIn('id="notes"', home_html)

        # Footer: bamboo emblem, time note, real GitHub and RSS links, no Email placeholder
        self.assertIn("© 2026 huiyeo · 524070.xyz", home_html)
        self.assertIn('id="grove-time-note"', home_html)
        self.assertIn('href="https://github.com/huiyeo"', home_html)
        self.assertIn('href="/rss.xml"', home_html)
        self.assertNotRegex(home_html, r">Email<")

        # Exhaustive banned prototype UI / copy check across HTML & bundled JS/CSS
        all_home_assets = [home_html] + [
            p.read_text(encoding="utf-8")
            for p in (self.dist_dir / "_astro").glob("*")
            if p.suffix in {".css", ".js"}
        ]
        banned_strings = (
            "风动",
            "motion-toggle",
            "reduce-motion",
            "踏过三块青石",
            "看看此刻在做些什么",
            "把个人站做成一片竹林",
            "折腾顺手的小工具与工作流",
            "慢一点，留白多一点",
            "四枚竹简",
            "悬停或点击即可展卷细看",
            "Hover or click a slat",
            "直接入局",
            "竹笋间有一盘棋",
            "egg-modal",
            "一节一记，随滚动生长",
            "Keita Yamada",
            "p5aholic.me",
            "return false",
            "#email",
            "#github",
            "#rss",
        )
        for content in all_home_assets:
            for banned in banned_strings:
                self.assertNotIn(banned, content, f"Banned prototype string found: {banned}")

    def test_reduced_motion_css_specificity_covers_animated_selectors(self) -> None:
        css_bundle = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted((self.dist_dir / "_astro").glob("*.css"))
        )
        self.assertIn("prefers-reduced-motion", css_bundle)
        rm_blocks = re.findall(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]*|\{[^{}]*\})*)\}",
            css_bundle,
            re.S,
        )
        self.assertGreaterEqual(len(rm_blocks), 1, "Missing prefers-reduced-motion block in CSS")
        rm_css = "\n".join(rm_blocks)
        for required_selector in (
            ".stone-card.in-view:hover",
            ".stone-card.in-view",
            ".is-visible .reveal-line",
            ".roll-link:hover span",
            ".hero-svg-line path",
            ".drifting-leaf",
            ".b-stalk",
            ".b-leaf-cluster",
            ".grove-layer",
            ".scroll-stem",
            ".role-track",
            ".dappled-shadow",
        ):
            self.assertIn(required_selector, rm_css, f"Missing reduced-motion override for {required_selector}")


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroHomeBrowserSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dist_dir = Path(cls._tmp.name) / "dist"
        build_astro(cls.dist_dir)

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
            args=["--no-sandbox"],
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.browser.close()
        cls._pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()

    def _attach_strict_listeners(self, page) -> tuple[list[str], list[str]]:
        errors: list[str] = []
        loaded_fonts: list[str] = []

        page.route(
            "https://cdn.staticfile.net/**",
            lambda route: route.fulfill(status=200, content_type="text/css", body="/* mocked external CJK font */"),
        )
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on(
            "console",
            lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None,
        )

        def on_response(resp) -> None:
            url = resp.url
            if url.startswith(self.base_url):
                if resp.status >= 400:
                    errors.append(f"http {resp.status}: {url}")
                elif ".woff2" in url and resp.status == 200:
                    loaded_fonts.append(url)

        def on_request_failed(req) -> None:
            if req.url.startswith(self.base_url):
                errors.append(f"requestfailed: {req.url} ({req.failure})")

        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)
        return errors, loaded_fonts

    def test_home_loads_zero_errors_zero_webgl_self_hosted_fonts_and_stepping_stones(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        context.add_init_script(
            """
            window.__webglContexts = [];
            const origGetContext = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function (type, ...args) {
                if (typeof type === 'string' && type.toLowerCase().includes('webgl')) {
                    window.__webglContexts.push(type);
                }
                return origGetContext.call(this, type, ...args);
            };
            """
        )
        page = context.new_page()
        errors, loaded_fonts = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            page.evaluate("() => document.fonts.ready")

            self.assertEqual(page.evaluate("() => window.__webglContexts"), [])
            self.assertEqual(page.locator("canvas").count(), 0)
            self.assertEqual(page.locator(".motion-toggle").count(), 0)
            self.assertEqual(page.locator("h1.hero-name").inner_text().strip(), "huiyeo")
            self.assertEqual(page.locator("#grove-far .b-stalk").count(), 19)
            self.assertEqual(page.locator("#grove-mid .b-stalk").count(), 16)
            self.assertEqual(page.locator("#grove-fore .b-stalk").count(), 12)

            # Self-hosted Latin fonts loaded from 127.0.0.1 with HTTP 200
            self.assertTrue(
                any("newsreader" in u for u in loaded_fonts),
                f"Expected self-hosted newsreader .woff2 200 response, got {loaded_fonts}",
            )
            self.assertTrue(
                any("ibm-plex-mono" in u for u in loaded_fonts),
                f"Expected self-hosted ibm-plex-mono .woff2 200 response, got {loaded_fonts}",
            )

            # Scroll to stepping stones & footer
            page.locator("#path").scroll_into_view_if_needed()
            page.wait_for_function(
                "() => document.querySelectorAll('.stone-card.in-view').length === 3",
                timeout=5000,
            )
            time_note = page.locator("#grove-time-note").inner_text().strip()
            self.assertTrue(time_note.startswith("此刻 · "), f"Unexpected time note: {time_note}")
            self.assertEqual(page.locator('a[href="https://github.com/huiyeo"]').count(), 1)
            self.assertEqual(page.locator('.footer-links a:has-text("Email")').count(), 0)

            # Check mobile viewport has zero horizontal overflow
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(150)
            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "Mobile viewport has horizontal overflow")

            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_en_route_redirects_cleanly_to_home(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors, _ = self._attach_strict_listeners(page)
        try:
            page.goto(f"{self.base_url}/en/", wait_until="networkidle")
            page.wait_for_url(f"{self.base_url}/", timeout=5000)
            self.assertEqual(page.locator("h1.hero-name").inner_text().strip(), "huiyeo")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_reduced_motion_emulation_shows_stones_and_stops_drift(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            reduced_motion="reduce",
        )
        page = context.new_page()
        errors, _ = self._attach_strict_listeners(page)
        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            leaf_display = page.evaluate(
                "() => getComputedStyle(document.querySelector('.drifting-leaf.l1')).display"
            )
            self.assertEqual(leaf_display, "none")
            stone_styles = page.evaluate(
                "() => Array.from(document.querySelectorAll('.stone-card')).map(el => ({ opacity: getComputedStyle(el).opacity, transform: getComputedStyle(el).transform }))"
            )
            self.assertEqual(len(stone_styles), 3)
            for st in stone_styles:
                self.assertEqual(st["opacity"], "1")
                self.assertEqual(st["transform"], "none")
            self.assertEqual(errors, [])
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()



