import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    FIXTURE_ARTICLE_NEWEST_SLUG,
    FIXTURE_ARTICLE_OLDER_SLUG,
    FIXTURE_ARTICLE_PINNED_SLUG,
    HAS_PLAYWRIGHT,
    HOME_CULM_LIMIT,
    assert_zero_broken_root_relative_links,
    attach_strict_listeners,
    get_shared_astro_dist,
    get_shared_fixture_astro_site,
    load_published_articles,
    start_static_server,
    sync_playwright,
)

PUBLISHED_ARTICLES = load_published_articles()
EXPECTED_ARTICLE_SLUGS = tuple(a["slug"] for a in PUBLISHED_ARTICLES)
HOME_EXPECTED_SLUGS = EXPECTED_ARTICLE_SLUGS[:HOME_CULM_LIMIT]


class TestAstroArticlesBuildSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.fixture_site, cls.fixture_dist = get_shared_fixture_astro_site()

    def test_builds_three_article_routes_rss_feed_and_footer_rss_link(self) -> None:
        for slug in EXPECTED_ARTICLE_SLUGS:
            article_path = self.dist_dir / "articles" / slug / "index.html"
            self.assertTrue(article_path.is_file(), f"Missing built article route: {article_path}")
            html = article_path.read_text(encoding="utf-8")
            self.assertIn('<html lang="zh-CN">', html)
            self.assertIn(f'<link rel="canonical" href="https://524070.xyz/articles/{slug}/">', html)
            self.assertIn('<meta property="og:type" content="article">', html)

            ld_matches = re.findall(
                r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
                html,
                re.S,
            )
            self.assertGreaterEqual(len(ld_matches), 1, f"Missing JSON-LD on /articles/{slug}/")
            parsed_lds = [json.loads(m) for m in ld_matches]
            self.assertTrue(
                any(ld.get("@type") == "Article" for ld in parsed_lds),
                f"Expected Article JSON-LD on /articles/{slug}/",
            )

        rss_path = self.dist_dir / "rss.xml"
        self.assertTrue(rss_path.is_file(), "Missing /rss.xml")
        rss_root = ET.fromstring(rss_path.read_text(encoding="utf-8"))
        self.assertEqual(rss_root.tag, "rss")
        channel = rss_root.find("channel")
        self.assertIsNotNone(channel)
        items = channel.findall("item")
        self.assertEqual(len(items), len(EXPECTED_ARTICLE_SLUGS))
        links = {item.findtext("link") for item in items}
        self.assertEqual(
            links,
            {f"https://524070.xyz/articles/{slug}/" for slug in EXPECTED_ARTICLE_SLUGS},
        )
        for item in items:
            self.assertTrue((item.findtext("title") or "").strip())
            self.assertTrue((item.findtext("description") or "").strip())
            self.assertTrue((item.findtext("pubDate") or "").strip())
            encoded = item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
            self.assertGreater(len(encoded.strip()), 80, "RSS item missing full HTML content:encoded")
            self.assertNotIn("copy-btn", encoded)
            self.assertNotIn("sn-inline", encoded)
            self.assertNotRegex(encoded, r'(?:src|href)="/[^/]')

        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/rss.xml"', home_html)

    def test_footnotes_converted_to_sidenotes_toc_and_codeblock_copy_ui(self) -> None:
        notes_html = (self.fixture_dist / "articles" / FIXTURE_ARTICLE_NEWEST_SLUG / "index.html").read_text(
            encoding="utf-8"
        )

        # GFM footnotes block completely removed; no Footnotes heading in TOC
        self.assertNotIn("data-footnotes", notes_html)
        self.assertNotIn("data-footnote-ref", notes_html)
        self.assertNotIn("data-footnote-backref", notes_html)
        self.assertNotIn("Footnotes", notes_html)

        # Two sidenote refs + phrasing inline spans + desktop rail cards
        for n in (1, 2):
            self.assertRegex(
                notes_html,
                rf'<button[^>]+class="[^"]*\bsn-ref\b[^"]*"[^>]+data-sn="{n}"[^>]+aria-expanded="false"[^>]+aria-controls="sn-inline-{n}"',
            )
            inline_match = re.search(
                rf'<span[^>]+class="[^"]*\bsn-inline\b[^"]*"[^>]+id="sn-inline-{n}"[^>]+data-sn-inline="{n}"[^>]+role="note"[^>]*>(.*?)</span>\s*(?:</p>|\S)',
                notes_html,
                re.S,
            )
            self.assertIsNotNone(inline_match, f"Missing .sn-inline for sidenote {n}")
            # Must contain valid phrasing content (no block <p> or <div> nested inside <p>)
            sn_inline_chunk = re.search(
                rf'id="sn-inline-{n}"[^>]*>.*?(?=</p>)',
                notes_html,
                re.S,
            )
            self.assertIsNotNone(sn_inline_chunk)
            self.assertNotIn("<p>", sn_inline_chunk.group(0))
            self.assertNotIn("<div", sn_inline_chunk.group(0))
            self.assertIn(f'data-sn-rail="{n}"', notes_html)

        self.assertIn("sidenotes-box", notes_html)
        self.assertIn("13.9:1", notes_html)

        # Bamboo Spine TOC generated from h2 headings (4 sections in bamboo-home-notes)
        self.assertIn('id="toc-spine"', notes_html)
        self.assertIn('id="toc-fill"', notes_html)
        toc_items = re.findall(r'<li[^>]*class="[^"]*\btoc-item\b[^"]*"[^>]*data-toc="([^"]+)"', notes_html)
        self.assertEqual(len(toc_items), 4)
        for slug_id in toc_items:
            self.assertRegex(
                notes_html,
                rf'<h2[^>]+id="{re.escape(slug_id)}"[^>]*>\s*<span class="h2-node" aria-hidden="true"></span>',
            )

        # Code block wrapped with language header and copy button
        self.assertIn('class="code-block"', notes_html)
        self.assertIn('class="code-head font-mono"', notes_html)
        self.assertRegex(notes_html, r'<span class="code-lang">\s*css\s*</span>')
        self.assertRegex(
            notes_html,
            r'<button[^>]+type="button"[^>]+class="[^"]*\bcopy-btn\b[^"]*"[^>]+data-copy-code(?:="")?[^>]*>\s*复制\s*</button>',
        )

    def test_article_chrome_real_pager_zero_broken_links_and_no_prototype_copy(self) -> None:
        all_pages = {
            slug: (self.dist_dir / "articles" / slug / "index.html").read_text(encoding="utf-8")
            for slug in EXPECTED_ARTICLE_SLUGS
        }
        valid_targets = {f"/articles/{slug}/" for slug in EXPECTED_ARTICLE_SLUGS}

        # Top progress bar, oblique bamboo branch hero, back-to-grove link, archive link, category link, and mobile TOC
        for slug, html in all_pages.items():
            self.assertIn('id="top-progress-fill"', html)
            self.assertIn('class="corner-branch"', html)
            self.assertRegex(html, r'<a[^>]+href="/"[^>]*>.*?回到竹林')
            self.assertIn('href="/articles/"', html)
            self.assertRegex(html, r'<a[^>]+href="/articles/\?cat=[^"]+"')
            self.assertIn('<details class="mobile-toc">', html)

            # Real prev/next pager links only (omitted when only 1 published article exists)
            pager_hrefs = re.findall(r'<a[^>]+href="([^"]+)"[^>]*class="[^"]*\bpager-card\b', html)
            if not pager_hrefs:
                pager_hrefs = re.findall(r'<a[^>]+class="[^"]*\bpager-card\b[^"]*"[^>]+href="([^"]+)"', html)
            if len(EXPECTED_ARTICLE_SLUGS) >= 2:
                self.assertGreaterEqual(len(pager_hrefs), 1, f"Missing pager links on /articles/{slug}/")
            for href in pager_hrefs:
                self.assertIn(href, valid_targets, f"Invalid pager target {href} on /articles/{slug}/")
                self.assertNotEqual(href, f"/articles/{slug}/")

            # Banned prototype artifacts and copy
            for banned in (
                "mode-switch",
                "data-set-mode",
                "风动",
                "motion-toggle",
                "reduce-motion",
                "Keita Yamada",
                "p5aholic.me",
                "四枚竹简",
                "一键安静关闭",
                "一键关闭风动",
                "return false",
                "index.html",
                "#prev",
                "#next",
            ):
                self.assertNotIn(banned, html, f"Found banned string '{banned}' in /articles/{slug}/")

        # Fixture site always has >= 3 articles: verify middle article has both prev and next links
        fixture_articles = load_published_articles(self.fixture_site / "src" / "content" / "articles")
        fixture_slugs = [a["slug"] for a in fixture_articles]
        newest_idx = fixture_slugs.index(FIXTURE_ARTICLE_NEWEST_SLUG)
        newest_html = (self.fixture_dist / "articles" / FIXTURE_ARTICLE_NEWEST_SLUG / "index.html").read_text(
            encoding="utf-8"
        )
        self.assertIn(f'href="/articles/{fixture_slugs[newest_idx - 1]}/"', newest_html)
        self.assertIn(f'href="/articles/{fixture_slugs[newest_idx + 1]}/"', newest_html)

        # Reduced-motion CSS specificity covers reading animations
        css_bundle = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted((self.dist_dir / "_astro").glob("*.css"))
        )
        rm_blocks = re.findall(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]*|\{[^{}]*\})*)\}",
            css_bundle,
            re.S,
        )
        rm_css = "\n".join(rm_blocks)
        for required_selector in (
            ".branch-sway",
            ".top-progress-fill",
            ".back-grove",
            ".back-grove:hover",
            ".back-grove:hover .back-arrow",
            ".prose a:hover",
            ".toc-item.active .toc-leaf",
            ".pager-card",
            ".pager-card:hover",
            ".copy-btn",
            ".copy-btn.copied",
            ".sn-ref",
            ".sn-ref.active",
            ".sn-card",
            ".sn-card.highlight",
            "html.js-enhanced .sn-inline",
            "html.js-enhanced .sn-inline.open",
        ):
            self.assertRegex(
                rm_css,
                rf"(?:^|[{{}},])\s*{re.escape(required_selector)}\s*[,{{]",
                f"Missing reduced-motion override for {required_selector}",
            )

    def test_articles_archive_page_lists_all_articles_by_year_and_categories(self) -> None:
        archive_path = self.dist_dir / "articles" / "index.html"
        self.assertTrue(archive_path.is_file(), f"Missing built archive route: {archive_path}")
        html = archive_path.read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://524070.xyz/articles/">', html)
        self.assertIn('id="archive-groups"', html)
        self.assertIn("全部随笔", html)

        ld_matches = re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
        parsed_lds = [json.loads(m) for m in ld_matches]
        self.assertTrue(any(ld.get("@type") == "CollectionPage" for ld in parsed_lds))

        for article in PUBLISHED_ARTICLES:
            self.assertIn(f'href="/articles/{article["slug"]}/"', html)
            self.assertIn(f'data-year="{article["date"][:4]}"', html)

        categories = {article["category"] for article in PUBLISHED_ARTICLES}
        if len(categories) > 1:
            self.assertIn('id="archive-filters"', html)
            for cat in categories:
                self.assertIn(f'data-category="{cat}"', html)

    def test_homepage_growing_culm_section_and_reduced_motion(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        self.assertIn('href="#notes"', home_html)
        self.assertNotIn("<!-- SECTION: CULM -->", home_html)
        self.assertIn('id="notes"', home_html)
        self.assertIn('class="culm-section"', home_html)
        self.assertIn(">随笔</h2>", home_html)
        self.assertNotIn("culm-lead", home_html)
        self.assertNotIn("一节一记", home_html)
        self.assertNotIn("每向下翻阅一段", home_html)

        self.assertIn('id="culm-timeline"', home_html)
        self.assertIn('id="culm-fill"', home_html)
        self.assertIn('href="/articles/"', home_html)
        self.assertEqual(
            len(re.findall(r'<article[^>]*class="[^"]*\bculm-node-item\b', home_html)),
            len(HOME_EXPECTED_SLUGS),
        )
        for slug in HOME_EXPECTED_SLUGS:
            self.assertIn(f'href="/articles/{slug}/"', home_html)

        css_bundle = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted((self.dist_dir / "_astro").glob("*.css"))
        )
        rm_blocks = re.findall(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]*|\{[^{}]*\})*)\}",
            css_bundle,
            re.S,
        )
        rm_css = "\n".join(rm_blocks)
        for required_selector in (
            "html.js-enhanced .culm-fill",
            "html.js-enhanced .culm-node-item",
            "html.js-enhanced .culm-node-item.sprouted",
            ".culm-node-item.sprouted .node-joint",
            ".culm-node-item.sprouted .node-leaf-1",
            ".culm-node-item.sprouted .node-leaf-2",
        ):
            self.assertIn(required_selector, rm_css, f"Missing reduced-motion override for {required_selector}")
        self.assertNotIn(".culm-node-item.lit", css_bundle, "Redundant .culm-node-item.lit class should be removed")
        self.assertNotIn(".culm-node-item.visible", css_bundle, "Redundant .culm-node-item.visible class should be removed")

        assert_zero_broken_root_relative_links(self, self.dist_dir)


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroArticlesBrowserSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.fixture_site, cls.fixture_dist = get_shared_fixture_astro_site()
        cls.server, cls.base_url = start_static_server(cls.dist_dir)
        cls.fixture_server, cls.fixture_base_url = start_static_server(cls.fixture_dist)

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
        cls.fixture_server.shutdown()
        cls.fixture_server.server_close()

    def _attach_strict_listeners(self, page, base_url: str | None = None) -> list[str]:
        return attach_strict_listeners(page, base_url or self.base_url)

    def test_homepage_growing_culm_scrolls_sprouts_and_navigates_to_article(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page)
        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")

            # Initially at top: culm spine is un-grown
            initial_sprouted = page.locator("#culm-timeline .culm-node-item.sprouted").count()
            self.assertEqual(initial_sprouted, 0)

            # Scroll through #notes down to footer so culm grows and activates all nodes
            page.locator("#notes").scroll_into_view_if_needed()
            page.locator("#contact").scroll_into_view_if_needed()
            expected_count = len(HOME_EXPECTED_SLUGS)
            page.wait_for_function(
                f"() => document.querySelectorAll('#culm-timeline .culm-node-item.sprouted').length === {expected_count}",
                timeout=5000,
            )

            page.wait_for_function(
                """() => {
                    const m = getComputedStyle(document.getElementById('culm-fill')).transform;
                    if (!m || m === 'none') return false;
                    const parts = m.match(/matrix\\(([^)]+)\\)/);
                    return parts ? parseFloat(parts[1].split(',')[3]) > 0.5 : false;
                }""",
                timeout=5000,
            )

            # Click first article node to navigate directly to article page
            if PUBLISHED_ARTICLES:
                first_article = PUBLISHED_ARTICLES[0]
                page.locator("#culm-timeline .culm-node-link").first.click()
                page.wait_for_url(f"{self.base_url}/articles/{first_article['slug']}/", timeout=5000)
                self.assertEqual(
                    page.locator("h1.article-title").inner_text().strip(),
                    first_article["title"],
                )
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_article_toc_scroll_sync_desktop_sidenote_hover_and_code_copy(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)
        try:
            page.goto(f"{self.fixture_base_url}/articles/{FIXTURE_ARTICLE_NEWEST_SLUG}/", wait_until="networkidle")

            self.assertTrue(page.locator(".side-rail").is_visible())
            self.assertEqual(page.locator(".toc-item").count(), 4)
            initial_active = page.locator(".toc-item.active").get_attribute("data-toc")
            self.assertEqual(initial_active, page.locator(".toc-item").first.get_attribute("data-toc"))

            # Desktop sidenote hover highlights right-rail card
            sn_ref_1 = page.locator('.sn-ref[data-sn="1"]')
            rail_card_1 = page.locator('[data-sn-rail="1"]')
            sn_ref_1.hover()
            page.wait_for_function(
                '() => document.querySelector(\'[data-sn-rail="1"]\')?.classList.contains("highlight")',
                timeout=3000,
            )
            self.assertIn("highlight", rail_card_1.get_attribute("class") or "")

            page.mouse.move(10, 10)
            page.wait_for_function(
                '() => !document.querySelector(\'[data-sn-rail="1"]\')?.classList.contains("highlight")',
                timeout=3000,
            )

            # Scrolling updates TOC active item and progress bar
            page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
            last_slug = page.locator(".toc-item").last.get_attribute("data-toc")
            page.wait_for_function(
                f'() => document.querySelector(".toc-item.active")?.getAttribute("data-toc") === {json.dumps(last_slug)}',
                timeout=5000,
            )
            progress_scale_x = page.evaluate(
                """() => {
                    const m = getComputedStyle(document.getElementById('top-progress-fill')).transform;
                    const parts = m.match(/matrix\\(([^)]+)\\)/);
                    return parts ? parseFloat(parts[1].split(',')[0]) : 0;
                }"""
            )
            self.assertGreater(progress_scale_x, 0.8)

            # Code block copy button gives copied state feedback
            copy_btn = page.locator(".copy-btn[data-copy-code]").first
            copy_btn.scroll_into_view_if_needed()
            copy_btn.click()
            page.wait_for_function(
                '() => document.querySelector(".copy-btn[data-copy-code]")?.classList.contains("copied")',
                timeout=3000,
            )
            self.assertEqual(copy_btn.inner_text().strip(), "已复制 ✓")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_article_mobile_sidenote_inline_expansion_and_zero_overflow(self) -> None:
        context = self.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)
        try:
            page.goto(f"{self.fixture_base_url}/articles/{FIXTURE_ARTICLE_NEWEST_SLUG}/", wait_until="networkidle")

            self.assertFalse(page.locator(".side-rail").is_visible())
            mobile_toc = page.locator("details.mobile-toc")
            self.assertTrue(mobile_toc.is_visible())
            self.assertIsNone(mobile_toc.get_attribute("open"))
            mobile_toc.locator("summary").click()
            self.assertIsNotNone(mobile_toc.get_attribute("open"))
            self.assertEqual(mobile_toc.locator(".mobile-toc-item a").count(), 4)
            mobile_toc.locator("summary").click()

            sn_ref_1 = page.locator('.sn-ref[data-sn="1"]')
            sn_inline_1 = page.locator("#sn-inline-1")

            self.assertFalse(sn_inline_1.is_visible())
            self.assertEqual(sn_ref_1.get_attribute("aria-expanded"), "false")

            sn_ref_1.click()
            page.wait_for_function(
                '() => document.getElementById("sn-inline-1")?.classList.contains("open")',
                timeout=3000,
            )
            self.assertTrue(sn_inline_1.is_visible())
            self.assertEqual(sn_ref_1.get_attribute("aria-expanded"), "true")
            self.assertIn("独立路由", sn_inline_1.inner_text())

            # Toggle closed
            sn_ref_1.click()
            self.assertFalse(sn_inline_1.is_visible())
            self.assertEqual(sn_ref_1.get_attribute("aria-expanded"), "false")

            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "Mobile article page has horizontal overflow")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_reduced_motion_on_culm_and_article_page(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            reduced_motion="reduce",
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page)
        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            culm_styles = page.evaluate(
                "() => Array.from(document.querySelectorAll('.culm-node-item')).map(el => ({ opacity: getComputedStyle(el).opacity, transform: getComputedStyle(el).transform }))"
            )
            self.assertEqual(len(culm_styles), len(HOME_EXPECTED_SLUGS))
            for st in culm_styles:
                self.assertEqual(st["opacity"], "1")
                self.assertEqual(st["transform"], "none")

            article_url = (
                f"{self.base_url}/articles/{PUBLISHED_ARTICLES[0]['slug']}/"
                if PUBLISHED_ARTICLES
                else f"{self.fixture_base_url}/articles/{FIXTURE_ARTICLE_NEWEST_SLUG}/"
            )
            page.goto(article_url, wait_until="networkidle")
            branch_anim = page.evaluate("() => getComputedStyle(document.querySelector('.branch-sway')).animationName")
            self.assertEqual(branch_anim, "none")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_article_mobile_no_js_displays_inline_sidenotes(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            java_script_enabled=False,
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)
        try:
            page.goto(f"{self.fixture_base_url}/articles/{FIXTURE_ARTICLE_NEWEST_SLUG}/", wait_until="networkidle")

            self.assertFalse(page.locator(".side-rail").is_visible())
            for n in (1, 2):
                inline_note = page.locator(f"#sn-inline-{n}")
                self.assertTrue(inline_note.is_visible(), f"Mobile sidenote {n} hidden without JS")
                display = inline_note.evaluate("el => getComputedStyle(el).display")
                self.assertEqual(display, "block")

            self.assertIn("独立路由", page.locator("#sn-inline-1").inner_text())
            self.assertIn("13.9:1", page.locator("#sn-inline-2").inner_text())

            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "Mobile no-JS article page has horizontal overflow")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_articles_archive_category_filter_and_no_js_fallback(self) -> None:
        fixture_articles = load_published_articles(self.fixture_site / "src" / "content" / "articles")
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)
        try:
            page.goto(f"{self.fixture_base_url}/articles/", wait_until="networkidle")
            rows = page.locator("#archive-groups .archive-row")
            self.assertEqual(rows.count(), len(fixture_articles))

            target_cat = "TEST · 富媒体"
            expected_cat_count = sum(1 for a in fixture_articles if a["category"] == target_cat)
            page.locator(f'#archive-filters .filter-pill[data-category="{target_cat}"]').click()
            visible_rows = page.locator("#archive-groups .archive-row:not([hidden])")
            self.assertEqual(visible_rows.count(), expected_cat_count)

            page.locator('#archive-filters .filter-pill[data-category="all"]').click()
            self.assertEqual(visible_rows.count(), len(fixture_articles))

            # Category pill on article detail page links directly into filtered archive
            page.goto(f"{self.fixture_base_url}/articles/{FIXTURE_ARTICLE_NEWEST_SLUG}/", wait_until="networkidle")
            self.assertFalse(page.locator("details.mobile-toc").is_visible())
            page.locator('.article-meta a[href^="/articles/?cat="]').click()
            page.wait_for_url(re.compile(r".*/articles/\?cat=.*"), timeout=5000)
            pressed = page.locator('#archive-filters .filter-pill[aria-pressed="true"]').get_attribute("data-category")
            self.assertEqual(pressed, target_cat)

            overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(overflow, 1)
            self.assertEqual(errors, [])
        finally:
            context.close()

        no_js_ctx = self.browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            java_script_enabled=False,
        )
        no_js_page = no_js_ctx.new_page()
        no_js_errors = self._attach_strict_listeners(no_js_page)
        try:
            no_js_page.goto(f"{self.base_url}/articles/", wait_until="networkidle")
            self.assertEqual(no_js_page.locator("#archive-groups .archive-row").count(), len(PUBLISHED_ARTICLES))
            self.assertFalse(no_js_page.locator("#archive-filters").is_visible())
            overflow = no_js_page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
            )
            self.assertLessEqual(overflow, 1)
            self.assertEqual(no_js_errors, [])
        finally:
            no_js_ctx.close()


if __name__ == "__main__":
    unittest.main()
