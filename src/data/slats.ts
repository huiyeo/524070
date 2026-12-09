export interface WipSlatSpec {
  readonly id: string;
  readonly foldedTitle: string;
  readonly badge: string;
  readonly title: string;
  readonly description: string;
  readonly footNote: string;
  readonly wipLabel: string;
}

export const projectSlatCtaLabel = '阅读项目详述 ↗';

export const trailingWipSlats: readonly WipSlatSpec[] = [
  {
    id: 'next-utility',
    foldedTitle: '下件工具',
    badge: '筹备中',
    title: '筹备中 · 下一件小工具',
    description:
      '为下一件独立运行的小型效率工具预留的一席竹简，延续轻量、克制与低资源占用的工程原则。',
    footNote: '静待落成',
    wipLabel: '筹备中',
  },
] as const;
