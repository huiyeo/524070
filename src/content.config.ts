import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const articles = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/articles' }),
  schema: z.object({
    title: z.string(),
    date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
    category: z.string(),
    summary: z.string(),
    order: z.number().int().positive(),
    readingTime: z.string().optional(),
  }),
});

const projects = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/projects' }),
  schema: z.object({
    title: z.string(),
    subtitle: z.string(),
    summary: z.string(),
    year: z.string(),
    role: z.string(),
    stack: z.string(),
    status: z.string(),
    linkUrl: z.string().optional(),
    linkLabel: z.string().optional(),
    order: z.number().int().positive(),
  }),
});

export const collections = { articles, projects };
