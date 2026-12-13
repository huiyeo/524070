import { getCollection } from 'astro:content';
import type { CollectionEntry } from 'astro:content';

/** Maximum number of published articles shown in the homepage Growing Culm section. */
export const HOME_CULM_LIMIT = 5;

/** Maximum total bamboo slats (published projects + trailing WIP placeholders) shown on the homepage. */
export const HOME_SLATS_LIMIT = 5;

type Pinnable = { readonly order?: number | null };

function byPinThen<T extends { id: string; data: Pinnable }>(recency: (entry: T) => string) {
  return (a: T, b: T): number =>
    (a.data.order ?? Infinity) - (b.data.order ?? Infinity) ||
    recency(b).localeCompare(recency(a)) ||
    a.id.localeCompare(b.id);
}

/** Published (non-draft) articles: pinned `order` ascending first, then newest `date` first. */
export async function getPublishedArticles(): Promise<CollectionEntry<'articles'>[]> {
  return (await getCollection('articles', ({ data }) => !data.draft)).sort(
    byPinThen<CollectionEntry<'articles'>>((entry) => entry.data.date),
  );
}

/** Published (non-draft) projects: pinned `order` ascending first, then newest `year` first. */
export async function getPublishedProjects(): Promise<CollectionEntry<'projects'>[]> {
  return (await getCollection('projects', ({ data }) => !data.draft)).sort(
    byPinThen<CollectionEntry<'projects'>>((entry) => entry.data.year),
  );
}
