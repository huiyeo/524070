import { site } from './site';

export interface GoStoneLink {
  readonly label: string;
  readonly href: string;
  readonly articleSlug?: string;
  readonly external: boolean;
}

export interface GoStone {
  readonly id: string;
  readonly color: 'black' | 'white';
  readonly grid: readonly [number, number];
  readonly seal: string;
  readonly title: string;
  readonly coordLabel: string;
  readonly status: string;
  readonly body: string;
  readonly tags: readonly string[];
  readonly isArticles: boolean;
  readonly links: readonly GoStoneLink[];
}

export interface GoArchiveArticle {
  readonly slug: string;
  readonly date: string;
  readonly title: string;
  readonly summary: string;
  readonly url: string;
  readonly html: string;
}

export interface GoBoardPayload {
  readonly locale: 'zh';
  readonly ui: {
    readonly homePath: '/go/';
    readonly dragHint: string;
    readonly backHint: string;
    readonly backButton: string;
    readonly soundOff: string;
    readonly soundOn: string;
  };
  readonly stones: readonly GoStone[];
  readonly articles: readonly GoArchiveArticle[];
}

export const goSite = {
  domain: site.domain,
  baseUrl: site.baseUrl,
  path: '/go/' as const,
  code: '524070',
  seal: '弈',
  author: site.author,
  lang: 'zh-CN',
  title: '524070 · 玻璃苔庭',
  description:
    '524070.xyz 的第一代「玻璃苔庭」3D 光学玻璃围棋时光机归档：保留 6 颗棋子、悬空玻璃格线与苔藓寒砂焦散微景观，现退居竹下作为彩蛋留存。',
  tagline: '方寸之间，落子无悔',
  dragHint: '拖动漫游棋盘 · 拈子观局',
  backHint: '轻触空处或按 Esc 落子归位',
  backButton: '落子归位',
  navLabel: '棋盘棋子导航',
  plainHint: '静阅版',
  soundOff: '声 · 静',
  soundOn: '声 · 开',
  returnLabel: '回到竹林',
  returnPath: '/',
  ogImage: `${site.baseUrl}/og-go.png`,
} as const;

export const goStones: readonly GoStone[] = [
  {
    id: 'tianyuan',
    color: 'black',
    grid: [0, 0],
    seal: '天元',
    title: '关于我',
    coordLabel: '五之五 · 天元',
    status: '',
    body: '你好，我是 524070。一名 Vibe Coding 爱好者与架构思维学习者。不执着于堆砌复杂代码，更在意系统如何清晰运转、边界如何优雅划定。这里是我第一方对外开放的数字棋盘，用来安放建站手记与未来的每一次实验。',
    tags: ['Vibe Coding', '架构思维', '极简自托管', '数字实验'],
    isArticles: false,
    links: [],
  },
  {
    id: 'notes',
    color: 'white',
    grid: [-2, -2],
    seal: '手谈',
    title: '手谈录',
    coordLabel: '三之三 · 星位',
    status: '',
    body: '古人称对弈为“手谈”。这里收录我从零折腾主机安全、理解网络网关与搭建第一个公开网站的架构复盘。点击下方篇目，可在棋局之中直接展卷阅读。',
    tags: [],
    isArticles: true,
    links: [],
  },
  {
    id: 'post',
    color: 'black',
    grid: [2, -2],
    seal: '驿站',
    title: '驿站与联系',
    coordLabel: '七之三 · 星位',
    status: '',
    body: '暂未公开外部社交账号，亦不设喧闹的留言墙。暂居方寸之间，专注打磨手头的小系统。待日后时机成熟，会在此添上专属的联系通道，静候有缘人。',
    tags: ['静候有缘', '524070.xyz'],
    isArticles: false,
    links: [],
  },
  {
    id: 'portal',
    color: 'white',
    grid: [-2, 2],
    seal: '本局',
    title: '524070.xyz · 玻璃苔庭',
    coordLabel: '三之七 · 星位',
    status: '退居竹下 · 彩蛋',
    body: '你此刻正身处 524070.xyz 第一代「玻璃苔庭」棋局之中。主站已迁往更轻盈的竹林主页，这盘悬空光学玻璃棋盘与苔藓寒砂焦散微景观现已退居竹下，作为彩蛋留存于竹笋之间——仍完整保留 WebGL 实时着色器与纯文本渐进增强降级。',
    tags: [],
    isArticles: false,
    links: [
      {
        label: '阅读本局架构设计手记 →',
        href: '/go/#archive-why-static-go',
        articleSlug: 'why-static-go',
        external: false,
      },
    ],
  },
  {
    id: 'lab-one',
    color: 'black',
    grid: [2, 2],
    seal: '壹号',
    title: '待落子 · 壹',
    coordLabel: '七之七 · 星位',
    status: '筹备中',
    body: '为下一个独立子域名小工具预留的星位。未来会延续轻量、克制、低资源占用的工程原则，解决一个真实而具体的小问题。',
    tags: [],
    isArticles: false,
    links: [],
  },
  {
    id: 'lab-two',
    color: 'white',
    grid: [0, 3],
    seal: '贰号',
    title: '待落子 · 贰',
    coordLabel: '五之八 · 边星',
    status: '构思中',
    body: '棋局才刚刚开始，留白本身也是布局的一部分。这里留给未来更具互动性的实验项目——或许是一个可视化架构沙盘，或许是一方轻量知识库。',
    tags: [],
    isArticles: false,
    links: [],
  },
];

export const goArchiveArticles: readonly GoArchiveArticle[] = [
  {
    slug: 'vps-hardening',
    date: '2026-12-01',
    title: '从零到公网：一台轻量 VPS 的安全加固与源站隐身',
    summary:
      '在写下第一行网站代码之前，先用最小权限、源站隐身与分层网关为 2.4G 轻量主机筑牢底座。',
    url: '/go/#archive-vps-hardening',
    html: [
      '<p>在部署第一个对外网站之前，我并没有急着写页面，而是先花时间把这台 2 vCPU、2.4 GiB 内存的轻量云主机打磨成了一块可靠的“棋盘底座”。</p>',
      '<h2>一、先定边界，再谈开放</h2>',
      '<p>公网服务器上线后的几分钟内，就会迎来全网自动化扫描器的试探。与其事后救火，不如在架构上把攻击面压缩到最小：</p>',
      '<ul>',
      '<li><strong>入站默认拒绝</strong>：防火墙默认拦截所有入站连接，管理通道改用非标准端口且仅允许公钥认证，彻底关闭密码登录。</li>',
      '<li><strong>最小权限与隔离</strong>：收紧默认文件掩码（<code>umask 027</code>），配合入侵防御、内核审计与强制访问控制，把日常运行态锁在可控范围内。</li>',
      '<li><strong>拥塞控制优化</strong>：开启 BBR + FQ，让这台仅有常规带宽上限的小机器在跨洋链路上依然保持平稳响应。</li>',
      '</ul>',
      '<h2>二、源站隐身：只信任 Cloudflare 边缘</h2>',
      '<p>传统建站往往直接把源站的 80 和 443 端口暴露给全网，既容易挨扫，也难以抵御直连源站的流量冲击。在这台主机上，我采用了<strong>源站隐身（Origin Cloaking）</strong>架构：</p>',
      '<ol>',
      '<li><strong>关闭 80 端口</strong>：彻底不接受明文 HTTP 入站。</li>',
      '<li><strong>443 端口仅对 Cloudflare 官方网段放行</strong>：除 CDN 边缘节点外，互联网上的任何直连扫描都会被防火墙直接丢弃。</li>',
      '<li><strong>端到端严格加密</strong>：Cloudflare 边缘与源站 Caddy 网关之间使用 15 年期 Origin CA 通配符证书，启用 <code>Full (strict)</code> 模式。</li>',
      '</ol>',
      '<h2>三、模块化网关：为未来留出棋位</h2>',
      '<p>Web 网关选用轻量的 Caddy，并将管理接口从本地 TCP 端口收口为受权限保护的 Unix Socket。所有站点配置按子域名拆分为独立模块——这意味着未来每新增一个实验项目，只需落下一份新的站点配置并重载网关，不会牵动已有服务。</p>',
      '<p>地基稳了，落子才从容。</p>',
    ].join('\n'),
  },
  {
    slug: 'why-static-go',
    date: '2026-12-01',
    title: '为何落子于此：关于极简、纯静态与东方棋局的设计思考',
    summary:
      '为什么第一个对外网站选择零后端纯静态架构，并用玄墨宣纸与围棋落子来组织信息？',
    url: '/go/#archive-why-static-go',
    html: [
      '<p>搭建第一个对外网站时，最容易陷入的诱惑是“一步到位”：装一套重型框架、拉起数据库、写登录后台、堆满酷炫组件。但对于一台 2.4 GiB 内存的轻量主机和个人门户而言，复杂性往往不是能力，而是负债。</p>',
      '<h2>一、为什么坚持纯静态架构</h2>',
      '<p>这座站点没有任何常驻后端进程，也没有数据库：</p>',
      '<ul>',
      '<li><strong>接近零的常驻开销</strong>：所有页面在构建时预先生成为标准 UTF-8 HTML5 文件，Caddy 配合 Cloudflare CDN 直接分发，全球访问几乎瞬间完成。</li>',
      '<li><strong>结构化的数据与展示分离</strong>：站点的棋子布局、中英双语文案与随笔文章都以清晰的数据文件维护，修改内容无需触碰渲染引擎。</li>',
      '<li><strong>极小的维护心智</strong>：没有依赖升级焦虑，也没有数据库备份与后台安全隐患。</li>',
      '</ul>',
      '<h2>二、渐进增强：酷炫与克制的平衡</h2>',
      '<p>页面正中央是一张用 WebGL 实时渲染的复古像素抖动（Ordered Dithering）围棋棋盘，但在它的底层，所有真实文字、文章与链接都完整地写在标准语义 HTML 中。</p>',
      '<p>这意味着：</p>',
      '<ol>',
      '<li><strong>搜索引擎友好</strong>：爬虫无需执行复杂脚本，就能完整读懂中英双语内容与结构化元信息。</li>',
      '<li><strong>无损降级</strong>：即便在不支持 WebGL 的老旧环境、纯键盘导航或弱网条件下，页面依然会自动退化为一卷干净素雅的玄墨宣纸文本页。</li>',
      '</ol>',
      '<h2>三、为什么是围棋</h2>',
      '<p>国际象棋讲究等级分明的角色分工，而中国围棋只有黑白二子，千变万化全凭<strong>落子位置、边界与气韵</strong>。这与我对软件架构的理解如出一辙——好的系统往往不是靠堆砌奇技淫巧，而是把最朴素的模块放在恰如其分的位置上。</p>',
      '<p>这六枚落子，只是 <code>524070.xyz</code> 的开局。</p>',
    ].join('\n'),
  },
];

export const goBoardPayload: GoBoardPayload = {
  locale: 'zh',
  ui: {
    homePath: goSite.path,
    dragHint: goSite.dragHint,
    backHint: goSite.backHint,
    backButton: goSite.backButton,
    soundOff: goSite.soundOff,
    soundOn: goSite.soundOn,
  },
  stones: goStones,
  articles: goArchiveArticles,
};
