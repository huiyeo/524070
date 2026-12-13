// /admin/ 预览页面骨架：用字符串复刻 ReadingLayout / ProjectSpecs / BambooToc / BambooSidenotes 的标记。
// 纯函数，可在 Node 中与构建产物做结构一致性测试（tests/test_astro_admin.py）。
// 修改上述 Astro 组件的标记时，须同步修改此文件，否则一致性测试会失败。
import { renderMarkdown } from './render-markdown.mjs';
import { resolveReadingTime } from '../data/reading-time.mjs';
import {
  SITE_COPYRIGHT,
  SITE_DOMAIN,
  TOC_LEAF_SVG,
  renderBambooEmblemSvg,
  renderCornerBranchSvg,
} from '../data/bamboo-shared.mjs';

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function text(value) {
  return typeof value === 'string' ? value.trim() : value == null ? '' : String(value).trim();
}

/** CMS 的 datetime 字段可能给出 Date 或字符串，统一成 YYYY-MM-DD。 */
export function normalizeDate(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
  return text(value).slice(0, 10);
}

const CORNER_BRANCH = renderCornerBranchSvg();
const EMBLEM = renderBambooEmblemSvg(26, 30);

export function renderToc(headings) {
  const items = headings.filter((h) => h.depth === 2 || h.depth === 3);
  if (items.length === 0) return '';
  const lis = items
    .map((h, idx) => {
      const cls = ['toc-item', idx === 0 ? 'active' : '', h.depth === 3 ? 'toc-sub' : ''].filter(Boolean).join(' ');
      return `<li class="${cls}" data-toc="${escapeHtml(h.slug)}">${TOC_LEAF_SVG}<a href="#${escapeHtml(h.slug)}">${escapeHtml(h.text)}</a></li>`;
    })
    .join('');
  return `<div class="toc-box"><div class="toc-label font-mono">Bamboo Spine · 竹节目录</div><div class="toc-spine-wrap" id="toc-spine"><div class="toc-track" aria-hidden="true"></div><div class="toc-fill" id="toc-fill" aria-hidden="true"></div><ul class="toc-list">${lis}</ul></div></div>`;
}

export function renderMobileToc(headings) {
  const items = headings.filter((h) => h.depth === 2 || h.depth === 3);
  if (items.length === 0) return '';
  const lis = items
    .map((h) => {
      const cls = ['mobile-toc-item', h.depth === 3 ? 'mobile-toc-sub' : ''].filter(Boolean).join(' ');
      return `<li class="${cls}"><a href="#${escapeHtml(h.slug)}">${escapeHtml(h.text)}</a></li>`;
    })
    .join('');
  return `<details class="mobile-toc"><summary class="mobile-toc-summary font-mono"><span class="mobile-toc-label">竹节目录</span><span class="mobile-toc-meta"><span>${items.length} 节</span><span class="mobile-toc-chevron" aria-hidden="true">▾</span></span></summary><ol class="mobile-toc-list">${lis}</ol></details>`;
}

export function renderSidenotes(sidenotes) {
  if (sidenotes.length === 0) return '';
  const cards = sidenotes
    .map(
      (sn) =>
        `<div class="sn-card" data-sn-rail="${sn.num}"><span class="sn-card-num font-mono">[${sn.num}]</span><span class="sn-card-body">${sn.html}</span></div>`
    )
    .join('');
  return `<div class="sidenotes-box" aria-label="竹叶边注"><div class="toc-label font-mono sidenotes-title">Sidenotes · 竹叶边注</div>${cards}</div>`;
}

export function renderProjectSpecs({ year, role, stack, status, linkUrl, linkLabel }) {
  const isExternal = Boolean(linkUrl && /^https?:\/\//.test(linkUrl));
  const link = linkUrl
    ? `<a href="${escapeHtml(linkUrl)}" class="spec-link"${isExternal ? ' target="_blank" rel="noopener noreferrer"' : ''}>${escapeHtml(linkLabel || linkUrl)}</a>`
    : '';
  const item = (label, value) =>
    `<div class="spec-item"><dt class="spec-label">${label}</dt><dd class="spec-val">${value}</dd></div>`;
  return `<dl class="project-specs font-mono">${item('时间', escapeHtml(year))}${item('定位', escapeHtml(role))}${item('技术栈', escapeHtml(stack))}${item('状态', `<span>${escapeHtml(status)}</span>${link}`)}</dl>`;
}

function renderPage({ draft, navExtra = '', meta, title, subtitle, heroExtra = '', body, railLabel }) {
  const { html, headings, sidenotes } = renderMarkdown(body);
  const rail = railLabel ?? (sidenotes.length > 0 ? '竹节目录与边注' : '竹节目录');
  const banner = draft
    ? `<div class="preview-draft-banner font-mono" role="status">草稿 · 不会发布到网站、首页与 RSS</div>`
    : '';
  return `<div class="top-progress" aria-hidden="true"><div class="top-progress-fill" id="top-progress-fill"></div></div><header class="site-header"><div class="container reading-container"><div class="nav-bar"><a href="/" class="back-grove font-mono"><span class="back-arrow" aria-hidden="true">←</span><span>回到竹林 · ${SITE_DOMAIN}</span></a>${navExtra}</div></div></header><main class="container reading-container">${banner}<section class="article-hero">${CORNER_BRANCH}<div class="article-meta font-mono">${meta}</div><h1 class="article-title font-serif">${escapeHtml(title || '（未命名）')}</h1><p class="article-subtitle">${escapeHtml(subtitle)}</p>${heroExtra}</section>${renderMobileToc(headings)}<div class="reading-grid"><article class="prose-sheet"><div class="prose" id="prose-body">${html}</div></article><aside class="side-rail" aria-label="${rail}">${renderToc(headings)}${renderSidenotes(sidenotes)}</aside></div><footer class="grove-footer"><div class="footer-brand">${EMBLEM}<span class="font-mono">${SITE_COPYRIGHT}</span></div><a href="/" class="back-grove font-mono">回到竹林 ↑</a></footer></main>`;
}

/** 对应 src/pages/articles/[slug].astro */
export function buildArticleHtml(data) {
  const date = normalizeDate(data.date);
  const category = text(data.category);
  const categoryHref = `/articles/?cat=${encodeURIComponent(category)}`;
  const readingTime = resolveReadingTime(data.readingTime, data.body);
  const meta =
    `<a href="${escapeHtml(categoryHref)}" class="meta-pill">${escapeHtml(category)}</a><time datetime="${escapeHtml(date)}">${escapeHtml(date.replaceAll('-', '.'))}</time>` +
    (readingTime ? `<span>·</span><span>阅读${escapeHtml(readingTime)}</span>` : '');
  return renderPage({
    draft: Boolean(data.draft),
    navExtra: `<a href="/articles/" class="nav-archive-link font-mono"><span>全部随笔</span><span class="nav-archive-arrow" aria-hidden="true">→</span></a>`,
    meta,
    title: text(data.title),
    subtitle: text(data.summary),
    body: data.body,
    railLabel: '文章目录与边注',
  });
}

/** 对应 src/pages/projects/[slug].astro */
export function buildProjectHtml(data) {
  const year = text(data.year);
  const role = text(data.role);
  return renderPage({
    draft: Boolean(data.draft),
    navExtra: `<a href="/projects/" class="nav-archive-link font-mono"><span>全部作品</span><span class="nav-archive-arrow" aria-hidden="true">→</span></a>`,
    meta: `<span class="meta-pill">PROJECT · 作品详述</span><span>${escapeHtml(year)}</span><span>·</span><span>${escapeHtml(role)}</span>`,
    title: text(data.title),
    subtitle: text(data.subtitle),
    heroExtra: renderProjectSpecs({
      year,
      role,
      stack: text(data.stack),
      status: text(data.status),
      linkUrl: text(data.linkUrl) || undefined,
      linkLabel: text(data.linkLabel) || undefined,
    }),
    body: data.body,
  });
}
