// /admin/ 预览页面骨架：用字符串复刻 ReadingLayout / ProjectSpecs / BambooToc / BambooSidenotes 的标记。
// 纯函数，可在 Node 中与构建产物做结构一致性测试（tests/test_astro_admin.py）。
// 修改上述 Astro 组件的标记时，须同步修改此文件，否则一致性测试会失败。
import { renderMarkdown } from './render-markdown.mjs';

const SITE_AUTHOR = 'huiyeo';
const SITE_DOMAIN = '524070.xyz';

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

const CORNER_BRANCH = `<svg class="corner-branch" viewBox="0 0 240 190" fill="none" aria-hidden="true"><g class="branch-sway"><path d="M236 6 L168 58 M161 63 L98 112" stroke="#3D6B44" stroke-width="3.2" stroke-linecap="round"></path><path d="M161 55 L168 65" stroke="#1B2D1F" stroke-width="1.6" stroke-linecap="round"></path><path d="M164 60 C124 44, 84 48, 54 68 C90 64, 128 63, 164 60 Z" fill="#3D6B44"></path><path d="M164 60 C142 96, 126 132, 118 168 C138 134, 152 96, 164 60 Z" fill="#3D6B44" opacity="0.78"></path><path d="M102 108 C64 96, 30 102, 8 120 C38 116, 70 112, 102 108 Z" fill="#7CA378"></path><path d="M102 108 C88 138, 76 162, 68 184 C84 158, 94 134, 102 108 Z" fill="#7CA378" opacity="0.7"></path></g></svg>`;

const EMBLEM = `<svg width="26" height="30" viewBox="0 0 28 32" fill="none" aria-hidden="true"><path d="M14 30 L14 19.5 M14 16.5 L14 7.5 M14 4.8 L14 2" stroke="#3D6B44" stroke-width="2.4" stroke-linecap="round"></path><path d="M10.8 18 L17.2 18 M11.2 6.2 L16.8 6.2" stroke="#1B2D1F" stroke-width="1.5" stroke-linecap="round"></path><path d="M14 17.8 C18.8 14.2, 23.2 14.2, 26 16.4 C22.2 17.2, 18.2 17.7, 14 17.8 Z" fill="#3D6B44"></path><path d="M14 8.2 C9.2 5.2, 4.8 5.4, 2 7.8 C5.8 8.4, 9.8 8.6, 14 8.2 Z" fill="#7CA378"></path></svg>`;

const TOC_LEAF = `<svg class="toc-leaf" viewBox="0 0 14 14" fill="none" aria-hidden="true"><path d="M1 9 C5 4, 10 3, 13 5 C9 8, 5 9, 1 9 Z" fill="#3D6B44"></path></svg>`;

export function renderToc(headings) {
  const items = headings.filter((h) => h.depth === 2 || h.depth === 3);
  if (items.length === 0) return '';
  const lis = items
    .map((h, idx) => {
      const cls = ['toc-item', idx === 0 ? 'active' : '', h.depth === 3 ? 'toc-sub' : ''].filter(Boolean).join(' ');
      return `<li class="${cls}" data-toc="${escapeHtml(h.slug)}">${TOC_LEAF}<a href="#${escapeHtml(h.slug)}">${escapeHtml(h.text)}</a></li>`;
    })
    .join('');
  return `<div class="toc-box"><div class="toc-label font-mono">Bamboo Spine · 竹节目录</div><div class="toc-spine-wrap" id="toc-spine"><div class="toc-track" aria-hidden="true"></div><div class="toc-fill" id="toc-fill" aria-hidden="true"></div><ul class="toc-list">${lis}</ul></div></div>`;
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
  return `<div class="top-progress" aria-hidden="true"><div class="top-progress-fill" id="top-progress-fill"></div></div><header class="site-header"><div class="container reading-container"><div class="nav-bar"><a href="/" class="back-grove font-mono"><span class="back-arrow" aria-hidden="true">←</span><span>回到竹林 · ${SITE_DOMAIN}</span></a>${navExtra}</div></div></header><main class="container reading-container">${banner}<section class="article-hero">${CORNER_BRANCH}<div class="article-meta font-mono">${meta}</div><h1 class="article-title font-serif">${escapeHtml(title || '（未命名）')}</h1><p class="article-subtitle">${escapeHtml(subtitle)}</p>${heroExtra}</section><div class="reading-grid"><article class="prose-sheet"><div class="prose" id="prose-body">${html}</div></article><aside class="side-rail" aria-label="${rail}">${renderToc(headings)}${renderSidenotes(sidenotes)}</aside></div><footer class="grove-footer"><div class="footer-brand">${EMBLEM}<span class="font-mono">© 2026 ${SITE_AUTHOR} · ${SITE_DOMAIN}</span></div><a href="/" class="back-grove font-mono">回到竹林 ↑</a></footer></main>`;
}

/** 对应 src/pages/articles/[slug].astro */
export function buildArticleHtml(data) {
  const date = normalizeDate(data.date);
  const readingTime = text(data.readingTime);
  const meta =
    `<span class="meta-pill">${escapeHtml(text(data.category))}</span><time datetime="${escapeHtml(date)}">${escapeHtml(date.replaceAll('-', '.'))}</time>` +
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
