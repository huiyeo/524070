import { unified } from 'unified';
import remarkParse from 'remark-parse';
import remarkGfm from 'remark-gfm';
import remarkSmartypants from 'remark-smartypants';
import remarkRehype from 'remark-rehype';
import rehypeRaw from 'rehype-raw';
import rehypeStringify from 'rehype-stringify';
import { visit } from 'unist-util-visit';

const DISALLOWED_TAGS = new Set([
  'script',
  'style',
  'iframe',
  'object',
  'embed',
  'form',
  'button',
  'input',
  'textarea',
  'select',
]);

const UNSAFE_URL_RE = /^\s*(?:javascript|vbscript|data):/i;

function resolveSiteUrl(rawUrl, siteUrl) {
  if (typeof rawUrl !== 'string') return rawUrl;
  const trimmed = rawUrl.trim();
  if (!trimmed) return trimmed;
  if (UNSAFE_URL_RE.test(trimmed)) return '';
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) {
    return new URL(trimmed, siteUrl).href;
  }
  return trimmed;
}

function rehypeRssClean({ siteUrl }) {
  return (tree) => {
    visit(tree, 'element', (node, index, parent) => {
      if (DISALLOWED_TAGS.has(node.tagName)) {
        if (parent && typeof index === 'number') {
          parent.children.splice(index, 1);
          return index;
        }
        return;
      }

      if (!node.properties) return;

      for (const key of Object.keys(node.properties)) {
        if (/^on/i.test(key)) {
          delete node.properties[key];
        }
      }

      if (typeof node.properties.href === 'string') {
        const next = resolveSiteUrl(node.properties.href, siteUrl);
        if (next) {
          node.properties.href = next;
        } else {
          delete node.properties.href;
        }
      }

      if (typeof node.properties.src === 'string') {
        const next = resolveSiteUrl(node.properties.src, siteUrl);
        if (next) {
          node.properties.src = next;
        } else {
          delete node.properties.src;
        }
      }
    });
  };
}

/**
 * Render Markdown article body into clean, self-contained HTML for RSS `<content:encoded>`.
 * @param {string | null | undefined} markdownBody
 * @param {string | URL} siteUrl
 * @returns {string}
 */
export function renderRssContent(markdownBody, siteUrl) {
  if (typeof markdownBody !== 'string' || !markdownBody.trim()) {
    return '';
  }

  const base = typeof siteUrl === 'string' ? siteUrl : siteUrl.toString();
  const file = unified()
    .use(remarkParse)
    .use(remarkGfm)
    .use(remarkSmartypants)
    .use(remarkRehype, { allowDangerousHtml: true })
    .use(rehypeRaw)
    .use(rehypeRssClean, { siteUrl: base })
    .use(rehypeStringify)
    .processSync(markdownBody);

  return String(file).trim();
}
