export interface ProjectSlatSpec {
  readonly kind: 'project';
  readonly projectId: string;
  readonly num: string;
  readonly foldedTitle: string;
  readonly ctaLabel: string;
}

export interface WipSlatSpec {
  readonly kind: 'wip';
  readonly id: string;
  readonly num: string;
  readonly foldedTitle: string;
  readonly meta: string;
  readonly badge: string;
  readonly title: string;
  readonly description: string;
  readonly footNote: string;
  readonly wipLabel: string;
}

export type SlatSpec = ProjectSlatSpec | WipSlatSpec;

export const slatSpecs: readonly SlatSpec[] = [
  {
    kind: 'project',
    projectId: 'site-524070',
    num: '01',
    foldedTitle: '站点演进',
    ctaLabel: '阅读项目详述 ↗',
  },
  {
    kind: 'project',
    projectId: 'vps-gateway',
    num: '02',
    foldedTitle: '安全底座',
    ctaLabel: '阅读项目详述 ↗',
  },
  {
    kind: 'wip',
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
