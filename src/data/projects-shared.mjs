import { SITE_COPYRIGHT_YEAR } from './bamboo-shared.mjs';

/** Matches explicit public `huiyeo/<repo>` coordinates allowed for GitHub sync. */
export const GITHUB_REPO_RE = /^huiyeo\/[A-Za-z0-9._-]+$/;

/** Matches GitHub URLs strictly scoped to the `huiyeo` namespace. */
export const ALLOWED_URL_RE = /^https:\/\/github\.com\/huiyeo\//;

/** Matches email-like PII strings disallowed in non-URL snapshot fields. */
export const EMAIL_PII_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/;

/** Matches YYYY-MM-DD calendar dates used in snapshot metadata. */
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/** Matches UTC ISO-8601 timestamps stored in `syncedAt`. */
const ISO_DATETIME_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/;

/** Matches 4-digit calendar years. */
const YEAR_RE = /^\d{4}$/;

/** Case-insensitive suffixes explicitly excluded from downloadable release assets. */
export const EXCLUDED_ASSET_EXTENSIONS = Object.freeze([
  '.sha256',
  '.sig',
  '.asc',
  '.pdb',
  '.map',
  '.blockmap',
  '.txt',
]);

/** @type {ReadonlyMap<string, { kind: 'installer' | 'archive'; priority: number }>} */
const SINGLE_EXTENSION_RULES = new Map([
  ['.exe', { kind: 'installer', priority: 0 }],
  ['.msi', { kind: 'installer', priority: 0 }],
  ['.dmg', { kind: 'installer', priority: 1 }],
  ['.pkg', { kind: 'installer', priority: 1 }],
  ['.appimage', { kind: 'installer', priority: 1 }],
  ['.deb', { kind: 'installer', priority: 1 }],
  ['.zip', { kind: 'archive', priority: 2 }],
  ['.7z', { kind: 'archive', priority: 2 }],
]);

const SNAPSHOT_TOP_KEYS = new Set(['schemaVersion', 'syncedAt', 'repos']);
const REPO_SNAPSHOT_KEYS = new Set([
  'repo',
  'htmlUrl',
  'primaryLanguage',
  'licenseSpdx',
  'isArchived',
  'pushedAt',
  'latestRelease',
]);
const RELEASE_SNAPSHOT_KEYS = new Set(['tagName', 'publishedAt', 'htmlUrl', 'assets']);
const ASSET_SNAPSHOT_KEYS = new Set(['name', 'downloadUrl', 'size', 'kind']);
const URL_FIELD_KEYS = new Set(['htmlUrl', 'downloadUrl']);

/**
 * @typedef {'installer' | 'archive'} SyncedAssetKind
 *
 * @typedef {object} SyncedAsset
 * @property {string} name
 * @property {string} downloadUrl
 * @property {number} size
 * @property {SyncedAssetKind} kind
 *
 * @typedef {object} SyncedRelease
 * @property {string} tagName
 * @property {string} publishedAt
 * @property {string} htmlUrl
 * @property {SyncedAsset[]} assets
 *
 * @typedef {object} SyncedRepoSnapshot
 * @property {string} repo
 * @property {string} htmlUrl
 * @property {string | null} primaryLanguage
 * @property {string | null} licenseSpdx
 * @property {boolean} isArchived
 * @property {string} pushedAt
 * @property {SyncedRelease | null} latestRelease
 *
 * @typedef {object} GithubProjectsSnapshot
 * @property {1} schemaVersion
 * @property {string | null} syncedAt
 * @property {Record<string, SyncedRepoSnapshot>} repos
 *
 * @typedef {object} PrimaryDownload
 * @property {string} downloadUrl
 * @property {string | null} name
 * @property {number | null} size
 * @property {SyncedAssetKind | 'release-page'} kind
 *
 * @typedef {'tool' | 'showcase'} ProjectArchetype
 *
 * @typedef {object} ProjectFrontmatterInput
 * @property {string} [title]
 * @property {string} [foldedTitle]
 * @property {string} [summary]
 * @property {string | null} [subtitle]
 * @property {string | null} [githubRepo]
 * @property {Array<string | { item?: string } | null | undefined> | null} [pros]
 * @property {Array<string | { item?: string } | null | undefined> | null} [cons]
 * @property {string | number | null} [year]
 * @property {string | null} [role]
 * @property {string | null} [stack]
 * @property {string | null} [status]
 * @property {string | null} [linkUrl]
 * @property {string | null} [linkLabel]
 * @property {number | null} [order]
 * @property {boolean | null} [draft]
 *
 * @typedef {object} NormalizedProject
 * @property {string} title
 * @property {string} foldedTitle
 * @property {string} summary
 * @property {string | undefined} subtitle
 * @property {string | undefined} githubRepo
 * @property {string | undefined} githubRepoKey
 * @property {ProjectArchetype} archetype
 * @property {string[]} pros
 * @property {string[]} cons
 * @property {string | undefined} year
 * @property {string | undefined} role
 * @property {string | undefined} stack
 * @property {string | undefined} status
 * @property {string | undefined} linkUrl
 * @property {string | undefined} linkLabel
 * @property {number | undefined} order
 * @property {boolean} draft
 * @property {SyncedRepoSnapshot | null} snapshot
 * @property {boolean} isSynced
 * @property {boolean} isArchived
 * @property {string | undefined} primaryLanguage
 * @property {string | undefined} licenseSpdx
 * @property {SyncedRelease | null} latestRelease
 * @property {string | undefined} releaseTag
 * @property {string | undefined} releaseDate
 * @property {string | undefined} displayVersion
 * @property {string} displayYear
 * @property {string | undefined} displayStack
 * @property {string | undefined} displayStatus
 * @property {string | undefined} repoUrl
 * @property {string | undefined} releasesUrl
 * @property {PrimaryDownload | null} primaryDownload
 */

/**
 * Canonicalize a `huiyeo/<repo>` identifier to its lowercase snapshot map key.
 * @param {string | null | undefined} repo
 * @returns {string}
 */
export function normalizeRepoKey(repo) {
  return typeof repo === 'string' ? repo.trim().toLowerCase() : '';
}

/**
 * Normalize a GitHub license SPDX identifier; `"NOASSERTION"` and `"NONE"` collapse to `null`.
 * @param {string | null | undefined} spdxId
 * @returns {string | null}
 */
export function normalizeLicenseSpdx(spdxId) {
  if (typeof spdxId !== 'string') return null;
  const trimmed = spdxId.trim();
  if (!trimmed) return null;
  const upper = trimmed.toUpperCase();
  if (upper === 'NOASSERTION' || upper === 'NONE') return null;
  return trimmed;
}

/**
 * Classify a release asset filename into installer/archive priority or `null` if excluded/unsupported.
 * Checks `.tar.gz` before single-suffix rules and rejects excluded metadata/checksum extensions.
 * @param {string | null | undefined} name
 * @returns {{ kind: SyncedAssetKind; priority: number; extension: string } | null}
 */
export function classifyAsset(name) {
  if (typeof name !== 'string') return null;
  const lower = name.trim().toLowerCase();
  if (!lower) return null;

  for (const excluded of EXCLUDED_ASSET_EXTENSIONS) {
    if (lower.endsWith(excluded)) return null;
  }

  if (lower.endsWith('.tar.gz')) {
    return { kind: 'archive', priority: 2, extension: '.tar.gz' };
  }

  const dotIdx = lower.lastIndexOf('.');
  if (dotIdx <= 0) return null;
  const ext = lower.slice(dotIdx);
  const rule = SINGLE_EXTENSION_RULES.get(ext);
  if (!rule) return null;

  return { kind: rule.kind, priority: rule.priority, extension: ext };
}

/**
 * Deterministically sort two release assets by extension tier priority, then filename.
 * @param {Pick<SyncedAsset, 'name'>} a
 * @param {Pick<SyncedAsset, 'name'>} b
 * @returns {number}
 */
export function compareAssets(a, b) {
  const prioA = classifyAsset(a.name)?.priority ?? Number.POSITIVE_INFINITY;
  const prioB = classifyAsset(b.name)?.priority ?? Number.POSITIVE_INFINITY;
  if (prioA !== prioB) return prioA - prioB;
  return a.name.localeCompare(b.name);
}

/**
 * Format a byte count for display (e.g. `12.4 MB`, `840 KB`), or `null` for invalid values.
 * @param {number | null | undefined} bytes
 * @returns {string | null}
 */
export function formatAssetSize(bytes) {
  if (typeof bytes !== 'number' || !Number.isFinite(bytes) || bytes < 0) return null;
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb >= 100 ? Math.round(kb) : Number(kb.toFixed(1))} KB`;
  const mb = kb / 1024;
  if (mb < 1024) return `${mb >= 100 ? Math.round(mb) : Number(mb.toFixed(1))} MB`;
  const gb = mb / 1024;
  return `${Number(gb.toFixed(2))} GB`;
}

/**
 * Select the primary download target for a synced release, falling back to the release page when no assets match.
 * @param {SyncedRelease | null | undefined} latestRelease
 * @returns {PrimaryDownload | null}
 */
export function selectPrimaryDownload(latestRelease) {
  if (!latestRelease) return null;
  const matching = Array.isArray(latestRelease.assets)
    ? latestRelease.assets.filter((asset) => asset && classifyAsset(asset.name) !== null)
    : [];

  if (matching.length > 0) {
    const [best] = [...matching].sort(compareAssets);
    return {
      downloadUrl: best.downloadUrl,
      name: best.name,
      size: best.size,
      kind: best.kind,
    };
  }

  return {
    downloadUrl: latestRelease.htmlUrl,
    name: null,
    size: null,
    kind: 'release-page',
  };
}

/**
 * Parse a simple YAML scalar value (quoted or unquoted, stripping trailing comments on unquoted values).
 * @param {string} raw
 * @returns {string}
 */
function parseYamlScalar(raw) {
  const trimmed = raw.trim();
  if (!trimmed) return '';

  const quote = trimmed[0];
  if ((quote === '"' || quote === "'") && trimmed.length >= 2) {
    let end = -1;
    for (let i = 1; i < trimmed.length; i += 1) {
      if (quote === '"' && trimmed[i] === '\\') {
        i += 1;
        continue;
      }
      if (quote === "'" && trimmed[i] === "'" && trimmed[i + 1] === "'") {
        i += 1;
        continue;
      }
      if (trimmed[i] === quote) {
        end = i;
        break;
      }
    }
    if (end !== -1) {
      const inner = trimmed.slice(1, end);
      return quote === "'" ? inner.replaceAll("''", "'") : inner.replace(/\\(["\\])/g, '$1');
    }
  }

  const commentIdx = trimmed.search(/\s+#/);
  return (commentIdx === -1 ? trimmed : trimmed.slice(0, commentIdx)).trim();
}

/**
 * Extract `draft` and `githubRepo` from the opening YAML frontmatter block (`---`) of a Markdown file.
 * Handles LF/CRLF line endings and quoted or unquoted scalars without external dependencies.
 * @param {string} markdownContent
 * @returns {{ draft: boolean; githubRepo: string | undefined }}
 */
export function extractProjectFrontmatter(markdownContent) {
  if (typeof markdownContent !== 'string') {
    return { draft: false, githubRepo: undefined };
  }

  const normalized = markdownContent.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  const lines = normalized.split('\n');
  if (lines.length < 2 || lines[0].trim() !== '---') {
    return { draft: false, githubRepo: undefined };
  }

  let endLine = -1;
  for (let i = 1; i < lines.length; i += 1) {
    const trimmed = lines[i].trim();
    if (trimmed === '---' || trimmed === '...') {
      endLine = i;
      break;
    }
  }
  if (endLine === -1) {
    return { draft: false, githubRepo: undefined };
  }

  let draft = false;
  /** @type {string | undefined} */
  let githubRepo;

  for (let i = 1; i < endLine; i += 1) {
    const line = lines[i];
    if (!line || /^\s/.test(line) || line.trimStart().startsWith('#')) continue;

    const colonIdx = line.indexOf(':');
    if (colonIdx <= 0) continue;

    const key = line.slice(0, colonIdx).trim();
    const rawValue = line.slice(colonIdx + 1);

    if (key === 'draft') {
      const val = parseYamlScalar(rawValue).toLowerCase();
      draft = val === 'true';
    } else if (key === 'githubRepo') {
      const val = parseYamlScalar(rawValue);
      const lower = val.toLowerCase();
      githubRepo = !val || lower === 'null' || val === '~' ? undefined : val;
    }
  }

  return { draft, githubRepo };
}

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>}
 */
function isPlainObject(value) {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/**
 * @param {Record<string, unknown>} obj
 * @param {Set<string>} allowedKeys
 * @param {string} path
 * @param {string[]} errors
 */
function checkAllowedKeys(obj, allowedKeys, path, errors) {
  for (const key of Object.keys(obj)) {
    if (!allowedKeys.has(key)) {
      errors.push(`${path}: unexpected key "${key}"`);
    }
  }
  for (const key of allowedKeys) {
    if (!Object.prototype.hasOwnProperty.call(obj, key)) {
      errors.push(`${path}: missing required key "${key}"`);
    }
  }
}

/**
 * @param {unknown} value
 * @param {string} path
 * @param {string | null} keyName
 * @param {string[]} errors
 */
function checkEmailPii(value, path, keyName, errors) {
  if (typeof value === 'string') {
    if (keyName && URL_FIELD_KEYS.has(keyName)) return;
    if (EMAIL_PII_RE.test(value)) {
      errors.push(`${path}: email-like PII detected in non-URL field`);
    }
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, idx) => checkEmailPii(item, `${path}[${idx}]`, null, errors));
    return;
  }
  if (isPlainObject(value)) {
    for (const [k, v] of Object.entries(value)) {
      checkEmailPii(v, `${path}.${k}`, k, errors);
    }
  }
}

/**
 * Validate a GitHub projects snapshot against the strict key allowlist, repository allowlist,
 * `huiyeo` URL scope, asset classification rules, and non-URL email PII guard.
 * @param {unknown} snapshot
 * @param {Iterable<string> | null} [allowlist]
 * @returns {{ ok: boolean; errors: string[] }}
 */
export function validateSnapshot(snapshot, allowlist = null) {
  /** @type {string[]} */
  const errors = [];

  if (!isPlainObject(snapshot)) {
    return { ok: false, errors: ['snapshot: must be a plain object'] };
  }

  checkAllowedKeys(snapshot, SNAPSHOT_TOP_KEYS, 'snapshot', errors);

  if (snapshot.schemaVersion !== 1) {
    errors.push(`snapshot.schemaVersion: expected 1, got ${JSON.stringify(snapshot.schemaVersion)}`);
  }

  if (snapshot.syncedAt !== null) {
    if (
      typeof snapshot.syncedAt !== 'string' ||
      !ISO_DATETIME_RE.test(snapshot.syncedAt) ||
      Number.isNaN(Date.parse(snapshot.syncedAt))
    ) {
      errors.push('snapshot.syncedAt: must be null or a valid UTC ISO-8601 timestamp');
    }
  }

  /** @type {Set<string> | null} */
  let normalizedAllowlist = null;
  if (allowlist !== null && allowlist !== undefined) {
    normalizedAllowlist = new Set();
    for (const rawRepo of allowlist) {
      if (typeof rawRepo !== 'string' || !GITHUB_REPO_RE.test(rawRepo.trim())) {
        errors.push(`allowlist: invalid repository coordinate "${String(rawRepo)}"`);
      } else {
        normalizedAllowlist.add(normalizeRepoKey(rawRepo));
      }
    }
  }

  if (!isPlainObject(snapshot.repos)) {
    errors.push('snapshot.repos: must be a plain object');
  } else {
    for (const [key, entry] of Object.entries(snapshot.repos)) {
      const repoPath = `snapshot.repos["${key}"]`;
      if (key !== key.toLowerCase()) {
        errors.push(`${repoPath}: repo key must be lowercase`);
      }
      if (!GITHUB_REPO_RE.test(key)) {
        errors.push(`${repoPath}: repo key must match ${GITHUB_REPO_RE}`);
      }
      if (normalizedAllowlist && !normalizedAllowlist.has(key)) {
        errors.push(`${repoPath}: repo is not in the published projects allowlist`);
      }

      if (!isPlainObject(entry)) {
        errors.push(`${repoPath}: must be a plain object`);
        continue;
      }

      if ('private' in entry && entry.private !== false) {
        errors.push(`${repoPath}: private repositories are forbidden`);
      }
      if ('disabled' in entry && entry.disabled) {
        errors.push(`${repoPath}: disabled repositories are forbidden`);
      }

      checkAllowedKeys(entry, REPO_SNAPSHOT_KEYS, repoPath, errors);

      if (typeof entry.repo !== 'string' || !GITHUB_REPO_RE.test(entry.repo)) {
        errors.push(`${repoPath}.repo: must match ${GITHUB_REPO_RE}`);
      } else if (entry.repo.toLowerCase() !== key) {
        errors.push(`${repoPath}.repo: lowercase value "${entry.repo.toLowerCase()}" must match key "${key}"`);
      }

      if (typeof entry.htmlUrl !== 'string' || !ALLOWED_URL_RE.test(entry.htmlUrl)) {
        errors.push(`${repoPath}.htmlUrl: must start with https://github.com/huiyeo/`);
      } else if (entry.htmlUrl.toLowerCase() !== `https://github.com/${key}`) {
        errors.push(`${repoPath}.htmlUrl: must match https://github.com/${key}`);
      }

      if (entry.primaryLanguage !== null && (typeof entry.primaryLanguage !== 'string' || !entry.primaryLanguage.trim())) {
        errors.push(`${repoPath}.primaryLanguage: must be null or a non-empty string`);
      }

      if (entry.licenseSpdx !== null) {
        if (typeof entry.licenseSpdx !== 'string' || !entry.licenseSpdx.trim()) {
          errors.push(`${repoPath}.licenseSpdx: must be null or a non-empty string`);
        } else if (normalizeLicenseSpdx(entry.licenseSpdx) === null) {
          errors.push(`${repoPath}.licenseSpdx: "${entry.licenseSpdx}" must be normalized to null`);
        }
      }

      if (typeof entry.isArchived !== 'boolean') {
        errors.push(`${repoPath}.isArchived: must be a boolean`);
      }

      if (typeof entry.pushedAt !== 'string' || !ISO_DATE_RE.test(entry.pushedAt)) {
        errors.push(`${repoPath}.pushedAt: must be YYYY-MM-DD`);
      }

      if (entry.latestRelease !== null) {
        const relPath = `${repoPath}.latestRelease`;
        if (!isPlainObject(entry.latestRelease)) {
          errors.push(`${relPath}: must be null or a plain object`);
        } else {
          const rel = entry.latestRelease;
          checkAllowedKeys(rel, RELEASE_SNAPSHOT_KEYS, relPath, errors);

          if (typeof rel.tagName !== 'string' || !rel.tagName.trim()) {
            errors.push(`${relPath}.tagName: must be a non-empty string`);
          }
          if (typeof rel.publishedAt !== 'string' || !ISO_DATE_RE.test(rel.publishedAt)) {
            errors.push(`${relPath}.publishedAt: must be YYYY-MM-DD`);
          }
          if (typeof rel.htmlUrl !== 'string' || !ALLOWED_URL_RE.test(rel.htmlUrl)) {
            errors.push(`${relPath}.htmlUrl: must start with https://github.com/huiyeo/`);
          }
          if (!Array.isArray(rel.assets)) {
            errors.push(`${relPath}.assets: must be an array`);
          } else {
            rel.assets.forEach((asset, idx) => {
              const assetPath = `${relPath}.assets[${idx}]`;
              if (!isPlainObject(asset)) {
                errors.push(`${assetPath}: must be a plain object`);
                return;
              }
              checkAllowedKeys(asset, ASSET_SNAPSHOT_KEYS, assetPath, errors);
              const classified = typeof asset.name === 'string' ? classifyAsset(asset.name) : null;
              if (!classified) {
                errors.push(`${assetPath}.name: unsupported or excluded asset "${String(asset.name)}"`);
              } else if (asset.kind !== classified.kind) {
                errors.push(`${assetPath}.kind: expected "${classified.kind}", got "${String(asset.kind)}"`);
              }
              if (typeof asset.downloadUrl !== 'string' || !ALLOWED_URL_RE.test(asset.downloadUrl)) {
                errors.push(`${assetPath}.downloadUrl: must start with https://github.com/huiyeo/`);
              }
              if (typeof asset.size !== 'number' || !Number.isInteger(asset.size) || asset.size < 0) {
                errors.push(`${assetPath}.size: must be a non-negative integer`);
              }
            });
          }
        }
      }
    }
  }

  checkEmailPii(snapshot, 'snapshot', null, errors);

  return { ok: errors.length === 0, errors };
}

/**
 * Look up a single repository snapshot using its canonical lowercase key.
 * @param {GithubProjectsSnapshot | null | undefined} snapshot
 * @param {string | null | undefined} githubRepo
 * @returns {SyncedRepoSnapshot | null}
 */
export function lookupRepoSnapshot(snapshot, githubRepo) {
  const key = normalizeRepoKey(githubRepo);
  if (!key || !snapshot || !isPlainObject(snapshot.repos)) return null;
  return snapshot.repos[key] ?? null;
}

/**
 * @param {unknown} value
 * @returns {string | undefined}
 */
function cleanText(value) {
  if (typeof value === 'string') {
    const trimmed = value.trim();
    return trimmed || undefined;
  }
  if (typeof value === 'number' && Number.isFinite(value)) {
    return String(value);
  }
  return undefined;
}

/**
 * @param {unknown} value
 * @returns {string[]}
 */
function cleanStringList(value) {
  if (!Array.isArray(value)) return [];
  /** @type {string[]} */
  const out = [];
  for (const item of value) {
    if (typeof item === 'string') {
      const trimmed = item.trim();
      if (trimmed) out.push(trimmed);
    } else if (isPlainObject(item) && typeof item.item === 'string') {
      const trimmed = item.item.trim();
      if (trimmed) out.push(trimmed);
    }
  }
  return out;
}

/**
 * @param {string | null | undefined} isoDate
 * @returns {string | undefined}
 */
function yearFromIsoDate(isoDate) {
  if (typeof isoDate !== 'string') return undefined;
  const candidate = isoDate.slice(0, 4);
  return YEAR_RE.test(candidate) ? candidate : undefined;
}

/**
 * Normalize flat project frontmatter data together with its optional synced GitHub repo snapshot.
 * Shared by `src/data/content.ts`, `src/admin/preview-template.mjs`, and test helpers.
 * @param {ProjectFrontmatterInput} data
 * @param {SyncedRepoSnapshot | null} [repoSnapshot=null]
 * @returns {NormalizedProject}
 */
export function normalizeProject(data, repoSnapshot = null) {
  const safeData = data ?? {};
  const snapshot = repoSnapshot ?? null;

  const title = cleanText(safeData.title) ?? '';
  const foldedTitle = cleanText(safeData.foldedTitle) ?? '';
  const summary = cleanText(safeData.summary) ?? '';
  const subtitle = cleanText(safeData.subtitle);
  const githubRepo = cleanText(safeData.githubRepo);
  const githubRepoKey = githubRepo ? normalizeRepoKey(githubRepo) : undefined;
  /** @type {ProjectArchetype} */
  const archetype = githubRepo ? 'tool' : 'showcase';
  const pros = cleanStringList(safeData.pros);
  const cons = cleanStringList(safeData.cons);
  const year = cleanText(safeData.year);
  const role = cleanText(safeData.role);
  const stack = cleanText(safeData.stack);
  const status = cleanText(safeData.status);
  const linkUrl = cleanText(safeData.linkUrl);
  const linkLabel = cleanText(safeData.linkLabel);
  const order = typeof safeData.order === 'number' && Number.isFinite(safeData.order) ? safeData.order : undefined;
  const draft = Boolean(safeData.draft);

  const primaryLanguage = cleanText(snapshot?.primaryLanguage);
  const licenseSpdx = normalizeLicenseSpdx(snapshot?.licenseSpdx) ?? undefined;
  const isArchived = Boolean(snapshot?.isArchived);
  const latestRelease = snapshot?.latestRelease ?? null;
  const releaseTag = cleanText(latestRelease?.tagName);
  const releaseDate = cleanText(latestRelease?.publishedAt);

  const displayYear =
    yearFromIsoDate(latestRelease?.publishedAt) ??
    (year && YEAR_RE.test(year) ? year : undefined) ??
    yearFromIsoDate(snapshot?.pushedAt) ??
    String(SITE_COPYRIGHT_YEAR);

  const fallbackStack = [primaryLanguage, licenseSpdx].filter(Boolean).join(' · ') || undefined;
  const displayStack = stack ?? fallbackStack;

  const displayStatus =
    status ?? (isArchived ? '已归档' : undefined) ?? releaseTag ?? (githubRepo ? '开源中' : undefined);

  const repoUrl = cleanText(snapshot?.htmlUrl) ?? (githubRepo ? `https://github.com/${githubRepo}` : undefined);
  const releasesUrl = repoUrl ? `${repoUrl}/releases` : undefined;
  const primaryDownload = selectPrimaryDownload(latestRelease);

  return {
    title,
    foldedTitle,
    summary,
    subtitle,
    githubRepo,
    githubRepoKey,
    archetype,
    pros,
    cons,
    year,
    role,
    stack,
    status,
    linkUrl,
    linkLabel,
    order,
    draft,
    snapshot,
    isSynced: Boolean(snapshot),
    isArchived,
    primaryLanguage,
    licenseSpdx,
    latestRelease,
    releaseTag,
    releaseDate,
    displayVersion: releaseTag,
    displayYear,
    displayStack,
    displayStatus,
    repoUrl,
    releasesUrl,
    primaryDownload,
  };
}

/**
 * Deterministic project sort comparator:
 * `order` asc (pinned first) -> `displayYear` desc -> `latestRelease.publishedAt` desc -> `id` asc.
 * @param {{ id?: string; order?: number | null; displayYear: string; latestRelease?: { publishedAt?: string } | null }} a
 * @param {{ id?: string; order?: number | null; displayYear: string; latestRelease?: { publishedAt?: string } | null }} b
 * @returns {number}
 */
export function compareProjects(a, b) {
  const orderA = a.order ?? Number.POSITIVE_INFINITY;
  const orderB = b.order ?? Number.POSITIVE_INFINITY;
  if (orderA !== orderB) return orderA - orderB;

  const yearDiff = String(b.displayYear ?? '').localeCompare(String(a.displayYear ?? ''));
  if (yearDiff !== 0) return yearDiff;

  const releaseA = a.latestRelease?.publishedAt ?? '';
  const releaseB = b.latestRelease?.publishedAt ?? '';
  const releaseDiff = releaseB.localeCompare(releaseA);
  if (releaseDiff !== 0) return releaseDiff;

  return String(a.id ?? '').localeCompare(String(b.id ?? ''));
}
