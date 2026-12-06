import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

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
  },
});
