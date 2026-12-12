import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import { bambooRehypePlugins, shikiTheme } from './src/plugins/markdown-pipeline.mjs';

export default defineConfig({
  site: 'https://524070.xyz',
  output: 'static',
  trailingSlash: 'always',
  integrations: [
    sitemap({
      filter: (page) => !page.endsWith('/en/') && !page.includes('/admin/') && !page.includes('/404'),
    }),
  ],
  markdown: {
    shikiConfig: {
      theme: shikiTheme,
    },
    rehypePlugins: bambooRehypePlugins,
  },
});
