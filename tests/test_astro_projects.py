import json
import re
import sys
import unittest
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    FIXTURE_TOOL_NORELEASE_SLUG,
    FIXTURE_TOOL_RELEASED_SLUG,
    HAS_PLAYWRIGHT,
    HOME_SLATS_LIMIT,
    assert_zero_broken_root_relative_links,
    attach_strict_listeners,
    expected_home_slat_count,
    get_shared_astro_dist,
    get_shared_fixture_astro_site,
    load_published_projects,
    start_static_server,
    sync_playwright,
)

PUBLISHED_PROJECTS = load_published_projects()


def _extract_json_ld_entities(html: str) -> list[dict]:
    entities: list[dict] = []
    for raw_ld in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        parsed = json.loads(raw_ld)
        items = parsed.get("@graph", [parsed])
        for item in items:
            if isinstance(item, dict):
                entities.append(item)
    return entities


class TestAstroProjectsBuildSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.fixture_site, cls.fixture_dist = get_shared_fixture_astro_site()
        cls.fixture_projects = load_published_projects(cls.fixture_site / "src" / "content" / "projects")

    def test_live_project_pages_use_dedicated_project_layout_and_valid_json_ld(self) -> None:
        for project in PUBLISHED_PROJECTS:
            slug = project["slug"]
            page_path = self.dist_dir / "projects" / slug / "index.html"
            self.assertTrue(page_path.is_file(), f"Missing built project page: {page_path}")
            html = page_path.read_text(encoding="utf-8")

            self.assertIn('<html lang="zh-CN">', html)
            self.assertIn(f'<link rel="canonical" href="https://524070.xyz/projects/{slug}/">', html)
            self.assertIn(project["title"], html)
            self.assertRegex(html, r'<h1[^>]*class="[^"]*\bproject-title\b[^"]*"')
            self.assertIn('class="project-hero"', html)
            self.assertIn('class="corner-branch"', html)
            self.assertIn('href="/"', html)
            self.assertIn('href="/projects/"', html)

            # Dedicated ProjectLayout omits article reading chrome
            for forbidden in (
                'id="top-progress-fill"',
                'id="toc-spine"',
                'class="sidenotes-box"',
                'class="reading-grid"',
                "mode-switch",
                "motion-toggle",
                "project-pager",
                "pager-card",
            ):
                self.assertNotIn(forbidden, html, f"Unexpected reading chrome {forbidden} on /projects/{slug}/")

            entities = _extract_json_ld_entities(html)
            types = {item.get("@type") for item in entities}
            expected_primary = "SoftwareApplication" if project["archetype"] == "tool" else "CreativeWork"
            self.assertTrue({expected_primary, "WebPage"}.issubset(types))

    def test_fixture_dual_archetypes_tool_released_norelease_and_showcase(self) -> None:
        # 1. Synced tool with release assets + pros/cons + empty body
        released_html = (self.fixture_dist / "projects" / FIXTURE_TOOL_RELEASED_SLUG / "index.html").read_text(
            encoding="utf-8"
        )
        self.assertRegex(released_html, r'<h1[^>]*class="[^"]*\bproject-title\b[^"]*"[^>]*>夹具桌面工具</h1>')
        self.assertIn("面向桌面环境的轻量工具夹具", released_html)
        self.assertIn("v1.4.0", released_html)
        self.assertIn("下载最新版本", released_html)
        self.assertIn(
            'href="https://github.com/huiyeo/Fixture-Tool-Released/releases/download/v1.4.0/FixtureTool-1.4.0-setup.exe"',
            released_html,
        )
        self.assertIn("FixtureTool-1.4.0-setup.exe", released_html)
        self.assertIn("全部版本 ↗", released_html)
        self.assertIn("GitHub 仓库 ↗", released_html)
        self.assertIn('class="project-verdict"', released_html)
        self.assertIn('class="verdict-card verdict-pros"', released_html)
        self.assertIn('class="verdict-card verdict-cons"', released_html)
        self.assertIn("单文件轻量化部署", released_html)
        self.assertIn("暂不提供多平台自动更新器", released_html)
        self.assertNotIn('class="project-body"', released_html)
        self.assertNotIn('id="prose-body"', released_html)
        self.assertNotIn('id="top-progress-fill"', released_html)
        self.assertNotIn('id="toc-spine"', released_html)

        released_entities = _extract_json_ld_entities(released_html)
        app_entity = next((e for e in released_entities if e.get("@type") == "SoftwareApplication"), None)
        self.assertIsNotNone(app_entity)
        assert app_entity is not None
        self.assertEqual(app_entity.get("softwareVersion"), "v1.4.0")
        self.assertTrue(str(app_entity.get("downloadUrl", "")).endswith("FixtureTool-1.4.0-setup.exe"))
        self.assertEqual(app_entity.get("codeRepository"), "https://github.com/huiyeo/Fixture-Tool-Released")

        # 2. Synced tool with 0 releases (graceful degradation, no empty verdict/body)
        norelease_html = (self.fixture_dist / "projects" / FIXTURE_TOOL_NORELEASE_SLUG / "index.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("查看 GitHub 源码 ↗", norelease_html)
        self.assertIn("暂无正式安装包", norelease_html)
        self.assertNotIn("project-btn-primary", norelease_html)
        self.assertNotIn('class="project-verdict', norelease_html)
        self.assertNotIn('class="project-body"', norelease_html)

        norelease_entities = _extract_json_ld_entities(norelease_html)
        norelease_app = next((e for e in norelease_entities if e.get("@type") == "SoftwareApplication"), None)
        self.assertIsNotNone(norelease_app)
        assert norelease_app is not None
        self.assertEqual(norelease_app.get("codeRepository"), "https://github.com/huiyeo/fixture-tool-norelease")
        self.assertNotIn("softwareVersion", norelease_app)
        self.assertNotIn("downloadUrl", norelease_app)

        # 3. Showcase narrative project (no actions/verdict empty boxes, single-column prose + codeblock + footnote)
        showcase_html = (self.fixture_dist / "projects" / "fixture-proj-1" / "index.html").read_text(encoding="utf-8")
        self.assertRegex(showcase_html, r'<h1[^>]*class="[^"]*\bproject-title\b[^"]*"[^>]*>夹具项目 1</h1>')
        self.assertNotIn('class="project-actions"', showcase_html)
        self.assertNotIn('class="project-verdict', showcase_html)
        self.assertNotIn('id="top-progress-fill"', showcase_html)
        self.assertNotIn('id="toc-spine"', showcase_html)
        self.assertNotIn('class="sidenotes-box"', showcase_html)
        self.assertIn('class="project-body"', showcase_html)
        self.assertIn('id="prose-body"', showcase_html)
        self.assertIn('class="code-block"', showcase_html)
        self.assertIn("data-copy-code", showcase_html)
        self.assertIn('class="sn-ref font-mono"', showcase_html)
        self.assertIn('id="sn-inline-1"', showcase_html)

        showcase_entities = _extract_json_ld_entities(showcase_html)
        self.assertTrue({"CreativeWork", "WebPage"}.issubset({e.get("@type") for e in showcase_entities}))

    def test_homepage_bamboo_slats_accessibility_zero_wip_and_zero_broken_links(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        self.assertIn('id="works"', home_html)
        self.assertRegex(home_html, r"<h2[^>]*>作品</h2>")
        self.assertRegex(home_html, r'<div class="works-egg-bar">.*?id="go-board-egg".*?</div>', re.S)
        self.assertIn('href="#works"', home_html)

        shown_projects = PUBLISHED_PROJECTS[:HOME_SLATS_LIMIT]
        expected_slats = expected_home_slat_count(len(PUBLISHED_PROJECTS))
        slat_blocks = re.findall(r'<article[^>]*class="[^"]*\bbamboo-slat\b[^"]*"[^>]*>.*?</article>', home_html, re.S)
        self.assertEqual(len(slat_blocks), expected_slats, f"Expected {expected_slats} bamboo slats, got {len(slat_blocks)}")

        if expected_slats == 0:
            self.assertIn('class="slats-empty"', home_html)
            self.assertNotIn('class="bamboo-scroll-frame"', home_html)
        else:
            self.assertIn("is-open", slat_blocks[0])
            self.assertIn('aria-expanded="true"', slat_blocks[0])
            for idx in range(1, len(slat_blocks)):
                self.assertIn('aria-expanded="false"', slat_blocks[idx])
            for idx, proj in enumerate(shown_projects):
                self.assertIn(proj["title"], slat_blocks[idx])
                self.assertIn(f'href="/projects/{proj["slug"]}/"', slat_blocks[idx])

        # WIP placeholder slats are completely retired
        self.assertNotIn("筹备中 · 下一件小工具", home_html)
        self.assertNotIn("slat-wip", home_html)

        for idx, block in enumerate(slat_blocks):
            self.assertIn('class="slat-trigger"', block)
            self.assertIn('class="slat-open-inner"', block)
            self.assertNotIn("/go/", block, f"Unexpected /go/ spoiler link inside bamboo slat {idx}")
            for btn_body in re.findall(r"<button\b[^>]*>(.*?)</button>", block, re.S):
                self.assertNotIn("<a ", btn_body, f"Nested <a> inside <button> in slat {idx}")

        for banned in (
            "四枚竹简",
            "悬停或点击即可展卷细看",
            "Hover or click a slat",
            "直接入局",
            "竹笋间有一盘棋",
            "竹下三维围棋",
            "回到林口",
            "return false",
            "#contact",
            "风动",
            "motion-toggle",
        ):
            self.assertNotIn(banned, home_html, f"Banned string found on home: {banned}")

        assert_zero_broken_root_relative_links(self, self.dist_dir)
        assert_zero_broken_root_relative_links(self, self.fixture_dist)

        # Fixture home surfaces tool release version badge cleanly
        fixture_home = (self.fixture_dist / "index.html").read_text(encoding="utf-8")
        self.assertIn("v1.4.0", fixture_home)
        self.assertIn(f'href="/projects/{FIXTURE_TOOL_RELEASED_SLUG}/"', fixture_home)

        # Projects archive lists published projects and version badges
        projects_archive = (self.dist_dir / "projects" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://524070.xyz/projects/">', projects_archive)
        self.assertIn("全部作品", projects_archive)
        for proj in PUBLISHED_PROJECTS:
            self.assertIn(f'href="/projects/{proj["slug"]}/"', projects_archive)
        self.assertIn('href="/projects/"', home_html)

        fixture_archive = (self.fixture_dist / "projects" / "index.html").read_text(encoding="utf-8")
        self.assertIn("· v1.4.0", fixture_archive)
        self.assertIn(f'href="/projects/{FIXTURE_TOOL_NORELEASE_SLUG}/"', fixture_archive)

        # Reduced motion CSS specificity covers slats, project buttons, and reading selectors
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
            ".bamboo-slat.is-open",
            ".bamboo-slat.is-open .slat-open",
            ".bamboo-slat.is-open .slat-trigger",
            ".slat-link:hover",
            ".branch-sway",
            ".back-grove:hover .back-arrow",
            ".project-btn:hover",
        ):
            self.assertIn(required_selector, rm_css, f"Missing reduced-motion override for {required_selector}")


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroProjectsBrowserSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.fixture_site, cls.fixture_dist = get_shared_fixture_astro_site()
        cls.fixture_projects = load_published_projects(cls.fixture_site / "src" / "content" / "projects")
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

    def test_desktop_slats_unfurl_without_text_reflow_keyboard_switch_and_navigate(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)

        try:
            page.goto(f"{self.fixture_base_url}/", wait_until="networkidle")
            works = page.locator("#works")
            works.scroll_into_view_if_needed()

            slats = page.locator("#bamboo-slats .bamboo-slat")
            self.assertEqual(slats.count(), HOME_SLATS_LIMIT)
            self.assertEqual(slats.nth(0).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(1).locator(".slat-trigger").get_attribute("aria-expanded"), "false")

            slat1_inner = slats.nth(1).locator(".slat-open-inner")
            inner_width_before = slat1_inner.evaluate("el => el.getBoundingClientRect().width")
            self.assertGreaterEqual(inner_width_before, 500.0)

            slats.nth(1).hover()
            page.wait_for_timeout(120)
            inner_width_mid = slat1_inner.evaluate("el => el.getBoundingClientRect().width")
            page.wait_for_timeout(300)
            inner_width_late = slat1_inner.evaluate("el => el.getBoundingClientRect().width")
            page.wait_for_timeout(700)
            inner_width_after = slat1_inner.evaluate("el => el.getBoundingClientRect().width")
            outer_width_after = slats.nth(1).evaluate("el => el.getBoundingClientRect().width")

            for sampled in (inner_width_mid, inner_width_late, inner_width_after):
                self.assertAlmostEqual(
                    sampled,
                    inner_width_before,
                    delta=0.5,
                    msg=f"Text container width drifted during unfurl: {inner_width_before} -> {sampled}",
                )
            self.assertGreaterEqual(outer_width_after, 500.0)
            self.assertEqual(slats.nth(1).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(0).locator(".slat-trigger").get_attribute("aria-expanded"), "false")

            slats.nth(2).click()
            page.wait_for_timeout(150)
            self.assertEqual(slats.nth(2).locator(".slat-trigger").get_attribute("aria-expanded"), "true")

            slats.nth(0).locator(".slat-trigger").focus()
            page.keyboard.press("Enter")
            self.assertEqual(slats.nth(0).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(2).locator(".slat-trigger").get_attribute("aria-expanded"), "false")
            page.wait_for_function(
                """() => {
                    const slat = document.querySelector('.bamboo-slat[data-slat="0"]');
                    const inner = slat?.querySelector('.slat-open-inner');
                    return slat && inner && slat.getBoundingClientRect().width >= inner.getBoundingClientRect().width - 2;
                }""",
                timeout=5000,
            )
            page.wait_for_timeout(150)

            first_proj = self.fixture_projects[0]
            slats.nth(0).locator("a.slat-link").click()
            page.wait_for_url(f"{self.fixture_base_url}/projects/{first_proj['slug']}/", timeout=5000)
            self.assertIn(first_proj["title"], page.locator("h1.project-title").inner_text())
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_mobile_vertical_accordion_and_zero_horizontal_overflow(self) -> None:
        context = self.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)

        try:
            page.goto(f"{self.fixture_base_url}/", wait_until="networkidle")
            page.locator("#works").scroll_into_view_if_needed()

            flex_dir = page.locator("#bamboo-slats").evaluate("el => getComputedStyle(el).flexDirection")
            self.assertEqual(flex_dir, "column")

            slats = page.locator("#bamboo-slats .bamboo-slat")
            ys = [slats.nth(i).evaluate("el => el.getBoundingClientRect().top") for i in range(3)]
            self.assertLess(ys[0], ys[1])
            self.assertLess(ys[1], ys[2])

            self.assertTrue(slats.nth(0).locator(".slat-open").is_visible())
            self.assertFalse(slats.nth(1).locator(".slat-open").is_visible())

            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "Mobile home viewport has horizontal overflow")

            slats.nth(1).locator(".slat-trigger").click()
            self.assertTrue(slats.nth(1).locator(".slat-open").is_visible())
            self.assertFalse(slats.nth(0).locator(".slat-open").is_visible())

            second_proj = self.fixture_projects[1]
            slats.nth(1).locator("a.slat-link").click()
            page.wait_for_url(f"{self.fixture_base_url}/projects/{second_proj['slug']}/", timeout=5000)
            self.assertIn(second_proj["title"], page.locator("h1.project-title").inner_text())

            proj_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(proj_overflow, "Mobile project viewport has horizontal overflow")

            # Released tool page stacks pros/cons cleanly in single column with zero horizontal overflow
            page.goto(f"{self.fixture_base_url}/projects/{FIXTURE_TOOL_RELEASED_SLUG}/", wait_until="networkidle")
            pros_box = page.locator(".verdict-pros").bounding_box()
            cons_box = page.locator(".verdict-cons").bounding_box()
            self.assertIsNotNone(pros_box)
            self.assertIsNotNone(cons_box)
            assert pros_box and cons_box
            self.assertGreater(cons_box["y"], pros_box["y"] + pros_box["height"] - 1)
            tool_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(tool_overflow, "Mobile tool project viewport has horizontal overflow")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_project_page_dual_archetypes_inline_footnote_and_code_copy(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            permissions=["clipboard-read", "clipboard-write"],
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)

        try:
            # 1. Showcase narrative project: no reading chrome, no empty boxes, inline footnote + code copy work
            page.goto(f"{self.fixture_base_url}/projects/fixture-proj-1/", wait_until="networkidle")
            self.assertEqual(page.locator("#top-progress-fill").count(), 0)
            self.assertEqual(page.locator("#toc-spine").count(), 0)
            self.assertEqual(page.locator(".sidenotes-box").count(), 0)
            self.assertEqual(page.locator(".project-verdict").count(), 0)
            self.assertEqual(page.locator(".project-actions").count(), 0)
            self.assertEqual(page.locator(".project-specs .spec-item").count(), 4)

            sn_ref = page.locator('.project-body .sn-ref[data-sn="1"]')
            sn_inline = page.locator("#sn-inline-1")
            self.assertFalse(sn_inline.is_visible())
            sn_ref.click()
            self.assertTrue(sn_inline.is_visible())
            self.assertEqual(sn_ref.get_attribute("aria-expanded"), "true")
            sn_ref.click()
            self.assertFalse(sn_inline.is_visible())
            self.assertEqual(sn_ref.get_attribute("aria-expanded"), "false")

            first_block = page.locator(".code-block").first
            expected_code = first_block.locator("pre").inner_text()
            copy_btn = first_block.locator(".copy-btn[data-copy-code]")
            copy_btn.scroll_into_view_if_needed()
            copy_btn.click()
            page.wait_for_function(
                "() => document.querySelector('.copy-btn[data-copy-code]')?.classList.contains('copied')",
                timeout=3000,
            )
            self.assertEqual(copy_btn.inner_text().strip(), "已复制 ✓")
            copied_text = page.evaluate("async () => await navigator.clipboard.readText()")
            self.assertEqual(copied_text.strip(), expected_code.strip())
            page.wait_for_function(
                "() => document.querySelector('.copy-btn[data-copy-code]')?.textContent?.trim() === '复制'",
                timeout=4000,
            )

            # 2. Released desktop tool: 2-column verdict side-by-side + primary download CTA
            page.goto(f"{self.fixture_base_url}/projects/{FIXTURE_TOOL_RELEASED_SLUG}/", wait_until="networkidle")
            self.assertTrue(page.locator(".project-btn-primary").is_visible())
            pros_box = page.locator(".verdict-pros").bounding_box()
            cons_box = page.locator(".verdict-cons").bounding_box()
            self.assertIsNotNone(pros_box)
            self.assertIsNotNone(cons_box)
            assert pros_box and cons_box
            self.assertAlmostEqual(pros_box["y"], cons_box["y"], delta=2.0)
            self.assertGreater(cons_box["x"], pros_box["x"] + pros_box["width"])
            self.assertEqual(page.locator(".project-body").count(), 0)

            # 3. 0-release tool: graceful fallback CTA without primary download button
            page.goto(f"{self.fixture_base_url}/projects/{FIXTURE_TOOL_NORELEASE_SLUG}/", wait_until="networkidle")
            self.assertEqual(page.locator(".project-btn-primary").count(), 0)
            self.assertIn("暂无正式安装包", page.locator(".project-download-note").inner_text())

            page.locator("header a.back-grove").click()
            page.wait_for_url(f"{self.fixture_base_url}/", timeout=5000)
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_reduced_motion_slats_switch_immediately(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            reduced_motion="reduce",
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)

        try:
            page.goto(f"{self.fixture_base_url}/", wait_until="networkidle")
            slat1 = page.locator('.bamboo-slat[data-slat="1"]')
            slat1.locator(".slat-trigger").focus()
            page.keyboard.press("Enter")
            styles = slat1.locator(".slat-open").evaluate(
                "el => ({ opacity: getComputedStyle(el).opacity, visibility: getComputedStyle(el).visibility })"
            )
            self.assertEqual(styles["opacity"], "1")
            self.assertEqual(styles["visibility"], "visible")
            self.assertTrue(slat1.locator("a.slat-link").is_visible())

            slat2 = page.locator('.bamboo-slat[data-slat="2"]')
            slat2.click()
            self.assertEqual(slat2.locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_slats_keyboard_arrow_home_end_navigation(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page, self.fixture_base_url)
        last_idx = HOME_SLATS_LIMIT - 1

        try:
            page.goto(f"{self.fixture_base_url}/", wait_until="networkidle")
            slat0_trigger = page.locator('.bamboo-slat[data-slat="0"] .slat-trigger')
            slat0_trigger.focus()

            page.keyboard.press("ArrowRight")
            self.assertEqual(
                page.locator('.bamboo-slat[data-slat="1"] .slat-trigger').get_attribute("aria-expanded"),
                "true",
            )
            focused_idx = page.evaluate(
                "() => document.activeElement?.closest('.bamboo-slat')?.getAttribute('data-slat')"
            )
            self.assertEqual(focused_idx, "1")

            page.keyboard.press("End")
            self.assertEqual(
                page.locator(f'.bamboo-slat[data-slat="{last_idx}"] .slat-trigger').get_attribute("aria-expanded"),
                "true",
            )

            page.keyboard.press("ArrowRight")
            self.assertEqual(
                page.locator('.bamboo-slat[data-slat="0"] .slat-trigger').get_attribute("aria-expanded"),
                "true",
            )

            page.keyboard.press("ArrowLeft")
            self.assertEqual(
                page.locator(f'.bamboo-slat[data-slat="{last_idx}"] .slat-trigger').get_attribute("aria-expanded"),
                "true",
            )

            page.keyboard.press("Home")
            self.assertEqual(
                page.locator('.bamboo-slat[data-slat="0"] .slat-trigger').get_attribute("aria-expanded"),
                "true",
            )
            self.assertEqual(errors, [])
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()
