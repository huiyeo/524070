import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import rehypeBambooSidenotes from './src/plugins/rehype-bamboo-sidenotes.mjs';
import rehypeBambooCodeblock from './src/plugins/rehype-bamboo-codeblock.mjs';

const goAssets = {
  '/assets/board.js': {
    src: resolve('src/assets/board.js'),
    dest: 'board.js',
    mime: 'application/javascript; charset=utf-8',
  },
  '/assets/go-board.css': {
    src: resolve('src/assets/style.css'),
    dest: 'go-board.css',
    mime: 'text/css; charset=utf-8',
  },
};

function serveGoAssets() {
  return {
    name: 'serve-go-assets',
    hooks: {
      'astro:server:setup': ({ server }) => {
        server.middlewares.use((req, res, next) => {
          const urlPath = req.url?.split('?')[0];
          const asset = urlPath ? goAssets[urlPath] : undefined;
          if (!asset) return next();
          res.setHeader('Content-Type', asset.mime);
          res.end(readFileSync(asset.src));
        });
      },
      'astro:build:done': ({ dir }) => {
        const outAssets = join(fileURLToPath(dir), 'assets');
        mkdirSync(outAssets, { recursive: true });
        for (const asset of Object.values(goAssets)) {
          copyFileSync(asset.src, join(outAssets, asset.dest));
        }
      },
    },
  };
}

export default defineConfig({
  site: 'https://524070.xyz',
  output: 'static',
  trailingSlash: 'always',
  integrations: [
    sitemap({
      filter: (page) => !page.endsWith('/en/'),
    }),
    serveGoAssets(),
  ],
  markdown: {
    shikiConfig: {
      theme: 'vitesse-light',
    },
    rehypePlugins: [rehypeBambooSidenotes, rehypeBambooCodeblock],
  },
});
