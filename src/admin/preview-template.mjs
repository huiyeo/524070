import { renderMarkdown } from './render-markdown.mjs';
import { resolveReadingTime } from '../data/reading-time.mjs';
import {
  SITE_COPYRIGHT,
  SITE_DOMAIN,
  TOC_LEAF_SVG,
  renderBambooEmblemSvg,
  renderCornerBranchSvg,
} from '../data/bamboo-shared.mjs';
import { formatAssetSize, lookupRepoSnapshot, normalizeProject } from '../data/projects-shared.mjs';

/**
 * Escape HTML special characters for safe interpolation into preview markup.
 * @param {unknown} value
 * @returns {string}
 */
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

/**
 * Normalize a CMS datetime value (`Date` or ISO string) into `YYYY-MM-DD`.
 * @param {unknown} value
 * @returns {string}
 */
export function normalizeDate(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
  return text(value).slice(0, 10);
}

const CORNER_BRANCH = renderCornerBranchSvg();
const EMBLEM = renderBambooEmblemSvg(26, 30);

/**
 * Render the desktop Bamboo Spine TOC for article preview.
 * @param {Array<{ depth: number; slug: string; text: string }>} headings
 * @returns {string}
 */
export function renderToc(headings) {
  const items = headings.filter((h) => h.depth === 2 || h.depth === 3);
  if (items.length === 0) return '';
  const lis = items
    .map((h, idx) => {
      const cls = ['toc-item', idx === 0 ? 'active' : '', h.depth === 3 ? 'toc-sub' : ''].filter(Boolean).join(' ');
      return `<li class="${cls}" data-toc="${escapeHtml(h.slug)}">${TOC_LEAF_SVG}<a href="#${escapeHtml(h.slug)}">${escapeHtml(h.text)}</a></li>`;
    })
    .join('');
  return `<div class="toc-box"><div class="toc-label">竹节目录</div><div class="toc-spine-wrap" id="toc-spine"><div class="toc-track" aria-hidden="true"></div><div class="toc-fill" id="toc-fill" aria-hidden="true"></div><ul class="toc-list">${lis}</ul></div></div>`;
}

/**
 * Render the collapsible mobile TOC for article preview.
 * @param {Array<{ depth: number; slug: string; text: string }>} headings
 * @returns {string}
 */
export function renderMobileToc(headings) {
  const items = headings.filter((h) => h.depth === 2 || h.depth === 3);
  if (items.length === 0) return '';
  const lis = items
    .map((h) => {
      const cls = ['mobile-toc-item', h.depth === 3 ? 'mobile-toc-sub' : ''].filter(Boolean).join(' ');
      return `<li class="${cls}"><a href="#${escapeHtml(h.slug)}">${escapeHtml(h.text)}</a></li>`;
    })
    .join('');
  return `<details class="mobile-toc"><summary class="mobile-toc-summary tabular-nums"><span class="mobile-toc-label">竹节目录</span><span class="mobile-toc-meta"><span>${items.length} 节</span><span class="mobile-toc-chevron" aria-hidden="true">▾</span></span></summary><ol class="mobile-toc-list">${lis}</ol></details>`;
}

/**
 * Render desktop margin sidenotes for article preview.
 * @param {Array<{ num: number; html: string }>} sidenotes
 * @returns {string}
 */
export function renderSidenotes(sidenotes) {
  if (sidenotes.length === 0) return '';
  const cards = sidenotes
    .map(
      (sn) =>
        `<div class="sn-card" data-sn-rail="${sn.num}"><span class="sn-card-num tabular-nums">[${sn.num}]</span><span class="sn-card-body">${sn.html}</span></div>`
    )
    .join('');
  return `<div class="sidenotes-box" aria-label="竹叶边注"><div class="toc-label sidenotes-title">竹叶边注</div>${cards}</div>`;
}

/**
 * Render non-empty project spec items matching `src/components/ProjectSpecs.astro`.
 * @param {{ version?: string; year?: string; role?: string; stack?: string; status?: string; license?: string }} specs
 * @returns {string}
 */
export function renderProjectSpecs({ version, year, role, stack, status, license }) {
  const items = [
    ['版本', text(version)],
    ['时间', text(year)],
    ['定位', text(role)],
    ['技术栈', text(stack)],
    ['状态', text(status)],
    ['协议', text(license)],
  ].filter(([, value]) => Boolean(value));

  if (items.length === 0) return '';
  const body = items
    .map(([label, value]) => `<div class="spec-item"><dt class="spec-label">${label}</dt><dd class="spec-val">${escapeHtml(value)}</dd></div>`)
    .join('');
  return `<dl class="project-specs tabular-nums">${body}</dl>`;
}

function renderArticlePage({ draft, navExtra = '', meta, title, subtitle, heroExtra = '', body, railLabel }) {
  const { html, headings, sidenotes } = renderMarkdown(body);
  const rail = railLabel ?? (sidenotes.length > 0 ? '竹节目录与边注' : '竹节目录');
  const banner = draft
    ? `<div class="preview-draft-banner" role="status">草稿 · 不会发布到网站、首页与 RSS</div>`
    : '';
  return `<div class="top-progress" aria-hidden="true"><div class="top-progress-fill" id="top-progress-fill"></div></div><header class="site-header"><div class="container reading-container"><div class="nav-bar"><a href="/" class="back-grove"><span class="back-arrow" aria-hidden="true">←</span><span>回到竹林 · ${SITE_DOMAIN}</span></a>${navExtra}</div></div></header><main class="container reading-container">${banner}<section class="article-hero">${CORNER_BRANCH}<h1 class="article-title font-serif">${escapeHtml(title || '（未命名）')}</h1><div class="article-meta tabular-nums">${meta}</div><p class="article-subtitle">${escapeHtml(subtitle)}</p>${heroExtra}</section>${renderMobileToc(headings)}<div class="reading-grid"><article class="prose-sheet"><div class="prose" id="prose-body">${html}</div></article><aside class="side-rail" aria-label="${rail}">${renderToc(headings)}${renderSidenotes(sidenotes)}</aside></div><footer class="grove-footer"><div class="footer-brand">${EMBLEM}<span class="tabular-nums">${SITE_COPYRIGHT}</span></div><a href="/" class="back-grove">回到竹林 ↑</a></footer></main>`;
}

/**
 * Render `/admin/` preview HTML for an article entry matching `src/pages/articles/[slug].astro`.
 * @param {Record<string, unknown>} data
 * @returns {string}
 */
export function buildArticleHtml(data) {
  const date = normalizeDate(data.date);
  const category = text(data.category);
  const categoryHref = `/articles/?cat=${encodeURIComponent(category)}`;
  const readingTime = resolveReadingTime(data.readingTime, data.body);
  const meta =
    `<a href="${escapeHtml(categoryHref)}" class="meta-category">${escapeHtml(category)}</a><span aria-hidden="true">·</span><time datetime="${escapeHtml(date)}">${escapeHtml(date.replaceAll('-', '.'))}</time>` +
    (readingTime ? `<span aria-hidden="true">·</span><span>阅读${escapeHtml(readingTime)}</span>` : '');
  return renderArticlePage({
    draft: Boolean(data.draft),
    navExtra: `<a href="/articles/" class="nav-archive-link"><span>全部随笔</span><span class="nav-archive-arrow" aria-hidden="true">→</span></a>`,
    meta,
    title: text(data.title),
    subtitle: text(data.summary),
    body: data.body,
    railLabel: '文章目录与边注',
  });
}

function renderProjectActions(project) {
  const primaryDownload = project.primaryDownload;
  const hasDirectAsset = Boolean(primaryDownload && primaryDownload.kind !== 'release-page');
  const hasReleasePage = Boolean(primaryDownload && primaryDownload.kind === 'release-page');
  const isExternalLink = Boolean(project.linkUrl && /^https?:\/\//.test(project.linkUrl));

  let downloadNote = '';
  if (hasDirectAsset && primaryDownload) {
    downloadNote = [
      primaryDownload.name,
      formatAssetSize(primaryDownload.size),
      project.releaseDate ? `发布于 ${project.releaseDate}` : null,
    ]
      .filter(Boolean)
      .join(' · ');
  } else if (hasReleasePage) {
    downloadNote = [
      project.releaseDate ? `发布于 ${project.releaseDate}` : null,
      '请前往 GitHub Release 查看附件',
    ]
      .filter(Boolean)
      .join(' · ');
  } else if (project.githubRepo) {
    downloadNote = project.isSynced ? '暂无正式安装包' : '发布并同步后自动加载最新 Release 下载';
  }

  if (!primaryDownload && !project.repoUrl && !project.linkUrl && !downloadNote) return '';

  const buttons = [];
  if (hasDirectAsset && primaryDownload) {
    const ver = project.releaseTag
      ? `<span class="project-btn-ver tabular-nums">${escapeHtml(project.releaseTag)}</span>`
      : '';
    buttons.push(
      `<a href="${escapeHtml(primaryDownload.downloadUrl)}" class="project-btn project-btn-primary" target="_blank" rel="noopener noreferrer"><span>下载最新版本</span>${ver}</a>`
    );
  }
  if (hasReleasePage && primaryDownload) {
    const ver = project.releaseTag
      ? `<span class="project-btn-ver tabular-nums">${escapeHtml(project.releaseTag)}</span>`
      : '';
    buttons.push(
      `<a href="${escapeHtml(primaryDownload.downloadUrl)}" class="project-btn project-btn-primary" target="_blank" rel="noopener noreferrer"><span>查看最新版本</span>${ver}</a>`
    );
  }
  if (hasDirectAsset && project.releasesUrl) {
    buttons.push(
      `<a href="${escapeHtml(project.releasesUrl)}" class="project-btn project-btn-secondary" target="_blank" rel="noopener noreferrer">全部版本 ↗</a>`
    );
  }
  if (project.repoUrl) {
    buttons.push(
      `<a href="${escapeHtml(project.repoUrl)}" class="project-btn project-btn-secondary" target="_blank" rel="noopener noreferrer">${primaryDownload ? 'GitHub 仓库 ↗' : '查看 GitHub 源码 ↗'}</a>`
    );
  }
  if (project.linkUrl) {
    const externalAttrs = isExternalLink ? ' target="_blank" rel="noopener noreferrer"' : '';
    buttons.push(
      `<a href="${escapeHtml(project.linkUrl)}" class="project-btn project-btn-secondary"${externalAttrs}>${escapeHtml(project.linkLabel ?? project.linkUrl)}</a>`
    );
  }

  const noteHtml = downloadNote ? `<p class="project-download-note tabular-nums">${escapeHtml(downloadNote)}</p>` : '';
  return `<div class="project-actions"><div class="project-actions-row">${buttons.join('')}</div>${noteHtml}</div>`;
}

function renderProjectVerdict(pros, cons) {
  if (pros.length === 0 && cons.length === 0) return '';
  const verdictClass = pros.length > 0 && cons.length > 0 ? 'project-verdict' : 'project-verdict project-verdict-single';
  const prosCard =
    pros.length > 0
      ? `<div class="verdict-card verdict-pros"><h2 class="verdict-heading font-serif">优点</h2><ul class="verdict-list">${pros.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`
      : '';
  const consCard =
    cons.length > 0
      ? `<div class="verdict-card verdict-cons"><h2 class="verdict-heading font-serif">缺点与局限</h2><ul class="verdict-list">${cons.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`
      : '';
  return `<section class="${verdictClass}" aria-label="优缺点评估">${prosCard}${consCard}</section>`;
}

/**
 * Render `/admin/` preview HTML for a project entry matching `src/layouts/ProjectLayout.astro`.
 * @param {Record<string, unknown>} data
 * @param {import('../data/projects-shared.mjs').GithubProjectsSnapshot | null} [snapshot=null]
 * @returns {string}
 */
export function buildProjectHtml(data, snapshot = null) {
  const safeData = data ?? {};
  const repoSnapshot = lookupRepoSnapshot(snapshot, typeof safeData.githubRepo === 'string' ? safeData.githubRepo : undefined);
  const project = normalizeProject(safeData, repoSnapshot);

  const banner = project.draft
    ? `<div class="preview-draft-banner" role="status">草稿 · 不会发布到网站、首页与 RSS</div>`
    : '';
  const showSubtitle = Boolean(project.subtitle && project.subtitle !== project.summary);
  const subtitleHtml = showSubtitle ? `<p class="project-subtitle">${escapeHtml(project.subtitle)}</p>` : '';

  const specVersion = project.releaseTag;
  const specStack = project.stack ?? project.primaryLanguage;
  const specStatus =
    project.displayStatus && project.displayStatus !== specVersion ? project.displayStatus : undefined;
  const specLicense = project.licenseSpdx;

  const specsHtml = renderProjectSpecs({
    version: specVersion,
    year: project.displayYear,
    role: project.role,
    stack: specStack,
    status: specStatus,
    license: specLicense,
  });
  const actionsHtml = renderProjectActions(project);
  const verdictHtml = renderProjectVerdict(project.pros, project.cons);

  const bodySource = text(safeData.body);
  const bodyHtml = bodySource
    ? `<section class="project-body"><article class="prose-sheet"><div class="prose" id="prose-body">${renderMarkdown(bodySource).html}</div></article></section>`
    : '';

  return `<header class="site-header"><div class="container reading-container"><div class="nav-bar"><a href="/" class="back-grove"><span class="back-arrow" aria-hidden="true">←</span><span>回到竹林 · ${SITE_DOMAIN}</span></a><a href="/projects/" class="nav-archive-link"><span>全部作品</span><span class="nav-archive-arrow" aria-hidden="true">→</span></a></div></div></header><main class="container reading-container">${banner}<section class="project-hero">${CORNER_BRANCH}<h1 class="project-title font-serif">${escapeHtml(project.title || '（未命名）')}</h1>${subtitleHtml}<p class="project-summary">${escapeHtml(project.summary)}</p>${specsHtml}${actionsHtml}</section>${verdictHtml}${bodyHtml}<footer class="grove-footer"><div class="footer-brand">${EMBLEM}<span class="tabular-nums">${SITE_COPYRIGHT}</span></div><a href="/" class="back-grove">回到竹林 ↑</a></footer></main>`;
}
