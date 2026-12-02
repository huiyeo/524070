import json
import re
import struct
import tempfile
import unittest
from pathlib import Path

from build import build_site


def write_minimal_fixture(base: Path) -> tuple[Path, Path, Path]:
    content_dir = base / "content"
    articles_dir = content_dir / "articles"
    assets_dir = base / "assets"
    dist_dir = base / "dist"
    articles_dir.mkdir(parents=True)
    assets_dir.mkdir(parents=True)

    site_json = {
        "site": {
            "domain": "example.test",
            "baseUrl": "https://example.test",
            "code": "TEST",
            "seal": "弈",
            "author": {"zh": "测试者", "en": "Tester"},
            "locales": {
                "zh": {
                    "lang": "zh-CN",
                    "path": "/",
                    "altPath": "/en/",
                    "altLabel": "EN",
                    "title": "测试棋局",
                    "description": "中文测试描述",
                    "tagline": "方寸之间",
                    "dragHint": "拖拽旋转",
                    "backHint": "返回",
                    "backButton": "返回棋局",
                    "navLabel": "棋盘导航",
                    "plainHint": "静阅版",
                },
                "en": {
                    "lang": "en",
                    "path": "/en/",
                    "altPath": "/",
                    "altLabel": "中文",
                    "title": "Test Board",
                    "description": "English test description",
                    "tagline": "Every stone counts",
                    "dragHint": "Drag to rotate",
                    "backHint": "Back",
                    "backButton": "Back to board",
                    "navLabel": "Board nav",
                    "plainHint": "Plain view",
                },
            },
        },
        "stones": [
            {
                "id": "tianyuan",
                "color": "black",
                "grid": [0, 0],
                "seal": {"zh": "天元", "en": "CENTER"},
                "title": {"zh": "关于", "en": "About"},
                "coordLabel": {"zh": "五之五", "en": "5-5"},
                "body": {"zh": "中文简介", "en": "English bio"},
                "links": [],
            },
            {
                "id": "notes",
                "color": "white",
                "grid": [-2, -2],
                "seal": {"zh": "手谈", "en": "NOTES"},
                "title": {"zh": "随笔", "en": "Notes"},
                "coordLabel": {"zh": "三之三", "en": "3-3"},
                "body": {"zh": "文章列表", "en": "Article list"},
                "isArticles": True,
                "links": [
                    {
                        "label": {"zh": "读第一篇", "en": "Read first"},
                        "articleSlug": "hello",
                    }
                ],
            },
        ],
        "articles": [
            {
                "slug": "hello",
                "date": "2026-12-01",
                "title": {"zh": "第一篇手记", "en": "First Note"},
                "summary": {"zh": "中文摘要", "en": "English summary"},
            }
        ],
    }

    (content_dir / "site.json").write_text(
        json.dumps(site_json, ensure_ascii=False), encoding="utf-8"
    )
    (articles_dir / "hello.zh.md").write_text("你好 **围棋**。", encoding="utf-8")
    (articles_dir / "hello.en.md").write_text("Hello **Go**.", encoding="utf-8")

    (assets_dir / "style.css").write_text("body { background: #0e0d0c; }", encoding="utf-8")
    (assets_dir / "board.js").write_text("export const ok = true;", encoding="utf-8")
    (assets_dir / "favicon.svg").write_text("<svg></svg>", encoding="utf-8")
    return content_dir, assets_dir, dist_dir


class TestSiteBuildSeam(unittest.TestCase):
    def test_build_site_generates_bilingual_routes_and_static_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            routes = build_site(content_dir, assets_dir, dist_dir)

            self.assertEqual(
                routes,
                [
                    "https://example.test/",
                    "https://example.test/en/",
                    "https://example.test/articles/hello/",
                    "https://example.test/en/articles/hello/",
                ],
            )
            self.assertTrue((dist_dir / "index.html").is_file())
            self.assertTrue((dist_dir / "en" / "index.html").is_file())
            self.assertTrue((dist_dir / "articles" / "hello" / "index.html").is_file())
            self.assertTrue((dist_dir / "en" / "articles" / "hello" / "index.html").is_file())
            self.assertTrue((dist_dir / "robots.txt").is_file())
            self.assertTrue((dist_dir / "sitemap.xml").is_file())
            self.assertTrue((dist_dir / "og-cover.png").is_file())
            self.assertTrue((dist_dir / "assets" / "board.js").is_file())

    def test_build_site_rejects_stone_referencing_unknown_article_slug(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            site_path = content_dir / "site.json"
            data = json.loads(site_path.read_text(encoding="utf-8"))
            data["stones"][1]["links"].append(
                {
                    "label": {"zh": "坏链", "en": "Broken"},
                    "articleSlug": "does-not-exist",
                }
            )
            site_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

            with self.assertRaises(ValueError):
                build_site(content_dir, assets_dir, dist_dir)

    def test_generated_pages_satisfy_bilingual_seo_and_fallback_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            build_site(content_dir, assets_dir, dist_dir)

            zh_html = (dist_dir / "index.html").read_text(encoding="utf-8")
            en_html = (dist_dir / "en" / "index.html").read_text(encoding="utf-8")

            self.assertIn('<html lang="zh-CN">', zh_html)
            self.assertIn('<meta charset="utf-8">', zh_html)
            self.assertIn('<link rel="canonical" href="https://example.test/">', zh_html)
            self.assertIn('<link rel="alternate" hreflang="zh-CN" href="https://example.test/">', zh_html)
            self.assertIn('<link rel="alternate" hreflang="en" href="https://example.test/en/">', zh_html)
            self.assertIn('<link rel="alternate" hreflang="x-default" href="https://example.test/">', zh_html)
            self.assertIn('<meta property="og:image" content="https://example.test/og-cover.png">', zh_html)
            self.assertIn("中文简介", zh_html)
            self.assertIn('<link rel="canonical" href="https://example.test/en/">', en_html)
            self.assertIn("English bio", en_html)

            robots = (dist_dir / "robots.txt").read_text(encoding="utf-8")
            self.assertIn("Allow: /", robots)
            self.assertIn("Sitemap: https://example.test/sitemap.xml", robots)

            sitemap = (dist_dir / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("<loc>https://example.test/</loc>", sitemap)
            self.assertIn("<loc>https://example.test/en/</loc>", sitemap)
            self.assertIn("<loc>https://example.test/articles/hello/</loc>", sitemap)
            self.assertIn("<loc>https://example.test/en/articles/hello/</loc>", sitemap)

    def test_embedded_board_json_escapes_closing_script_tags_and_parses_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            (content_dir / "articles" / "hello.zh.md").write_text(
                "避免闭合 </script> 标签导致页面截断。", encoding="utf-8"
            )
            build_site(content_dir, assets_dir, dist_dir)

            zh_html = (dist_dir / "index.html").read_text(encoding="utf-8")
            match = re.search(
                r'<script id="board-data" type="application/json">(.*?)</script>',
                zh_html,
                re.S,
            )
            self.assertIsNotNone(match)
            raw_json = match.group(1)
            self.assertNotIn("</script>", raw_json)
            payload = json.loads(raw_json)
            self.assertEqual(payload["locale"], "zh")
            self.assertEqual(len(payload["stones"]), 2)
            self.assertIn("&lt;/script&gt;", payload["articles"][0]["html"])

    def test_generated_og_cover_is_valid_1200x630_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            build_site(content_dir, assets_dir, dist_dir)

            png_bytes = (dist_dir / "og-cover.png").read_bytes()
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
            width, height = struct.unpack(">II", png_bytes[16:24])
            self.assertEqual((width, height), (1200, 630))

    def test_homepage_uses_domain_structure_sound_toggle_and_script_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            content_dir, assets_dir, dist_dir = write_minimal_fixture(Path(tmp))
            build_site(content_dir, assets_dir, dist_dir)

            zh_html = (dist_dir / "index.html").read_text(encoding="utf-8")
            en_html = (dist_dir / "en" / "index.html").read_text(encoding="utf-8")

            # Domain-aligned HTML hooks (no legacy Spanish identifiers)
            for legacy in ("tablero-vivo", 'class="tablero"', 'id="piezas"', 'id="rotulo"', 'id="articulo"'):
                self.assertNotIn(legacy, zh_html)
            for hook in ('class="board"', 'id="stones-nav"', 'id="panel"', 'id="article-reader"', 'class="sections"'):
                self.assertIn(hook, zh_html)

            # Sound toggle exists, muted by default, and localized labels are embedded
            self.assertIn('id="sound-toggle"', zh_html)
            self.assertIn('aria-pressed="false"', zh_html)
            zh_payload = json.loads(
                re.search(r'<script id="board-data" type="application/json">(.*?)</script>', zh_html, re.S).group(1)
            )
            en_payload = json.loads(
                re.search(r'<script id="board-data" type="application/json">(.*?)</script>', en_html, re.S).group(1)
            )
            self.assertTrue(zh_payload["ui"]["soundOff"])
            self.assertTrue(zh_payload["ui"]["soundOn"])
            self.assertNotEqual(zh_payload["ui"]["soundOff"], en_payload["ui"]["soundOff"])

            # Module script includes load-error fallback to reveal plain semantic HTML
            self.assertRegex(
                zh_html,
                r'<script[^>]+type="module"[^>]+src="/assets/board\.js"[^>]+onerror="[^"]*board-live[^"]*"',
            )

    def test_runtime_fragment_shader_uses_prebaked_textures_instead_of_per_pixel_cellular_loops(self) -> None:
        board_src = (Path(__file__).resolve().parent.parent / "src" / "assets" / "board.js").read_text(encoding="utf-8")
        frag_match = re.search(r"const FRAG_SRC\s*=\s*`(.*?)`;", board_src, re.S)
        self.assertIsNotNone(frag_match)
        frag_src = frag_match.group(1)

        # Static bed terrain and caustic interference must be sampled from pre-baked textures
        for sampler in ("uBedTex", "uNormalTex", "uGardenTex", "uCausticTex"):
            self.assertIn(f"uniform sampler2D {sampler};", frag_src)

        # Prevent regression back to 12x per-pixel Voronoi / finite-difference terrain evaluation
        for forbidden in ("mossPillowDomes", "calcBedNormal", "evalBed"):
            self.assertNotIn(forbidden, frag_src)


if __name__ == "__main__":
    unittest.main()
