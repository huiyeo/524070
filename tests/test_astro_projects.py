import functools
import http.server
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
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


class TestAstroProjectsBuildSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dist_dir = Path(cls._tmp.name) / "dist"
        build_astro(cls.dist_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_builds_two_project_pages_with_specs_toc_codeblocks_and_clean_metadata(self) -> None:
        expected_projects = {
            "site-524070": "524070.xyz 站点演进",
            "vps-gateway": "轻量 VPS 安全底座与网关",
        }
        for slug, title_fragment in expected_projects.items():
            page_path = self.dist_dir / "projects" / slug / "index.html"
            self.assertTrue(page_path.is_file(), f"Missing built project page: {page_path}")
            html = page_path.read_text(encoding="utf-8")

            self.assertIn('<html lang="zh-CN">', html)
            self.assertIn(f'<link rel="canonical" href="https://524070.xyz/projects/{slug}/">', html)
            self.assertIn(title_fragment, html)

            # Minimal navigation back to Bamboo Grove, without mode switcher or motion toggle
            self.assertIn('href="/"', html)
            self.assertIn("回到竹林", html)
            self.assertNotIn("mode-switch", html)
            self.assertNotIn("data-set-mode", html)
            self.assertNotIn("motion-toggle", html)
            self.assertNotIn("风动", html)

            # Top reading progress bar + oblique bamboo hero + 4-column structured specs
            self.assertIn('id="top-progress-fill"', html)
            self.assertIn('class="corner-branch"', html)
            self.assertIn('class="project-specs', html)
            for spec_label in ("时间", "定位", "技术栈", "状态"):
                self.assertIn(spec_label, html)

            # Bamboo Spine TOC populated from h2 headings + bamboo joint node + codeblock wrapper
            self.assertIn('id="toc-spine"', html)
            self.assertIn('id="toc-fill"', html)
            toc_items = re.findall(r'<li[^>]*class="[^"]*\btoc-item\b[^"]*"[^>]*data-toc="([^"]+)"', html)
            self.assertGreaterEqual(len(toc_items), 3, f"Expected >= 3 TOC headings in {slug}")
            for heading_id in toc_items:
                self.assertRegex(html, rf'<h2[^>]*\bid="{re.escape(heading_id)}"')
            self.assertIn('class="h2-node"', html)

            self.assertIn('class="code-block"', html)
            self.assertIn('class="code-head', html)
            self.assertIn('class="code-lang', html)
            self.assertIn("data-copy-code", html)
            self.assertIn("copy-btn", html)

            # JSON-LD includes CreativeWork and WebPage
            ld_matches = re.findall(
                r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
                html,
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
            self.assertTrue({"CreativeWork", "WebPage"}.issubset(graph_types))

    def test_homepage_bamboo_slats_three_items_accessibility_and_zero_broken_links(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        # Minimal non-tutorial heading + works section + corner bamboo-shoot egg mounted cleanly
        self.assertIn('id="works"', home_html)
        self.assertIn("02 · 竹简", home_html)
        self.assertRegex(home_html, r"<h2[^>]*>作品</h2>")
        self.assertRegex(home_html, r'<div class="works-egg-bar">.*?id="go-board-egg".*?</div>', re.S)
        self.assertIn('href="#works"', home_html)

        # Exactly 3 bamboo slats, first open by default, clean trigger button without nested <a>
        slat_blocks = re.findall(r'<article[^>]*class="[^"]*\bbamboo-slat\b[^"]*"[^>]*>.*?</article>', home_html, re.S)
        self.assertEqual(len(slat_blocks), 3, f"Expected exactly 3 bamboo slats, got {len(slat_blocks)}")

        self.assertIn("is-open", slat_blocks[0])
        self.assertIn('aria-expanded="true"', slat_blocks[0])
        self.assertIn("524070.xyz 站点演进", slat_blocks[0])
        self.assertIn('href="/projects/site-524070/"', slat_blocks[0])

        self.assertIn('aria-expanded="false"', slat_blocks[1])
        self.assertIn("轻量 VPS 安全底座与网关", slat_blocks[1])
        self.assertIn('href="/projects/vps-gateway/"', slat_blocks[1])

        self.assertIn('aria-expanded="false"', slat_blocks[2])
        self.assertIn("筹备中 · 下一件小工具", slat_blocks[2])
        # WIP slat must not contain any anchor or dummy link
        self.assertNotIn("<a ", slat_blocks[2])
        self.assertNotIn('href="#"', slat_blocks[2])
        self.assertNotIn("onclick", slat_blocks[2])

        # Verify no <a> inside <button> anywhere in slats and .slat-open-inner wrapper exists
        for idx, block in enumerate(slat_blocks):
            self.assertIn('class="slat-trigger"', block)
            self.assertIn('class="slat-open-inner"', block)
            for btn_body in re.findall(r"<button\b[^>]*>(.*?)</button>", block, re.S):
                self.assertNotIn("<a ", btn_body, f"Nested <a> inside <button> in slat {idx}")

        # Zero /go/ spoiler card inside bamboo slats and zero banned prototype strings on home
        for idx, block in enumerate(slat_blocks):
            self.assertNotIn("/go/", block, f"Unexpected /go/ spoiler link inside bamboo slat {idx}")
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

        # Zero broken root-relative links across all built HTML files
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

        # Reduced motion CSS specificity covers slats and reading selectors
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
            ".toc-item.active .toc-leaf",
            ".back-grove:hover .back-arrow",
        ):
            self.assertIn(required_selector, rm_css, f"Missing reduced-motion override for {required_selector}")


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroProjectsBrowserSeam(unittest.TestCase):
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

    def _attach_strict_listeners(self, page) -> list[str]:
        errors: list[str] = []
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
            if resp.url.startswith(self.base_url) and resp.status >= 400:
                errors.append(f"http {resp.status}: {resp.url}")

        def on_request_failed(req) -> None:
            if req.url.startswith(self.base_url):
                errors.append(f"requestfailed: {req.url} ({req.failure})")

        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)
        return errors

    def test_desktop_slats_unfurl_without_text_reflow_keyboard_switch_and_navigate(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            works = page.locator("#works")
            works.scroll_into_view_if_needed()

            slats = page.locator("#bamboo-slats .bamboo-slat")
            self.assertEqual(slats.count(), 3)
            self.assertEqual(slats.nth(0).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(1).locator(".slat-trigger").get_attribute("aria-expanded"), "false")

            slat1_inner = slats.nth(1).locator(".slat-open-inner")
            inner_width_before = slat1_inner.evaluate("el => el.getBoundingClientRect().width")
            self.assertGreaterEqual(inner_width_before, 700.0)

            # Hover slat 1 on desktop and sample inner width mid-transition and after transition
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
            self.assertGreaterEqual(outer_width_after, 700.0)
            self.assertEqual(slats.nth(1).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(0).locator(".slat-trigger").get_attribute("aria-expanded"), "false")

            # Click WIP slat 2 and verify it opens cleanly with zero links
            slats.nth(2).click()
            page.wait_for_timeout(150)
            self.assertEqual(slats.nth(2).locator(".slat-trigger").get_attribute("aria-expanded"), "true")
            self.assertEqual(slats.nth(2).locator("a").count(), 0)

            # Keyboard focus + Enter on collapsed slat 0 switches it back open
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

            # Navigate to project page from slat 0 link
            slats.nth(0).locator("a.slat-link").click()
            page.wait_for_url(f"{self.base_url}/projects/site-524070/", timeout=5000)
            self.assertIn("524070.xyz 站点演进", page.locator("h1.article-title").inner_text())
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_mobile_vertical_accordion_and_zero_horizontal_overflow(self) -> None:
        context = self.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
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

            # Tap slat 1 trigger to toggle accordion
            slats.nth(1).locator(".slat-trigger").click()
            self.assertTrue(slats.nth(1).locator(".slat-open").is_visible())
            self.assertFalse(slats.nth(0).locator(".slat-open").is_visible())

            # Open second project page from mobile accordion link
            slats.nth(1).locator("a.slat-link").click()
            page.wait_for_url(f"{self.base_url}/projects/vps-gateway/", timeout=5000)
            self.assertIn("轻量 VPS 安全底座与网关", page.locator("h1.article-title").inner_text())

            proj_overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(proj_overflow, "Mobile project viewport has horizontal overflow")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_project_page_toc_scroll_sync_code_copy_and_back_navigation(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            permissions=["clipboard-read", "clipboard-write"],
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/projects/site-524070/", wait_until="networkidle")

            self.assertEqual(page.locator(".mode-switch").count(), 0)
            self.assertEqual(page.locator(".motion-toggle").count(), 0)
            self.assertEqual(page.locator(".project-specs .spec-item").count(), 4)

            toc_items = page.locator(".toc-item")
            self.assertGreaterEqual(toc_items.count(), 3)
            self.assertIn("active", toc_items.nth(0).get_attribute("class") or "")

            # Scroll to bottom and confirm TOC active item and progress bars update
            page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
            page.wait_for_function(
                """() => {
                    const items = Array.from(document.querySelectorAll('.toc-item'));
                    return items.length > 0 && items[items.length - 1].classList.contains('active');
                }""",
                timeout=5000,
            )
            progress_transform = page.locator("#top-progress-fill").evaluate("el => el.style.transform")
            self.assertIn("scaleX(1", progress_transform)

            # Code block copy interaction (shared CodeCopyInit)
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

            # Return to Bamboo Grove home
            page.locator("header a.back-grove").click()
            page.wait_for_url(f"{self.base_url}/", timeout=5000)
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
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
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


if __name__ == "__main__":
    unittest.main()
