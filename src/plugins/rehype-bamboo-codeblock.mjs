import { visit, SKIP } from 'unist-util-visit';

function extractLanguage(preNode) {
  const fromPre = preNode.properties?.dataLanguage ?? preNode.properties?.['data-language'];
  if (fromPre) {
    return String(fromPre);
  }

  const codeChild = (preNode.children || []).find(
    (child) => child.type === 'element' && child.tagName === 'code'
  );
  const rawClasses = codeChild?.properties?.className;
  const classList = Array.isArray(rawClasses)
    ? rawClasses
    : typeof rawClasses === 'string'
      ? rawClasses.split(/\s+/)
      : [];

  for (const cls of classList) {
    const match = /^language-(\S+)$/.exec(String(cls));
    if (match) {
      return match[1];
    }
  }

  return 'text';
}

export default function rehypeBambooCodeblock() {
  return (tree) => {
    visit(tree, 'element', (node, index, parent) => {
      if (node.tagName !== 'pre' || !parent || typeof index !== 'number') return;

      const parentClasses = parent.properties?.className;
      if (Array.isArray(parentClasses) && parentClasses.includes('code-block')) {
        return;
      }

      const lang = extractLanguage(node);

      const wrapper = {
        type: 'element',
        tagName: 'div',
        properties: { className: ['code-block'] },
        children: [
          {
            type: 'element',
            tagName: 'div',
            properties: { className: ['code-head', 'font-mono'] },
            children: [
              {
                type: 'element',
                tagName: 'span',
                properties: { className: ['code-lang'] },
                children: [{ type: 'text', value: lang }],
              },
              {
                type: 'element',
                tagName: 'button',
                properties: {
                  type: 'button',
                  className: ['copy-btn', 'font-mono'],
                  dataCopyCode: '',
                },
                children: [{ type: 'text', value: '复制' }],
              },
            ],
          },
          node,
        ],
      };

      parent.children[index] = wrapper;
      return SKIP;
    });
  };
}
