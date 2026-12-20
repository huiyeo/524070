---
status: accepted
---

# 首页精简、GitHub 工具型项目离线同步快照与独立项目页布局

对竹林主站的首页结构、项目内容模型、GitHub Release 同步链路与项目详情页模板进行三项解耦演进，使站点在不引入运行期后端与构建期外网依赖的前提下，低摩擦承接站主持续维护的公开桌面工具与既有叙述型项目。

本决策显式取代既有 ADR 的以下局部条款：

- **取代 ADR-0005 局部条款**：主站首页移除无日常更新计划的步阶区块（删除 `src/components/SteppingStones.astro` 及 `site.steps`），个人定位文案收敛至首屏，顶栏导航收口为「作品」（`#works`）与「随笔」（`#notes`）。
- **取代 ADR-0006 局部条款**：
  1. 退役「筹备中」占位竹简（删除 `src/data/slats.ts`），首页竹简仅渲染真实已发布项目（支持 0/1/N 内容弹性）；
  2. 项目排序由纯手填 `year` 演进为归一化 `displayYear`（优先最新 Release 年份，其次手填 `year`、`pushedAt`、`SITE_COPYRIGHT_YEAR`）与 `latestRelease.publishedAt` 倒序；
  3. `/projects/[slug]/` 及内容发布页 `/admin/` 的项目预览由复用文章 `ReadingLayout.astro` 演进为独立三段式 `ProjectLayout.astro`。

## 架构决策

1. **单一精简项目清单（人工低频登记层）**：保留单一 `projects` 集合承载全部项目，Zod Schema（`src/content.config.ts`）与 `/admin/` 配置（`public/admin/config.yml`）保持 1:1 一致——仅 `title`、`foldedTitle`（1–6 字）与 `summary` 为必填，新增可选 `githubRepo`（`^huiyeo/[A-Za-z0-9._-]+$`）、`pros`、`cons`，其余 `subtitle`、`year`、`role`、`stack`、`status`、`body` 均为纯可选（不使用 Sveltia 无法校验的条件必填）。
2. **独立定时同步与离线同步快照（同步层与构建层分离）**：新增零依赖纯 ESM 共享模块 `src/data/projects-shared.mjs`、同步脚本 `scripts/sync-github-projects.mjs`、离线同步快照 `src/data/github-projects.snapshot.json` 与工作流 `.github/workflows/sync-github-projects.yml`。每日定时（UTC `17 2 * * *`）或手动 `workflow_dispatch` 拉取非草稿项目白名单的公开仓库元数据与 `/releases/latest`；仅当 `repos` 发生内容差异时更新 `syncedAt`、通过 `--check` 预校验后提交至 `main`，再通过 `workflow_call` 传入新 commit `sha` 与 `deploy: true` 触发 `ci.yml` 校验并发布至 Cloudflare Workers。`astro build`、`./scripts/check.sh` 与 `/tmp` 隔离测试夹具全程只读本地快照，不发起外网请求。
3. **四层隐私与安全边界**：
   - 仅同步非草稿本地项目显式声明的 `huiyeo/<repo>` 公开仓库，不扫描账号全量仓库，不收录私密日记或私有仓库；
   - `sync` 作业仅在作业级声明单仓 `permissions: { contents: write }`，使用默认 `GITHUB_TOKEN`（对站主其他仓库仅具公开只读能力），不引入跨仓库 PAT；
   - 同步脚本 fail-closed 硬校验 `private === false && !disabled`，公开归档仓库记录 `isArchived: true` 而不中断批次，仅保留安装包/归档扩展名白名单并剔除 `.sha256`/`.sig`/`.asc`/`.pdb`/`.map`/`.blockmap`/`.txt`，校验全部同步链接以 `https://github.com/huiyeo/` 开头并阻断非 URL 字段中的邮箱类 PII，裁剪未渲染自由文本字段；
   - `scripts/check.sh` Stage 3 复用 `node scripts/sync-github-projects.mjs --check` 作为静态隐私与结构守卫，禁止未知键与白名单漂移。
4. **独立项目页布局与 `/admin/` 预览对齐**：`src/layouts/ProjectLayout.astro` 复用竹林顶栏、底栏与 `reading.css` 正文排版，移除阅读进度条、竹节目录与竹叶边注侧栏，按「首屏档案与下载/源码操作条 → 可选双栏优缺点对照 → 可选单栏 Markdown 正文（含行内脚注点击展开）」组织，并按形态输出 `SoftwareApplication` 或 `CreativeWork` JSON-LD。`src/admin/preview-template.mjs` 与 `src/admin/preview.ts` 共用 `projects-shared.mjs` 与静态导入的离线同步快照，保持预览与线上结构一致。

## Considered Options

- **在 `astro build` 构建期直接请求 GitHub API**：破坏离线确定性构建与测试夹具，且 GitHub API 瞬态错误或未认证限流会阻断内容发布页的正常发版。
- **零同步脚本 + 浏览器端实时拉取 GitHub API**：静态 HTML 与 `SoftwareApplication` JSON-LD 缺失版本号与安装包直链，且共享公网 IP 访客易受浏览器端 60 次/小时限流影响。
- **通过全账号 Topic 自动发现仓库**：扩大隐私暴露面，缺少单一可审计白名单，也无法提供竹简所需的 ≤6 字中文短标题与人工策展优缺点。
- **拆分为 `projects` 与独立工具集合，或为 `year` 添加 `.superRefine()` 条件必填**：扩大内容发布页、预览与测试维护面，且 Sveltia 无法实时校验跨字段条件必填。
- **复用 `ReadingLayout.astro` 条件隐藏侧栏与进度条**：文章阅读语义与工具档案首屏强耦合，不利于独立演进与测试。
- **同步后自动提 PR 人工合入，或仅临时生成快照不提交 Git**：自动 PR 易因遗忘滞留新版；不提交 Git 会导致普通内容发布触发构建时回滚已上线版本号。

## Consequences

- 构建与测试链路维持 100% 离线确定性与零运行期 Worker 计算开销；安装包始终外链 GitHub Releases，不占用仓库或静态资源存储。
- 新增 `docs/adr/0007` 同步约束：`src/layouts/ProjectLayout.astro`、`src/data/projects-shared.mjs` 与 `src/admin/preview-template.mjs` 纳入一致性维护范围，由 `tests/test_astro_admin.py`、`tests/test_astro_projects.py`、`tests/test_github_sync.py` 与 `scripts/check.sh` 守卫。
- GitHub Actions 公开仓库连续 60 天无提交时会自动暂停 `schedule` 触发，需在 GitHub Actions 界面重新启用并手动触发 `workflow_dispatch` 恢复（不引入刷提交保活脚本）。
- `sync` 作业推送前执行 `git pull --rebase` 处理与内容发布页的并发推送竞态，若仍冲突则非零退出并保留上一份有效线上快照。
- `/go/` 玻璃苔庭与主站仍保持完全解耦（延续 ADR-0004）。
