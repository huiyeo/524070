import {
  SITE_AUTHOR,
  SITE_BASE_URL,
  SITE_COPYRIGHT,
  SITE_COPYRIGHT_YEAR,
  SITE_DOMAIN,
} from './bamboo-shared.mjs';

export const site = {
  author: SITE_AUTHOR,
  domain: SITE_DOMAIN,
  baseUrl: SITE_BASE_URL,
  copyrightYear: SITE_COPYRIGHT_YEAR,
  copyright: SITE_COPYRIGHT,
  title: `${SITE_AUTHOR} — ${SITE_DOMAIN}`,
  description:
    'huiyeo 的竹林清风个人主页与数字角落：Vibe Coding、架构思维与极简自托管实践。',
  tagline: [
    '喧嚣之外，留一处竹影摇曳的安静角落。',
    '入林、展卷、拔节，记录自用小工具、架构思考与轻量自托管实践。',
  ] as const,
  githubUrl: 'https://github.com/huiyeo',
  email: undefined as string | undefined,
  rssUrl: '/rss.xml' as string | undefined,
  ogImage: '/og-cover.png',
  identities: ['竹下数字角落', '轻量静态主义', '折腾与思考录'] as const,
} as const;
