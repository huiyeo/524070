import { visit, SKIP } from 'unist-util-visit';

function hasClass(node, className) {
  const raw = node?.properties?.className;
  if (Array.isArray(raw)) return raw.includes(className);
  if (typeof raw === 'string') return raw.split(/\s+/).includes(className);
  return false;
}

/**
 * Rehype plugin shared by Astro build and /admin/ preview:
 * - Injects loading="lazy" and decoding="async" on <img> elements unless already set.
 * - Wraps <table> elements in a horizontally scrollable .table-wrap container.
 */
export default function rehypeBambooMedia() {
  return (tree) => {
    visit(tree, 'element', (node, index, parent) => {
      if (node.tagName === 'img') {
        node.properties ??= {};
        if (node.properties.loading == null) node.properties.loading = 'lazy';
        if (node.properties.decoding == null) node.properties.decoding = 'async';
        return;
      }

      if (node.tagName === 'table' && parent && typeof index === 'number') {
        if (hasClass(parent, 'table-wrap')) return;
        parent.children[index] = {
          type: 'element',
          tagName: 'div',
          properties: { className: ['table-wrap'] },
          children: [node],
        };
        return SKIP;
      }
    });
  };
}
