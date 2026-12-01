#!/usr/bin/env python3
"""Zero-dependency bilingual static site generator for 524070.xyz."""

from __future__ import annotations

import html
import json
import re
import shutil
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
SRC_ASSETS = ROOT / "src" / "assets"
DIST_DIR = ROOT / "dist"


def render_inline(text: str) -> str:
    escaped = html.escape(text, quote=False)
    parts = re.split(r"(`[^`]+`)", escaped)
    rendered: list[str] = []
    for part in parts:
        if len(part) >= 2 and part.startswith("`") and part.endswith("`"):
            rendered.append(f"<code>{part[1:-1]}</code>")
        else:
            rendered.append(re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", part))
    return "".join(rendered)


def render_markdown(md: str) -> str:
    lines = md.strip().splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    para: list[str] = []

    def flush_para() -> None:
        if para:
            out.append(f"<p>{render_inline(' '.join(para))}</p>")
            para.clear()

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        line = raw.strip()
        if not line:
            flush_para()
            close_lists()
            continue

        if line.startswith("## "):
            flush_para()
            close_lists()
            out.append(f"<h2>{render_inline(line[3:].strip())}</h2>")
            continue

        if line.startswith("- "):
            flush_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{render_inline(line[2:].strip())}</li>")
            continue

        ol_match = re.match(r"^\d+\.\s+(.*)$", line)
        if ol_match:
            flush_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{render_inline(ol_match.group(1).strip())}</li>")
            continue

        close_lists()
        para.append(line)

    flush_para()
    close_lists()
    return "\n".join(out)


def generate_og_png(dest: Path) -> None:
    """Generate a crisp 1200x630 ink-paper-cinnabar Go board PNG using stdlib only."""
    w, h = 1200, 630
    ink = (14, 13, 12)
    paper = (236, 229, 213)
    paper_dim = (82, 78, 70)
    cinnabar = (200, 75, 49)

    buf = bytearray(w * h * 3)

    # Fill background
    for i in range(0, len(buf), 3):
        buf[i : i + 3] = bytes(ink)

    def put(x: int, y: int, col: tuple[int, int, int]) -> None:
        if 0 <= x < w and 0 <= y < h:
            idx = (y * w + x) * 3
            buf[idx] = col[0]
            buf[idx + 1] = col[1]
            buf[idx + 2] = col[2]

    def fill_rect(x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]) -> None:
        for y in range(max(0, y0), min(h, y1)):
            row = y * w * 3
            for x in range(max(0, x0), min(w, x1)):
                idx = row + x * 3
                buf[idx] = col[0]
                buf[idx + 1] = col[1]
                buf[idx + 2] = col[2]

    def fill_circle(cx: int, cy: int, r: int, col: tuple[int, int, int]) -> None:
        r2 = r * r
        for y in range(cy - r, cy + r + 1):
            dy2 = (y - cy) ** 2
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + dy2 <= r2:
                    put(x, y, col)

    # Outer subtle border frame
    fill_rect(44, 44, w - 44, 46, paper_dim)
    fill_rect(44, h - 46, w - 44, h - 44, paper_dim)
    fill_rect(44, 44, 46, h - 44, paper_dim)
    fill_rect(w - 46, 44, w - 44, h - 44, paper_dim)

    # 9x9 Go grid centered
    step = 48
    cx0, cy0 = w // 2, h // 2
    half = 4 * step
    for i in range(-4, 5):
        pos = i * step
        thick = 2 if abs(i) == 4 else 1
        fill_rect(cx0 - half, cy0 + pos - thick // 2, cx0 + half + 1, cy0 + pos + thick // 2 + 1, paper_dim)
        fill_rect(cx0 + pos - thick // 2, cy0 - half, cx0 + pos + thick // 2 + 1, cy0 + half + 1, paper_dim)

    # Star points
    for gx, gy in [(0, 0), (-2, -2), (2, -2), (-2, 2), (2, 2)]:
        fill_circle(cx0 + gx * step, cy0 + gy * step, 4, paper)

    # 6 stones matching site.json
    stones = [
        (0, 0, False),
        (-2, -2, True),
        (2, -2, False),
        (-2, 2, True),
        (2, 2, False),
        (0, 3, True),
    ]
    for gx, gy, is_white in stones:
        sx, sy = cx0 + gx * step, cy0 + gy * step
        if gx == 0 and gy == 0:
            # Cinnabar halo around Tianyuan
            fill_circle(sx, sy, 23, cinnabar)
            fill_circle(sx, sy, 20, ink)
        if is_white:
            fill_circle(sx, sy, 18, paper)
        else:
            fill_circle(sx, sy, 18, paper_dim)
            fill_circle(sx, sy, 16, ink)
            fill_circle(sx - 5, sy - 5, 4, paper)

    # Cinnabar seal stamp top-left inside frame
    fill_rect(82, 82, 134, 134, cinnabar)
    fill_rect(87, 87, 129, 129, ink)
    fill_rect(94, 94, 122, 122, cinnabar)

    # Encode PNG
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride : (y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    dest.write_bytes(png)


def article_url(locale: str, slug: str) -> str:
    return f"/articles/{slug}/" if locale == "zh" else f"/en/articles/{slug}/"


def build_head(
    *,
    title: str,
    description: str,
    canonical: str,
    zh_url: str,
    en_url: str,
    lang: str,
    og_type: str,
    json_ld: dict,
    base_url: str,
) -> str:
    ld_str = json.dumps(json_ld, ensure_ascii=False)
    og_image = f"{base_url}/og-cover.png"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}">
  <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" hreflang="zh-CN" href="{zh_url}">
  <link rel="alternate" hreflang="en" href="{en_url}">
  <link rel="alternate" hreflang="x-default" href="{zh_url}">
  <link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">
  <meta property="og:type" content="{og_type}">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(description)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:site_name" content="524070.xyz">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(description)}">
  <meta name="twitter:image" content="{og_image}">
  <script type="application/ld+json">{ld_str}</script>
  <link rel="stylesheet" href="/assets/style.css">
</head>"""


def build_home(site_data: dict, articles_by_locale: dict[str, list[dict]], locale: str) -> str:
    site = site_data["site"]
    loc = site["locales"][locale]
    base_url = site["baseUrl"]
    canonical = f"{base_url}{loc['path']}"
    zh_url = f"{base_url}/"
    en_url = f"{base_url}/en/"

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": f"{base_url}/#person",
                "name": site["author"][locale],
                "url": canonical,
                "knowsAbout": ["Vibe Coding", "Systems Architecture", "Self-Hosting"],
            },
            {
                "@type": "WebSite",
                "@id": f"{base_url}/#website",
                "name": site["domain"],
                "url": f"{base_url}/",
                "inLanguage": loc["lang"],
                "author": {"@id": f"{base_url}/#person"},
            },
            {
                "@type": "ProfilePage",
                "name": loc["title"],
                "description": loc["description"],
                "url": canonical,
                "inLanguage": loc["lang"],
                "isPartOf": {"@id": f"{base_url}/#website"},
                "mainEntity": {"@id": f"{base_url}/#person"},
            },
        ],
    }

    localized_stones = []
    nav_buttons = []
    fallback_sections = []

    for s in site_data["stones"]:
        links = []
        for ln in s.get("links", []):
            if "articleSlug" in ln:
                links.append(
                    {
                        "label": ln["label"][locale],
                        "href": article_url(locale, ln["articleSlug"]),
                        "articleSlug": ln["articleSlug"],
                        "external": False,
                    }
                )
            else:
                links.append(
                    {
                        "label": ln["label"][locale],
                        "href": ln["href"],
                        "external": bool(ln.get("external", True)),
                    }
                )

        item = {
            "id": s["id"],
            "color": s["color"],
            "grid": s["grid"],
            "seal": s["seal"][locale],
            "title": s["title"][locale],
            "coordLabel": s["coordLabel"][locale],
            "status": s["status"][locale] if "status" in s else "",
            "body": s["body"][locale],
            "tags": s.get("tags", {}).get(locale, []),
            "isArticles": bool(s.get("isArticles", False)),
            "links": links,
        }
        localized_stones.append(item)
        nav_buttons.append(
            f'<button type="button" data-stone="{s["id"]}">{html.escape(item["seal"])} · {html.escape(item["title"])}</button>'
        )

        # Fallback semantic HTML section
        sec_links = []
        if item["isArticles"]:
            for art in articles_by_locale[locale]:
                sec_links.append(
                    f'<li><a href="{art["url"]}">{html.escape(art["title"])}</a> <span>({art["date"]})</span></li>'
                )
        for ln in links:
            ext = ' target="_blank" rel="noopener noreferrer"' if ln["external"] else ""
            sec_links.append(f'<li><a href="{ln["href"]}"{ext}>{html.escape(ln["label"])}</a></li>')
        ul_html = f"<ul>{''.join(sec_links)}</ul>" if sec_links else ""
        fallback_sections.append(
            f"""<section data-stone="{s["id"]}">
        <h2><span class="stone-seal">{html.escape(item["seal"])}</span> {html.escape(item["title"])}</h2>
        <p>{html.escape(item["body"])}</p>
        {ul_html}
      </section>"""
        )

    sound_off = loc.get("soundOff", "声 · 静" if locale == "zh" else "Sound · Off")
    sound_on = loc.get("soundOn", "声 · 开" if locale == "zh" else "Sound · On")

    payload = {
        "locale": locale,
        "ui": {
            "homePath": loc["path"],
            "dragHint": loc["dragHint"],
            "backHint": loc["backHint"],
            "backButton": loc["backButton"],
            "soundOff": sound_off,
            "soundOn": sound_on,
        },
        "stones": localized_stones,
        "articles": articles_by_locale[locale],
    }
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    head = build_head(
        title=loc["title"],
        description=loc["description"],
        canonical=canonical,
        zh_url=zh_url,
        en_url=en_url,
        lang=loc["lang"],
        og_type="website",
        json_ld=json_ld,
        base_url=base_url,
    )

    return f"""{head}
<body>
  <script>
    document.documentElement.classList.add("board-live");
    window.addEventListener("error", function () {{
      if (!window.__boardReady) document.documentElement.classList.remove("board-live");
    }});
  </script>
  <div class="board">
    <header class="top-bar">
      <button id="brand-reset" class="brand" type="button" aria-label="{html.escape(loc['title'])}">
        <span class="brand-seal" aria-hidden="true">{html.escape(site['seal'])}</span>
        <span>{html.escape(site['code'])}</span>
      </button>
      <div class="top-actions">
        <button id="sound-toggle" class="pill-link" type="button" aria-pressed="false">{html.escape(sound_off)}</button>
        <button id="plain-toggle" class="pill-link" type="button" aria-pressed="false">{html.escape(loc['plainHint'])}</button>
        <a class="pill-link" href="{loc['altPath']}" hreflang="{ 'en' if locale == 'zh' else 'zh-CN' }">{html.escape(loc['altLabel'])}</a>
      </div>
    </header>

    <canvas id="c" aria-hidden="true"></canvas>
    <canvas id="hud" aria-hidden="true"></canvas>

    <nav id="stones-nav" class="stones-nav" aria-label="{html.escape(loc['navLabel'])}">
      {''.join(nav_buttons)}
    </nav>

    <aside id="panel" class="panel" role="region" aria-live="polite" tabindex="-1">
      <div class="panel-view">
        <div class="panel-head">
          <span id="panel-seal" class="stone-seal"></span>
          <span id="panel-coord" class="stone-coord"></span>
          <span id="panel-status" class="stone-status" hidden></span>
        </div>
        <h2 id="panel-title" class="panel-title"></h2>
        <p id="panel-body" class="panel-body"></p>
        <div id="panel-tags" class="tags" hidden></div>
        <ul id="panel-list" class="panel-list" hidden></ul>
        <div class="panel-actions">
          <button id="panel-back" class="back-btn" type="button">← {html.escape(loc['backButton'])}</button>
        </div>
      </div>

      <article id="article-reader" class="article-reader" tabindex="-1">
        <div class="article-meta">
          <button id="article-back" class="back-btn" type="button">← {html.escape(loc['backButton'])}</button>
          <time id="article-date" class="article-date"></time>
        </div>
        <h1 id="article-title"></h1>
        <div id="article-body" class="article-prose"></div>
      </article>
      <p id="sr-status" class="sr-only" aria-live="polite"></p>
    </aside>

    <div id="hint-bar" class="hint-bar">{html.escape(loc['dragHint'])}</div>

    <main class="sections">
      <h1 class="sr-only">{html.escape(loc['title'])}</h1>
      <p class="stone-coord">{html.escape(loc['tagline'])}</p>
      {''.join(fallback_sections)}
    </main>
  </div>

  <script id="board-data" type="application/json">{payload_json}</script>
  <script type="module" src="/assets/board.js" onerror="document.documentElement.classList.remove('board-live')"></script>
</body>
</html>
"""


def build_article_page(site_data: dict, art: dict, locale: str) -> str:
    site = site_data["site"]
    loc = site["locales"][locale]
    base_url = site["baseUrl"]
    zh_url = f"{base_url}{article_url('zh', art['slug'])}"
    en_url = f"{base_url}{article_url('en', art['slug'])}"
    canonical = zh_url if locale == "zh" else en_url
    alt_path = article_url("en" if locale == "zh" else "zh", art["slug"])

    json_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": art["title"],
        "description": art["summary"],
        "datePublished": art["date"],
        "inLanguage": loc["lang"],
        "url": canonical,
        "author": {"@type": "Person", "name": site["author"][locale]},
        "publisher": {"@type": "Organization", "name": site["domain"]},
    }

    head = build_head(
        title=f"{art['title']} · {site['code']}",
        description=art["summary"],
        canonical=canonical,
        zh_url=zh_url,
        en_url=en_url,
        lang=loc["lang"],
        og_type="article",
        json_ld=json_ld,
        base_url=base_url,
    )

    return f"""{head}
<body>
  <main class="standalone-article">
    <nav class="standalone-nav">
      <a class="back-btn" href="{loc['path']}">← {html.escape(loc['backButton'])}</a>
      <a class="pill-link" href="{alt_path}" hreflang="{ 'en' if locale == 'zh' else 'zh-CN' }">{html.escape(loc['altLabel'])}</a>
    </nav>
    <article>
      <p class="article-date">{html.escape(art['date'])}</p>
      <h1>{html.escape(art['title'])}</h1>
      <div class="article-prose">
        {art['html']}
      </div>
    </article>
  </main>
</body>
</html>
"""


def build_site(
    content_dir: Path = CONTENT_DIR,
    assets_dir: Path = SRC_ASSETS,
    dist_dir: Path = DIST_DIR,
) -> list[str]:
    site_data = json.loads((content_dir / "site.json").read_text(encoding="utf-8"))
    known_slugs = {art["slug"] for art in site_data["articles"]}
    for stone in site_data["stones"]:
        for ln in stone.get("links", []):
            slug = ln.get("articleSlug")
            if slug and slug not in known_slugs:
                raise ValueError(f"Stone '{stone['id']}' references unknown articleSlug '{slug}'")

    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    (dist_dir / "assets").mkdir(parents=True)

    # Copy static assets
    for asset in ["style.css", "board.js", "favicon.svg"]:
        shutil.copy2(assets_dir / asset, dist_dir / "assets" / asset)

    # Generate OG cover PNG
    generate_og_png(dist_dir / "og-cover.png")

    # Load & render articles for both locales
    articles_by_locale: dict[str, list[dict]] = {"zh": [], "en": []}
    for art_meta in site_data["articles"]:
        slug = art_meta["slug"]
        for locale in ("zh", "en"):
            md_path = content_dir / "articles" / f"{slug}.{locale}.md"
            md_text = md_path.read_text(encoding="utf-8")
            articles_by_locale[locale].append(
                {
                    "slug": slug,
                    "date": art_meta["date"],
                    "title": art_meta["title"][locale],
                    "summary": art_meta["summary"][locale],
                    "url": article_url(locale, slug),
                    "html": render_markdown(md_text),
                }
            )

    # Write home pages
    (dist_dir / "index.html").write_text(build_home(site_data, articles_by_locale, "zh"), encoding="utf-8")
    (dist_dir / "en").mkdir(parents=True, exist_ok=True)
    (dist_dir / "en" / "index.html").write_text(build_home(site_data, articles_by_locale, "en"), encoding="utf-8")

    # Write standalone article pages
    sitemap_urls = [
        f"{site_data['site']['baseUrl']}/",
        f"{site_data['site']['baseUrl']}/en/",
    ]
    for locale in ("zh", "en"):
        for art in articles_by_locale[locale]:
            rel = art["url"].lstrip("/")
            out_dir = dist_dir / rel
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "index.html").write_text(build_article_page(site_data, art, locale), encoding="utf-8")
            sitemap_urls.append(f"{site_data['site']['baseUrl']}{art['url']}")

    # robots.txt & sitemap.xml
    base_url = site_data["site"]["baseUrl"]
    (dist_dir / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n",
        encoding="utf-8",
    )
    sitemap_items = "\n".join(f"  <url><loc>{u}</loc></url>" for u in sitemap_urls)
    (dist_dir / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{sitemap_items}\n"
        f"</urlset>\n",
        encoding="utf-8",
    )
    return sitemap_urls


def main() -> None:
    sitemap_urls = build_site()
    print(f"Built {len(sitemap_urls)} routes into {DIST_DIR}")


if __name__ == "__main__":
    main()
