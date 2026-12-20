import json
import re
import struct
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    HAS_PLAYWRIGHT,
    HOME_CULM_LIMIT,
    HOME_SLATS_LIMIT,
    ROOT,
    assert_zero_broken_root_relative_links,
    attach_strict_listeners,
    expected_home_slat_count,
    get_shared_astro_dist,
    load_published_articles,
    load_published_projects,
    start_static_server,
    sync_playwright,
)


class TestAstroHomeBuildSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()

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

        # OG cover is a valid 1200x630 PNG under 100 KB with Bamboo Grove palette (not dark Go board)
        og_path = self.dist_dir / "og-cover.png"
        self.assertTrue(og_path.is_file())
        png_bytes = og_path.read_bytes()
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", png_bytes[16:24])
        self.assertEqual((width, height), (1200, 630))
        self.assertLess(len(png_bytes), 100 * 1024, f"og-cover.png too large: {len(png_bytes)} bytes")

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

        assert_zero_broken_root_relative_links(self, self.dist_dir)

    def test_homepage_bamboo_hero_nav_and_footer_contract(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        # Zero WebGL / canvas on homepage
        self.assertNotIn("<canvas", home_html.lower())

        # Header & identity carousel without motion toggle
        self.assertIn("524070.xyz", home_html)
        for phrase in ("竹下数字角落", "轻量静态主义", "折腾与思考录"):
            self.assertIn(phrase, home_html)
        nav_match = re.search(r'<nav[^>]*class="[^"]*\bnav-links\b[^"]*"[^>]*>(.*?)</nav>', home_html, re.S)
        self.assertIsNotNone(nav_match, "Missing primary nav-links")
        nav_html = nav_match.group(1)
        self.assertNotIn('href="#path"', nav_html)
        self.assertRegex(nav_html, r'(?s)<a[^>]+href="#works"[^>]*>.*?作品.*?</a>')
        self.assertRegex(nav_html, r'(?s)<a[^>]+href="#notes"[^>]*>.*?随笔.*?</a>')

        # 3-layer Bamboo Hero with deterministic stalks, drifting leaves, huiyeo H1 & brushstroke
        for layer_id in ("grove-far", "grove-mid", "grove-fore"):
            self.assertIn(f'id="{layer_id}"', home_html)
        self.assertGreaterEqual(home_html.count('class="b-stalk"'), 40)
        self.assertIn("drifting-leaf l1", home_html)
        self.assertIn("drifting-leaf l2", home_html)
        self.assertIn("drifting-leaf l3", home_html)
        self.assertRegex(home_html, r"<h1[^>]*>.*?huiyeo.*?</h1>")
        self.assertIn("入林、展卷、拔节，记录自用小工具、架构思考与轻量自托管实践。", home_html)
        self.assertNotIn("STEP IN", home_html)

        # Stepping stones (#path) retired from homepage
        self.assertNotIn('id="path"', home_html)
        self.assertNotIn('href="#path"', home_html)
        self.assertNotIn(">此刻</h2>", home_html)
        self.assertEqual(len(re.findall(r'<article[^>]*class="[^"]*\bstone-card\b', home_html)), 0)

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
            "html.js-enhanced .bamboo-slat.is-open .slat-open",
            ".slat-link:hover",
            ".is-visible .reveal-line",
            ".roll-link:hover span",
            ".hero-svg-line path",
            ".drifting-leaf",
            ".b-stalk",
            ".b-leaf-cluster",
            ".grove-layer",
            ".site-header.is-scrolled",
            ".role-track",
            ".dappled-shadow",
        ):
            self.assertIn(required_selector, rm_css, f"Missing reduced-motion override for {required_selector}")

    def test_legacy_build_retired_english_articles_archived_and_public_go_assets(self) -> None:
        # Archived legacy English articles exist in repo and never emit public /en/articles/ pages
        archive_dir = ROOT / "docs" / "archive" / "en-articles"
        for filename in ("vps-hardening.en.md", "why-static-go.en.md"):
            archived = archive_dir / filename
            self.assertTrue(archived.is_file(), f"Missing archived English article: {archived}")
            self.assertTrue(archived.read_text(encoding="utf-8").strip())

        self.assertFalse((self.dist_dir / "en" / "articles").exists(), "Archived EN articles must not build into dist/en/articles/")
        en_html_files = sorted(p.relative_to(self.dist_dir).as_posix() for p in (self.dist_dir / "en").rglob("*.html"))
        self.assertEqual(en_html_files, ["en/index.html"])

        # Retired legacy Python builder, VPS deploy scripts, old content/, src/assets/, SteppingStones, slats.ts, and obsolete tests are gone
        for retired in (
            "build.py",
            "deploy.sh",
            "deploy.env.example",
            "content",
            "src/assets",
            "src/components/SteppingStones.astro",
            "src/data/slats.ts",
            "tests/test_markdown.py",
            "tests/test_site_build.py",
            "tests/test_content_integrity.py",
            "tests/test_board_browser.py",
        ):
            self.assertFalse((ROOT / retired).exists(), f"Retired legacy path still exists: {retired}")

        # Canonical /go/ assets live in public/assets/ and are emitted natively to dist/assets/
        for rel in ("assets/board.js", "assets/go-board.css", "favicon.svg"):
            src_file = ROOT / "public" / rel
            out_file = self.dist_dir / rel
            self.assertTrue(src_file.is_file(), f"Missing canonical static asset: {src_file}")
            self.assertTrue(out_file.is_file(), f"Missing built static asset: {out_file}")
            self.assertEqual(out_file.read_bytes(), src_file.read_bytes(), f"Asset mismatch for {rel}")

    def test_custom_404_page_cloudflare_headers_and_wrangler_config(self) -> None:
        nf_path = self.dist_dir / "404.html"
        self.assertTrue(nf_path.is_file(), "Missing built 404.html")
        nf_html = nf_path.read_text(encoding="utf-8")
        self.assertIn('<meta name="robots" content="noindex,follow">', nf_html)
        self.assertIn('href="/"', nf_html)
        self.assertIn('href="/articles/"', nf_html)
        self.assertIn("© 2026 huiyeo · 524070.xyz", nf_html)

        sitemap = "\n".join(p.read_text(encoding="utf-8") for p in self.dist_dir.glob("sitemap-*.xml"))
        self.assertNotIn("/404", sitemap)

        headers_path = self.dist_dir / "_headers"
        self.assertTrue(headers_path.is_file(), "Missing dist/_headers")
        headers = headers_path.read_text(encoding="utf-8")
        for required in (
            "X-Content-Type-Options: nosniff",
            "Referrer-Policy: strict-origin-when-cross-origin",
            "X-Frame-Options: SAMEORIGIN",
            "/_astro/*",
            "Cache-Control: public, max-age=31536000, immutable",
        ):
            self.assertIn(required, headers)

        wrangler = json.loads((ROOT / "wrangler.jsonc").read_text(encoding="utf-8"))
        self.assertEqual(wrangler["assets"]["not_found_handling"], "404-page")


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroHomeBrowserSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.server, cls.base_url = start_static_server(cls.dist_dir)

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

    def _attach_strict_listeners(self, page) -> tuple[list[str], list[str]]:
        loaded_fonts: list[str] = []
        errors = attach_strict_listeners(page, self.base_url, loaded_fonts=loaded_fonts)
        return errors, loaded_fonts

    def test_home_loads_zero_errors_zero_webgl_self_hosted_fonts_and_footer(self) -> None:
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

            # Retired stepping stones must stay absent and primary nav must point to works & notes
            self.assertEqual(page.locator("#path").count(), 0)
            self.assertEqual(page.locator(".stone-card").count(), 0)
            nav_items = page.locator(".nav-links a").evaluate_all(
                "els => els.map(el => ({ href: el.getAttribute('href'), label: el.querySelector('span')?.textContent?.trim() }))"
            )
            self.assertEqual(
                nav_items,
                [{"href": "#works", "label": "作品"}, {"href": "#notes", "label": "随笔"}],
            )

            # Scroll to footer and check grove time note & real links
            page.locator("#grove-time-note").scroll_into_view_if_needed()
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

    def test_reduced_motion_emulation_stops_drift_and_transitions(self) -> None:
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

            def parse_seconds(token: str) -> float:
                token = token.strip()
                if token.endswith("ms"):
                    return float(token[:-2]) / 1000.0
                if token.endswith("s"):
                    return float(token[:-1])
                raise AssertionError(f"Unexpected CSS duration token: {token!r}")

            def assert_zero_motion(selectors: list[str], route_label: str) -> None:
                results = page.evaluate(
                    """(sels) => sels.map((sel) => {
                        const el = document.querySelector(sel);
                        if (!el) return { sel, found: false };
                        const cs = getComputedStyle(el);
                        return {
                            sel,
                            found: true,
                            transitionDuration: cs.transitionDuration,
                            animationDuration: cs.animationDuration,
                        };
                    })""",
                    selectors,
                )
                for item in results:
                    self.assertTrue(item["found"], f"{route_label}: missing selector {item['sel']}")
                    for prop in ("transitionDuration", "animationDuration"):
                        durations = [parse_seconds(part) for part in item[prop].split(",")]
                        self.assertTrue(
                            all(d <= 0.001 for d in durations),
                            f"{route_label}: {item['sel']} has non-zero {prop}={item[prop]!r} under reduced motion",
                        )

            published_projects = load_published_projects()
            published_articles = load_published_articles()
            home_selectors = [
                "#go-board-egg",
                ".hero-svg-line path",
            ]
            if published_projects:
                home_selectors.extend(
                    [
                        ".bamboo-slat",
                        ".bamboo-slat.is-open .slat-open",
                        ".slat-link",
                    ]
                )
            if published_articles:
                home_selectors.append(".culm-node-item")
            assert_zero_motion(home_selectors, "home")

            if published_articles:
                page.goto(f"{self.base_url}/articles/{published_articles[0]['slug']}/", wait_until="networkidle")
                article_selectors = [
                    ".back-grove",
                    ".back-arrow",
                    ".toc-item",
                ]
                if len(published_articles) >= 2:
                    article_selectors.append(".pager-card")
                assert_zero_motion(article_selectors, "article")

            page.goto(f"{self.base_url}/go/", wait_until="networkidle")
            assert_zero_motion(
                [
                    "#panel",
                    ".hint-bar",
                    ".brand-seal",
                    ".pill-link",
                    ".back-btn",
                ],
                "go",
            )
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_home_no_js_fallback_shows_all_slats_and_culm(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            java_script_enabled=False,
        )
        page = context.new_page()
        errors, _ = self._attach_strict_listeners(page)
        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            self.assertEqual(page.locator("#path").count(), 0)
            self.assertEqual(page.locator(".stone-card").count(), 0)

            # All bamboo slats rendered stacked & open so every project link is readable and clickable
            published_projects = load_published_projects()
            expected_slats = expected_home_slat_count(len(published_projects))
            if expected_slats == 0:
                self.assertTrue(page.locator(".slats-empty").is_visible(), "Empty slats notice hidden without JS")
            slats = page.locator("#bamboo-slats .bamboo-slat")
            self.assertEqual(slats.count(), expected_slats)
            for idx in range(expected_slats):
                panel = slats.nth(idx).locator(".slat-open")
                self.assertTrue(panel.is_visible(), f"Bamboo slat {idx} panel hidden without JS")
                panel_styles = panel.evaluate(
                    "el => ({ display: getComputedStyle(el).display, opacity: getComputedStyle(el).opacity, visibility: getComputedStyle(el).visibility, clipPath: getComputedStyle(el).clipPath })"
                )
                self.assertEqual(panel_styles["display"], "block")
                self.assertEqual(panel_styles["opacity"], "1")
                self.assertEqual(panel_styles["visibility"], "visible")
                self.assertEqual(panel_styles["clipPath"], "none")

            shown_projects = published_projects[:HOME_SLATS_LIMIT]
            for proj in shown_projects:
                link = page.locator(f'#bamboo-slats a.slat-link[href="/projects/{proj["slug"]}/"]')
                self.assertTrue(link.is_visible(), f"Project slat link {proj['slug']} hidden without JS")

            # Clicking first project slat link navigates cleanly even without JS
            if shown_projects:
                first_proj = shown_projects[0]
                page.locator(f'#bamboo-slats a.slat-link[href="/projects/{first_proj["slug"]}/"]').click()
                page.wait_for_url(f"{self.base_url}/projects/{first_proj['slug']}/", timeout=5000)
                self.assertIn(first_proj["title"], page.locator("h1.project-title").inner_text())

            # Return to home and verify growing culm items are readable at full opacity without JS
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            expected_home_culm = min(len(load_published_articles()), HOME_CULM_LIMIT)
            culm_items = page.locator("#culm-timeline .culm-node-item")
            self.assertEqual(culm_items.count(), expected_home_culm)
            for idx in range(expected_home_culm):
                opacity = culm_items.nth(idx).evaluate("el => getComputedStyle(el).opacity")
                self.assertEqual(opacity, "1", f"Culm item {idx} dimmed without JS: opacity={opacity}")

            self.assertEqual(errors, [])
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()



