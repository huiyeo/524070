// /admin/ 预览用的 Markdown 渲染器：在浏览器中同步复现 Astro 的 Markdown 管线
// （@astrojs/markdown-remark createMarkdownProcessor），使预览与线上页面输出一致。
// 纯 ESM、无浏览器 API 依赖，可直接在 Node 中做一致性测试。
import { unified } from 'unified';
import remarkParse from 'remark-parse';
import remarkGfm from 'remark-gfm';
import remarkSmartypants from 'remark-smartypants';
import remarkRehype from 'remark-rehype';
import rehypeRaw from 'rehype-raw';
import rehypeStringify from 'rehype-stringify';
import Slugger from 'github-slugger';
import { toText } from 'hast-util-to-text';
import { visit } from 'unist-util-visit';
import { visitParents } from 'unist-util-visit-parents';
import { createHighlighterCoreSync } from 'shiki/core';
import { createJavaScriptRegexEngine } from 'shiki/engine/javascript';
import vitesseLight from 'shiki/themes/vitesse-light.mjs';
import langShell from 'shiki/langs/shellscript.mjs';
import langCss from 'shiki/langs/css.mjs';
import langJs from 'shiki/langs/javascript.mjs';
import langTs from 'shiki/langs/typescript.mjs';
import langJson from 'shiki/langs/json.mjs';
import langJsonc from 'shiki/langs/jsonc.mjs';
import langYaml from 'shiki/langs/yaml.mjs';
import langToml from 'shiki/langs/toml.mjs';
import langHtml from 'shiki/langs/html.mjs';
import langXml from 'shiki/langs/xml.mjs';
import langDiff from 'shiki/langs/diff.mjs';
import langIni from 'shiki/langs/ini.mjs';
import langDocker from 'shiki/langs/docker.mjs';
import langNginx from 'shiki/langs/nginx.mjs';
import langPython from 'shiki/langs/python.mjs';
import langGo from 'shiki/langs/go.mjs';
import langRust from 'shiki/langs/rust.mjs';
import langSql from 'shiki/langs/sql.mjs';
import { bambooRehypePlugins, shikiTheme } from '../plugins/markdown-pipeline.mjs';

const highlighter = createHighlighterCoreSync({
  themes: [vitesseLight],
  langs: [
    langShell, langCss, langJs, langTs, langJson, langJsonc, langYaml, langToml, langHtml, langXml,
    langDiff, langIni, langDocker, langNginx, langPython, langGo, langRust, langSql,
  ],
  engine: createJavaScriptRegexEngine(),
});

const SPECIAL_LANGS = new Set(['plaintext', 'plain', 'text', 'txt', 'ansi']);
const languagePattern = /\blanguage-(\S+)\b/;

function normalizeClass(value) {
  return Array.isArray(value) ? value.join(' ') : value;
}

function highlight(code, requestedLang, meta) {
  let lang = requestedLang;
  if (!SPECIAL_LANGS.has(lang) && !highlighter.getLoadedLanguages().includes(lang)) {
    // 预览只内置常用语言；其余语言降级为不高亮（线上构建仍会正常高亮）。
    lang = 'plaintext';
  }
  code = code.replace(/(?:\r\n|\r|\n)$/, '');
  return highlighter.codeToHast(code, {
    theme: shikiTheme,
    lang,
    meta: meta ? { __raw: meta } : undefined,
    transformers: [
      {
        // 与 @astrojs/markdown-remark/dist/shiki.js 的 pre 变换保持一致
        pre(node) {
          const classValue = normalizeClass(node.properties.class) ?? '';
          const styleValue = normalizeClass(node.properties.style) ?? '';
          node.properties.class = classValue.replace(/shiki/g, 'astro-code');
          node.properties.dataLanguage = lang;
          node.properties.style = styleValue + '; overflow-x: auto;';
        },
        line(node) {
          if (lang === 'diff') {
            const innerSpanNode = node.children[0];
            const innerSpanTextNode = innerSpanNode?.type === 'element' && innerSpanNode.children?.[0];
            if (innerSpanTextNode && innerSpanTextNode.type === 'text') {
              const start = innerSpanTextNode.value[0];
              if (start === '+' || start === '-') {
                innerSpanTextNode.value = innerSpanTextNode.value.slice(1);
                innerSpanNode.children.unshift({
                  type: 'element',
                  tagName: 'span',
                  properties: { style: 'user-select: none;' },
                  children: [{ type: 'text', value: start }],
                });
              }
            }
          }
        },
      },
    ],
  });
}

// 对应 @astrojs/markdown-remark 的 rehypeShiki + highlightCodeBlocks（同步版）
function rehypeShikiSync() {
  return (tree) => {
    const nodes = [];
    visitParents(tree, { type: 'element', tagName: 'code' }, (node, ancestors) => {
      const parent = ancestors.at(-1);
      if (parent?.type !== 'element' || parent.tagName !== 'pre') return;
      if (parent.children.length !== 1) return;
      let languageMatch;
      const { className } = node.properties;
      if (typeof className === 'string') {
        languageMatch = languagePattern.exec(className);
      } else if (Array.isArray(className)) {
        for (const cls of className) {
          if (typeof cls !== 'string') continue;
          languageMatch = languagePattern.exec(cls);
          if (languageMatch) break;
        }
      }
      const language = languageMatch?.[1] || 'plaintext';
      if (language === 'math') return;
      nodes.push({ node, language, parent, grandParent: ancestors.at(-2) });
    });
    for (const { node, language, parent, grandParent } of nodes) {
      const meta = node.data?.meta ?? node.properties.metastring ?? undefined;
      const code = toText(node, { whitespace: 'pre' });
      const replacement = highlight(code, language, meta).children[0];
      const index = grandParent.children.indexOf(parent);
      grandParent.children[index] = replacement;
    }
  };
}

// 对应 @astrojs/markdown-remark 的 rehypeHeadingIds（非 MDX 分支）
function rehypeHeadingIds() {
  return (tree, file) => {
    const headings = [];
    const slugger = new Slugger();
    visit(tree, (node) => {
      if (node.type !== 'element') return;
      const { tagName } = node;
      if (tagName[0] !== 'h') return;
      const [, level] = /h([0-6])/.exec(tagName) ?? [];
      if (!level) return;
      const depth = Number.parseInt(level, 10);
      let text = '';
      visit(node, (child, _, parent) => {
        if (child.type === 'element' || parent == null) return;
        if (child.type === 'raw' && /^\n?<.*>\n?$/.test(child.value)) return;
        if (child.type === 'text' || child.type === 'raw') {
          text += parent.tagName === 'code' || parent.tagName === 'pre' ? child.value : child.value.replace(/\{/g, '${');
        }
      });
      node.properties = node.properties || {};
      if (typeof node.properties.id !== 'string') {
        let slug = slugger.slug(text);
        if (slug.endsWith('-')) slug = slug.slice(0, -1);
        node.properties.id = slug;
      }
      headings.push({ depth, slug: node.properties.id, text });
    });
    file.data.astro ??= {};
    file.data.astro.headings = headings;
  };
}

const processor = unified()
  .use(remarkParse)
  .use(remarkGfm)
  .use(remarkSmartypants)
  .use(remarkRehype, { allowDangerousHtml: true, passThrough: [] })
  .use(rehypeShikiSync)
  .use(bambooRehypePlugins)
  .use(rehypeHeadingIds)
  .use(rehypeRaw)
  .use(rehypeStringify, { allowDangerousHtml: true });

/**
 * @param {string} body Markdown 正文（不含 frontmatter）
 * @returns {{ html: string, headings: Array<{depth:number, slug:string, text:string}>, sidenotes: Array<{num:number, html:string}> }}
 */
export function renderMarkdown(body) {
  const file = processor.processSync({ value: body ?? '', data: { astro: { frontmatter: {} } } });
  return {
    html: String(file.value),
    headings: file.data.astro?.headings ?? [],
    sidenotes: file.data.astro?.frontmatter?.sidenotes ?? [],
  };
}
