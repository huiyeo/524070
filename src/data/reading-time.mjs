const CJK_CHAR_RE = /[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]/g;
const LATIN_WORD_RE = /[A-Za-z0-9]+/g;

/**
 * Estimate reading time from Markdown body (CJK chars + Latin/numeric words).
 * Returns undefined when body has no readable words.
 * @param {string | null | undefined} markdownBody
 * @param {number} [wordsPerMinute=350]
 * @returns {string | undefined}
 */
export function estimateReadingTime(markdownBody, wordsPerMinute = 350) {
  if (typeof markdownBody !== 'string' || !markdownBody.trim()) {
    return undefined;
  }

  const stripped = markdownBody
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`]*`/g, ' ')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/\[\^[^\]]+\]/g, ' ')
    .replace(/<[^>]+>/g, ' ');

  const cjkCount = (stripped.match(CJK_CHAR_RE) || []).length;
  const latinCount = (stripped.replace(CJK_CHAR_RE, ' ').match(LATIN_WORD_RE) || []).length;
  const totalWords = cjkCount + latinCount;

  if (totalWords === 0) {
    return undefined;
  }

  const minutes = Math.max(1, Math.ceil(totalWords / wordsPerMinute));
  return `约 ${minutes} 分钟`;
}

/**
 * Resolve display reading time: explicit frontmatter value takes precedence over auto-estimate.
 * @param {string | null | undefined} explicitReadingTime
 * @param {string | null | undefined} markdownBody
 * @returns {string | undefined}
 */
export function resolveReadingTime(explicitReadingTime, markdownBody) {
  if (typeof explicitReadingTime === 'string' && explicitReadingTime.trim()) {
    return explicitReadingTime.trim();
  }
  return estimateReadingTime(markdownBody);
}
