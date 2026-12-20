import { getCollection } from 'astro:content';
import type { CollectionEntry } from 'astro:content';
import rawSnapshot from './github-projects.snapshot.json';
import { compareProjects, lookupRepoSnapshot, normalizeProject } from './projects-shared.mjs';
import type { GithubProjectsSnapshot, NormalizedProject } from './projects-shared.mjs';

/** Maximum number of published articles shown in the homepage Growing Culm section. */
export const HOME_CULM_LIMIT = 5;

/** Maximum number of published projects shown as bamboo slats on the homepage. */
export const HOME_SLATS_LIMIT = 5;

const githubSnapshot = rawSnapshot as unknown as GithubProjectsSnapshot;

/** Normalized published project view model wrapping the raw Astro content entry. */
export interface PublishedProject extends NormalizedProject {
  readonly id: string;
  readonly entry: CollectionEntry<'projects'>;
}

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

/** Published (non-draft) projects normalized with synced GitHub snapshot metadata. */
export async function getPublishedProjects(): Promise<PublishedProject[]> {
  const entries = await getCollection('projects', ({ data }) => !data.draft);
  return entries
    .map((entry): PublishedProject => {
      const repoSnapshot = lookupRepoSnapshot(githubSnapshot, entry.data.githubRepo);
      const normalized = normalizeProject(entry.data, repoSnapshot);
      return {
        ...normalized,
        id: entry.id,
        entry,
      };
    })
    .sort(compareProjects);
}
