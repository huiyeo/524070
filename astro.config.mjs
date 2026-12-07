import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import rehypeBambooSidenotes from './src/plugins/rehype-bamboo-sidenotes.mjs';
import rehypeBambooHeadings from './src/plugins/rehype-bamboo-headings.mjs';
import rehypeBambooCodeblock from './src/plugins/rehype-bamboo-codeblock.mjs';

export default defineConfig({
  site: 'https://524070.xyz',
  output: 'static',
  trailingSlash: 'always',
  integrations: [
    sitemap({
      filter: (page) => !page.endsWith('/en/'),
    }),
  ],
  markdown: {
    shikiConfig: {
      theme: 'vitesse-light',
    },
    rehypePlugins: [rehypeBambooSidenotes, rehypeBambooHeadings, rehypeBambooCodeblock],
  },
});
