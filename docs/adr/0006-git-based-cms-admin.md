---
status: accepted
---

# 以 Git-based CMS（Sveltia CMS）在 /admin/ 提供站主内容发布页

在站点 `/admin/` 加入一个纯静态的**内容发布页**：页面由 `src/pages/admin/index.astro` 构建（Sveltia CMS 编辑器脚本锁定精确版本并带 SRI 校验），配合 `public/admin/config.yml` 与 `/admin/` 专用预览脚本（`src/admin/preview.ts`）。站主用 GitHub 账号登录后，可以直接在浏览器里新建、编辑、删除文章与项目（竹简），也能上传配图；编辑时的右侧预览复用站点的 Markdown 管线（`src/plugins/markdown-pipeline.mjs`）与阅读页样式，实时呈现与线上一致的排版、竹叶边注、竹节标题与高亮代码块。点击发布时，编辑器把 Markdown 和图片直接 commit 到 `huiyeo/524070` 的 `main` 分支，再由既有 CI（`check.sh` → `wrangler deploy`）校验并上线。

原因：每次写完文章还得交给他人提交，发布被卡在一个人工环节上；内容本来就是 Git 中的 Markdown，Git-based CMS 让"发布"等同于一次 commit，完全复用现有的 schema 校验与部署链路，也延续了 ADR-0005"运行期零后端"的前提。

为支撑后台自助发布，内容模型同步调整：

- 文章与项目新增 `draft` 字段（默认 `false`），草稿不生成页面，也不进入首页、RSS 与站点地图；
- `order` 改为可选的"置顶序号"：未置顶的文章按 `date`、项目按 `year` 倒序排列，同一天（同一年）的条目按 slug 字母序；
- 首页竹简改为由项目内容集合驱动（新增 `foldedTitle` 字段），不再需要手动登记到 `src/data/slats.ts`；"筹备中"占位竹简始终排在最后；
- `tests/test_astro_admin.py` 校验 CMS 字段与 zod schema 一一对应，防止两者漂移。

## Considered Options

- **Decap CMS**：生态最大，但体积大，且 GitHub 登录必须自建 OAuth 中转。
- **Pages CMS 等第三方托管编辑器**：仓库几乎零改动，但后台不在自有域名上，还要依赖外部服务长期可用。
- **自研 Workers + D1/KV 动态后台**：发布即时生效，但要推翻纯静态架构，自行承担登录鉴权、安全与数据备份。
- **子域名 `admin.524070.xyz` / 隐藏路径**：子域名需要额外的路由配置，收益有限；隐藏路径不能提供实际的安全性。

## Consequences

- 安全边界在于 GitHub 账号对仓库的写权限，而不在 `/admin/` 路径本身；页面带 `noindex`，也不进入站点地图。如需额外门禁，可在 Cloudflare 面板为 `/admin/*` 启用 Cloudflare Access，无需改代码。
- 首次登录需要一个仅授权本仓库 Contents 读写的 Fine-grained PAT；后续如需一键 OAuth 登录，可再部署 `sveltia-cms-auth` Worker。
- 发布到上线要等 CI 跑完（约数分钟）；frontmatter 不合规时 CI 失败、不会部署，线上内容不受影响。
- 后台上传的图片存放在 `public/images/uploads/`，原样随静态资源分发。
- 编辑器脚本从 jsDelivr 加载，失败时回退到 unpkg；升级版本时需同时更新版本号与 SRI 哈希。
- `/admin/` 预览脚本打包了 unified、Shiki（JS 正则引擎与常用语言）以及内联站点 CSS，仅在 `/admin/` 加载，对线上公开页面零开销；`tests/test_astro_admin.py` 会直接对比预览渲染输出与 Astro 构建产物，防止两边漂移。
- CMS 增删任意文章或项目均不得破坏站内链接或测试套件：`/go/` 时光机归档使用页内锚点（`/go/#archive-<slug>`）独立自包含，线上测试保持内容无关，依赖特定内容形态的回归测试统一运行在 `tests/astro_test_helpers.py` 的隔离夹具构建上，并由 `scripts/check.sh` 静态守卫禁止硬编码线上内容 slug。
