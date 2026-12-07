import { visit } from 'unist-util-visit';

export default function rehypeBambooHeadings() {
  return (tree) => {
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
  };
}
