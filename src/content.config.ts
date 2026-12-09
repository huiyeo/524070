import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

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
    subtitle: z.string(),
    foldedTitle: z.string().min(1).max(6),
    summary: z.string(),
    year: z.coerce.string().regex(/^\d{4}$/),
    role: z.string(),
    stack: z.string(),
    status: z.string(),
    linkUrl: z.string().nullish().transform((v) => v?.trim() || undefined),
    linkLabel: z.string().nullish().transform((v) => v?.trim() || undefined),
    order: z.number().int().positive().nullish(),
    draft: z.boolean().nullish().transform((v) => Boolean(v)),
  }),
});

export const collections = { articles, projects };
