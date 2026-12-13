import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { getPublishedArticles } from '../data/content';
import { site } from '../data/site';
import { renderRssContent } from '../plugins/rss-markdown.mjs';

export async function GET(context: APIContext) {
  const articles = await getPublishedArticles();
  const siteUrl = context.site ?? site.baseUrl;

  return rss({
    title: site.title,
    description: site.description,
    site: siteUrl,
    customData: '<language>zh-CN</language>',
    items: articles.map((article) => ({
      title: article.data.title,
      description: article.data.summary,
      content: renderRssContent(article.body, siteUrl),
      pubDate: new Date(`${article.data.date}T00:00:00+08:00`),
      link: `/articles/${article.id}/`,
      categories: [article.data.category],
    })),
  });
}
