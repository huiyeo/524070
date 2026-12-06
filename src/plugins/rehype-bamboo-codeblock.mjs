/**
 * Dependency-free rehype plugin that wraps Markdown `<pre>` code blocks
 * in a Bamboo Grove `.code-block` frame with language label and copy button.
 */

/**
 * @param {unknown} value
 * @returns {string}
 */
function normalizeClassList(value) {
  if (Array.isArray(value)) return value.map(String).join(' ');
  if (typeof value === 'string') return value;
  return '';
}

/**
 * @param {any} preNode
 * @returns {string}
 */
function extractLanguage(preNode) {
  const props = preNode?.properties ?? {};
  const direct = props.dataLanguage ?? props['data-language'];
  if (typeof direct === 'string' && direct.trim()) {
    return direct.trim();
  }

  const firstChild = Array.isArray(preNode?.children) ? preNode.children[0] : null;
  if (firstChild && firstChild.type === 'element' && firstChild.tagName === 'code') {
    const classes = normalizeClassList(firstChild.properties?.className ?? firstChild.properties?.class);
    const match = classes.match(/\blanguage-([^\s]+)/);
    if (match?.[1]) {
      return match[1];
    }
  }
  return '';
}

/**
 * @param {string} lang
 * @returns {string}
 */
function formatLangLabel(lang) {
  if (!lang || lang === 'plaintext' || lang === 'text') {
    return 'TEXT';
  }
  return lang.toUpperCase();
}

/**
 * @param {any} preNode
 * @returns {any}
 */
function wrapCodeBlock(preNode) {
  const langLabel = formatLangLabel(extractLanguage(preNode));
  return {
    type: 'element',
    tagName: 'div',
    properties: {
      className: ['code-block'],
    },
    children: [
      {
        type: 'element',
        tagName: 'div',
        properties: {
          className: ['code-head', 'font-mono'],
        },
        children: [
          {
            type: 'element',
            tagName: 'span',
            properties: {
              className: ['code-lang'],
            },
            children: [{ type: 'text', value: langLabel }],
          },
          {
            type: 'element',
            tagName: 'button',
            properties: {
              type: 'button',
              className: ['copy-btn', 'font-mono'],
              'data-copy-code': '',
              'aria-label': '复制代码',
            },
            children: [{ type: 'text', value: '复制' }],
          },
        ],
      },
      preNode,
    ],
  };
}

/**
 * @param {any} node
 */
function transformChildren(node) {
  if (!node || !Array.isArray(node.children)) return;

  const isAlreadyWrapped =
    node.type === 'element' &&
    normalizeClassList(node.properties?.className ?? node.properties?.class)
      .split(/\s+/)
      .includes('code-block');

  for (let i = 0; i < node.children.length; i += 1) {
    const child = node.children[i];
    if (child && child.type === 'element' && child.tagName === 'pre' && !isAlreadyWrapped) {
      node.children[i] = wrapCodeBlock(child);
    } else if (child && Array.isArray(child.children)) {
      transformChildren(child);
    }
  }
}

export default function rehypeBambooCodeblock() {
  /**
   * @param {any} tree
   */
  return function transformer(tree) {
    transformChildren(tree);
  };
}
