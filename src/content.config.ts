import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';
import { GITHUB_REPO_RE } from './data/projects-shared.mjs';

const articles = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/articles' }),
  schema: z.object({
    title: z.string(),
    date: z.union([z.string(), z.date()]).transform((v) => (v instanceof Date ? v.toISOString().slice(0, 10) : v)).pipe(z.string().regex(/^\d{4}-\d{2}-\d{2}$/)),
    category: z.string(),
    summary: z.string(),
    order: z.number().int().positive().nullish(),
    readingTime: z.string().nullish().transform((v) => v?.trim() || undefined),
    draft: z.boolean().nullish().transform((v) => Boolean(v)),
  }),
});

const projects = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/projects' }),
  schema: z.object({
    title: z.string(),
    foldedTitle: z.string().min(1).max(6),
    summary: z.string(),
    githubRepo: z
      .string()
      .nullish()
      .transform((v) => v?.trim() || undefined)
      .pipe(z.string().regex(GITHUB_REPO_RE).optional()),
    pros: z
      .array(z.string().nullish())
      .nullish()
      .transform((items) => (items ?? []).map((item) => item?.trim() ?? '').filter(Boolean)),
    cons: z
      .array(z.string().nullish())
      .nullish()
      .transform((items) => (items ?? []).map((item) => item?.trim() ?? '').filter(Boolean)),
    subtitle: z.string().nullish().transform((v) => v?.trim() || undefined),
    year: z
      .union([z.string(), z.number()])
      .nullish()
      .transform((v) => {
        if (v == null) return undefined;
        const normalized = String(v).trim();
        return normalized || undefined;
      })
      .pipe(z.string().regex(/^\d{4}$/).optional()),
    role: z.string().nullish().transform((v) => v?.trim() || undefined),
    stack: z.string().nullish().transform((v) => v?.trim() || undefined),
    status: z.string().nullish().transform((v) => v?.trim() || undefined),
    linkUrl: z
      .string()
      .nullish()
      .transform((v) => v?.trim() || undefined)
      .pipe(z.string().regex(/^(?:https?:\/\/|\/(?!\/))/).optional()),
    linkLabel: z.string().nullish().transform((v) => v?.trim() || undefined),
    order: z.number().int().positive().nullish(),
    draft: z.boolean().nullish().transform((v) => Boolean(v)),
  }),
});

export const collections = { articles, projects };
