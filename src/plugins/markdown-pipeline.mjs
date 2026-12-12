// 站点 Markdown 渲染配置的唯一来源：astro.config.mjs 与 /admin/ 预览渲染器共用，避免两边漂移。
import rehypeBambooSidenotes from './rehype-bamboo-sidenotes.mjs';
import rehypeBambooHeadings from './rehype-bamboo-headings.mjs';
import rehypeBambooCodeblock from './rehype-bamboo-codeblock.mjs';
import rehypeBambooMedia from './rehype-bamboo-media.mjs';

export const shikiTheme = 'vitesse-light';

export const bambooRehypePlugins = [
  rehypeBambooSidenotes,
  rehypeBambooHeadings,
  rehypeBambooCodeblock,
  rehypeBambooMedia,
];
