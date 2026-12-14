import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    HAS_PLAYWRIGHT,
    HOME_CULM_LIMIT,
    HOME_SLATS_LIMIT,
    ROOT,
    get_shared_astro_dist,
    load_published_articles,
    load_published_projects,
    start_static_server,
    sync_playwright,
)

CMS_CONFIG = ROOT / "public" / "admin" / "config.yml"
CONTENT_CONFIG = ROOT / "src" / "content.config.ts"
SVELTIA_SRC_RE = re.compile(r"@sveltia/cms@(\d+\.\d+\.\d+)/dist/sveltia-cms\.js")


def zod_fields(collection: str) -> dict[str, bool]:
    """Map each frontmatter key of a content collection to whether the zod schema requires it."""
    src = CONTENT_CONFIG.read_text(encoding="utf-8")
    block = re.search(rf"const {collection} = defineCollection\(\{{(.*?)\n\}}\);", src, re.S)
    assert block, f"Collection {collection} not found in content.config.ts"
    fields: dict[str, bool] = {}
    for name, chain in re.findall(r"^\s{4}(\w+): (z\..*?),$", block.group(1), re.M):
        fields[name] = not any(tok in chain for tok in (".optional()", ".default()", ".nullish()"))
    return fields


def cms_collection(name: str) -> dict:
    config = yaml.safe_load(CMS_CONFIG.read_text(encoding="utf-8"))
    matches = [c for c in config["collections"] if c["name"] == name]
    assert len(matches) == 1, f"CMS collection {name} missing or duplicated"
    return matches[0]


class TestAdminCmsSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()

    def test_admin_page_is_emitted_noindexed_pinned_and_out_of_sitemap(self) -> None:
        html = (self.dist_dir / "admin" / "index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'<meta name="robots" content="noindex, nofollow"\s*/?>')
        versions = set(SVELTIA_SRC_RE.findall(html))
        self.assertEqual(len(versions), 1, f"CMS script must be pinned to one exact version, got {versions}")
        hashes = re.findall(r"sha384-[A-Za-z0-9+/=]+", html)
        self.assertEqual(len(hashes), 2, "Primary and fallback CMS scripts must both carry SRI")
        self.assertEqual(len(set(hashes)), 1, "Primary and fallback CMS scripts must share one SRI hash")
        self.assertRegex(html, r'<script type="module" src="/_astro/[^"]+\.js"></script>')
        self.assertTrue((self.dist_dir / "admin" / "config.yml").is_file())

        sitemap = "\n".join(p.read_text(encoding="utf-8") for p in self.dist_dir.glob("sitemap-*.xml"))
        self.assertNotIn("/admin/", sitemap)

    def test_cms_backend_targets_main_branch_of_site_repo(self) -> None:
        config = yaml.safe_load(CMS_CONFIG.read_text(encoding="utf-8"))
        self.assertEqual(config["backend"]["name"], "github")
        self.assertEqual(config["backend"]["repo"], "huiyeo/524070")
        self.assertEqual(config["backend"]["branch"], "main")
        self.assertTrue(config["media_folder"].startswith("public/"))
        self.assertEqual("/" + config["media_folder"].removeprefix("public/"), config["public_folder"])

    def test_cms_fields_match_zod_schema_for_every_collection(self) -> None:
        for name in ("articles", "projects"):
            with self.subTest(collection=name):
                collection = cms_collection(name)
                self.assertEqual(collection["folder"], f"src/content/{name}")
                self.assertEqual(collection["extension"], "md")
                cms_fields = {f["name"]: f.get("required", True) is not False for f in collection["fields"]}
                self.assertTrue(cms_fields.pop("body"), "Markdown body field must be present")
                self.assertEqual(cms_fields, zod_fields(name))

    def test_preview_renderer_matches_astro_build_for_articles_and_projects(self) -> None:
        """Verify /admin/ preview HTML matches Astro's built pages for prose, TOC, sidenotes, hero, and specs."""
        samples = [
            ("articles", "bamboo-home-notes"),
            ("articles", "github-cloudflare-free-deploy"),
            ("projects", "site-524070"),
            ("projects", "vps-gateway"),
        ]
        entries = []
        for collection, slug in samples:
            md_text = (ROOT / "src" / "content" / collection / f"{slug}.md").read_text(encoding="utf-8")
            m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", md_text, re.S)
            assert m, f"Missing frontmatter in {collection}/{slug}.md"
            data = yaml.safe_load(m.group(1))
            if hasattr(data.get("date"), "isoformat"):
                data["date"] = data["date"].isoformat()[:10]
            data["body"] = m.group(2)
            entries.append({"collection": collection, "slug": slug, "data": data})

        node_script = (
            "import { buildArticleHtml, buildProjectHtml } from './src/admin/preview-template.mjs';"
            "const entries = JSON.parse(process.argv[1]);"
            "const out = {};"
            "for (const e of entries) {"
            "  const fn = e.collection === 'articles' ? buildArticleHtml : buildProjectHtml;"
            "  out[`${e.collection}/${e.slug}`] = fn(e.data);"
            "}"
            "out['draft_banner'] = buildArticleHtml({ ...entries[0].data, draft: true });"
            "process.stdout.write(JSON.stringify(out));"
        )
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script, json.dumps(entries)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"Preview renderer failed:\n{proc.stderr}")
        rendered = json.loads(proc.stdout)

        def norm(fragment: str) -> str:
            return re.sub(r"\s+<", "<", re.sub(r">\s+", ">", re.sub(r"\s+", " ", fragment))).strip()

        def extract_prose(html: str) -> str:
            m = re.search(r'<div class="prose" id="prose-body">(.*?)</div>\s*</article>', html, re.S)
            assert m, "Missing #prose-body"
            return norm(m.group(1))

        def extract_toc(html: str) -> list[tuple[str, str]]:
            return re.findall(r'data-toc="([^"]+)".*?<a href="#[^"]+">([^<]+)</a>', html, re.S)

        def extract_sidenotes(html: str) -> list[tuple[str, str]]:
            return [
                (num, norm(body))
                for num, body in re.findall(
                    r'data-sn-rail="(\d+)".*?<span class="sn-card-body">(.*?)</span></div>',
                    html,
                    re.S,
                )
            ]

        def extract_nav(html: str) -> str:
            m = re.search(r'<div class="nav-bar">(.*?)</div>\s*</div>\s*</header>', html, re.S)
            assert m, "Missing .nav-bar"
            return norm(m.group(1))

        def extract_hero_parts(html: str) -> tuple[str, str, str]:
            meta = re.search(r'<div class="article-meta(?:\s+[^"]*)?">(.*?)</div>', html, re.S)
            title = re.search(r'<h1 class="article-title(?:\s+[^"]*)?">(.*?)</h1>', html, re.S)
            subtitle = re.search(r'<p class="article-subtitle(?:\s+[^"]*)?">(.*?)</p>', html, re.S)
            assert meta and title and subtitle, "Missing .article-hero elements"
            return (norm(meta.group(1)), norm(title.group(1)), norm(subtitle.group(1)))

        for collection, slug in samples:
            with self.subTest(entry=f"{collection}/{slug}"):
                built = (self.dist_dir / collection / slug / "index.html").read_text(encoding="utf-8")
                preview = rendered[f"{collection}/{slug}"]
                self.assertEqual(extract_nav(preview), extract_nav(built))
                self.assertEqual(extract_hero_parts(preview), extract_hero_parts(built))
                self.assertEqual(extract_prose(preview), extract_prose(built))
                self.assertEqual(extract_toc(preview), extract_toc(built))
                self.assertEqual(extract_sidenotes(preview), extract_sidenotes(built))
                self.assertNotIn("preview-draft-banner", preview)
                if collection == "projects":
                    built_specs = re.search(r'<dl class="project-specs.*?</dl>', built, re.S)
                    prev_specs = re.search(r'<dl class="project-specs.*?</dl>', preview, re.S)
                    assert built_specs and prev_specs
                    self.assertEqual(norm(prev_specs.group(0)), norm(built_specs.group(0)))

        self.assertIn("preview-draft-banner", rendered["draft_banner"])
        self.assertIn("草稿 · 不会发布", rendered["draft_banner"])


class TestDraftsAndOrderingSeam(CompactTestCase):
    """Builds an isolated copy of the site with fixture entries to exercise draft filtering and sorting."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="524070-drafts-")
        site = Path(cls._tmp.name) / "site"
        site.mkdir()
        for name in ("src", "public"):
            shutil.copytree(ROOT / name, site / name)
        for name in ("astro.config.mjs", "package.json", "tsconfig.json"):
            shutil.copy2(ROOT / name, site / name)
        (site / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)

        articles = site / "src" / "content" / "articles"
        (articles / "fixture-draft.md").write_text(
            "---\ntitle: 草稿夹具文章\ndate: 2999-01-01\ncategory: TEST\n"
            "summary: 不应发布\nreadingTime: ''\norder: null\ndraft: true\n---\n\n草稿正文。\n",
            encoding="utf-8",
        )
        (articles / "fixture-newest.md").write_text(
            "---\ntitle: 最新夹具文章\ndate: 2999-01-02\ncategory: TEST\n"
            "summary: 最新\nreadingTime: ''\norder: null\ndraft: false\n---\n\n"
            "最新正文。\n\n![竹林封面](/og-cover.png)\n\n"
            "| 字段 | 说明 | 备注 |\n| --- | --- | --- |\n| image | 懒加载 | 自动注入 |\n",
            encoding="utf-8",
        )
        (articles / "fixture-pinned.md").write_text(
            '---\ntitle: "置顶夹具文章"\ndate: "2000-01-01"\ncategory: "TEST"\n'
            'summary: "置顶"\norder: 1\n---\n\n置顶正文。\n',
            encoding="utf-8",
        )
        (site / "src" / "content" / "projects" / "fixture-draft-project.md").write_text(
            "---\ntitle: 草稿夹具项目\nsubtitle: 不应发布\nfoldedTitle: 草稿\nsummary: 不应发布\n"
            "year: 2999\nrole: TEST\nstack: TEST\nstatus: TEST\nlinkUrl: ''\nlinkLabel: ''\n"
            "order: null\ndraft: true\n---\n\n草稿项目正文。\n",
            encoding="utf-8",
        )
        for idx in range(1, 5):
            (site / "src" / "content" / "projects" / f"fixture-proj-{idx}.md").write_text(
                f"---\ntitle: 夹具项目 {idx}\nsubtitle: 副标题 {idx}\nfoldedTitle: 夹具{idx}\n"
                f"summary: 夹具项目简介 {idx}\nyear: {2020 + idx}\nrole: TEST\nstack: TEST\n"
                f"status: 运行中\n---\n\n## 概览\n\n夹具项目正文 {idx}。\n",
                encoding="utf-8",
            )

        proc = subprocess.run(
            ["npx", "--no-install", "astro", "build"],
            cwd=site,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "ASTRO_TELEMETRY_DISABLED": "1"},
        )
        if proc.returncode != 0:
            raise AssertionError(f"fixture astro build failed:\n{proc.stdout}\n{proc.stderr}")
        cls.dist_dir = site / "dist"

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_drafts_are_excluded_from_pages_home_rss_and_sitemap(self) -> None:
        self.assertFalse((self.dist_dir / "articles" / "fixture-draft").exists())
        self.assertFalse((self.dist_dir / "projects" / "fixture-draft-project").exists())
        home = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        archive = (self.dist_dir / "articles" / "index.html").read_text(encoding="utf-8")
        rss = (self.dist_dir / "rss.xml").read_text(encoding="utf-8")
        sitemap = "\n".join(p.read_text(encoding="utf-8") for p in self.dist_dir.glob("sitemap-*.xml"))
        for haystack in (home, archive, rss, sitemap):
            self.assertNotIn("fixture-draft", haystack)
            self.assertNotIn("草稿夹具", haystack)

    def test_pinned_first_then_newest_date_first(self) -> None:
        total_published = len(load_published_articles()) + 2
        home = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        culm_slugs = list(dict.fromkeys(re.findall(r'href="/articles/([\w-]+)/"', home)))
        self.assertEqual(culm_slugs[:2], ["fixture-pinned", "fixture-newest"])
        self.assertEqual(len(culm_slugs), min(total_published, HOME_CULM_LIMIT))
        if total_published > HOME_CULM_LIMIT:
            remaining = total_published - HOME_CULM_LIMIT
            self.assertIn(f"尚余 {remaining} 篇随笔", home)

        archive = (self.dist_dir / "articles" / "index.html").read_text(encoding="utf-8")
        archive_slugs = list(dict.fromkeys(re.findall(r'href="/articles/([\w-]+)/"', archive)))
        self.assertEqual(len(archive_slugs), total_published)
        self.assertIn("fixture-pinned", archive_slugs)
        self.assertIn("fixture-newest", archive_slugs)

        rss = (self.dist_dir / "rss.xml").read_text(encoding="utf-8")
        rss_slugs = re.findall(r"<link>https://524070\.xyz/articles/([\w-]+)/</link>", rss)
        self.assertEqual(rss_slugs[:2], ["fixture-pinned", "fixture-newest"])
        self.assertEqual(len(rss_slugs), total_published)
        self.assertLess(rss_slugs.index("bamboo-home-notes"), rss_slugs.index("vps-hardening"))

    def test_rich_media_rehype_plugin_matches_between_astro_build_and_preview(self) -> None:
        built = (self.dist_dir / "articles" / "fixture-newest" / "index.html").read_text(encoding="utf-8")
        built_prose = re.search(r'<div class="prose" id="prose-body">(.*?)</div>\s*</article>', built, re.S)
        assert built_prose, "Missing #prose-body in fixture-newest"
        built_html = re.sub(r"\s+<", "<", re.sub(r">\s+", ">", re.sub(r"\s+", " ", built_prose.group(1)))).strip()

        self.assertIn('loading="lazy"', built_html)
        self.assertIn('decoding="async"', built_html)
        self.assertIn('<div class="table-wrap"><table>', built_html)

        body = (
            "最新正文。\n\n![竹林封面](/og-cover.png)\n\n"
            "| 字段 | 说明 | 备注 |\n| --- | --- | --- |\n| image | 懒加载 | 自动注入 |\n"
        )
        proc = subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                "import { renderMarkdown } from './src/admin/render-markdown.mjs';"
                "process.stdout.write(renderMarkdown(process.argv[1]).html);",
                body,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        preview_html = re.sub(r"\s+<", "<", re.sub(r">\s+", ">", re.sub(r"\s+", " ", proc.stdout))).strip()
        self.assertEqual(preview_html, built_html)

    def test_auto_reading_time_rss_absolute_media_and_home_slats_cap(self) -> None:
        newest_html = (self.dist_dir / "articles" / "fixture-newest" / "index.html").read_text(encoding="utf-8")
        pinned_html = (self.dist_dir / "articles" / "fixture-pinned" / "index.html").read_text(encoding="utf-8")
        self.assertIn("阅读约 1 分钟", newest_html)
        self.assertIn("阅读约 1 分钟", pinned_html)

        rss = (self.dist_dir / "rss.xml").read_text(encoding="utf-8")
        self.assertIn("https://524070.xyz/og-cover.png", rss)

        home = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        slat_blocks = re.findall(r'<article[^>]*class="[^"]*\bbamboo-slat\b[^"]*"[^>]*>.*?</article>', home, re.S)
        self.assertEqual(len(slat_blocks), HOME_SLATS_LIMIT)
        self.assertNotIn("筹备中 · 下一件小工具", home)

        total_projects = len(load_published_projects()) + 4
        projects_archive = (self.dist_dir / "projects" / "index.html").read_text(encoding="utf-8")
        project_slugs = list(dict.fromkeys(re.findall(r'href="/projects/([\w-]+)/"', projects_archive)))
        self.assertEqual(len(project_slugs), total_projects)


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAdminCmsBrowserSeam(CompactTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()
        cls.server, cls.base_url = start_static_server(cls.dist_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_sveltia_cms_validates_config_and_renders_login_screen(self) -> None:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME_BIN)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                errors: list[str] = []
                page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
                page.on(
                    "console",
                    lambda m: errors.append(f"console.{m.type}: {m.text}")
                    if m.type == "error"
                    else None,
                )
                page.route("https://api.github.com/**", lambda r: r.abort())
                page.route(
                    "https://cdn.jsdelivr.net/fontsource/**",
                    lambda r: r.fulfill(status=200, content_type="text/css", body=""),
                )
                page.route(
                    "https://unpkg.com/@sindresorhus/transliterate*",
                    lambda r: r.fulfill(
                        status=200,
                        content_type="application/javascript",
                        body="export default (value) => String(value ?? '');",
                    ),
                )

                page.goto(f"{self.base_url}/admin/", wait_until="domcontentloaded")
                page.wait_for_function(
                    "() => /Sign In Using Access Token|There are errors in the CMS configuration/.test(document.body.innerText)",
                    timeout=20000,
                )
                page.wait_for_function(
                    "() => Boolean(window.__bambooPreview && window.__bambooPreview.registered.length === 2)",
                    timeout=10000,
                )
                body_text = page.inner_text("body")
                self.assertNotIn("There are errors in the CMS configuration", body_text)
                self.assertIn("Sign In Using Access Token", body_text)

                preview_info = page.evaluate(
                    """() => {
                        const bp = window.__bambooPreview;
                        const articleHtml = bp.render('articles', {
                            title: '预览测试文章',
                            date: '2026-12-10',
                            category: 'TEST · 测试',
                            summary: '摘要测试',
                            readingTime: '约 2 分钟',
                            draft: true,
                            body: '## 第一节\\n\\n正文带边注[^1]。\\n\\n![竹林图](/og-cover.png)\\n\\n| 列一 | 列二 | 列三 | 列四 | 列五 | 列六 |\\n| --- | --- | --- | --- | --- | --- |\\n| 长单元格内容演示 | 1234567890 | abcdefghijkl | 横向滚动测试 | 不撑破容器 | OK |\\n\\n```js\\nconst x = 1;\\n```\\n\\n[^1]: 边注内容。',
                        });
                        const iframe = document.createElement('iframe');
                        iframe.style.cssText = 'position:fixed;left:0;top:0;width:390px;height:800px;';
                        document.body.appendChild(iframe);
                        const doc = iframe.contentDocument;
                        doc.open();
                        doc.write(`<!doctype html><html><head><style>${bp.css}</style></head><body><div class="bamboo-preview">${articleHtml}</div></body></html>`);
                        doc.close();
                        const bg = iframe.contentWindow.getComputedStyle(doc.body).backgroundColor;
                        const hasHero = Boolean(doc.querySelector('.article-hero'));
                        const hasCode = Boolean(doc.querySelector('.code-block .copy-btn'));
                        const hasSidenote = Boolean(doc.querySelector('.sidenotes-box .sn-card'));
                        const hasDraft = Boolean(doc.querySelector('.preview-draft-banner'));
                        const img = doc.querySelector('.prose img');
                        const hasLazyImg = Boolean(img && img.getAttribute('loading') === 'lazy' && img.getAttribute('decoding') === 'async');
                        const hasTableWrap = Boolean(doc.querySelector('.prose .table-wrap > table'));
                        const narrowOverflow = doc.documentElement.scrollWidth > 390;
                        const hasRelativeAsset = /url\\((['"]?)\\/_astro\\//.test(bp.css);
                        const hasReactHooks = typeof window.CMS?.React?.useState === 'function' && typeof window.CMS?.React?.useEffect === 'function';
                        iframe.remove();
                        return {
                            registered: bp.registered,
                            debounceMs: bp.debounceMs,
                            error: bp.error || null,
                            bg,
                            hasHero,
                            hasCode,
                            hasSidenote,
                            hasDraft,
                            hasLazyImg,
                            hasTableWrap,
                            narrowOverflow,
                            hasRelativeAsset,
                            hasReactHooks,
                        };
                    }"""
                )
                self.assertEqual(preview_info["registered"], ["articles", "projects"])
                self.assertEqual(preview_info["debounceMs"], 200)
                self.assertIsNone(preview_info["error"])
                self.assertEqual(preview_info["bg"], "rgb(234, 240, 230)")
                self.assertTrue(preview_info["hasHero"])
                self.assertTrue(preview_info["hasCode"])
                self.assertTrue(preview_info["hasSidenote"])
                self.assertTrue(preview_info["hasDraft"])
                self.assertTrue(preview_info["hasLazyImg"])
                self.assertTrue(preview_info["hasTableWrap"])
                self.assertFalse(preview_info["narrowOverflow"], "Narrow preview with wide image/table must not overflow")
                self.assertTrue(preview_info["hasReactHooks"], "Sveltia CMS React must expose useState and useEffect")
                self.assertFalse(preview_info["hasRelativeAsset"], "CSS font URLs must be absolutized for blob stylesheets")
                self.assertEqual(errors, [], f"Unexpected /admin/ runtime errors: {errors}")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
