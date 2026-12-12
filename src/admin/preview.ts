// /admin/ 预览接入：把站点样式与“所见即所发”的预览模板注册到 Sveltia CMS。
// Sveltia 在 iframe 中渲染预览，注册后会自动重渲染，因此无需 CMS_MANUAL_INIT。
import newsreader400 from '@fontsource/newsreader/400.css?inline';
import newsreader500 from '@fontsource/newsreader/500.css?inline';
import newsreader400Italic from '@fontsource/newsreader/400-italic.css?inline';
import plexMono400 from '@fontsource/ibm-plex-mono/400.css?inline';
import plexMono500 from '@fontsource/ibm-plex-mono/500.css?inline';
import tokensCss from '../styles/tokens.css?inline';
import readingCss from '../styles/reading.css?inline';
import projectsCss from '../styles/projects.css?inline';
import previewCss from './preview.css?inline';
import { buildArticleHtml, buildProjectHtml } from './preview-template.mjs';

const WENKAI_CSS = 'https://cdn.staticfile.net/lxgw-wenkai-screen-webfont/1.7.0/style.min.css';
const PREVIEW_DEBOUNCE_MS = 200;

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
      render?: (collection: string, data: Record<string, unknown>) => string;
      error?: string;
    };
  }
}

type Builder = (data: Record<string, unknown>) => string;

const FIELDS: Record<string, readonly string[]> = {
  articles: ['title', 'date', 'category', 'summary', 'readingTime', 'draft', 'body'],
  projects: ['title', 'subtitle', 'summary', 'year', 'role', 'stack', 'status', 'linkUrl', 'linkLabel', 'draft', 'body'],
};

const BUILDERS: Record<string, Builder> = {
  articles: buildArticleHtml,
  projects: buildProjectHtml,
};

// 预览样式以 blob: URL 注入 iframe，blob 不能作为相对地址的基准，须把根相对的字体地址补全为绝对地址。
function absolutizeUrls(css: string): string {
  return css.replace(/url\((['"]?)\/(?!\/)/g, `url($1${window.location.origin}/`);
}

function readData(entry: ImmutableLike, fields: readonly string[]): Record<string, unknown> {
  const data: Record<string, unknown> = {};
  for (const key of fields) {
    data[key] = entry.getIn(['data', key]);
  }
  return data;
}

// 预览 iframe 内的交互：锚点在 iframe 内滚动、外链新开页、站内链接不跳转；边注与线上一致可展开/高亮。
function handlePreviewClick(event: MouseEvent): void {
  const target = event.target as Element | null;
  const doc = target?.ownerDocument;
  if (!target || !doc) return;

  const ref = target.closest<HTMLButtonElement>('.sn-ref');
  if (ref) {
    const num = ref.dataset.sn;
    const view = doc.defaultView;
    const isNarrow = view?.matchMedia('(max-width: 980px)').matches ?? false;
    const inline = doc.getElementById(ref.getAttribute('aria-controls') ?? '');
    if (isNarrow && inline) {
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
    render: (collection, data) => {
      const build = BUILDERS[collection];
      if (!build) throw new Error(`Unknown collection: ${collection}`);
      return build(data);
    },
  };
}

// 主脚本（jsDelivr）同步加载，通常此时 CMS 已就绪；回退到 unpkg 时脚本异步插入，需等待其加载完成。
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
