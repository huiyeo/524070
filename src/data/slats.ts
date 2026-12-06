export interface BambooSlat {
  readonly id: string;
  readonly num: string;
  readonly foldedTitle: string;
  readonly meta: string;
  readonly badge: string;
  readonly title: string;
  readonly description: string;
  readonly footNote: string;
  readonly href?: string;
  readonly ctaLabel?: string;
  readonly wipLabel?: string;
}

export const slats: readonly BambooSlat[] = [
  {
    id: 'site-524070',
    num: '01',
    foldedTitle: '站点演进',
    meta: 'SLAT 01 · 2026',
    badge: 'Astro · Workers',
    title: '524070.xyz 站点演进',
    description:
      '将个人主站收敛为纯中文 Astro 静态构建：淡竹雾配色、混合字体分发、零文字重排展卷竹简，以及边缘节点原子发布。',
    footNote: '纯静态 · 双空间解耦',
    href: '/projects/site-524070/',
    ctaLabel: '阅读项目详述 ↗',
  },
  {
    id: 'vps-gateway',
    num: '02',
    foldedTitle: '安全底座',
    meta: 'SLAT 02 · 2026',
    badge: 'UFW · Caddy',
    title: '轻量 VPS 安全底座与网关',
    description:
      '在 2.4 GiB 轻量云主机上实践最小攻击面：关闭明文入站、仅对 Cloudflare 边缘网段开放 443，并将 Caddy 管理面收口至 Unix Socket。',
    footNote: '源站隐身 · 最小权限',
    href: '/projects/vps-gateway/',
    ctaLabel: '阅读项目详述 ↗',
  },
  {
    id: 'next-utility',
    num: '03',
    foldedTitle: '下件工具',
    meta: 'SLAT 03 · WIP',
    badge: '筹备中',
    title: '筹备中 · 下一件小工具',
    description:
      '为下一件独立运行的小型效率工具预留的一席竹简，延续轻量、克制与低资源占用的工程原则。',
    footNote: '静待落成',
    wipLabel: '筹备中',
  },
] as const;
