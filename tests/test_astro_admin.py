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
    HAS_PLAYWRIGHT,
    HOME_CULM_LIMIT,
    ROOT,
    get_shared_astro_dist,
    load_published_articles,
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


class TestAdminCmsSeam(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist_dir = get_shared_astro_dist()

    def test_admin_page_is_emitted_noindexed_pinned_and_out_of_sitemap(self) -> None:
        html = (self.dist_dir / "admin" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta name="robots" content="noindex, nofollow" />', html)
        versions = set(SVELTIA_SRC_RE.findall(html))
        self.assertEqual(len(versions), 1, f"CMS script must be pinned to one exact version, got {versions}")
        hashes = re.findall(r"sha384-[A-Za-z0-9+/=]+", html)
        self.assertEqual(len(hashes), 2, "Primary and fallback CMS scripts must both carry SRI")
        self.assertEqual(len(set(hashes)), 1, "Primary and fallback CMS scripts must share one SRI hash")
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


class TestDraftsAndOrderingSeam(unittest.TestCase):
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
            "summary: 最新\nreadingTime: ''\norder: null\ndraft: false\n---\n\n最新正文。\n",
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


@unittest.skipUnless(
    HAS_PLAYWRIGHT and CHROME_BIN,
    "Browser E2E seam requires Playwright and Chrome/Chromium",
)
class TestAdminCmsBrowserSeam(unittest.TestCase):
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

                page.goto(f"{self.base_url}/admin/", wait_until="domcontentloaded")
                page.wait_for_function(
                    "() => /Sign In Using Access Token|There are errors in the CMS configuration/.test(document.body.innerText)",
                    timeout=20000,
                )
                body_text = page.inner_text("body")
                self.assertNotIn("There are errors in the CMS configuration", body_text)
                self.assertIn("Sign In Using Access Token", body_text)
                self.assertEqual(errors, [], f"Unexpected /admin/ runtime errors: {errors}")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
