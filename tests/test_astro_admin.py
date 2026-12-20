import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from astro_test_helpers import (  # noqa: E402
    CHROME_BIN,
    CompactTestCase,
    FIXTURE_ARTICLE_NEWEST_SLUG,
    FIXTURE_ARTICLE_OLDER_SLUG,
    FIXTURE_ARTICLE_PINNED_SLUG,
    FIXTURE_PUBLISHED_ARTICLE_COUNT,
    FIXTURE_PUBLISHED_PROJECT_COUNT,
    FIXTURE_TOOL_NORELEASE_SLUG,
    FIXTURE_TOOL_RELEASED_SLUG,
    HAS_PLAYWRIGHT,
    HOME_CULM_LIMIT,
    HOME_SLATS_LIMIT,
    ROOT,
    get_shared_astro_dist,
    get_shared_fixture_astro_site,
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
    schema_match = re.search(r"schema:\s*z\.object\(\{\n(.*?)\n\s{2}\}\),", block.group(1), re.S)
    assert schema_match, f"schema z.object block not found for {collection}"
    schema_body = schema_match.group(1)
    field_starts = list(re.finditer(r"^\s{4}(\w+):\s*z\b", schema_body, re.M))
    assert field_starts, f"No zod fields found for {collection}"

    fields: dict[str, bool] = {}
    for idx, match in enumerate(field_starts):
        name = match.group(1)
        start = match.start()
        end = field_starts[idx + 1].start() if idx + 1 < len(field_starts) else len(schema_body)
        chain = schema_body[start:end]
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
        self.assertNotIn(".superRefine", CONTENT_CONFIG.read_text(encoding="utf-8"))
        for name in ("articles", "projects"):
            with self.subTest(collection=name):
                collection = cms_collection(name)
                self.assertEqual(collection["folder"], f"src/content/{name}")
                self.assertEqual(collection["extension"], "md")
                cms_fields = {f["name"]: f.get("required", True) is not False for f in collection["fields"]}
                self.assertIn("body", cms_fields, "Markdown body field must be present")
                body_required = cms_fields.pop("body")
                if name == "articles":
                    self.assertTrue(body_required, "Article markdown body must stay required")
                else:
                    self.assertFalse(body_required, "Project markdown body must be optional")
                    fields_by_name = {f["name"]: f for f in collection["fields"]}
                    for list_key in ("pros", "cons"):
                        list_field = fields_by_name[list_key]
                        self.assertEqual(list_field["widget"], "list")
                        self.assertEqual(list_field["field"]["widget"], "string")
                self.assertEqual(cms_fields, zod_fields(name))

    def test_preview_renderer_matches_astro_build_for_articles_and_projects(self) -> None:
        """Verify /admin/ preview HTML matches Astro's built pages for articles and both project archetypes."""
        live_samples = [
            (ROOT, self.dist_dir, "articles", a["slug"]) for a in load_published_articles()
        ] + [
            (ROOT, self.dist_dir, "projects", p["slug"]) for p in load_published_projects()
        ]
        fixture_site, fixture_dist = get_shared_fixture_astro_site()
        fixture_samples = [
            (fixture_site, fixture_dist, "articles", FIXTURE_ARTICLE_NEWEST_SLUG),
            (fixture_site, fixture_dist, "projects", "fixture-proj-1"),
            (fixture_site, fixture_dist, "projects", FIXTURE_TOOL_RELEASED_SLUG),
            (fixture_site, fixture_dist, "projects", FIXTURE_TOOL_NORELEASE_SLUG),
        ]
        samples = live_samples + fixture_samples
        entries = []
        for site_root, dist_root, collection, slug in samples:
            md_text = (site_root / "src" / "content" / collection / f"{slug}.md").read_text(encoding="utf-8")
            m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", md_text, re.S)
            assert m, f"Missing frontmatter in {collection}/{slug}.md"
            data = yaml.safe_load(m.group(1))
            if hasattr(data.get("date"), "isoformat"):
                data["date"] = data["date"].isoformat()[:10]
            data["body"] = m.group(2)
            snapshot_path = site_root / "src" / "data" / "github-projects.snapshot.json"
            snapshot = json.loads(snapshot_path.read_text(encoding="utf-8")) if snapshot_path.is_file() else None
            key = f"{'live' if site_root == ROOT else 'fixture'}:{collection}/{slug}"
            entries.append(
                {
                    "key": key,
                    "collection": collection,
                    "slug": slug,
                    "dist_root": str(dist_root),
                    "data": data,
                    "snapshot": snapshot,
                }
            )

        node_script = (
            "import { buildArticleHtml, buildProjectHtml } from './src/admin/preview-template.mjs';"
            "const entries = JSON.parse(process.argv[1]);"
            "const out = {};"
            "for (const e of entries) {"
            "  out[e.key] = e.collection === 'articles' ? buildArticleHtml(e.data) : buildProjectHtml(e.data, e.snapshot);"
            "}"
            "const firstArticle = entries.find((e) => e.collection === 'articles');"
            "out['draft_banner'] = buildArticleHtml({ ...firstArticle.data, draft: true });"
            "out['unsynced_tool'] = buildProjectHtml({"
            "  title: '待同步工具',"
            "  foldedTitle: '待同步',"
            "  summary: '尚未同步快照的工具预览占位检查。',"
            "  githubRepo: 'huiyeo/unsynced-preview-tool',"
            "  pros: ['优点一'],"
            "  cons: ['缺点一'],"
            "  body: '',"
            "}, null);"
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

        def extract_prose(html: str) -> str | None:
            m = re.search(r'<div class="prose" id="prose-body">(.*?)</div>\s*</article>', html, re.S)
            return norm(m.group(1)) if m else None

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

        def extract_article_hero_parts(html: str) -> tuple[str, str, str]:
            meta = re.search(r'<div class="article-meta(?:\s+[^"]*)?">(.*?)</div>', html, re.S)
            title = re.search(r'<h1 class="article-title(?:\s+[^"]*)?">(.*?)</h1>', html, re.S)
            subtitle = re.search(r'<p class="article-subtitle(?:\s+[^"]*)?">(.*?)</p>', html, re.S)
            assert meta and title and subtitle, "Missing .article-hero elements"
            return (norm(meta.group(1)), norm(title.group(1)), norm(subtitle.group(1)))

        def extract_section(html: str, pattern: str) -> str | None:
            m = re.search(pattern, html, re.S)
            return norm(m.group(0)) if m else None

        for entry in entries:
            key = entry["key"]
            collection = entry["collection"]
            slug = entry["slug"]
            dist_root = Path(entry["dist_root"])
            with self.subTest(entry=key):
                built = (dist_root / collection / slug / "index.html").read_text(encoding="utf-8")
                preview = rendered[key]
                self.assertEqual(extract_nav(preview), extract_nav(built))
                self.assertNotIn("preview-draft-banner", preview)

                if collection == "articles":
                    self.assertEqual(extract_article_hero_parts(preview), extract_article_hero_parts(built))
                    self.assertEqual(extract_prose(preview), extract_prose(built))
                    self.assertEqual(extract_toc(preview), extract_toc(built))
                    self.assertEqual(extract_sidenotes(preview), extract_sidenotes(built))
                else:
                    self.assertNotIn('id="top-progress-fill"', preview)
                    self.assertNotIn('id="toc-spine"', preview)
                    self.assertEqual(
                        extract_section(preview, r'<section class="project-hero">.*?</section>'),
                        extract_section(built, r'<section class="project-hero">.*?</section>'),
                    )
                    self.assertEqual(
                        extract_section(preview, r'<section class="project-verdict[^"]*"[^>]*>.*?</section>'),
                        extract_section(built, r'<section class="project-verdict[^"]*"[^>]*>.*?</section>'),
                    )
                    self.assertEqual(extract_prose(preview), extract_prose(built))

        self.assertIn("preview-draft-banner", rendered["draft_banner"])
        self.assertIn("草稿 · 不会发布", rendered["draft_banner"])

        unsynced = rendered["unsynced_tool"]
        self.assertIn("发布并同步后自动加载最新 Release 下载", unsynced)
        self.assertIn('href="https://github.com/huiyeo/unsynced-preview-tool"', unsynced)
        self.assertIn('class="verdict-card verdict-pros"', unsynced)
        self.assertIn('class="verdict-card verdict-cons"', unsynced)
        self.assertNotIn('id="prose-body"', unsynced)
        self.assertNotIn('class="project-body"', unsynced)


class TestDraftsAndOrderingSeam(CompactTestCase):
    """Uses the shared isolated fixture site to exercise draft filtering, ordering, and rich media."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.site_dir, cls.dist_dir = get_shared_fixture_astro_site()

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
        total_published = len(load_published_articles()) + FIXTURE_PUBLISHED_ARTICLE_COUNT
        home = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        culm_slugs = list(dict.fromkeys(re.findall(r'href="/articles/([\w-]+)/"', home)))
        self.assertEqual(culm_slugs[:2], [FIXTURE_ARTICLE_PINNED_SLUG, FIXTURE_ARTICLE_NEWEST_SLUG])
        self.assertEqual(len(culm_slugs), min(total_published, HOME_CULM_LIMIT))
        if total_published > HOME_CULM_LIMIT:
            remaining = total_published - HOME_CULM_LIMIT
            self.assertIn(f"尚余 {remaining} 篇随笔", home)

        archive = (self.dist_dir / "articles" / "index.html").read_text(encoding="utf-8")
        archive_slugs = list(dict.fromkeys(re.findall(r'href="/articles/([\w-]+)/"', archive)))
        self.assertEqual(len(archive_slugs), total_published)
        self.assertIn(FIXTURE_ARTICLE_PINNED_SLUG, archive_slugs)
        self.assertIn(FIXTURE_ARTICLE_NEWEST_SLUG, archive_slugs)

        rss = (self.dist_dir / "rss.xml").read_text(encoding="utf-8")
        rss_slugs = re.findall(r"<link>https://524070\.xyz/articles/([\w-]+)/</link>", rss)
        self.assertEqual(rss_slugs[:2], [FIXTURE_ARTICLE_PINNED_SLUG, FIXTURE_ARTICLE_NEWEST_SLUG])
        self.assertEqual(len(rss_slugs), total_published)
        self.assertLess(
            rss_slugs.index(FIXTURE_ARTICLE_NEWEST_SLUG),
            rss_slugs.index(FIXTURE_ARTICLE_OLDER_SLUG),
        )

    def test_rich_media_rehype_plugin_matches_between_astro_build_and_preview(self) -> None:
        built = (self.dist_dir / "articles" / FIXTURE_ARTICLE_NEWEST_SLUG / "index.html").read_text(encoding="utf-8")
        built_prose = re.search(r'<div class="prose" id="prose-body">(.*?)</div>\s*</article>', built, re.S)
        assert built_prose, "Missing #prose-body in fixture-newest"
        built_html = re.sub(r"\s+<", "<", re.sub(r">\s+", ">", re.sub(r"\s+", " ", built_prose.group(1)))).strip()

        self.assertIn('loading="lazy"', built_html)
        self.assertIn('decoding="async"', built_html)
        self.assertIn('<div class="table-wrap"><table>', built_html)

        md_text = (self.site_dir / "src" / "content" / "articles" / f"{FIXTURE_ARTICLE_NEWEST_SLUG}.md").read_text(
            encoding="utf-8"
        )
        body = re.match(r"^---\r?\n.*?\r?\n---\r?\n?(.*)$", md_text, re.S).group(1)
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
        newest_html = (self.dist_dir / "articles" / FIXTURE_ARTICLE_NEWEST_SLUG / "index.html").read_text(
            encoding="utf-8"
        )
        pinned_html = (self.dist_dir / "articles" / FIXTURE_ARTICLE_PINNED_SLUG / "index.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("阅读约 1 分钟", newest_html)
        self.assertIn("阅读约 1 分钟", pinned_html)

        rss = (self.dist_dir / "rss.xml").read_text(encoding="utf-8")
        self.assertIn("https://524070.xyz/og-cover.png", rss)

        home = (self.dist_dir / "index.html").read_text(encoding="utf-8")
        slat_blocks = re.findall(r'<article[^>]*class="[^"]*\bbamboo-slat\b[^"]*"[^>]*>.*?</article>', home, re.S)
        self.assertEqual(len(slat_blocks), HOME_SLATS_LIMIT)
        self.assertNotIn("筹备中 · 下一件小工具", home)

        total_projects = len(load_published_projects()) + FIXTURE_PUBLISHED_PROJECT_COUNT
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
                        const toolHtml = bp.render('projects', {
                            title: '预览工具测试',
                            foldedTitle: '预览工具',
                            summary: '用于在 /admin/ 预览验证工具页布局与优缺点卡片。',
                            githubRepo: 'huiyeo/preview-tool',
                            pros: ['轻量化单文件运行', '零外部依赖'],
                            cons: ['仅支持桌面系统'],
                            body: '',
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

                        doc.open();
                        doc.write(`<!doctype html><html><head><style>${bp.css}</style></head><body><div class="bamboo-preview">${toolHtml}</div></body></html>`);
                        doc.close();
                        const hasProjectHero = Boolean(doc.querySelector('.project-hero'));
                        const hasProjectVerdict = Boolean(doc.querySelector('.verdict-pros') && doc.querySelector('.verdict-cons'));
                        const hasProjectBody = Boolean(doc.querySelector('.project-body'));
                        const toolNarrowOverflow = doc.documentElement.scrollWidth > 390;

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
                            hasProjectHero,
                            hasProjectVerdict,
                            hasProjectBody,
                            toolNarrowOverflow,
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
                self.assertTrue(preview_info["hasProjectHero"])
                self.assertTrue(preview_info["hasProjectVerdict"])
                self.assertFalse(preview_info["hasProjectBody"])
                self.assertFalse(preview_info["toolNarrowOverflow"], "Narrow tool preview must not overflow")
                self.assertTrue(preview_info["hasReactHooks"], "Sveltia CMS React must expose useState and useEffect")
                self.assertFalse(preview_info["hasRelativeAsset"], "CSS font URLs must be absolutized for blob stylesheets")
                self.assertEqual(errors, [], f"Unexpected /admin/ runtime errors: {errors}")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
