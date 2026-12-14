import json
import re
import struct
import sys
import unittest
from pathlib import Path
from urllib.parse import urlparse

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    HAS_PLAYWRIGHT,
    attach_strict_listeners,
    get_shared_astro_dist,
    start_static_server,
    sync_playwright,
)


class TestAstroGoAndEggBuildSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()

    def test_go_route_assets_archive_contract_and_shaders(self) -> None:
        go_path = self.dist_dir / "go" / "index.html"
        self.assertTrue(go_path.is_file(), f"Missing built /go/ route: {go_path}")
        go_html = go_path.read_text(encoding="utf-8")

        # Head metadata, canonical, OG Go cover, stylesheet
        self.assertIn('<html lang="zh-CN">', go_html)
        self.assertIn('<link rel="canonical" href="https://524070.xyz/go/">', go_html)
        self.assertIn('<meta property="og:image" content="https://524070.xyz/og-go.png">', go_html)
        self.assertIn('<meta name="twitter:image" content="https://524070.xyz/og-go.png">', go_html)
        self.assertIn('href="/favicon.svg"', go_html)
        self.assertIn('href="/assets/go-board.css"', go_html)

        # Static assets copied cleanly into built output
        board_js_path = self.dist_dir / "assets" / "board.js"
        go_css_path = self.dist_dir / "assets" / "go-board.css"
        og_go_path = self.dist_dir / "og-go.png"
        self.assertTrue(board_js_path.is_file(), "Missing dist/assets/board.js")
        self.assertTrue(go_css_path.is_file(), "Missing dist/assets/go-board.css")
        self.assertTrue(og_go_path.is_file(), "Missing dist/og-go.png")

        png_bytes = og_go_path.read_bytes()
        self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", png_bytes[16:24])
        self.assertEqual((width, height), (1200, 630))

        # JSON-LD parses cleanly and matches main site #person author name ("huiyeo")
        ld_matches = re.findall(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            go_html,
            re.S,
        )
        self.assertGreaterEqual(len(ld_matches), 1, "Missing JSON-LD on /go/")
        person_names: list[str] = []
        for raw_ld in ld_matches:
            parsed = json.loads(raw_ld)
            for item in parsed.get("@graph", [parsed]):
                if item.get("@id") == "https://524070.xyz/#person":
                    person_names.append(str(item.get("name", "")))
        self.assertEqual(person_names, ["huiyeo"], f"Expected #person name 'huiyeo' on /go/, got {person_names}")
        self.assertIn("<span>524070</span>", go_html)

        # Early board-live boot + error fallback + module onerror fallback
        self.assertIn('classList.add("board-live")', go_html)
        self.assertRegex(
            go_html,
            r'<script[^>]+type="module"[^>]+src="/assets/board\.js"[^>]+onerror="[^"]*board-live[^"]*"',
        )

        # Top bar: brand reset, sound toggle, plain toggle, "回到竹林" link to "/", NO EN switcher
        top_bar_match = re.search(r'<header[^>]*class="top-bar"[^>]*>(.*?)</header>', go_html, re.S)
        self.assertIsNotNone(top_bar_match, "Missing header.top-bar on /go/")
        top_bar = top_bar_match.group(1)
        self.assertIn('id="brand-reset"', top_bar)
        self.assertIn('id="sound-toggle"', top_bar)
        self.assertIn('aria-pressed="false"', top_bar)
        self.assertIn("声 · 静", top_bar)
        self.assertIn('id="plain-toggle"', top_bar)
        self.assertIn("静阅版", top_bar)
        self.assertRegex(top_bar, r'<a[^>]+class="pill-link"[^>]+href="/"[^>]*>\s*回到竹林\s*</a>')
        self.assertNotIn('href="/en/"', top_bar)
        self.assertNotIn(">EN<", top_bar)

        # Core board.js DOM hooks + semantic fallback
        for hook in (
            'class="board"',
            'id="c"',
            'id="hud"',
            'id="stones-nav"',
            'id="panel"',
            'class="panel-view"',
            'id="article-reader"',
            'id="sr-status"',
            'id="hint-bar"',
            'class="sections"',
        ):
            self.assertIn(hook, go_html, f"Missing /go/ DOM hook: {hook}")

        nav_stone_ids = re.findall(r'<button[^>]+data-stone="([^"]+)"', go_html)
        self.assertEqual(
            nav_stone_ids,
            ["tianyuan", "notes", "post", "portal", "lab-one", "lab-two"],
        )

        # #board-data payload contract
        payload_match = re.search(
            r'<script[^>]+id="board-data"[^>]+type="application/json"[^>]*>(.*?)</script>',
            go_html,
            re.S,
        )
        self.assertIsNotNone(payload_match, "Missing #board-data JSON script on /go/")
        raw_payload = payload_match.group(1)
        self.assertNotIn("</", raw_payload, "Unescaped </ inside #board-data JSON payload")
        payload = json.loads(raw_payload)

        self.assertEqual(payload["locale"], "zh")
        self.assertEqual(payload["ui"]["homePath"], "/go/")
        self.assertEqual(payload["ui"]["soundOff"], "声 · 静")
        self.assertEqual(payload["ui"]["soundOn"], "声 · 开")
        self.assertEqual(len(payload["stones"]), 6)

        portal_stone = next((s for s in payload["stones"] if s["id"] == "portal"), None)
        self.assertIsNotNone(portal_stone)
        self.assertEqual(portal_stone["seal"], "本局")
        self.assertIn("竹下", portal_stone["body"])
        self.assertIn("彩蛋", portal_stone["body"])
        self.assertTrue(
            any(
                ln.get("articleSlug") == "why-static-go" and ln.get("href") == "/go/#archive-why-static-go"
                for ln in portal_stone.get("links", [])
            ),
            f"Expected portal stone link to why-static-go, got {portal_stone.get('links')}",
        )

        article_slugs = [a["slug"] for a in payload["articles"]]
        self.assertEqual(article_slugs, ["vps-hardening", "why-static-go"])
        for art in payload["articles"]:
            self.assertEqual(art["url"], f"/go/#archive-{art['slug']}")
            self.assertIn(f'id="archive-{art["slug"]}"', go_html)
            self.assertTrue(art["html"].strip())

        # Pre-baked shader samplers, constant parity, and WebGL1 pow() guards in built board.js
        board_src = board_js_path.read_text(encoding="utf-8")
        shader_blocks = {
            name: body
            for name, body in re.findall(
                r"const\s+(BAKE_[A-Z_]+|FRAG_SRC)\s*=\s*(?:[A-Z_]+\s*\+\s*)?`(.*?)`;",
                board_src,
                re.S,
            )
        }
        self.assertIn("BAKE_COMMON_GLSL", shader_blocks)
        self.assertIn("FRAG_SRC", shader_blocks)

        frag_src = shader_blocks["FRAG_SRC"]
        for sampler in ("uBedTex", "uNormalTex", "uGardenTex", "uCausticTex"):
            self.assertIn(f"uniform sampler2D {sampler};", frag_src)
        for forbidden in ("mossPillowDomes", "calcBedNormal", "evalBed"):
            self.assertNotIn(forbidden, frag_src)

        js_vals = {
            "GRID_STEP": float(re.search(r"const GRID_STEP\s*=\s*([0-9.]+)", board_src).group(1)),
            "PERIOD_CELLS": int(re.search(r"const PERIOD_CELLS\s*=\s*([0-9]+)", board_src).group(1)),
            "STONE_R": float(re.search(r"const STONE_R\s*=\s*([0-9.]+)", board_src).group(1)),
            "STONE_H": float(re.search(r"const STONE_H\s*=\s*([0-9.]+)", board_src).group(1)),
            "BED_H_SCALE": float(re.search(r"const BED_H_SCALE\s*=\s*([0-9.]+)", board_src).group(1)),
        }
        js_vals["PERIOD"] = round(js_vals["PERIOD_CELLS"] * js_vals["GRID_STEP"], 4)
        for key in ("GRID_STEP", "PERIOD", "STONE_R", "STONE_H", "BED_H_SCALE"):
            m = re.search(rf"const float {key}\s*=\s*([0-9.]+)", frag_src)
            self.assertIsNotNone(m, f"Missing GLSL const float {key} in FRAG_SRC")
            self.assertAlmostEqual(float(m.group(1)), js_vals[key], delta=1e-4)

        for shader_name, shader_body in shader_blocks.items():
            for idx, line in enumerate(shader_body.splitlines(), 1):
                for m in re.finditer(r"\bpow\(([^,\n]+),", line):
                    base = m.group(1).strip()
                    self.assertTrue(
                        any(g in base for g in ("max(", "clamp(", "abs(")),
                        f"Unguarded GLSL pow() base on {shader_name}:{idx}: {line.strip()}",
                    )

        # Zero broken root-relative links in /go/index.html
        for m in re.finditer(r'(?:href|src)="(/[^"]*)"', go_html):
            target = m.group(1).split("#", 1)[0].split("?", 1)[0]
            resolved = (
                self.dist_dir / "index.html"
                if target == "/"
                else self.dist_dir / target.lstrip("/") / "index.html"
                if target.endswith("/")
                else self.dist_dir / target.lstrip("/")
            )
            self.assertTrue(resolved.is_file(), f"Broken link {target} in /go/index.html")

        # Reduced-motion specificity in /assets/go-board.css covers stateful/hover selectors
        go_css = go_css_path.read_text(encoding="utf-8")
        go_rm_blocks = re.findall(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]*|\{[^{}]*\})*)\}",
            go_css,
            re.S,
        )
        self.assertGreaterEqual(len(go_rm_blocks), 1, "Missing prefers-reduced-motion block in go-board.css")
        go_rm_css = "\n".join(go_rm_blocks)
        for required_selector in (
            "#panel.open",
            "#panel.reading",
            ".hint-bar.faded",
            ".brand:hover .brand-seal",
            ".pill-link:hover",
            '.pill-link[aria-pressed="true"]',
            ".back-btn:hover",
        ):
            self.assertIn(required_selector, go_rm_css, f"Missing go-board.css reduced-motion override for {required_selector}")

    def test_homepage_bamboo_shoot_egg_occluded_contract_and_reduced_motion(self) -> None:
        home_html = (self.dist_dir / "index.html").read_text(encoding="utf-8")

        # Mounted cleanly inside .works-egg-bar with zero prototype modal
        egg_bar_match = re.search(r'<div[^>]*class="works-egg-bar"[^>]*>(.*?)</div>', home_html, re.S)
        self.assertIsNotNone(egg_bar_match, "Missing .works-egg-bar on homepage")
        egg_bar = egg_bar_match.group(1)

        egg_anchor_match = re.search(r'<a\b[^>]*\bid="go-board-egg"[^>]*>(.*?)</a>', egg_bar, re.S)
        self.assertIsNotNone(egg_anchor_match, "Missing <a id='go-board-egg'> inside .works-egg-bar")
        egg_open_tag = re.search(r'<a\b[^>]*\bid="go-board-egg"[^>]*>', egg_bar).group(0)
        egg_inner = egg_anchor_match.group(1)

        self.assertIn('href="/go/"', egg_open_tag)
        self.assertIn('class="go-egg"', egg_open_tag)
        self.assertIn('data-egg-state="idle"', egg_open_tag)
        aria_match = re.search(r'aria-label="([^"]+)"', egg_open_tag)
        self.assertIsNotNone(aria_match, "Missing aria-label on #go-board-egg")
        self.assertNotIn("/go", aria_match.group(1), "aria-label must not expose raw /go path")
        self.assertNotIn('title="', egg_open_tag, "Remove prototype title tooltip from #go-board-egg")

        # Poetic whisper text without /go path literal
        whisper_match = re.search(r'<span[^>]*class="[^"]*\begg-whisper\b[^"]*"[^>]*>(.*?)</span>', egg_inner, re.S)
        self.assertIsNotNone(whisper_match, "Missing .egg-whisper inside #go-board-egg")
        whisper_text = re.sub(r"<[^>]+>", "", whisper_match.group(1)).strip()
        self.assertEqual(whisper_text, "竹下有一局 ↗")
        self.assertNotIn("/go", whisper_text)

        # SVG vignette parts required for occluded-parting visual state machine
        self.assertIn('class="egg-vignette"', egg_inner)
        self.assertIn('class="egg-board"', egg_inner)
        self.assertIn('class="egg-shoot-l"', egg_inner)
        self.assertIn('class="egg-shoot-r"', egg_inner)
        self.assertIn('class="egg-drop-stone"', egg_inner)

        # Zero preview modal anywhere on homepage
        for forbidden in ("egg-modal", "egg-backdrop", "竹笋间有一盘棋", "直接入局"):
            self.assertNotIn(forbidden, home_html)

        # Reduced-motion CSS overrides must cover all stateful egg selectors with >= specificity
        css_bundle = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted((self.dist_dir / "_astro").glob("*.css"))
        )
        rm_blocks = re.findall(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]*|\{[^{}]*\})*)\}",
            css_bundle,
            re.S,
        )
        rm_css = "\n".join(rm_blocks)
        for required_pattern in (
            r"#go-board-egg\b",
            r'#go-board-egg\[data-egg-state="?idle"?\]\s+\.egg-shoot-r\b',
            r'#go-board-egg\[data-egg-state="?revealed"?\]\s+\.egg-shoot-l\b',
            r'#go-board-egg\[data-egg-state="?revealed"?\]\s+\.egg-shoot-r\b',
            r'#go-board-egg\[data-egg-state="?revealed"?\]\s+\.egg-board\b',
            r'#go-board-egg\[data-egg-state="?revealed"?\]\s+\.egg-drop-stone\b',
            r'#go-board-egg\[data-egg-state="?revealed"?\]\s+\.egg-whisper\b',
        ):
            self.assertRegex(rm_css, required_pattern, f"Missing reduced-motion override for {required_pattern}")


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAstroGoAndEggBrowserSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.server, cls.base_url = start_static_server(cls.dist_dir)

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

    def _attach_strict_listeners(self, page) -> list[str]:
        return attach_strict_listeners(page, self.base_url)

    def test_go_board_full_smoke_history_coherence_and_return_to_grove(self) -> None:
        context = self.browser.new_context(viewport={"width": 640, "height": 400}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/go/", wait_until="networkidle")
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)
            self.assertTrue(page.evaluate("document.documentElement.classList.contains('board-live')"))

            # Pick up center Tianyuan stone by clicking center of board
            page.mouse.click(320, 200)
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(page.locator("#panel-title").text_content(), "关于我")
            self.assertTrue(page.evaluate("document.getElementById('panel').contains(document.activeElement)"))
            self.assertTrue(page.evaluate("document.getElementById('hint-bar').classList.contains('faded')"))

            # Put stone down with Escape
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )

            # Open Notes stone via keyboard nav and open inline article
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
            parsed_url = urlparse(page.url)
            self.assertEqual(parsed_url.path, "/go/")
            self.assertTrue(parsed_url.fragment.startswith("archive-"))
            self.assertTrue(page.evaluate("document.getElementById('article-reader').contains(document.activeElement)"))

            # History coherence path 1: Escape restores /go/
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "")

            # History coherence path 2: Browser back button restores /go/
            page.locator("#panel-list a").first.click()
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertTrue(urlparse(page.url).fragment.startswith("archive-"))
            page.go_back()
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "")

            # History coherence path 3: Picking up another stone (portal) directly while reading restores /go/
            page.locator("#panel-list a").first.click()
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertTrue(urlparse(page.url).fragment.startswith("archive-"))
            portal_btn = page.locator('#stones-nav button[data-stone="portal"]')
            portal_btn.focus()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('reading') && document.getElementById('panel-seal').textContent === '本局'",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "")
            portal_body = page.locator("#panel-body").text_content() or ""
            self.assertIn("竹下", portal_body)
            self.assertIn("彩蛋", portal_body)

            # History coherence path 4: Brand reset while reading portal's article restores /go/
            page.locator("#panel-list a").first.click()
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "archive-why-static-go")
            page.locator("#brand-reset").click()
            page.wait_for_function(
                "() => !document.getElementById('panel').classList.contains('open') && !document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "")

            # Sound toggle starts muted, toggles on, and persists across reload
            sound_btn = page.locator("#sound-toggle")
            self.assertEqual(sound_btn.get_attribute("aria-pressed"), "false")
            self.assertEqual(sound_btn.text_content(), "声 · 静")
            sound_btn.click()
            self.assertEqual(sound_btn.get_attribute("aria-pressed"), "true")
            self.assertEqual(sound_btn.text_content(), "声 · 开")

            page.reload(wait_until="networkidle")
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)
            self.assertEqual(page.locator("#sound-toggle").get_attribute("aria-pressed"), "true")
            self.assertEqual(page.locator("#sound-toggle").text_content(), "声 · 开")

            # History coherence path 5: Toggling #plain-toggle while reading an inline article restores /go/
            notes_btn = page.locator('#stones-nav button[data-stone="notes"]')
            notes_btn.focus()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('open')",
                polling=100,
                timeout=10000,
            )
            page.locator("#panel-list a").first.click()
            page.wait_for_function(
                "() => document.getElementById('panel').classList.contains('reading')",
                polling=100,
                timeout=10000,
            )
            self.assertTrue(urlparse(page.url).fragment.startswith("archive-"))

            page.locator("#plain-toggle").click()
            self.assertEqual(urlparse(page.url).path, "/go/")
            self.assertEqual(urlparse(page.url).fragment, "")
            self.assertFalse(page.evaluate("document.documentElement.classList.contains('board-live')"))
            self.assertFalse(page.evaluate("document.getElementById('panel').classList.contains('reading')"))
            self.assertTrue(page.locator("main.sections").is_visible())
            self.assertEqual(page.locator("main.sections section[data-stone]").count(), 6)
            page.locator("#plain-toggle").click()
            self.assertTrue(page.evaluate("document.documentElement.classList.contains('board-live')"))

            # Top-bar "回到竹林" link returns cleanly to Bamboo Grove homepage
            return_link = page.locator('header.top-bar a.pill-link[href="/"]')
            self.assertEqual((return_link.text_content() or "").strip(), "回到竹林")
            return_link.click()
            page.wait_for_url(f"{self.base_url}/", timeout=5000)
            self.assertEqual(page.locator("h1.hero-name").inner_text().strip(), "huiyeo")
            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_go_script_load_failure_falls_back_to_plain_html(self) -> None:
        context = self.browser.new_context(viewport={"width": 960, "height": 600}, device_scale_factor=1)
        page = context.new_page()
        try:
            page.route("**/assets/board.js", lambda route: route.abort())
            page.goto(f"{self.base_url}/go/", wait_until="domcontentloaded")
            page.wait_for_function("!document.documentElement.classList.contains('board-live')", timeout=5000)
            self.assertTrue(page.locator("main.sections").is_visible())
            self.assertIn("关于我", page.locator("main.sections").text_content() or "")
            self.assertTrue(page.locator('header.top-bar a.pill-link[href="/"]').is_visible())
        finally:
            context.close()

    def test_bamboo_shoot_egg_desktop_hover_keyboard_and_navigate(self) -> None:
        context = self.browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            egg = page.locator("#go-board-egg")
            egg.scroll_into_view_if_needed()

            # Starts occluded in idle state with hidden whisper and stone
            self.assertEqual(egg.get_attribute("data-egg-state"), "idle")
            self.assertEqual(egg.locator(".egg-whisper").evaluate("el => getComputedStyle(el).opacity"), "0")
            self.assertEqual(egg.locator(".egg-drop-stone").evaluate("el => getComputedStyle(el).opacity"), "0")

            idle_shoot_l_x = egg.locator(".egg-shoot-l").evaluate("el => el.getBoundingClientRect().left")
            idle_shoot_r_x = egg.locator(".egg-shoot-r").evaluate("el => el.getBoundingClientRect().left")

            # Hover reveals board, parts shoots, drops Tianyuan stone, and shows poetic whisper
            box = egg.bounding_box()
            self.assertIsNotNone(box)
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            page.wait_for_function(
                """() => {
                    const w = document.querySelector('#go-board-egg .egg-whisper');
                    const s = document.querySelector('#go-board-egg .egg-drop-stone');
                    return w && s && parseFloat(getComputedStyle(w).opacity) > 0.95 && parseFloat(getComputedStyle(s).opacity) > 0.95;
                }""",
                timeout=3000,
            )
            page.wait_for_timeout(450)
            whisper_text = (egg.locator(".egg-whisper").inner_text() or "").strip()
            self.assertEqual(whisper_text, "竹下有一局 ↗")
            self.assertNotIn("/go", whisper_text)

            revealed_shoot_l_x = egg.locator(".egg-shoot-l").evaluate("el => el.getBoundingClientRect().left")
            revealed_shoot_r_x = egg.locator(".egg-shoot-r").evaluate("el => el.getBoundingClientRect().left")
            self.assertLess(revealed_shoot_l_x, idle_shoot_l_x - 10.0, "Left front shoot did not part outward")
            self.assertGreater(revealed_shoot_r_x, idle_shoot_r_x + 10.0, "Right front shoot did not part outward")

            # Moving mouse away returns egg cleanly to idle
            page.mouse.move(10, 10)
            self.assertEqual(egg.get_attribute("data-egg-state"), "idle")
            page.wait_for_function(
                "() => parseFloat(getComputedStyle(document.querySelector('#go-board-egg .egg-whisper')).opacity) < 0.05",
                timeout=3000,
            )

            # Keyboard focus reveals, blur returns to idle, focus + Enter navigates directly to /go/
            egg.focus()
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            egg.evaluate("el => el.blur()")
            self.assertEqual(egg.get_attribute("data-egg-state"), "idle")

            egg.focus()
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            page.keyboard.press("Enter")
            page.wait_for_url(f"{self.base_url}/go/", timeout=5000)
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)

            # Hover + click also navigates directly to /go/
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            egg = page.locator("#go-board-egg")
            egg.scroll_into_view_if_needed()
            egg.hover()
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            egg.click()
            page.wait_for_url(f"{self.base_url}/go/", timeout=5000)
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)

            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_bamboo_shoot_egg_mobile_two_tap_and_outside_close(self) -> None:
        context = self.browser.new_context(
            has_touch=True,
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            self.assertFalse(
                page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"),
                "Mobile viewport has horizontal overflow in idle state",
            )

            egg = page.locator("#go-board-egg")
            egg.scroll_into_view_if_needed()
            self.assertEqual(egg.get_attribute("data-egg-state"), "idle")

            # First tap reveals without navigating away from /
            egg.tap()
            page.wait_for_timeout(300)
            self.assertEqual(urlparse(page.url).path, "/")
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            page.wait_for_function(
                "() => parseFloat(getComputedStyle(document.querySelector('#go-board-egg .egg-whisper')).opacity) > 0.95",
                timeout=3000,
            )
            self.assertFalse(
                page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth"),
                "Mobile viewport has horizontal overflow in revealed state",
            )

            # Tapping outside closes back to idle
            page.locator("#works .works-head-row").tap()
            page.wait_for_timeout(150)
            self.assertEqual(urlparse(page.url).path, "/")
            self.assertEqual(egg.get_attribute("data-egg-state"), "idle")

            # Tap again to reveal, then second tap navigates directly to /go/
            egg.tap()
            page.wait_for_timeout(200)
            self.assertEqual(urlparse(page.url).path, "/")
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")

            egg.tap()
            page.wait_for_url(f"{self.base_url}/go/", timeout=5000)
            page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)

            self.assertEqual(errors, [])
        finally:
            context.close()

    def test_bamboo_shoot_egg_reduced_motion(self) -> None:
        context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1,
            reduced_motion="reduce",
        )
        page = context.new_page()
        errors = self._attach_strict_listeners(page)

        try:
            page.goto(f"{self.base_url}/", wait_until="networkidle")
            egg = page.locator("#go-board-egg")
            egg.scroll_into_view_if_needed()

            self.assertEqual(
                egg.locator(".egg-shoot-r").evaluate("el => getComputedStyle(el).animationName"),
                "none",
            )
            egg.hover()
            self.assertEqual(egg.get_attribute("data-egg-state"), "revealed")
            self.assertEqual(egg.locator(".egg-whisper").evaluate("el => getComputedStyle(el).opacity"), "1")
            self.assertEqual(egg.locator(".egg-drop-stone").evaluate("el => getComputedStyle(el).opacity"), "1")
            self.assertEqual(
                egg.locator(".egg-shoot-l").evaluate("el => getComputedStyle(el).transitionDuration"),
                "0s",
            )
            self.assertEqual(errors, [])
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main()
