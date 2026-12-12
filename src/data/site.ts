import {
  SITE_AUTHOR,
  SITE_BASE_URL,
  SITE_COPYRIGHT,
  SITE_COPYRIGHT_YEAR,
  SITE_DOMAIN,
} from './bamboo-shared.mjs';

export interface SteppingStone {
  readonly code: string;
  readonly tag: string;
  readonly title: string;
  readonly body: string;
}

export const site = {
  author: SITE_AUTHOR,
  domain: SITE_DOMAIN,
  baseUrl: SITE_BASE_URL,
  copyrightYear: SITE_COPYRIGHT_YEAR,
  copyright: SITE_COPYRIGHT,
  title: `${SITE_AUTHOR} — ${SITE_DOMAIN}`,
  description:
    'huiyeo 的竹林清风个人主页与数字角落：Vibe Coding、架构思维与极简自托管实践。',
  tagline: ['喧嚣之外，留一处竹影摇曳的安静角落。', '入林、踏石、展卷，记录折腾与慢思考。'] as const,
  githubUrl: 'https://github.com/huiyeo',
  email: undefined as string | undefined,
  rssUrl: '/rss.xml' as string | undefined,
  ogImage: '/og-cover.png',
  identities: ['竹下数字角落', '轻量静态主义', '折腾与思考录'] as const,
  steps: [
    {
      code: 'STEP 01 · PRACTICE',
      tag: 'CODING',
      title: 'Vibe Coding',
      body: '让直觉与工程对话——先用轻量原型把想法落到屏幕上，再以测试接缝与类型契约把粗糙实验打磨成可靠系统。',
    },
    {
      code: 'STEP 02 · STRUCTURE',
      tag: 'DESIGN',
      title: '架构思维',
      body: '关注模块深度、清晰边界与低耦合演进，用恰如其分的抽象隔离复杂度，而非堆砌过度设计。',
    },
    {
      code: 'STEP 03 · HOSTING',
      tag: 'STATIC',
      title: '极简自托管',
      body: '从最小权限主机底座到纯静态边缘分发，追求低资源占用、可预期运行与零冗余维护心智。',
    },
  ] as readonly SteppingStone[],
} as const;
