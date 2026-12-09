import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { getPublishedArticles } from '../data/content';
import { site } from '../data/site';

export async function GET(context: APIContext) {
  const articles = await getPublishedArticles();

  return rss({
    title: site.title,
    description: site.description,
    site: context.site ?? site.baseUrl,
    customData: '<language>zh-CN</language>',
    items: articles.map((article) => ({
      title: article.data.title,
      description: article.data.summary,
      pubDate: new Date(`${article.data.date}T00:00:00+08:00`),
      link: `/articles/${article.id}/`,
      categories: [article.data.category],
    })),
  });
}
