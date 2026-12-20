#!/usr/bin/env node
import { mkdir, readdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  ALLOWED_URL_RE,
  GITHUB_REPO_RE,
  classifyAsset,
  compareAssets,
  extractProjectFrontmatter,
  normalizeLicenseSpdx,
  normalizeRepoKey,
  validateSnapshot,
} from '../src/data/projects-shared.mjs';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const DEFAULT_PROJECTS_DIR = path.join(REPO_ROOT, 'src', 'content', 'projects');
const DEFAULT_SNAPSHOT_PATH = path.join(REPO_ROOT, 'src', 'data', 'github-projects.snapshot.json');
const DEFAULT_API_BASE_URL = 'https://api.github.com';
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/**
 * Parse CLI arguments for `--projects-dir`, `--snapshot-path`, and `--check`.
 * @param {string[]} argv
 */
function parseArgs(argv) {
  let projectsDir = DEFAULT_PROJECTS_DIR;
  let snapshotPath = DEFAULT_SNAPSHOT_PATH;
  let checkOnly = false;

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--check') {
      checkOnly = true;
    } else if (arg === '--projects-dir') {
      const value = argv[i + 1];
      if (!value || value.startsWith('--')) {
        throw new Error('Missing value for --projects-dir');
      }
      projectsDir = path.resolve(value);
      i += 1;
    } else if (arg.startsWith('--projects-dir=')) {
      const value = arg.slice('--projects-dir='.length);
      if (!value) throw new Error('Missing value for --projects-dir');
      projectsDir = path.resolve(value);
    } else if (arg === '--snapshot-path') {
      const value = argv[i + 1];
      if (!value || value.startsWith('--')) {
        throw new Error('Missing value for --snapshot-path');
      }
      snapshotPath = path.resolve(value);
      i += 1;
    } else if (arg.startsWith('--snapshot-path=')) {
      const value = arg.slice('--snapshot-path='.length);
      if (!value) throw new Error('Missing value for --snapshot-path');
      snapshotPath = path.resolve(value);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  return { projectsDir, snapshotPath, checkOnly };
}

/**
 * Recursively collect Markdown file paths under `dir`, sorted by relative path.
 * @param {string} dir
 * @returns {Promise<string[]>}
 */
async function listMarkdownFiles(dir) {
  const dirStat = await stat(dir).catch(() => null);
  if (!dirStat || !dirStat.isDirectory()) {
    throw new Error(`Projects directory does not exist: ${dir}`);
  }

  /** @type {string[]} */
  const files = [];
  /** @param {string} current */
  async function walk(current) {
    const entries = await readdir(current, { withFileTypes: true });
    entries.sort((a, b) => a.name.localeCompare(b.name));
    for (const entry of entries) {
      const fullPath = path.join(current, entry.name);
      if (entry.isDirectory()) {
        await walk(fullPath);
      } else if (entry.isFile() && entry.name.endsWith('.md')) {
        files.push(fullPath);
      }
    }
  }

  await walk(dir);
  return files;
}

/**
 * Scan non-draft project Markdown files and return the deduplicated, sorted `huiyeo/<repo>` allowlist.
 * @param {string} projectsDir
 * @returns {Promise<Array<{ key: string; repo: string }>>}
 */
async function collectAllowlist(projectsDir) {
  const mdFiles = await listMarkdownFiles(projectsDir);
  /** @type {Map<string, string>} */
  const byKey = new Map();

  for (const filePath of mdFiles) {
    const content = await readFile(filePath, 'utf8');
    const { draft, githubRepo } = extractProjectFrontmatter(content);
    if (draft || !githubRepo) continue;

    if (!GITHUB_REPO_RE.test(githubRepo)) {
      throw new Error(`Invalid githubRepo "${githubRepo}" in ${filePath}; expected ${GITHUB_REPO_RE}`);
    }
    const key = normalizeRepoKey(githubRepo);
    if (!byKey.has(key)) {
      byKey.set(key, githubRepo);
    }
  }

  return [...byKey.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, repo]) => ({ key, repo }));
}

/**
 * Deterministic JSON serializer with recursively sorted object keys for semantic diffing.
 * @param {unknown} value
 * @returns {string}
 */
function stableStringify(value) {
  if (Array.isArray(value)) {
    return `[${value.map((item) => stableStringify(item)).join(',')}]`;
  }
  if (typeof value === 'object' && value !== null) {
    const record = /** @type {Record<string, unknown>} */ (value);
    const keys = Object.keys(record).sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${stableStringify(record[k])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

/**
 * Extract a validated `YYYY-MM-DD` date string from a GitHub ISO timestamp.
 * @param {unknown} raw
 * @param {string} fieldName
 * @returns {string}
 */
function parseIsoDate(raw, fieldName) {
  if (typeof raw !== 'string' || raw.length < 10) {
    throw new Error(`Missing or invalid ISO date for ${fieldName}`);
  }
  const datePart = raw.slice(0, 10);
  if (!ISO_DATE_RE.test(datePart) || Number.isNaN(Date.parse(raw))) {
    throw new Error(`Malformed ISO date "${raw}" for ${fieldName}`);
  }
  return datePart;
}

/**
 * Read and parse an existing snapshot JSON file, returning `null` when absent.
 * @param {string} snapshotPath
 * @returns {Promise<unknown | null>}
 */
async function readExistingSnapshot(snapshotPath) {
  try {
    const raw = await readFile(snapshotPath, 'utf8');
    return JSON.parse(raw);
  } catch (err) {
    if (err && typeof err === 'object' && 'code' in err && err.code === 'ENOENT') {
      return null;
    }
    throw err;
  }
}

/**
 * Atomically write JSON content to `targetPath` via a sibling temporary file.
 * @param {string} targetPath
 * @param {unknown} payload
 */
async function writeJsonAtomic(targetPath, payload) {
  await mkdir(path.dirname(targetPath), { recursive: true });
  const tmpPath = `${targetPath}.tmp.${process.pid}.${Date.now()}`;
  const serialized = `${JSON.stringify(payload, null, 2)}\n`;
  try {
    await writeFile(tmpPath, serialized, 'utf8');
    await rename(tmpPath, targetPath);
  } catch (err) {
    await unlink(tmpPath).catch(() => {});
    throw err;
  }
}

/**
 * Build standard GitHub REST API request headers.
 * @param {string | undefined} token
 * @returns {Record<string, string>}
 */
function buildHeaders(token) {
  /** @type {Record<string, string>} */
  const headers = {
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    'User-Agent': '524070-sync-github-projects',
  };
  if (token && token.trim()) {
    headers.Authorization = `Bearer ${token.trim()}`;
  }
  return headers;
}

/**
 * Fetch a GitHub REST JSON endpoint; optionally accept HTTP 404 as `{ status: 404, data: null }`.
 * @param {string} url
 * @param {Record<string, string>} headers
 * @param {{ allow404?: boolean }} [options]
 */
async function fetchGitHubJson(url, headers, { allow404 = false } = {}) {
  const response = await fetch(url, { headers });
  const rateLimitRemaining = response.headers.get('x-ratelimit-remaining');

  if (allow404 && response.status === 404) {
    return { status: 404, data: null, rateLimitRemaining };
  }
  if (!response.ok) {
    const bodySnippet = (await response.text().catch(() => '')).slice(0, 200);
    throw new Error(`GitHub API request failed (${response.status}) for ${url}: ${bodySnippet}`);
  }

  const data = await response.json();
  return { status: response.status, data, rateLimitRemaining };
}

/**
 * Project a single repository + optional latest release payload into a strict allowlisted snapshot entry.
 * Fails closed on private, disabled, or cross-namespace responses.
 * @param {string} expectedKey
 * @param {any} repoPayload
 * @param {any | null} releasePayload
 */
function projectRepoSnapshot(expectedKey, repoPayload, releasePayload) {
  if (!repoPayload || typeof repoPayload !== 'object') {
    throw new Error(`${expectedKey}: empty repository payload`);
  }
  if (repoPayload.private !== false) {
    throw new Error(`${expectedKey}: refusing non-public repository (private=${String(repoPayload.private)})`);
  }
  if (repoPayload.disabled) {
    throw new Error(`${expectedKey}: refusing disabled repository`);
  }

  const fullName = typeof repoPayload.full_name === 'string' ? repoPayload.full_name.trim() : '';
  if (!GITHUB_REPO_RE.test(fullName) || fullName.toLowerCase() !== expectedKey) {
    throw new Error(`${expectedKey}: unexpected full_name "${fullName}"`);
  }

  const htmlUrl = typeof repoPayload.html_url === 'string' ? repoPayload.html_url.trim() : '';
  if (!ALLOWED_URL_RE.test(htmlUrl) || htmlUrl.toLowerCase() !== `https://github.com/${expectedKey}`) {
    throw new Error(`${expectedKey}: disallowed repository html_url "${htmlUrl}"`);
  }

  const primaryLanguage =
    typeof repoPayload.language === 'string' && repoPayload.language.trim() ? repoPayload.language.trim() : null;
  const licenseSpdx = normalizeLicenseSpdx(repoPayload.license?.spdx_id);
  const isArchived = Boolean(repoPayload.archived);
  const pushedAt = parseIsoDate(repoPayload.pushed_at, `${expectedKey}.pushed_at`);

  /** @type {string[]} */
  const skippedAssets = [];
  let latestRelease = null;

  if (releasePayload !== null) {
    if (!releasePayload || typeof releasePayload !== 'object') {
      throw new Error(`${expectedKey}: malformed release payload`);
    }
    if (releasePayload.draft || releasePayload.prerelease) {
      throw new Error(`${expectedKey}: refusing draft or prerelease from /releases/latest`);
    }

    const tagName = typeof releasePayload.tag_name === 'string' ? releasePayload.tag_name.trim() : '';
    if (!tagName) {
      throw new Error(`${expectedKey}: release missing tag_name`);
    }
    const publishedAt = parseIsoDate(
      releasePayload.published_at ?? releasePayload.created_at,
      `${expectedKey}.latestRelease.published_at`,
    );
    const releaseHtmlUrl = typeof releasePayload.html_url === 'string' ? releasePayload.html_url.trim() : '';
    if (!ALLOWED_URL_RE.test(releaseHtmlUrl)) {
      throw new Error(`${expectedKey}: disallowed release html_url "${releaseHtmlUrl}"`);
    }

    const rawAssets = Array.isArray(releasePayload.assets) ? releasePayload.assets : [];
    const selectedAssets = [];
    for (const rawAsset of rawAssets) {
      const name = typeof rawAsset?.name === 'string' ? rawAsset.name.trim() : '';
      const classified = classifyAsset(name);
      if (!classified) {
        if (name) skippedAssets.push(name);
        continue;
      }

      const downloadUrl =
        typeof rawAsset.browser_download_url === 'string' ? rawAsset.browser_download_url.trim() : '';
      if (!ALLOWED_URL_RE.test(downloadUrl)) {
        throw new Error(`${expectedKey}: disallowed asset download URL "${downloadUrl}" for "${name}"`);
      }
      if (typeof rawAsset.size !== 'number' || !Number.isInteger(rawAsset.size) || rawAsset.size < 0) {
        throw new Error(`${expectedKey}: invalid asset size for "${name}"`);
      }

      selectedAssets.push({
        name,
        downloadUrl,
        size: rawAsset.size,
        kind: classified.kind,
      });
    }

    selectedAssets.sort(compareAssets);
    latestRelease = {
      tagName,
      publishedAt,
      htmlUrl: releaseHtmlUrl,
      assets: selectedAssets,
    };
  }

  return {
    entry: {
      repo: fullName,
      htmlUrl,
      primaryLanguage,
      licenseSpdx,
      isArchived,
      pushedAt,
      latestRelease,
    },
    skippedAssets,
  };
}

/**
 * Offline validation mode (`--check`): validate snapshot schema, allowlist membership, URL scope, and PII rules.
 * @param {string} projectsDir
 * @param {string} snapshotPath
 */
async function runCheck(projectsDir, snapshotPath) {
  const allowlist = await collectAllowlist(projectsDir);
  const allowlistKeys = allowlist.map((item) => item.key);

  const existing = await readExistingSnapshot(snapshotPath);
  if (existing === null) {
    throw new Error(`Snapshot file not found: ${snapshotPath}`);
  }

  const result = validateSnapshot(existing, allowlistKeys);
  if (!result.ok) {
    throw new Error(`Snapshot validation failed:\n- ${result.errors.join('\n- ')}`);
  }

  const repoCount = Object.keys(/** @type {{ repos: Record<string, unknown> }} */ (existing).repos).length;
  console.log(
    `[sync-github-projects] check passed (${repoCount} synced repo(s), ${allowlistKeys.length} allowlisted).`,
  );
}

/**
 * Sync mode: fetch allowlisted public repos & latest releases, validate, and write atomically on semantic diff.
 * @param {string} projectsDir
 * @param {string} snapshotPath
 */
async function runSync(projectsDir, snapshotPath) {
  const allowlist = await collectAllowlist(projectsDir);
  const allowlistKeys = allowlist.map((item) => item.key);
  const existing = await readExistingSnapshot(snapshotPath);
  const existingValid = existing !== null && validateSnapshot(existing, allowlistKeys).ok;
  const existingRepos = existingValid
    ? /** @type {{ repos: Record<string, unknown>; syncedAt: string | null }} */ (existing).repos
    : null;

  /** @type {Record<string, ReturnType<typeof projectRepoSnapshot>['entry']>} */
  const nextRepos = {};

  if (allowlist.length === 0) {
    console.log(JSON.stringify({ event: 'allowlist-empty', syncedRepos: 0 }));
  } else {
    const apiBaseUrl = (process.env.GITHUB_API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/+$/, '');
    const headers = buildHeaders(process.env.GITHUB_TOKEN);

    for (const { key, repo } of allowlist) {
      const repoRes = await fetchGitHubJson(`${apiBaseUrl}/repos/${repo}`, headers);
      const releaseRes = await fetchGitHubJson(`${apiBaseUrl}/repos/${repo}/releases/latest`, headers, {
        allow404: true,
      });

      const { entry, skippedAssets } = projectRepoSnapshot(key, repoRes.data, releaseRes.data);
      nextRepos[key] = entry;

      console.log(
        JSON.stringify({
          repo: entry.repo,
          tagName: entry.latestRelease?.tagName ?? null,
          isArchived: entry.isArchived,
          selectedAssets: (entry.latestRelease?.assets ?? []).map((asset) => asset.name),
          skippedAssets,
          status: entry.latestRelease ? 'synced' : 'no-release',
          rateLimitRemaining: releaseRes.rateLimitRemaining ?? repoRes.rateLimitRemaining ?? null,
        }),
      );
    }
  }

  if (existingRepos !== null && stableStringify(existingRepos) === stableStringify(nextRepos)) {
    const preservedAt = /** @type {{ syncedAt: string | null }} */ (existing).syncedAt;
    console.log(
      JSON.stringify({
        event: 'no-diff',
        syncedAt: preservedAt,
        repoCount: Object.keys(nextRepos).length,
      }),
    );
    return;
  }

  const nextSyncedAt =
    Object.keys(nextRepos).length === 0 && existing === null ? null : new Date().toISOString();

  const nextSnapshot = {
    schemaVersion: 1,
    syncedAt: nextSyncedAt,
    repos: nextRepos,
  };

  const validation = validateSnapshot(nextSnapshot, allowlistKeys);
  if (!validation.ok) {
    throw new Error(`Refusing to write invalid snapshot:\n- ${validation.errors.join('\n- ')}`);
  }

  await writeJsonAtomic(snapshotPath, nextSnapshot);
  console.log(
    JSON.stringify({
      event: 'written',
      syncedAt: nextSnapshot.syncedAt,
      repoCount: Object.keys(nextRepos).length,
    }),
  );
}

async function main() {
  const { projectsDir, snapshotPath, checkOnly } = parseArgs(process.argv.slice(2));
  if (checkOnly) {
    await runCheck(projectsDir, snapshotPath);
  } else {
    await runSync(projectsDir, snapshotPath);
  }
}

main().catch((err) => {
  console.error(`[sync-github-projects] ${err instanceof Error ? err.message : String(err)}`);
  process.exitCode = 1;
});
