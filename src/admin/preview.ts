import newsreader400 from '@fontsource/newsreader/400.css?inline';
import newsreader500 from '@fontsource/newsreader/500.css?inline';
import newsreader400Italic from '@fontsource/newsreader/400-italic.css?inline';
import plexMono400 from '@fontsource/ibm-plex-mono/400.css?inline';
import plexMono500 from '@fontsource/ibm-plex-mono/500.css?inline';
import tokensCss from '../styles/tokens.css?inline';
import readingCss from '../styles/reading.css?inline';
import projectsCss from '../styles/projects.css?inline';
import previewCss from './preview.css?inline';
import rawSnapshot from '../data/github-projects.snapshot.json';
import type { GithubProjectsSnapshot } from '../data/projects-shared.mjs';
import { buildArticleHtml, buildProjectHtml } from './preview-template.mjs';

const WENKAI_CSS = 'https://cdn.staticfile.net/lxgw-wenkai-screen-webfont/1.7.0/style.min.css';
const PREVIEW_DEBOUNCE_MS = 200;
const githubSnapshot = rawSnapshot as unknown as GithubProjectsSnapshot;

interface ImmutableLike {
  getIn(path: string[]): unknown;
}

interface PreviewProps {
  entry: ImmutableLike;
}

interface ReactLike {
  createElement: (type: string, props: Record<string, unknown>) => unknown;
  useMemo: <T>(factory: () => T, deps: unknown[]) => T;
  useState: <T>(initial: T | (() => T)) => [T, (next: T) => void];
  useEffect: (effect: () => void | (() => void), deps?: unknown[]) => void;
}

interface SveltiaCms {
  React: ReactLike;
  registerPreviewStyle: (style: string, options?: { raw?: boolean }) => void;
  registerPreviewTemplate: (name: string, component: (props: PreviewProps) => unknown) => void;
}

declare global {
  interface Window {
    CMS?: SveltiaCms;
    __bambooPreview?: {
      registered: string[];
      debounceMs?: number;
      css?: string;
      render?: (
        collection: string,
        data: Record<string, unknown>,
        snapshot?: GithubProjectsSnapshot | null,
      ) => string;
      error?: string;
    };
  }
}

type Builder = (data: Record<string, unknown>, snapshot?: GithubProjectsSnapshot | null) => string;

const FIELDS: Record<string, readonly string[]> = {
  articles: ['title', 'date', 'category', 'summary', 'readingTime', 'draft', 'body'],
  projects: [
    'title',
    'foldedTitle',
    'summary',
    'githubRepo',
    'pros',
    'cons',
    'subtitle',
    'year',
    'role',
    'stack',
    'status',
    'linkUrl',
    'linkLabel',
    'draft',
    'body',
  ],
};

const BUILDERS: Record<string, Builder> = {
  articles: (data) => buildArticleHtml(data),
  projects: (data, snapshot) => buildProjectHtml(data, snapshot === undefined ? githubSnapshot : snapshot),
};

// Sveltia injects raw preview styles as a blob: URL, which cannot resolve root-relative @fontsource URLs.
function absolutizeUrls(css: string): string {
  return css.replace(/url\((['"]?)\/(?!\/)/g, `url($1${window.location.origin}/`);
}

function normalizePreviewValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(normalizePreviewValue);
  }
  if (value && typeof value === 'object' && typeof (value as { toJS?: () => unknown }).toJS === 'function') {
    return (value as { toJS: () => unknown }).toJS();
  }
  return value;
}

function readData(entry: ImmutableLike, fields: readonly string[]): Record<string, unknown> {
  const data: Record<string, unknown> = {};
  for (const key of fields) {
    data[key] = normalizePreviewValue(entry.getIn(['data', key]));
  }
  return data;
}

function handlePreviewClick(event: MouseEvent): void {
  const target = event.target as Element | null;
  const doc = target?.ownerDocument;
  if (!target || !doc) return;

  const ref = target.closest<HTMLButtonElement>('.sn-ref');
  if (ref) {
    const num = ref.dataset.sn;
    const view = doc.defaultView;
    const isNarrow = view?.matchMedia('(max-width: 980px)').matches ?? false;
    const isProjectBody = Boolean(ref.closest('.project-body'));
    const inline = doc.getElementById(ref.getAttribute('aria-controls') ?? '');
    if ((isNarrow || isProjectBody) && inline) {
      const open = !inline.classList.contains('open');
      inline.classList.toggle('open', open);
      ref.classList.toggle('active', open);
      ref.setAttribute('aria-expanded', String(open));
    } else if (num) {
      doc.querySelector(`[data-sn-rail="${num}"]`)?.classList.toggle('highlight');
    }
    return;
  }

  const link = target.closest<HTMLAnchorElement>('a[href]');
  if (!link) return;
  const href = link.getAttribute('href') ?? '';
  event.preventDefault();
  if (href.startsWith('#')) {
    doc.getElementById(decodeURIComponent(href.slice(1)))?.scrollIntoView({ block: 'start' });
  } else if (/^https?:\/\//.test(href)) {
    window.open(href, '_blank', 'noopener,noreferrer');
  }
}

function renderSafe(build: Builder, data: Record<string, unknown>): string {
  try {
    return build(data);
  } catch (error) {
    return `<pre class="preview-error">预览渲染失败：${String(error)}</pre>`;
  }
}

function register(cms: SveltiaCms): void {
  const { React } = cms;
  cms.registerPreviewStyle(WENKAI_CSS);
  const siteCss = [newsreader400, newsreader500, newsreader400Italic, plexMono400, plexMono500, tokensCss, readingCss, projectsCss, previewCss]
    .map(absolutizeUrls)
    .join('\n');
  cms.registerPreviewStyle(siteCss, { raw: true });

  const registered: string[] = [];
  for (const [collection, build] of Object.entries(BUILDERS)) {
    const fields = FIELDS[collection];
    const Preview = ({ entry }: PreviewProps) => {
      const data = readData(entry, fields);
      const key = JSON.stringify(data);
      const [debounced, setDebounced] = React.useState(() => ({ key, data }));

      React.useEffect(() => {
        if (key === debounced.key) return;
        const timer = window.setTimeout(() => {
          setDebounced({ key, data });
        }, PREVIEW_DEBOUNCE_MS);
        return () => window.clearTimeout(timer);
      }, [key]);

      const html = React.useMemo(() => renderSafe(build, debounced.data), [debounced.key]);
      return React.createElement('div', {
        className: 'bamboo-preview',
        onClick: handlePreviewClick,
        dangerouslySetInnerHTML: { __html: html },
      });
    };
    cms.registerPreviewTemplate(collection, Preview);
    registered.push(collection);
  }
  window.__bambooPreview = {
    registered,
    debounceMs: PREVIEW_DEBOUNCE_MS,
    css: siteCss,
    render: (collection, data, snapshot) => {
      const build = BUILDERS[collection];
      if (!build) throw new Error(`Unknown collection: ${collection}`);
      return build(data, snapshot);
    },
  };
}

// Primary Sveltia script loads synchronously from jsDelivr; unpkg fallback loads asynchronously.
function whenCmsReady(callback: (cms: SveltiaCms) => void): void {
  const startedAt = Date.now();
  const tick = () => {
    if (window.CMS) {
      callback(window.CMS);
    } else if (Date.now() - startedAt < 30000) {
      window.setTimeout(tick, 100);
    } else {
      window.__bambooPreview = { registered: [], error: 'Sveltia CMS 未加载，预览模板未注册' };
    }
  };
  tick();
}

whenCmsReady((cms) => {
  try {
    register(cms);
  } catch (error) {
    window.__bambooPreview = { registered: [], error: String(error) };
    console.error('[bamboo-preview]', error);
  }
});
