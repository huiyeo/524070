export const SITE_AUTHOR = 'huiyeo';
export const SITE_DOMAIN = '524070.xyz';
export const SITE_BASE_URL = 'https://524070.xyz';
export const SITE_COPYRIGHT_YEAR = 2026;
export const SITE_COPYRIGHT = `© ${SITE_COPYRIGHT_YEAR} ${SITE_AUTHOR} · ${SITE_DOMAIN}`;

const CORNER_BRANCH_PATHS =
  '<path d="M236 6 L168 58 M161 63 L98 112" stroke="#3D6B44" stroke-width="3.2" stroke-linecap="round"></path>' +
  '<path d="M161 55 L168 65" stroke="#1B2D1F" stroke-width="1.6" stroke-linecap="round"></path>' +
  '<path d="M164 60 C124 44, 84 48, 54 68 C90 64, 128 63, 164 60 Z" fill="#3D6B44"></path>' +
  '<path d="M164 60 C142 96, 126 132, 118 168 C138 134, 152 96, 164 60 Z" fill="#3D6B44" opacity="0.78"></path>' +
  '<path d="M102 108 C64 96, 30 102, 8 120 C38 116, 70 112, 102 108 Z" fill="#7CA378"></path>' +
  '<path d="M102 108 C88 138, 76 162, 68 184 C84 158, 94 134, 102 108 Z" fill="#7CA378" opacity="0.7"></path>';

/**
 * Render the oblique corner bamboo branch SVG shared by ReadingLayout, archive, 404, and /admin/ preview.
 * @param {string} [className='corner-branch']
 * @param {{ sway?: boolean }} [options]
 */
export function renderCornerBranchSvg(className = 'corner-branch', { sway = true } = {}) {
  const inner = sway ? `<g class="branch-sway">${CORNER_BRANCH_PATHS}</g>` : CORNER_BRANCH_PATHS;
  return `<svg class="${className}" viewBox="0 0 240 190" fill="none" aria-hidden="true">${inner}</svg>`;
}

/**
 * Render the bamboo emblem SVG at the given dimensions.
 * @param {number | string} [width=28]
 * @param {number | string} [height=32]
 */
export function renderBambooEmblemSvg(width = 28, height = 32) {
  return (
    `<svg width="${width}" height="${height}" viewBox="0 0 28 32" fill="none" aria-hidden="true">` +
    '<path d="M14 30 L14 19.5 M14 16.5 L14 7.5 M14 4.8 L14 2" stroke="#3D6B44" stroke-width="2.4" stroke-linecap="round"></path>' +
    '<path d="M10.8 18 L17.2 18 M11.2 6.2 L16.8 6.2" stroke="#1B2D1F" stroke-width="1.5" stroke-linecap="round"></path>' +
    '<path d="M14 17.8 C18.8 14.2, 23.2 14.2, 26 16.4 C22.2 17.2, 18.2 17.7, 14 17.8 Z" fill="#3D6B44"></path>' +
    '<path d="M14 8.2 C9.2 5.2, 4.8 5.4, 2 7.8 C5.8 8.4, 9.8 8.6, 14 8.2 Z" fill="#7CA378"></path>' +
    '</svg>'
  );
}

export const TOC_LEAF_SVG =
  '<svg class="toc-leaf" viewBox="0 0 14 14" fill="none" aria-hidden="true">' +
  '<path d="M1 9 C5 4, 10 3, 13 5 C9 8, 5 9, 1 9 Z" fill="#3D6B44"></path>' +
  '</svg>';
