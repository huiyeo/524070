import { visit } from 'unist-util-visit';
import { toHtml } from 'hast-util-to-html';

function cloneAst(node) {
  if (!node || typeof node !== 'object') return node;
  if (Array.isArray(node)) return node.map(cloneAst);
  const copy = { ...node };
  if (node.properties) {
    copy.properties = { ...node.properties };
    if (Array.isArray(node.properties.className)) {
      copy.properties.className = [...node.properties.className];
    }
  }
  if (Array.isArray(node.children)) {
    copy.children = node.children.map(cloneAst);
  }
  return copy;
}

function hasProp(node, camelKey, kebabKey) {
  const props = node?.properties;
  if (!props) return false;
  return props[camelKey] !== undefined || props[kebabKey] !== undefined;
}

function getTextContent(node) {
  if (!node) return '';
  if (node.type === 'text') return node.value || '';
  if (Array.isArray(node.children)) {
    return node.children.map(getTextContent).join('');
  }
  return '';
}

function stripBackrefs(nodes) {
  const cleaned = [];
  for (const child of nodes) {
    if (child.type === 'element' && child.tagName === 'a' && hasProp(child, 'dataFootnoteBackref', 'data-footnote-backref')) {
      continue;
    }
    const next = { ...child };
    if (Array.isArray(child.children)) {
      next.children = stripBackrefs(child.children);
    }
    cleaned.push(next);
  }
  while (cleaned.length > 0) {
    const last = cleaned[cleaned.length - 1];
    if (last.type === 'text') {
      const trimmed = last.value.replace(/\s+$/, '');
      if (trimmed.length === 0) {
        cleaned.pop();
        continue;
      }
      last.value = trimmed;
    }
    break;
  }
  return cleaned;
}

function toPhrasingNodes(liChildren) {
  const phrasing = [];
  const blockParagraphs = [];

  for (const child of liChildren) {
    if (child.type === 'text' && !child.value.trim()) continue;
    if (child.type === 'element' && child.tagName === 'p') {
      const inner = stripBackrefs(child.children || []);
      if (inner.length > 0) {
        blockParagraphs.push(inner);
      }
    } else if (child.type === 'element' && (child.tagName === 'div' || child.tagName === 'blockquote')) {
      const inner = toPhrasingNodes(child.children || []);
      if (inner.length > 0) {
        blockParagraphs.push(inner);
      }
    } else {
      const cleaned = stripBackrefs([child]);
      if (cleaned.length > 0) {
        blockParagraphs.push(cleaned);
      }
    }
  }

  blockParagraphs.forEach((group, idx) => {
    if (idx > 0) {
      phrasing.push(
        { type: 'element', tagName: 'br', properties: {}, children: [] },
        { type: 'element', tagName: 'br', properties: {}, children: [] }
      );
    }
    phrasing.push(...group);
  });

  return phrasing;
}

export default function rehypeBambooSidenotes() {
  return (tree, file) => {
    const footnotesById = new Map();

    // 1. Extract and remove <section data-footnotes>
    visit(tree, 'element', (node, index, parent) => {
      if (node.tagName !== 'section') return;
      if (!hasProp(node, 'dataFootnotes', 'data-footnotes')) return;

      visit(node, 'element', (liNode) => {
        if (liNode.tagName !== 'li') return;
        const id = liNode.properties?.id;
        if (!id) return;

        const phrasingNodes = toPhrasingNodes(liNode.children || []);
        const html = toHtml(phrasingNodes);
        footnotesById.set(String(id), { nodes: phrasingNodes, html });
      });

      if (parent && typeof index === 'number') {
        parent.children.splice(index, 1);
        return index;
      }
    });

    // 2. Replace <sup><a data-footnote-ref>...</a></sup> with .sn-ref button + .sn-inline phrasing span
    const sidenotes = [];
    const seenNums = new Set();
    const refCounts = new Map();

    visit(tree, 'element', (node, index, parent) => {
      if (node.tagName !== 'sup' || !parent || typeof index !== 'number') return;

      const refAnchor = (node.children || []).find(
        (child) => child.type === 'element' && child.tagName === 'a' && hasProp(child, 'dataFootnoteRef', 'data-footnote-ref')
      );
      if (!refAnchor) return;

      const href = String(refAnchor.properties?.href || '');
      const targetId = href.startsWith('#') ? href.slice(1) : href;
      const entry = footnotesById.get(targetId);
      if (!entry) return;

      const rawLabel = getTextContent(refAnchor).trim();
      const parsedNum = Number.parseInt(rawLabel, 10);
      const num = Number.isFinite(parsedNum) ? parsedNum : sidenotes.length + 1;

      if (!seenNums.has(num)) {
        seenNums.add(num);
        sidenotes.push({ num, html: entry.html });
      }

      const occurrence = (refCounts.get(num) || 0) + 1;
      refCounts.set(num, occurrence);
      const inlineId = occurrence === 1 ? `sn-inline-${num}` : `sn-inline-${num}-${occurrence}`;

      const refButton = {
        type: 'element',
        tagName: 'button',
        properties: {
          type: 'button',
          className: ['sn-ref', 'font-mono'],
          dataSn: String(num),
          ariaExpanded: 'false',
          ariaControls: inlineId,
          ariaLabel: `查看边注 ${num}`,
        },
        children: [{ type: 'text', value: `[${num}]` }],
      };

      const inlineSpan = {
        type: 'element',
        tagName: 'span',
        properties: {
          className: ['sn-inline'],
          id: inlineId,
          dataSnInline: String(num),
          role: 'note',
        },
        children: [
          {
            type: 'element',
            tagName: 'span',
            properties: { className: ['sn-inline-num', 'font-mono'] },
            children: [{ type: 'text', value: `[${num}]` }],
          },
          ...cloneAst(entry.nodes),
        ],
      };

      parent.children.splice(index, 1, refButton, inlineSpan);
      return index + 2;
    });

    // 3. Prepend bamboo joint node to article h2 headings
    visit(tree, 'element', (node) => {
      if (node.tagName !== 'h2') return;
      const children = node.children || [];
      const alreadyHasNode = children.some(
        (child) =>
          child.type === 'element' &&
          Array.isArray(child.properties?.className) &&
          child.properties.className.includes('h2-node')
      );
      if (!alreadyHasNode) {
        node.children = [
          {
            type: 'element',
            tagName: 'span',
            properties: { className: ['h2-node'], ariaHidden: 'true' },
            children: [],
          },
          ...children,
        ];
      }
    });

    // 4. Attach extracted sidenotes to Astro frontmatter metadata
    file.data.astro ??= {};
    file.data.astro.frontmatter ??= {};
    file.data.astro.frontmatter.sidenotes = sidenotes;
  };
}
