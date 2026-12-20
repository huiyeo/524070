# 524070.xyz

纯中文 Astro 静态个人站，采用「轻主站 + 重彩蛋」双空间结构（见 `GLOSSARY.md`、`docs/adr/0004`、`docs/adr/0005`）：

- **竹林主站（`/`、`/articles/<slug>/`、`/projects/<slug>/`）**：「竹林清风」淡竹雾视觉、零首屏 WebGL 负载；包含三层矢量竹林首屏、零文字重排展卷**竹简**、随滚动生长的**拔节**文章索引、文章页**竹节目录**与标准 Markdown 脚注自动转换的**竹叶边注**、兼容**工具型项目**与叙述型项目的独立项目页、GitHub **离线同步快照**以及 `/rss.xml` 与站点地图（`/en/` 自动重定向回 `/`）。
- **玻璃苔庭彩蛋（`/go/`）**：藏于竹简区右下角**竹笋彩蛋**之后；保留 v1 光学玻璃棋盘、3D 绒感苔丘与寒砂焦散的 WebGL 周期循环围棋时光机，并与主站内容模型解耦。

## 目录结构

```text
.
├── astro.config.mjs              # Astro 纯静态输出、Sitemap 与自定义 Rehype 管线配置
├── wrangler.jsonc                # Cloudflare Workers 静态资源与自定义域名配置
├── package.json                  # Node.js / Astro 构建脚本与依赖清单
├── src/
│   ├── admin/                    # 内容发布页实时预览桥接与共享模板（preview.ts / preview-template.mjs）
│   ├── content/
│   │   ├── articles/             # 中文 Markdown 文章（标准脚注构建期转为竹叶边注）
│   │   └── projects/             # 独立项目详情 Markdown 内容集合（支持工具型项目与叙述型项目）
│   ├── data/                     # 站点配置、项目归一化与离线同步快照、内容查询（草稿过滤与置顶排序）与 /go/ v1 归档数据
│   ├── components/               # 竹林首屏、竹简、拔节、竹笋彩蛋、项目规格、竹节目录与边注组件
│   ├── layouts/                  # 主站基础布局、文章阅读布局（ReadingLayout）与独立项目页布局（ProjectLayout）
│   ├── pages/                    # /、/articles/、/projects/、/admin/、/go/、/en/、/rss.xml
│   ├── plugins/                  # Rehype 插件（脚注转竹叶边注、代码块高亮与复制头）
│   └── styles/                   # 竹林浅绿令牌、首页、竹简、阅读页与独立项目页样式
├── public/
│   ├── admin/
│   │   └── config.yml            # 内容发布页集合与字段配置（须与 src/content.config.ts 一一对应）
│   ├── images/uploads/           # 内容发布页上传的文章 / 项目配图
│   ├── assets/
│   │   ├── board.js              # /go/ WebGL 离屏周期烘焙 + 玻璃苔庭与围棋交互引擎
│   │   └── go-board.css          # /go/ 玻璃苔庭暗室磨砂样式与静阅降级布局
│   ├── favicon.svg               # 站点竹节图标
│   ├── og-cover.png              # 竹林主站 1200×630 OG 封面图
│   ├── og-go.png                 # /go/ 独立 1200×630 OG 封面图
│   └── robots.txt
├── docs/
│   ├── adr/                      # 架构决策记录（ADR-0001 ~ ADR-0007）
│   └── archive/en-articles/      # 历史英文文章归档（不参与公开路由构建）
├── scripts/
│   ├── check.sh                  # 统一校验入口（Shell/JS/MJS/GLSL/工作流/路径与快照隐私守卫 + Astro 检查构建 + 全量测试）
│   ├── sync-github-projects.mjs  # 零依赖公开 GitHub 仓库与 Release 离线同步快照脚本（支持 --check）
│   ├── visual_audit.py           # 无头 Chromium 18 张视觉审计截图脚本（主页/彩蛋/文章/项目/归档/404//go///admin/预览）
│   ├── perf_audit.py             # /go/ SwiftShader WebGL 交互帧耗时性能审计脚本
│   └── setup-cloudflare-deploy.sh # Cloudflare Workers 首次部署交互式引导脚本
└── tests/                        # Seam 1 静态产物契约 + Seam 2 Playwright 端到端测试套件
```

## 本地开发与验证（Node.js 22+ & Python 3.12+）

1. **安装依赖**：
   ```bash
   npm ci
   ```
2. **启动本地开发服务器**：
   ```bash
   npm run dev
   ```
3. **Astro 类型检查、构建与本地静态预览**（产物输出至 `dist/`）：
   ```bash
   npm run check
   npm run build
   npm run preview
   ```
4. **运行完整校验与自动化测试**：
   ```bash
   ./scripts/check.sh
   ```
   （若本机未安装 Playwright / Chromium，Seam 2 浏览器测试会自动跳过，Seam 1 静态产物契约与 GLSL/工作流检查仍完整执行。）
5. **视觉与性能审计**（需 Playwright + Chrome/Chromium）：
   ```bash
   python3 scripts/visual_audit.py
   python3 scripts/perf_audit.py
   ```

## 自动发布到 Cloudflare Workers

本站采用 GitHub Actions + Cloudflare Workers 静态资源作为唯一生产发布链路（`.github/workflows/ci.yml` + `wrangler.jsonc`）：

- 推送到 `main`（或手动触发 `workflow_dispatch`）后，CI 会先执行 `npm ci` 与 `./scripts/check.sh`；
- 校验全部通过后，`deploy` 任务执行 `npm run build` 并通过 `npx --yes wrangler@4 deploy` 将 `dist/` 原子发布至 `524070.xyz` 与 `www.524070.xyz`。

首次接入需配置 `CLOUDFLARE_ACCOUNT_ID` 与 `CLOUDFLARE_API_TOKEN` 两个 GitHub Actions Secrets，可运行引导脚本完成配置：

```bash
./scripts/setup-cloudflare-deploy.sh
```

## GitHub 工具型项目同步（离线同步快照）

站内**工具型项目**通过 `src/data/github-projects.snapshot.json` 与外部公开 GitHub 仓库解耦，保证 `npm run build` 与 `./scripts/check.sh` 全程离线确定性执行（见 `docs/adr/0007`）：

- **定时与手动工作流（`.github/workflows/sync-github-projects.yml`）**：每日定时（UTC `17 2 * * *`）或手动触发 `workflow_dispatch`，仅使用当前单仓默认 `GITHUB_TOKEN` 拉取非草稿本地项目显式声明的 `huiyeo/<repo>` 公开仓库与最新正式 Release。若快照 `repos` 无内容差异则直接跳过提交与部署；有变化且经 `--check` 校验通过后提交至 `main`，再通过 `workflow_call` 传入新 commit SHA 触发 `ci.yml` 校验并部署至 Cloudflare Workers。
- **本地手动同步与校验**：
  ```bash
  node scripts/sync-github-projects.mjs
  node scripts/sync-github-projects.mjs --check
  ```
- **平台限制提示**：若本公开仓库连续 60 天无提交，GitHub Actions 会自动暂停 `schedule` 定时触发；届时在 GitHub Actions 界面重新启用工作流并手动触发 `workflow_dispatch` 即可恢复。

## 内容发布页（`/admin/`）

站主可直接在 <https://524070.xyz/admin/> 撰写和管理**文章**与**项目（竹简）**，无需本地环境（见 `docs/adr/0006`、`docs/adr/0007`）：

1. **首次登录**：在 GitHub → Settings → Developer settings → *Fine-grained personal access tokens* 生成一个 Token：
   - Repository access 选 **Only select repositories → `huiyeo/524070`**；
   - Permissions → Repository permissions → **Contents: Read and write**；
   - 回到 `/admin/`，点击 **Sign In Using Access Token** 粘贴即可，浏览器会记住登录状态（「Sign In with GitHub」需要另行部署 OAuth 中转，当前未启用）。
2. **写作与发布**：新建条目时在 **Slug** 栏填写网址名（只用小写英文、数字和短横线，即 `/articles/<网址名>/` 或 `/projects/<网址名>/`）；文章正文支持标准 Markdown，脚注会自动转为竹叶边注；插入的图片保存至 `public/images/uploads/`。登记**工具型项目**仅需填写标题、≤6 字合拢标题、一句话用途，按需填写 `githubRepo`（`huiyeo/<repo>`）与优点/缺点列表（正文与其余规格字段均为可选），右侧实时预览基于本地**离线同步快照**呈现独立项目页结构。点击发布即向 `main` 提交一次 commit，CI 校验通过后几分钟内自动上线。
3. **草稿与排序**：勾选「草稿」可先存入仓库而不公开；「置顶序号」留空时文章按日期、项目按展示年份（优先最新版本年份）与发布时间倒序排列，填写后置顶（数字越小越靠前）。

> 本地调试内容发布页：`npm run build && npm run preview` 后打开 `http://localhost:4321/admin/`（登录后读写的仍是 GitHub 上的仓库）。
