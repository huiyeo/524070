# 524070.xyz 首页精简、GitHub 工具同步与独立项目页设计文档

* **Author**: huiyeo
* **Status**: Proposed
* **Date**: 2026-12-20

--------------------------------------------------------------------------------

## Overview

本设计文档面向纯静态个人站点 `524070.xyz`（基于 Astro 5 构建，部署于 Cloudflare Workers 静态资源，配 `/admin/` 内容发布页），解决站点在首页信息结构、桌面小工具更新维护以及项目详情页展示形态上的三项工程缺口：

1. **首页结构精简**：移除首屏下方无日常更新计划的「步阶」（`src/components/SteppingStones.astro`）及竹简占位条（`src/data/slats.ts`），将个人定位说明收敛至首屏，首页保留「作品（竹简）」与「随笔（拔节）」两根内容主干，并保持 `/go/` 玻璃苔庭彩蛋空间独立。
2. **本地轻量登记 + 定时离线快照同步**：站主持续开发的公开桌面小工具（如 `Memory Optimizer`、`CleanSweep`）已托管在公开 GitHub 仓库与 Releases。通过精简 `projects` 必填字段并引入独立定时同步工作流：上架新工具只需一次性填写核心元数据与公开仓库坐标，后续在 GitHub 发布的新版本与安装包下载链接由定时任务刷新至本地离线快照，构建与离线测试链路不发起外部网络请求。
3. **独立项目页布局**：将 `/projects/[slug]/` 从文章阅读模板拆分为独立 `ProjectLayout.astro`（同步更新内容发布页 `/admin/` 实时预览），访客打开工具型项目页首屏即可查看核心用途、优点、缺点与最新版本下载/仓库入口，同时兼容无安装包的叙述型项目。

## The Problem

当前 `524070.xyz` 的结构以“长文专栏 + 成品复盘”为主，与站主实际的工具开发和维护节奏存在四点不匹配：

* **首页存在无更新计划的静态占位区块**：首屏下方的「步阶」（`SteppingStones.astro`）在代码中写死了 3 条定位文案且没有内容发布页编辑入口；站主并无持续向该区块补充内容的计划，保留或为其补建表单均会增加长期维护成本。
* **项目表单字段过重导致工具更新滞后**：当前 `/admin/` 项目集合要求填写 8 个必填字段及必填 Markdown 正文。站主在 GitHub 发布桌面小工具与新版安装包后，需手动打开 `/admin/` 二次搬运信息，导致站内「作品」区长期仅展示 1 篇站点介绍和 1 枚不可点击的占位竹简。
* **项目详情页复用长文阅读布局**：`/projects/[slug].astro` 目前直接包裹在文章用的 `ReadingLayout.astro` 中，页面包含顶部阅读进度条、右侧竹节目录与竹叶边注栏，仅在头部展示 4 项短规格。访客查看桌面小工具时，首屏缺乏工具用途、优缺点判断依据与安装包下载入口。
* **公开仓库的隐私边界缺少自动化校验**：`huiyeo/524070` 为公开仓库，构建产物发布于公网。对接 GitHub 数据源时，若采用全账号扫描或跨库高权限令牌，存在误拉非公开仓库或序列化个人邮箱与提交元数据的风险；同时私人日记与自言自语不能进入本公开仓库。

## Goals

* **首页信息收敛与残留清理**：移除「步阶」组件、样式、默认导航、测试断言与视觉审计锚点；首屏在不滚动的视口内展示站主定位文案及直达「作品」与「随笔」的顶栏导航。
* **工具型项目低摩擦上架与自动版本同步**：精简项目表单后，登记一个公开 GitHub 工具型项目仅需填写 3 项必填字段（标题、≤6 字竹简短标题、一句话用途）及 `githubRepo`（优缺点为可选列表）；后续工具仓库在 GitHub 发布正式 Release 后，定时任务在 24 小时内自动同步最新版本号与安装包下载链接，无需手动编辑 `/admin/`。
* **独立项目页首屏信息完整且双形态兼容**：独立项目页首屏直接展示核心用途、最新版本与直链下载/源码入口以及优缺点对照；对于无优缺点、无安装包的叙述型项目（如现有站点架构介绍）或暂无正式 Release 的工具仓库，相关区块自动省略或降级，不出现空框或失效按钮。
* **离线确定性构建与测试**：`npm run build`、`./scripts/check.sh` 与 `/tmp` 隔离测试夹具在无外部网络访问时基于本地快照稳定通过；GitHub API 瞬态错误或限流不会阻断 `/admin/` 随笔发布，也不会向 Cloudflare Workers 部署残缺产物。
* **最小权限与白名单隐私门禁**：同步范围限定为非草稿本地项目显式声明的 `huiyeo/<repo>` 公开仓库，仅使用本仓默认 `GITHUB_TOKEN`（权限隔离机制见技术方案 §2.2），经显式字段白名单过滤并由 `scripts/check.sh` 静态校验无私有标记与邮箱类 PII。
* **内容发布页与彩蛋边界保持完整**：`/admin/` 实时预览与线上项目页主内容结构保持一致（遵守 `ADR-0006`），`/go/` 玻璃苔庭与主站数据保持解耦（遵守 `ADR-0004`）。

## Non-Goals

* 不为「步阶」增加 `/admin/` 内容发布页表单。
* 不收录私人日记、私密自言自语或任何非公开 GitHub 仓库内容。
* 本期不做「公开灵感收藏（视频 / 前端案例 / 好设计）」栏目（推迟至后续独立评估，避免引入第三套媒体与外链维护模型）。
* 不在 Git 仓库或 Cloudflare Workers Static Assets 中镜像托管软件安装包二进制文件（始终外链 GitHub Releases）。
* 不引入跨仓库个人 PAT 或 `repository_dispatch` 密钥分发。
* 不改动 `/go/` 玻璃苔庭的渲染引擎、棋子内容或归档数据。

## Open Questions

无。

## Critical User Journeys (CUJs)

### CUJ 1: 陌生访客首次进入首页

* **Given**: 站点已部署更新后的纯静态构建产物；首页已移除「步阶」与占位竹简，且站内至少包含 1 件叙述型项目与 1 件绑定公开 GitHub 仓库的工具型项目。
* **When**: 陌生访客打开 `https://524070.xyz/` 并向下滚动浏览首页。
* **Then**:
  1. 首屏呈现站名与定位说明，顶栏仅包含「作品」（`#works`）与「随笔」（`#notes`）两项有效锚点导航（无 `#path` 链接）；
  2. 首屏下方直接进入「作品（竹简）」区，仅展示真实已发布项目（含工具型竹简的版本标识与 ≤6 字竖排竹简标题），随后进入「随笔（拔节）」区；
  3. 全页无步阶条目残影，且竹简区右下角通往 `/go/` 的隐藏微型围棋机关（竹笋彩蛋）行为不受影响。

### CUJ 2: 访客查看可下载工具型项目详情页

* **Given**: 某工具型项目（如 `Memory Optimizer` 或 `CleanSweep`）在本地登记了 `title`、`foldedTitle`、`summary`、`pros`、`cons` 与 `githubRepo`，且离线快照中包含该仓库的最新正式 Release（至少 1 个符合白名单的安装包或归档附件）。
* **When**: 访客从首页竹简或 `/projects/` 归档页点击进入 `/projects/<slug>/`。
* **Then**:
  1. 页面使用独立项目页布局，无顶部阅读进度条，无右侧竹节目录与竹叶边注栏；
  2. 首屏展示项目标题、一句话用途、精简规格信息、最新版本号与发布时间、直接下载主按钮（指向经来源校验的 GitHub Release 资产直链）及 GitHub 仓库/全部版本链接；
  3. 紧随其后展示双栏「优点 / 缺点与局限」对照卡片（移动端自动单栏堆叠），页面输出合法的 `SoftwareApplication` 结构化数据（JSON-LD）。

### CUJ 3: 访客查看叙述型项目或暂无 Release 的仓库页

* **Given**: 存在无 `githubRepo`、无 `pros`/`cons` 但包含长文 Markdown 的叙述型项目，或存在已绑定 `githubRepo` 但尚未在 GitHub 发布任何正式 Release 的工具型项目。
* **When**: 访客打开对应的 `/projects/<slug>/` 页面。
* **Then**:
  1. 对叙述型项目：首屏不渲染下载按钮与优缺点区块，下方展示单栏 Markdown 正文（代码块高亮、复制按钮、图片懒加载、宽表格滚动及行内脚注展开均正常工作），并输出 `CreativeWork` JSON-LD；
  2. 对暂无正式 Release 的工具型项目：下载主按钮降级为「查看 GitHub 源码 / 暂无正式安装包」，不产生失效链接或构建错误。

### CUJ 4: 站主在外部工具仓库发布新版本

* **Given**: 站主已在 `524070` 登记了某工具的 `githubRepo`；定时同步工作流配置在 GitHub Actions 中。
* **When**: 站主在目标公开仓库发布新的正式 Release（如 `v1.4.0`），随后定时同步工作流按计划运行（或站主手动触发 `workflow_dispatch`）。
* **Then**:
  1. 同步脚本仅查询白名单内的公开仓库，过滤非安装产物（如 `.sha256`）与非白名单字段，生成并校验本地快照文件；
  2. 若快照 `repos` 内容无差异，工作流跳过提交、`scripts/check.sh` 与 Cloudflare Workers 部署直接退出；
  3. 若版本号或下载资产发生变化，预校验通过后提交快照至 `main`，并经由显式传入新 commit SHA 的 `ci.yml` 执行校验与 Cloudflare Workers 部署，线上竹简与工具型项目页同步展示 `v1.4.0` 与新下载链接；
  4. 若同步期间 GitHub API 返回错误或响应校验失败，工作流报错退出并保留上一份有效快照，线上站点不受影响。

### CUJ 5: 站主在 `/admin/` 登记新工具并实时预览

* **Given**: 站主已登录 `https://524070.xyz/admin/` 内容发布页（Sveltia CMS）。
* **When**: 站主新建一个「项目（竹简）」条目，仅填写标题、≤6 字合拢标题、一句话用途、可选优缺点列表与 `githubRepo`（不填长正文与其余可选字段）。
* **Then**:
  1. 表单允许直接保存发布；
  2. 右侧实时预览区以 `ProjectLayout` 主内容结构渲染头部、规格与优缺点卡片——对已同步仓库直接渲染快照中的版本与下载按钮，对尚未同步的新仓库展示待同步占位提示与 GitHub 仓库链接；
  3. 发布提交进入 `main` 后，离线构建与自动化测试稳定通过，不因外部网络波动而中断发版。

## Technical Plan (Architecture)

整体架构按**“人工低频登记层 → 独立定时同步层 → 离线静态构建层”**三层解耦：人工仅登记低频人工策展信息，定时任务将公开 GitHub 仓库与 Release 数据投影为受控快照，构建与测试链路只读取本地文件。

```mermaid
flowchart TD
  subgraph L1["1. 人工低频登记层（单一项目清单）"]
    MD["src/content/projects/**/*.md<br/>必填: title, foldedTitle, summary<br/>可选: githubRepo, pros, cons, year, ..."]
    CMS["/admin/ 内容发布页（Sveltia CMS）<br/>精简表单 + ProjectLayout 实时预览"] <--> MD
  end

  subgraph L2["2. 独立定时同步层（sync-github-projects.yml）"]
    SYNC["scripts/sync-github-projects.mjs<br/>零依赖 ESM · 公开 REST 拉取白名单仓库"]
    MD --> SYNC
    GH[("GitHub Public REST API<br/>/repos/{repo} + /releases/latest")] --> SYNC
    SYNC -->|"显式白名单投影 + 隐私/URL 校验"| SNAP["src/data/github-projects.snapshot.json"]
    SNAP -->|"repos 无内容差异 -> 直接退出"| SKIP["跳过提交、测试与部署"]
    SNAP -->|"有差异 -> 预校验通过后 push main (sha)"| WFC["workflow_call -> ci.yml<br/>传入 ref=sha, deploy=true"]
  end

  subgraph L3["3. 离线静态构建层（astro build / check.sh）"]
    MD --> NORM["src/data/projects-shared.mjs + content.ts<br/>统一归一化 PublishedProject 视图模型"]
    SNAP --> NORM
    NORM --> HOME["首页 / : 顶栏(作品/随笔)<br/>-> BambooSlats(无占位条) -> GrowingCulm"]
    NORM --> ARCH["/projects/ 归档页（带版本标签）"]
    NORM --> PROJ["/projects/&lt;slug&gt;/ : 独立 ProjectLayout.astro"]
  end
```

### 1. 数据模型与 Schema 契约

#### 1.1 本地项目集合（`src/content.config.ts` 与 `public/admin/config.yml`）

保留单一 `projects` 集合作为全部项目的唯一清单（统一承载 `order` 置顶排序与 `draft` 草稿过滤），所有前置字段在 Zod 与 Sveltia CMS 中保持 1:1 必填性一致：

| 字段 | 类型 | Zod & CMS 必填性 | 说明与校验规则 |
| :--- | :--- | :--- | :--- |
| `title` | `string` | 必填 | 项目名称 |
| `foldedTitle` | `string` | 必填 | 1–6 字竖排竹简短标题（`min(1).max(6)`） |
| `summary` | `string` | 必填 | 一句话定位（用于竹简、归档与项目页首屏核心说明） |
| `githubRepo` | `string` | 可选 | 显式公开仓库坐标；空字符串/null 归一为 `undefined` 后校验 `^huiyeo/[A-Za-z0-9._-]+$` |
| `pros` | `string[]` | 可选 | 「优点」列表；空值归一为 `[]` 并剔除空白条目；CMS 使用 `widget: list` 嵌套单字符串字段 |
| `cons` | `string[]` | 可选 | 「缺点与局限」列表；同上 |
| `subtitle` | `string` | 可选 | 副标题（叙述型项目按需填写，项目页标题下仅在与 `summary` 不同时展示） |
| `year` | `string` | 可选 | 四位年份 `^\d{4}$`（兼容 YAML 整数年份与空串归一）；无手填值时按 §1.3 回退推导，不设跨字段条件必填 |
| `role` | `string` | 可选 | 角色定位（如 `设计 · 开发`） |
| `stack` | `string` | 可选 | 技术栈（留空且有快照时回退为仓库主语言与开源协议） |
| `status` | `string` | 可选 | 状态文案（留空且有快照时回退为最新 Release 标签、`已归档` 或 `开源中`） |
| `linkUrl` | `string` | 可选 | 外部展示链接；非空时校验为 `https://`、`http://` 或站内根相对路径 `/` |
| `linkLabel` | `string` | 可选 | 外部链接按钮文案 |
| `order` | `int` | 可选 | 置顶序号（正整数，升序优先） |
| `draft` | `boolean` | 可选 | 草稿开关（默认 `false`） |
| `body` | Markdown | 可选 | 详情长文（`public/admin/config.yml` 设为 `required: false`，工具型项目可留空） |

#### 1.2 GitHub 离线快照契约（`src/data/github-projects.snapshot.json`）

快照文件由零依赖纯 ESM 模块 `src/data/projects-shared.mjs` 负责显式白名单投影与结构校验（不引入 `zod` 或外部 YAML 库，避免向 `package.json` 添加新依赖及增大 `/admin/` 打包体积）。`repos` 键统一规范化为全小写 `githubRepo.toLowerCase()`，仅持久化页面实际渲染的公开字段（剔除未使用的 `description` 与 `latestRelease.name`）：

```ts
// 逻辑结构示意（由零依赖 src/data/projects-shared.mjs 校验，禁止未知键）
type SyncedAsset = {
  name: string;
  downloadUrl: string; // 必须匹配 ^https://github.com/huiyeo/
  size: number;
  kind: 'installer' | 'archive';
};

type SyncedRepoSnapshot = {
  repo: string;              // GitHub 原始大小写 full_name，如 "huiyeo/Memory-Optimizer"
  htmlUrl: string;           // "https://github.com/huiyeo/<name>"
  primaryLanguage: string | null;
  licenseSpdx: string | null; // "NOASSERTION" / "NONE" 归一为 null
  isArchived: boolean;
  pushedAt: string;          // YYYY-MM-DD
  latestRelease: {
    tagName: string;
    publishedAt: string;     // YYYY-MM-DD
    htmlUrl: string;
    assets: SyncedAsset[];
  } | null;
};

type GithubProjectsSnapshot = {
  schemaVersion: 1;
  syncedAt: string | null;   // 仅在 repos 发生内容差异时更新，避免空 diff
  repos: Record<string, SyncedRepoSnapshot>; // key 为 repo.toLowerCase()
};
```

#### 1.3 统一归一化视图模型（`src/data/projects-shared.mjs` + `src/data/content.ts`）

`src/data/projects-shared.mjs` 提供纯函数 `normalizeProject(data, repoSnapshot)`（接受扁平 frontmatter `data` 与对应仓库快照，供 `content.ts` 与 `/admin/preview-template.mjs` 共用），`src/data/content.ts` 包装输出 `PublishedProject`（保留原始 `entry: CollectionEntry<'projects'>` 供 Astro 5 `render(project.entry)` 与空正文判定使用）：

* **形态判定**：存在 `githubRepo` 时 `archetype = 'tool'`（工具型项目），否则为 `'showcase'`（叙述型项目）。
* **字段回退优先级**：
  * `displayYear`：`latestRelease.publishedAt.slice(0, 4)` → 本地 `year` → `snapshot.pushedAt.slice(0, 4)` → `String(SITE_COPYRIGHT_YEAR)`（显式转字符串，避免数值 `2026` 触发 `localeCompare` 异常）；
  * `displayStack`：本地 `stack` → `[primaryLanguage, licenseSpdx]` 拼接；
  * `displayStatus`：本地 `status` →（若 `snapshot.isArchived` 则 `'已归档'`）→ `latestRelease.tagName` →（有 `githubRepo` 时 `'开源中'`）；
  * `repoUrl`：`snapshot.htmlUrl` → `https://github.com/${githubRepo}`；
  * `primaryDownload`：从 `latestRelease.assets` 按固定扩展名优先级挑选首个匹配项（不区分大小写，先 `.tar.gz` 后单后缀：`.exe`/`.msi` → `.dmg`/`.pkg`/`.AppImage`/`.deb` → `.zip`/`.7z`/`.tar.gz`，同类按 `name.localeCompare` 确定性排序）；若 Release 无匹配资产则回退 `{ downloadUrl: latestRelease.htmlUrl, name: null, size: null, kind: 'release-page' }`；无正式 Release 时为 `null`（页面降级展示源码入口与「暂无正式安装包」提示）。
* **排序规则**：`order` 升序（置顶优先）→ `displayYear` 降序 → `latestRelease.publishedAt`（无则空串）降序 → `id` 升序。

### 2. 离线同步脚本与 CI/CD 编排

#### 2.1 同步脚本（`scripts/sync-github-projects.mjs`）

1. **显式白名单采集**：递归扫描 `src/content/projects/**/*.md`（使用 `src/data/projects-shared.mjs` 内置的零依赖 frontmatter 提取器，仅解析开头 `---` 块中的 `draft` 与 `githubRepo`），跳过 `draft: true`，按全小写去重排序；校验每项符合 `^huiyeo/[A-Za-z0-9._-]+$`。白名单为空时直接写入空快照且不发起网络请求。
2. **公开 REST 拉取**：对白名单内每个仓库通过 Node 22 内置 `fetch` 调用公开 GitHub REST API（`GET /repos/huiyeo/<repo>` 与 `GET /repos/huiyeo/<repo>/releases/latest`）。CI 中附带 `Authorization: Bearer ${GITHUB_TOKEN}`（5,000 次/小时额度），本地演练可无令牌直接运行（2–5 个仓库远低于 60 次/小时未认证额度）。`/releases/latest` 天然排除 draft 与 prerelease 版本，HTTP `404` 视为合法无版本状态（`latestRelease: null`）；其余非 2xx 响应均直接报错退出。
3. **Fail-Closed 安全与生命周期隔离**：
   * 硬断言 `private === false && !disabled` 且 `full_name.toLowerCase()` 匹配白名单；不满足即报错退出且不覆盖旧快照。
   * 对公开归档仓库（`archived === true`）不中断全批次同步，将其记录为 `isArchived: true`（由归一化层默认展示「已归档」并保留既有 Release 下载）。
   * 过滤资产仅保留安装包/归档白名单，显式剔除 `.sha256` / `.sig` / `.asc` / `.pdb` / `.map` / `.blockmap` / `.txt`；校验所有输出 URL 均以 `https://github.com/huiyeo/` 开头。
   * 将新生成的 `repos` 与现有快照的 `repos` 做规范化深度比对——仅存在内容差异时更新 `syncedAt` 并原子写盘，确保无变更时 `git diff` 为空。
   * 同时提供 `--check` 模式，复用同一套白名单、结构与隐私校验逻辑供 `sync` 预校验与 `scripts/check.sh` 调用。
4. **结构化日志**：输出每仓库的 `repo`、`tagName`、`isArchived`、`selectedAssets`、`skippedAssets`、`status`（`synced` / `no-release`）与 REST 响应头 `x-ratelimit-remaining`。

#### 2.2 工作流编排（`.github/workflows/ci.yml` 与 `.github/workflows/sync-github-projects.yml`）

* **改造 `ci.yml`**：
  * 在 `on:` 中增加 `workflow_call:`，声明显式输入 `ref`（string，可选，默认 `''`）与 `deploy`（boolean，默认 `false`）。
  * `check` 与 `deploy` 两个作业中的 `actions/checkout@v7`（本仓库采用 SHA-256 Git 对象格式所必需）统一传入 `with: ref: ${{ inputs.ref || github.sha }}`，确保被调用时检出最新推送的快照 commit 而非触发时刻的旧 `github.sha`。
  * `deploy` 作业条件更新为 `github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch' || inputs.deploy == true)`（避免在 `schedule` 触发的 `workflow_call` 中因 `github.event_name` 仍为 `'schedule'` 而静默跳过部署），并在 `inputs.deploy == true` 缺失 Cloudflare Secrets 时显式报错失败。
* **新增 `sync-github-projects.yml`**：
  * 触发条件：`schedule`（每日一次非整点 cron，例如 `17 2 * * *` UTC）+ `workflow_dispatch`（不加 `push` 触发器，避免与正常文章/项目提交并发冲突）。
  * 作业级并发控制：`concurrency: { group: sync-github-projects, cancel-in-progress: false }`。
  * `sync` 作业：仅对本作业授予 `permissions: { contents: write }`（GitHub Actions 将默认 `GITHUB_TOKEN` 作用域限定在当前单仓 `huiyeo/524070`，对站主其他仓库仍仅具公开只读能力，无法访问其他私有仓库）。不执行 `npm ci` 或 Playwright，直接运行 `node scripts/sync-github-projects.mjs` 与 `node scripts/sync-github-projects.mjs --check`（预校验失败则中止，绝不推送坏快照）；若 `git diff --quiet src/data/github-projects.snapshot.json` 成立，则输出 `changed=false` 并直接跳过后续测试与部署；若有差异，则以 `github-actions[bot]` 提交推送至 `main`，输出 `changed=true` 与新提交 `sha=$(git rev-parse HEAD)`。
  * `publish` 作业：`needs: sync`、`if: needs.sync.outputs.changed == 'true'`、`permissions: { contents: read }`，通过 `uses: ./.github/workflows/ci.yml`（`secrets: inherit`，`with: { ref: ${{ needs.sync.outputs.sha }}, deploy: true }`）运行完整校验（含 Seam 1 静态产物契约测试与 Seam 2 Playwright 无头浏览器端到端测试）并部署至 Cloudflare Workers。

### 3. 独立项目页模板与 `/admin/` 预览同步

#### 3.1 `src/layouts/ProjectLayout.astro` 与 `src/pages/projects/[slug].astro`

将项目详情页从 `ReadingLayout.astro` 解耦（`ReadingLayout.astro` 专职服务 `/articles/[slug]`）：

* **样式与外壳复用策略**：`ProjectLayout.astro` 复用 `BaseLayout.astro`、顶栏（`← 回到竹林 · 524070.xyz` + `全部作品 →`）、角枝 SVG、`BambooEmblem` 底栏与 `CodeCopyInit.astro`，并显式导入 `reading.css`（复用共享顶栏、底栏、正文 `.prose`、代码块与宽表样式）和 `projects.css`（承载项目页专属样式与单栏正文宽幅覆盖）；移除阅读进度条、竹节目录、竹叶边注侧栏与双栏阅读栅格。
* **三段式页面结构**：
  1. **首屏档案区**：项目标题、可选副标题（仅存在且与 `summary` 不同时显示）、一句话用途、统一由 `ProjectSpecs.astro` 承载的非空规格条（自动适配 1–6 个可选字段），以及主操作条（有安装包/归档时展示「下载最新版本」主按钮含文件名/大小提示 + 「全部版本 / GitHub 仓库 ↗」次按钮；有 `githubRepo` 但无 Release 时降级展示「查看 GitHub 源码 ↗」与「暂无正式安装包」提示；额外填写 `linkUrl` 时展示为补充外链）。
  2. **优缺点对照区**：双栏竹宣纸卡片，并列展示「优点」与「缺点与局限」，移动端单栏堆叠；当两者均为空时整块省略。
  3. **下方可选正文区**：单栏阅读面，仅在 Markdown 正文非空时渲染；内置轻量行内脚注点击展开脚本（适配全局 `rehypeBambooSidenotes` 生成的 `.sn-ref` / `.sn-inline` 标记，使项目正文中的脚注在桌面端与移动端均可正常展开阅读）。
* **结构化数据（JSON-LD）**：工具型项目输出 `SoftwareApplication` + `WebPage`（无 Release 时省略 `softwareVersion` 与 `downloadUrl`，保留 `codeRepository`）；叙述型项目保持 `CreativeWork` + `WebPage`。
* **归档页 `/projects/`**：基于归一化 `PublishedProject` 按 `displayYear` 分组，工具型项目复用既有状态样式展示版本徽标，安全省略空 `displayStatus` / `displayStack` 分隔符。

#### 3.2 `/admin/` 预览模板同步

* 重构 `src/admin/preview-template.mjs` 的 `buildProjectHtml(data, snapshot = null)` 与 `renderProjectSpecs`，复用 `src/data/projects-shared.mjs` 输出与 `ProjectLayout.astro` 主内容区结构一致的 HTML。
* `src/admin/preview.ts` 在构建期静态导入 `src/data/github-projects.snapshot.json` 并传入 `buildProjectHtml`：编辑已同步的工具型项目时直接预览真实版本与下载条；填写尚未同步的新 `githubRepo` 时展示待同步占位提示与 `https://github.com/${githubRepo}` 链接。同时兼容 Sveltia 传入的原生数组与 Immutable 列表对象。

### 4. 首页精简、竹简改造与 0/1/N 内容弹性

* **移除「步阶」与占位竹简**：删除 `SteppingStones.astro`、`src/data/slats.ts`、`site.steps` 及对应样式与术语；调整背景竹影纵向偏移以适配缩短后的首页高度。
* **首屏定位与导航**：首页顶栏导航统一为「作品」（`#works`）与「随笔」（`#notes`），并修订首屏次行文案以去除「踏石」并交代站主关注方向。
* **竹简 0/1/N 弹性**：`BambooSlats.astro` 仅渲染真实已发布项目（上限 `HOME_SLATS_LIMIT = 5`）；0 件项目时省略竹简外框装饰线并展示空态提示；1 件项目时桌面端满宽展开；2–5 件保持零文本重排展卷与移动端竖向展卷交互；空 `displayStatus`/`displayStack` 时条件隐藏分隔点。

### 5. 测试与离线夹具隔离策略

* `tests/astro_test_helpers.py` 的隔离夹具构建（`get_shared_fixture_astro_site()`）向 `/tmp` 副本写入受控的离线快照与 2 篇工具型夹具（1 篇含模拟 Release 资产与优缺点，1 篇为 0-Release 降级），并保留既有叙述型夹具，全程零外网请求。
* `scripts/check.sh`（共 5 阶段：1 Shell 语法、2 JS/MJS 语法、3 GLSL/工作流/路径与隐私静态守卫、4 Astro 检查与构建、5 Seam 1/Seam 2 测试）在 Stage 2 新增 `scripts/*.mjs` 语法校验，在 Stage 3 通过 `node scripts/sync-github-projects.mjs --check` 统一执行快照白名单、非私有、URL 来源与非 URL 字段邮箱类 PII 静态校验，避免 Node 与 Python 双份重复实现。

### 6. ADR 冲突与演进说明

按照 `docs/agents/domain.md` 的 ADR 冲突显式标记规范，本设计取代以下既有 ADR 条款，实施时需新增 `docs/adr/0007-github-tools-sync-and-project-layout.md` 记录演进：

* **取代 `ADR-0005` 局部条款**：主站首页架构不再包含「步阶」区块。
* **取代 `ADR-0006` 局部条款**：(a) 移除「筹备中」占位竹简；(b) 项目排序依据由纯手填 `year` 演进为归一化后的 `displayYear`（优先最新 Release 年份）；(c) `/projects/[slug]/` 及其 `/admin/` 预览由复用文章「阅读页样式」演进为独立 `ProjectLayout.astro`。

## Alternatives Considered

### Alternative A: 在 `astro build` 构建期间直接调用 GitHub API

* **Pros**: 无需维护本地快照文件与独立同步脚本，每次构建实时获取远端数据。
* **Cons**: 破坏 `./scripts/check.sh --build-only` 与 `/tmp` 隔离夹具构建的离线确定性；单次 CI 多次构建易触发未认证 60 次/小时限流（403）；外部 API 故障会阻断 `/admin/` 随笔发布。
* **Reason for Rejection**: 离线构建与发版隔离属于核心稳定性约束，故改为同步与构建分离的离线快照模式。

### Alternative B: 零同步脚本，静态直链 `/releases/latest` + 前端脚本渐进增强

* **Pros**: 无同步脚本、无定时工作流与无快照文件，代码量最少，且无定时同步延迟。
* **Cons**: 静态 HTML 与 `SoftwareApplication` JSON-LD 缺失最新版本号与安装包直链；访客在共享公网 IP 环境下可能触发浏览器端 60 次/小时未认证限流，导致下载直链退化。
* **Reason for Rejection**: 本设计优先保障静态 HTML 与结构化数据直接产出版本号与安装包直链，不依赖访客端请求与限流，因此选择每日定时同步快照。

### Alternative C: 通过全账号 Topic 扫描（`GET /user/repos`）自动发现工具仓库

* **Pros**: 在 GitHub 仓库打 Topic 标签即可自动上架，省去站内一次性登记。
* **Cons**: 存在误拉非公开、实验或 Fork 仓库的隐私面；缺乏主站单一可审计清单；无法自动提供竹简所需的 ≤6 字中文 `foldedTitle` 与优缺点要点。
* **Reason for Rejection**: 违反显式白名单隐私边界，且无法满足竖排竹简与优缺点字段需求。

### Alternative D: 将「优点 / 缺点」与 6 字竹简名存放在各工具仓库的 `.524070.json`

* **Pros**: 上架新工具时无需在主站 `/admin/` 中编辑，单个工具仓库自包含展示元数据。
* **Cons**: 将主站特有的 6 字竖排竹简 UI 约束耦合至独立桌面工具仓库；同步项目脱离 `/admin/` 统一管理、置顶排序与实时预览。
* **Reason for Rejection**: 为保持主站与外部工具仓库的职责解耦并保留 `/admin/` 统一策展能力，采用精简后的本地项目元数据叠加快照模式。

### Alternative E: 强制保留 `year` 必填（或 `.superRefine()` 条件必填），或拆分为 `projects` + `tools` 两个集合

* **Pros**: 保留 `year` 全局必填无需回退逻辑；`.superRefine()` 可在构建期拦截无年份的叙述型项目；拆双集合可为两类项目分别设表单。
* **Cons**: 保留 `year` 必填会增加工具型项目登记字段；Sveltia CMS 无法校验 `.superRefine()` 条件必填，会导致 `/admin/` 保存通过但 CI 异步失败且增加测试解析复杂度；拆双集合会扩大 `/admin/` 侧栏、预览模板与测试维护面。
* **Reason for Rejection**: `normalizeProject()` 已有确定性的 `displayYear` 回退链（Release 年份 → 手填年份 → `pushedAt` → `SITE_COPYRIGHT_YEAR`），将 `year` 设为全域纯可选可实现单一集合与 100% CMS/Zod 行为一致。

### Alternative F: 定时同步自动创建 PR（人工 Merge）或仅用临时快照部署不提交 Git

* **Pros**: 自动 PR 兼容严格分支保护；不提交 Git 可避免仓库出现自动同步 commit 且无需 `contents: write`。
* **Cons**: 自动 PR 需要人工合并，容易因遗忘导致新版长期停滞未上线；不提交 Git 会使 `main` 快照落后于线上，普通 `/admin/` 发文触发 `push` 部署时会用旧快照回滚已上线的新版本号。
* **Reason for Rejection**: 采用预校验通过后自动提交 `main` 并经显式 `sha` 触发 `workflow_call` 部署，同时保证自动闭环与 Git 状态一致。

### Alternative G: 复用 `ReadingLayout.astro` 仅条件隐藏正文与侧栏

* **Pros**: 无需新增布局文件，样式复用路径短。
* **Cons**: 长文阅读页与工具档案页的 DOM 语义（`.article-hero`、`.article-title`）与条件分支互相缠绕，不利于工具页独立演进。
* **Reason for Rejection**: 工具型项目与长文随笔在首屏结构、JSON-LD 语义与交互组件上差异显著，拆分为独立 `ProjectLayout.astro` 边界更清晰。

### Alternative H: 为「步阶」补 `/admin/` 表单，或保留暗喻导航与占位竹简

* **Pros**: 维持原有三段首页结构；在真实项目极少时靠占位竹简补足数量。
* **Cons**: 站主无内容填入「步阶」，补表单只会固化无用维护面；暗喻导航（`竹简`/`拔节`）对首次访客存在理解门槛，不可点击的占位卡无实际信息价值。
* **Reason for Rejection**: 直接移除「步阶」与占位竹简，顶栏统一采用直白的「作品 / 随笔」。

### Alternative I: 本期同步纳入「公开灵感收藏」与私密日记

* **Pros**: 在同一迭代内覆盖站主更多日常记录场景。
* **Cons**: 私人日记存入公开仓库（即使设 `draft: true`）会直接暴露于 Git 历史；公开灵感收藏涉及外部视频/媒体外链失效与三方嵌入，与 `attach_strict_listeners`（拦截控制台报错与三方网络请求失败的 Playwright 监听器）及低维护目标冲突。
* **Reason for Rejection**: 私人日记永久排除在本公开仓库之外；公开灵感收藏移出本期，留待未来独立评估。

--------------------------------------------------------------------------------

## Non-Functional Requirements

* **Security & Privacy（安全与隐私）**：
  * **四层隔离**：(1) 仅查询非草稿本地项目显式声明的 `githubRepo` 白名单；(2) `sync` 作业仅使用当前单仓默认 `GITHUB_TOKEN`，架构上无法读取其他私有仓库；(3) 同步脚本硬校验公开且未禁用状态并经零依赖显式白名单投影，剥离全部作者/提交者/邮箱与原始响应体；(4) `scripts/check.sh` Stage 3 复用同一校验器静态阻断快照隐私回归。
  * **XSS 与链接安全**：不通过 `set:html` 注入任何来自 GitHub API 的远端文本或 HTML；所有同步链接校验 `^https://github\.com/huiyeo/`，手动 `linkUrl` 校验 `^https?://` 或站内根相对路径 `/`。
* **Performance, Cost & Quota（性能、成本与配额）**：
  * **零 Worker 计算开销与零安装包存储占用**：站点维持纯静态资产托管于 Cloudflare Workers Static Assets，安装包直链 GitHub Releases。
  * **配额与空闲 CI 节制**：每仓库 2 次 REST 请求，2–10 个仓库单次同步仅消耗 4–20 次请求（远低于 5,000 次/小时额度）；同步作业不运行 `npm ci` 与 Playwright，快照无内容差异时跳过后续 `check` 与 `deploy` 作业。
* **Rollout & Rollback（上线、降级与回滚）**：
  * **向后兼容**：既有叙述型项目与文章路由无需改写即可通过新 schema 与布局渲染；旧 `/#path` 书签落回首页顶部，不产生 404。
  * **故障保底与回滚**：同步脚本遇到 API 错误或校验失败时非零退出且不覆盖旧快照，线上站点不受影响；任意已上线变更可通过 `git revert` 经 `ci.yml` 原子回滚，或在 Cloudflare Workers 控制台回切历史部署。

## Risks & Limits

| 风险 / 边界限制 | 影响 | 缓解措施 |
| :--- | :--- | :--- |
| **GitHub Actions 60 天不活跃自动停用定时任务** | 公开仓库连续 60 天无提交时，GitHub 会自动暂停 `schedule` 触发，导致后续新 Release 不再自动同步 | 在文档中明确标注该平台限制；需要时通过 GitHub Actions 界面一键重新启用并手动触发 `workflow_dispatch`（不引入保活刷提交机器人） |
| **`main` 并发推送竞态或未来开启强制 PR 分支保护** | `sync` 作业推送快照期间若恰逢 `/admin/` 提交，可能出现非快进推送失败；若未来限制直接 push `main`，自动提交会受阻 | `sync-github-projects.yml` 配置独立 `concurrency` 组；推送前先 `git pull --rebase` 并若失败则显式报错退出（留待下次运行重试）；如未来启用强制 PR 保护，再切换为 PR 合入模式 |
| **首页竹简上限与单 Release 资产数上限** | 首页竹简硬性上限 `HOME_SLATS_LIMIT = 5`；REST `/releases/latest` 默认返回每页最多 30 条 `assets` | 超过 5 件的项目完整收录于 `/projects/` 归档页；单工具只展示 1 个主下载按钮 + 「全部版本 / GitHub 仓库」链接，多平台/多架构用户经 Release 页获取其余文件 |
| **公开仓库文案中含个人敏感信息** | 同步脚本只拦截非公开仓库与邮箱格式字符串，无法语义识别用户在公开仓库名或文件名中主动写入的个人信息 | 快照已裁剪未渲染的 `description` 与 `latestRelease.name` 自由文本字段，最小化外部输入面；发布前由站主自主确认公开仓库与 Release 命名 |

## Additional Resources

* [GLOSSARY.md](../../GLOSSARY.md)（竹林主站术语与命名边界）
* [ADR-0004](../adr/0004-bamboo-home-and-go-easter-egg.md)（主站与 `/go/` 玻璃苔庭解耦约束）
* [ADR-0005](../adr/0005-astro-chinese-single-deploy.md)（纯静态 Astro 与 Cloudflare Workers 单一发布链路）
* [ADR-0006](../adr/0006-git-based-cms-admin.md)（`/admin/` Sveltia CMS 预览与 Schema 一致性契约）

## Future Improvements

* **事件驱动分钟级同步**：若未来 24 小时同步延迟不再满足需求，可评估使用权限仅限于单仓 `contents: write` 的 GitHub App 替代定时轮询（避免分发跨仓库长期个人 PAT）。
* **公开灵感收藏（独立迭代）**：若后续确认有稳定维护需求，可复用本设计的离线快照同步机制单独扩展独立路由，不污染 `projects` 与 `articles` 模型。

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Execution Phases & Checkpoints

为保证每个增量阶段均可独立编译、测试并保持绿灯，将全部 29 项文件变更拆分为 4 个垂直交付阶段（每阶段与其对应测试同步落地；沙箱环境下将 `./scripts/check.sh` 拆为 `--build-only` + `--seam1-only`，完整验证执行 `REQUIRE_SEAM2=1 ./scripts/check.sh --test-only`）：

1. **Phase 1 — 首页精简（「步阶」与占位竹简移除）**：落地 Items 16–22 + `test_astro_home.py`（移除 `#path`/步阶断言、更新顶栏断言与 0 项目守卫）+ `test_astro_projects.py`（移除占位竹简断言、增加 0 项目守卫）+ `astro_test_helpers.py`（移除 `TRAILING_WIP_SLATS_COUNT`）+ `visual_audit.py`（移除 `#path` 滚动定位）。
   * *Checkpoint*: `./scripts/check.sh --build-only && ./scripts/check.sh --seam1-only`（全绿）。
2. **Phase 2 — 零依赖同步模块、快照隐私守卫与 CI 编排**：落地 Items 1, 2, 6, 7, 8, 23, 25（`projects-shared.mjs`、初始空快照、`sync-github-projects.mjs`、`ci.yml`、`sync-github-projects.yml`、`scripts/check.sh` Stage 2/3 守卫、`test_github_sync.py`）。
   * *Checkpoint*: `./scripts/check.sh --build-only && ./scripts/check.sh --seam1-only`（含离线同步与隐私单测全绿）。
3. **Phase 3 — 精简 Schema/CMS、独立 `ProjectLayout.astro` 与 `/admin/` 预览对齐**：落地 Items 3, 4, 5, 9–15 + `astro_test_helpers.py`（注入离线夹具快照与 2 篇工具型夹具）+ `test_astro_home.py` / `test_astro_projects.py` / `test_astro_admin.py`（`h1.project-title`、新布局与快照预览一致性、Sveltia 配置校验）。
   * *Checkpoint*: `./scripts/check.sh --build-only && ./scripts/check.sh --seam1-only` + `REQUIRE_SEAM2=1 ./scripts/check.sh --test-only`。
4. **Phase 4 — 视觉审计扩展与文档/ADR 更新**：落地 Item 27（工具型项目预览桌面/移动端截图）+ Items 28–29（`GLOSSARY.md`、`README.md`、`AGENTS.md`、`docs/adr/0007-github-tools-sync-and-project-layout.md`）。
   * *Checkpoint*: 全量 `REQUIRE_SEAM2=1 ./scripts/check.sh` + `scripts/visual_audit.py --dist dist` 逐张目检。

### Target Files to Create / Modify / Delete

#### 一、数据模型、同步脚本与 CI 编排

##### 1. `src/data/projects-shared.mjs` (Create)
* **Type / Scope**: 零依赖纯 ESM 共享逻辑模块（Astro、Node 预览模板、同步脚本与校验守卫共用；附完整 JSDoc `@typedef`/`@param`/`@returns` 以通过 `astro/tsconfigs/strict` 类型检查）
* **Proposed Changes**: 定义 `GITHUB_REPO_RE`（`^huiyeo/[A-Za-z0-9._-]+$`）、`ALLOWED_URL_RE`（`^https://github\.com/huiyeo/`）、不区分大小写的资产分类与扩展名优先级（先匹配 `.tar.gz`；`installer`: `.exe` / `.msi` > `.dmg` / `.pkg` / `.AppImage` / `.deb`；`archive`: `.zip` / `.7z` / `.tar.gz`；排除 `.sha256` / `.sig` / `.asc` / `.pdb` / `.map` / `.blockmap` / `.txt`）；实现零依赖 frontmatter 提取器（仅解析开头 `---` 块的 `draft` 与 `githubRepo`，兼容 LF/CRLF 与引号/无引号标量）、严格键白名单快照校验器 `validateSnapshot(snapshot, allowlist)`（拒绝未知键、私有标记、白名单外键与非 URL 字段中的邮箱格式 `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}`）、`selectPrimaryDownload(latestRelease)`，以及接受扁平 `data` 的 `normalizeProject(data, repoSnapshot)`（将 `SITE_COPYRIGHT_YEAR` 转为字符串，将 `"NOASSERTION"`/`"NONE"` 协议归一为 `null`，按全小写键查快照）。

##### 2. `src/data/github-projects.snapshot.json` (Create)
* **Type / Scope**: 版本受控的离线同步快照数据文件
* **Proposed Changes**: 初始化符合 `schemaVersion: 1` 契约的基线空快照（`{ "schemaVersion": 1, "syncedAt": null, "repos": {} }`），供 `astro build` 与测试离线读取。

##### 3. `src/content.config.ts` (Modify)
* **Type / Scope**: Astro Content Collections Zod Schema
* **Proposed Changes**: 精简 `projects` 集合 schema：保留 `title`、`foldedTitle`（`min(1).max(6)`）、`summary` 为必填；新增可选 `githubRepo`（`.nullish().transform(...)` 将空串/null 转为 `undefined` 后 piped 校验 `GITHUB_REPO_RE`）、`pros` 与 `cons`（`.nullish().transform(...)` 归一为去空字符串数组）；将 `subtitle`、`year`（`z.union([z.string(), z.number()]).nullish().transform(...)` 后 piped 校验 `^\d{4}$`）、`role`、`stack`、`status` 改为可选；为 `linkUrl` 补充 `^https?://` 或 `/` 协议前缀校验。不设 `.superRefine()` 条件必填。

##### 4. `public/admin/config.yml` (Modify)
* **Type / Scope**: 内容发布页（Sveltia CMS）集合与字段配置
* **Proposed Changes**: 与 `src/content.config.ts` 保持 1:1 字段与必填性一致：`projects` 新增 `githubRepo`（含正则校验）、`pros` 与 `cons`（`widget: list`，嵌套 `field: { name: item, label: 条目, widget: string }`，`required: false`）；将 `subtitle`、`year`、`role`、`stack`、`status` 与 `body` 设为 `required: false`；更新 `projects.summary` 模板避免 `year` 留空时出现悬挂分隔符（如 `{{title}}{{year | ternary(" · " + year, "")}}{{draft | ternary(" · 草稿", "")}}`）。

##### 5. `src/data/content.ts` (Modify)
* **Type / Scope**: 站点内容查询与排序层
* **Proposed Changes**: 静态导入 `src/data/github-projects.snapshot.json`，通过 `normalizeProject(entry.data, snapshot.repos[key])` 将非草稿 `projects` 包装为 `PublishedProject`（保留 `entry: CollectionEntry<'projects'>` 供 `[slug].astro` 调用 `render(project.entry)` 与判断 `Boolean(project.entry.body?.trim())`）；`getPublishedProjects()` 按 `order` 升序 → `displayYear` 降序 → `latestRelease.publishedAt` 降序 → `id` 升序排列。

##### 6. `scripts/sync-github-projects.mjs` (Create)
* **Type / Scope**: 零依赖 Node 22 ESM 同步与校验脚本
* **Proposed Changes**: 支持 CLI 参数 `--projects-dir`、`--snapshot-path`、`--check` 及环境变量 `GITHUB_API_BASE_URL`（默认 `https://api.github.com`，供离线单测指向本地 Python `http.server`）与可选 `GITHUB_TOKEN`。常规同步模式：递归扫描 `projects/**/*.md` 提取非草稿 `githubRepo` 白名单；白名单为空时写入空快照不联网；非空时调用 REST `GET /repos/huiyeo/<repo>` 与 `GET /repos/huiyeo/<repo>/releases/latest`（404 视为 `latestRelease: null`，其余非 2xx 失败退出）；硬校验 `private === false && !disabled`，保留 `isArchived: boolean`；经 `projects-shared.mjs` 显式字段投影与验证；仅在规范化后的 `repos` 发生内容差异时更新 `syncedAt` 并原子写盘；打印结构化每仓库日志与 `x-ratelimit-remaining`。`--check` 模式执行离线白名单、结构与隐私守卫校验。

##### 7. `.github/workflows/ci.yml` (Modify)
* **Type / Scope**: 主校验与 Cloudflare Workers 部署工作流
* **Proposed Changes**: 在 `on:` 增加 `workflow_call:` 并声明输入 `ref`（string，默认 `''`）与 `deploy`（boolean，默认 `false`）；`check` 与 `deploy` 中的 `actions/checkout@v7` 均传入 `with: ref: ${{ inputs.ref || github.sha }}`；`deploy` 条件扩展为 `github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch' || inputs.deploy == true)`，且当 `inputs.deploy == true` 缺失 Cloudflare Secrets 时报错退出。

##### 8. `.github/workflows/sync-github-projects.yml` (Create)
* **Type / Scope**: 每日定时 + 手动触发同步工作流
* **Proposed Changes**: 触发器为 `schedule`（`cron: '17 2 * * *'`）+ `workflow_dispatch`，配置 `concurrency: { group: sync-github-projects, cancel-in-progress: false }`；`sync` 作业仅声明作业级 `permissions: { contents: write }`，使用 `actions/checkout@v7` 与 `actions/setup-node@v7`（无 `npm ci`、无 Playwright），依次运行 `node scripts/sync-github-projects.mjs` 与 `node scripts/sync-github-projects.mjs --check`；无 diff 时输出 `changed=false` 退出；有 diff 时先 `git pull --rebase` 再以 `github-actions[bot]` 提交并推送至 `main`，输出 `changed=true` 与 `sha=$(git rev-parse HEAD)`；`publish` 作业仅声明 `permissions: { contents: read }`，在 `changed == 'true'` 时通过 `uses: ./.github/workflows/ci.yml`（`secrets: inherit`，`with: { ref: ${{ needs.sync.outputs.sha }}, deploy: true }`）触发校验与部署。

#### 二、独立项目页、归档页与 `/admin/` 预览对齐

##### 9. `src/layouts/ProjectLayout.astro` (Create)
* **Type / Scope**: 独立项目详情页布局（解耦自 `ReadingLayout.astro`）
* **Proposed Changes**: 基于 `BaseLayout.astro`，显式导入 `../styles/reading.css` 与 `../styles/projects.css`；复用竹林顶栏、底栏、`renderCornerBranchSvg()` 与 `CodeCopyInit.astro`（移除 `.top-progress`、`BambooToc`、`BambooSidenotes` 与双栏 `.reading-grid`）；构建三段式 DOM：(1) `.project-hero`（`h1.project-title`、可选 `.project-subtitle`（仅与 `summary` 不同时显示）、`.project-summary`、`ProjectSpecs.astro` 规格条、`.project-actions` 操作条）；(2) 条件 `.project-verdict`（双栏 `.verdict-pros` / `.verdict-cons`，全空时省略）；(3) 条件 `.project-body`（单栏 `.prose#prose-body`，无正文时省略），并内联约 10 行 `.sn-ref` 点击切换脚本支持正文行内脚注展开。

##### 10. `src/pages/projects/[slug].astro` (Modify)
* **Type / Scope**: 项目详情参数化静态路由（`[slug]`）
* **Proposed Changes**: 移除重复的 `projects.css` 导入，改用 `ProjectLayout.astro` 与 `PublishedProject`；仅在 `Boolean(project.entry.body?.trim())` 时调用 `render(project.entry)` 并渲染 `<Content />`；按 `archetype` 生成 `SoftwareApplication`（无 Release 时省略 `softwareVersion`/`downloadUrl`）或 `CreativeWork` + `WebPage` JSON-LD。

##### 11. `src/components/ProjectSpecs.astro` (Modify)
* **Type / Scope**: 项目规格元信息组件（首屏唯一规格区）
* **Proposed Changes**: 适配可选字段（`version`、`year`、`role`、`stack`、`status`、`license`），仅渲染非空项，不再在 `status` 字段中混放下载或外部链接。

##### 12. `src/pages/projects/index.astro` (Modify)
* **Type / Scope**: `/projects/` 全部作品归档页
* **Proposed Changes**: 基于归一化 `PublishedProject` 按 `displayYear` 分组；工具型项目复用 `archive.css` 既有 `.archive-status-text` 展示版本徽标（无需修改 `archive.css`），条件渲染可选 `displayStatus` 与 `displayStack` 避免多余分隔符。

##### 13. `src/styles/projects.css` (Modify)
* **Type / Scope**: 项目页与 `/admin/` 项目预览共享样式表
* **Proposed Changes**: 将 `.project-specs` 由固定 4 列改为自适应栅格（`repeat(auto-fit, minmax(140px, 1fr))`）；新增 `.project-hero`、`.project-title`、`.project-subtitle`、`.project-summary`、`.project-actions`（主下载按钮与次操作链接）、`.project-verdict`（桌面双栏、`<= 720px` 单栏的竹宣纸优缺点卡片）、`.project-body`（将 `.project-body .prose` 宽幅覆写为 `max-width: 760px`）、`.project-body .sn-inline.open { display: block; }` 及 `prefers-reduced-motion` 覆盖，保证 1280px 与 390px 均无横向溢出。

##### 14. `src/admin/preview-template.mjs` (Modify)
* **Type / Scope**: `/admin/` 实时预览纯函数模板
* **Proposed Changes**: 保持 `buildArticleHtml()` 不变；更新 `renderProjectSpecs()` 匹配可选规格项；重构 `buildProjectHtml(data, snapshot = null)` 复用 `normalizeProject(data, repoSnapshot)`，输出与 `ProjectLayout.astro` 主内容区结构一致的 DOM（`.project-hero`、`.project-actions`、`.project-verdict`、条件 `.project-body`）；当 `githubRepo` 存在且在 `snapshot` 中未命中时，展示「发布并同步后自动加载最新 Release 下载」占位提示与 `https://github.com/${githubRepo}` 链接。

##### 15. `src/admin/preview.ts` (Modify)
* **Type / Scope**: `/admin/` Sveltia CMS 预览桥接脚本
* **Proposed Changes**: 静态导入 `src/data/github-projects.snapshot.json` 并作为第二参数传给 `buildProjectHtml(data, snapshot)`；在 `FIELDS.projects` 新增 `githubRepo`、`pros`、`cons`；升级 `readData()` 同时支持原生数组（`Array.isArray(val)`）与 Immutable 列表（`typeof val?.toJS === 'function'`）。

#### 三、首页精简与竹简 0/1/N 弹性

##### 16. `src/components/SteppingStones.astro` (Delete)
* **Type / Scope**: 废弃首页组件
* **Proposed Changes**: 删除「步阶」组件文件。

##### 17. `src/data/slats.ts` (Delete)
* **Type / Scope**: 废弃竹简占位数据模块
* **Proposed Changes**: 删除 `trailingWipSlats` 占位数据文件；详情链接文案常量（`查看详情 ↗`）收口至 `src/components/BambooSlats.astro`。

##### 18. `src/data/site.ts` (Modify)
* **Type / Scope**: 站点全局静态配置
* **Proposed Changes**: 删除 `SteppingStone` 接口与 `site.steps`；将 `site.tagline[1]` 锁定更新为 `'入林、展卷、拔节，记录自用小工具、架构思考与轻量自托管实践。'`。

##### 19. `src/components/BambooHero.astro` (Modify)
* **Type / Scope**: 首页首屏与顶栏组件
* **Proposed Changes**: 将默认 `navItems` 更新为 `[{ href: '#works', label: '作品' }, { href: '#notes', label: '随笔' }]`，避免指向已移除 `#path` 的失效锚点。

##### 20. `src/pages/index.astro` (Modify)
* **Type / Scope**: 站点首页路由
* **Proposed Changes**: 移除 `SteppingStones` 导入与挂载；将 `navItems` 更新为「作品」（`#works`）与「随笔」（`#notes`）。

##### 21. `src/components/BambooSlats.astro` (Modify)
* **Type / Scope**: 首页「作品（竹简）」展示与交互组件
* **Proposed Changes**: 移除对 `src/data/slats.ts` 的依赖，定义本地 CTA 常量 `查看详情 ↗`，仅渲染真实已发布项目（上限 `HOME_SLATS_LIMIT = 5`）；工具型竹简展示版本徽标，条件渲染 `displayStatus` 与 `displayStack` 分隔符；0 件项目时省略 `.bamboo-scroll-frame`（避免横向装饰线横穿文案）并渲染 `<p class="slats-empty">暂无已发布作品。</p>`；1 件项目时桌面端保持完整展开宽度；2–5 件保持零重排展卷与键盘导航。

##### 22. `src/styles/home.css` & `src/styles/slats.css` (Modify)
* **Type / Scope**: 首页与竹简样式表
* **Proposed Changes**: 从 `home.css` 删除 `.path-section`、`.stepping-stones`、`.stone-card` 及对应 `prefers-reduced-motion` 覆盖，并将 `.dappled-shadow.ds-right` 纵向偏移调整至 `top: 380px`（视觉审计复核）；在 `slats.css` 补充 `.slats-empty` 与 1 枚竹简展开时的显式宽度规则。

#### 四、校验守卫、测试套件与文档更新

##### 23. `scripts/check.sh` (Modify)
* **Type / Scope**: 统一本地与 CI 校验入口（5 阶段：语法检查 → JS/MJS 检查 → GLSL/工作流/路径/隐私守卫 → Astro 检查构建 → Seam 1/2 测试）
* **Proposed Changes**: 在 Stage 2 增加 `for script in scripts/*.mjs; do node --check "${script}"; done`；在 Stage 3 增加 `node scripts/sync-github-projects.mjs --check`，复用同一零依赖校验器验证快照白名单、结构、URL 来源与无邮箱类 PII。

##### 24. `tests/astro_test_helpers.py` (Modify)
* **Type / Scope**: 共享构建、夹具生成与测试辅助层
* **Proposed Changes**: 移除 `TRAILING_WIP_SLATS_COUNT`，将 `expected_home_slat_count(n)` 简化为 `min(n, HOME_SLATS_LIMIT)`；`load_published_projects(projects_dir)` 通过 `node --input-type=module` 复用 `src/data/projects-shared.mjs` 并按 `projects_dir.parents[1] / "data" / "github-projects.snapshot.json"` 解析对应快照，确保与 `content.ts` 排序一致；在 `get_shared_fixture_astro_site()` 中写入受控离线快照与 2 篇工具型夹具（`fixture-tool-released.md` 含优缺点与模拟 Release 资产、`fixture-tool-norelease.md` 为 `latestRelease: null`），同步将 `FIXTURE_PUBLISHED_PROJECT_COUNT` 更新为 `7`。

##### 25. `tests/test_github_sync.py` (Create)
* **Type / Scope**: 同步与隐私守卫离线单元测试
* **Proposed Changes**: 使用 Python 本地 `http.server` 模拟 GitHub REST API 并通过 `GITHUB_API_BASE_URL`、`--projects-dir`、`--snapshot-path` 驱动 Node 子进程测试 `projects-shared.mjs` 与 `sync-github-projects.mjs`：覆盖空清单退出、多资产白名单筛选与优先级（`.exe`/`.msi` 优先、`.tar.gz` 优先于 `.gz`、剔除 `.sha256`/`.pdb`）、0-Release（HTTP 404）降级、归档仓库 `isArchived: true` 非阻塞记录、私有/禁用仓库 fail-closed 拒绝、大小写规范化、非 `huiyeo` URL 与邮箱 PII 拦截，以及无内容差异时不改写 `syncedAt`（零 diff）。

##### 26. `tests/test_astro_home.py`, `tests/test_astro_projects.py`, `tests/test_astro_admin.py` (Modify)
* **Type / Scope**: Seam 1（静态产物契约）+ Seam 2（Playwright 无头浏览器端到端）测试
* **Proposed Changes**:
  * `test_astro_home.py`：移除 `#path`、`>此刻</h2>`、`.stone-card` 与旧 `Vibe Coding / 架构思维 / 极简自托管` 断言（保留 `#grove-time-note` 的 `"此刻 · "` 断言），转为断言首页不含 `#path` 与 `SteppingStones.astro` 已退役，顶栏包含「作品 / 随笔」，将项目页点击断言从 `h1.article-title` 更新为 `h1.project-title`，并在 0 真实项目时安全守卫 `assert_zero_motion` 中的竹简选择器。
  * `test_astro_projects.py`：更新项目页断言匹配 `ProjectLayout.astro`（无 `#top-progress-fill`、无 `#toc-spine`、`h1.project-title`），移除占位竹简断言并在 0 项目时守卫 `slat_blocks[0]`；对线上 `dist/` 动态遍历 `load_published_projects()`（不硬编码真实 slug，遵守 CMS-slug 守卫），对夹具站验证 `fixture-tool-released`（首屏用途/优缺点/主下载/`SoftwareApplication` JSON-LD）、`fixture-tool-norelease`（0-Release 降级）与 `fixture-proj-1`（无空框、行内脚注展开、代码复制、`CreativeWork` JSON-LD）。
  * `test_astro_admin.py`：允许 `projects` 集合的 `body` 为可选并更新 `zod_fields()` 适配多行数组/变换链（无 `.superRefine()`）；向 `buildProjectHtml(e.data, snapshot)` 传入对应站点的离线快照验证项目页主内容结构一致性，并补充 `snapshot = null` 占位分支与空正文省略 `#prose-body` 断言；Seam 2 验证 Sveltia CMS 接受新版 `config.yml`（含 `widget: list` 字段）且零报错。

##### 27. `scripts/visual_audit.py` (Modify)
* **Type / Scope**: 无头 Chromium 视觉审计截图脚本
* **Proposed Changes**: 移除 `#path` 滚动定位（改为直接滚至 `#works` 与 `#notes`）；在 `OUTPUT_NAMES` 新增 `admin_preview_project_tool_desktop.png`（1280×800）与 `admin_preview_project_tool_mobile.png`（390×844），通过 `/admin/` 预览渲染合成的工具型项目样例（含优缺点双栏与下载条，兼容线上 0 工具状态并校验零横向溢出）。

##### 28. `GLOSSARY.md`, `README.md`, `AGENTS.md` (Modify)
* **Type / Scope**: 域术语表、仓库说明与 Agent 校验指引
* **Proposed Changes**: 在 `GLOSSARY.md` 中退役「步阶」并补充「工具型项目」「离线同步快照」条目；在 `README.md` 更新目录结构、视觉审计 PNG 数量、精简项目发布说明与 `node scripts/sync-github-projects.mjs` 手动/定时同步说明；在 `AGENTS.md` 更新视觉审计 PNG 总数（18 张）并将 `src/layouts/ProjectLayout.astro` 与 `src/data/projects-shared.mjs` 纳入 CMS 同步清单。

##### 29. `docs/adr/0007-github-tools-sync-and-project-layout.md` (Create)
* **Type / Scope**: 架构决策记录（ADR）
* **Proposed Changes**: 记录本设计对 `ADR-0005`（移除步阶）与 `ADR-0006`（移除占位竹简、`displayYear` 排序、解耦项目页布局）的演进决策、离线快照同步边界与隐私隔离机制。

### Verification Plan

实施完成后按以下确定性门禁逐项验证：

* **离线构建与静态守卫（沙箱可执行）**：
  * `./scripts/check.sh --build-only`（验证 Shell/JS/MJS 含 `scripts/*.mjs` 语法、GLSL 着色器安全、`actions/checkout@v7+`、CMS-slug 守卫、GitHub 快照隐私守卫、`astro check` 与基于本地快照的离线 `astro build`）
  * `./scripts/check.sh --seam1-only`（验证全部 Seam 1 静态产物契约、Schema/CMS 1:1 校验、预览结构一致性与 `tests/test_github_sync.py` 离线单测）
* **完整端到端浏览器测试（Seam 1 + Seam 2）**：
  * `REQUIRE_SEAM2=1 ./scripts/check.sh --test-only`（`REQUIRE_SEAM2=1` 在缺少浏览器环境时显式报错；Playwright 覆盖首页无 `#path` 与零横向溢出、竹简展卷与键盘切换、双形态项目页、行内脚注展开、`/admin/` Sveltia 新配置加载与预览零报错、`/go/` 未回归）
* **视觉审计**：
  * `/usr/local/venvs/playwright/bin/python scripts/visual_audit.py --dist dist` 并逐张目检全部 18 张 PNG（重点核对首屏与竹简区的垂直间距及留白、竹简展开、工具型项目预览桌面/移动端优缺点双栏与下载条、叙述型项目页与 `/admin/` 预览）。
* **合入后人工上线演练（非本代码 PR 范围）**：
  * 代码变更合入后，站主通过 `/admin/` 或本地新增 `Memory Optimizer` 与 `CleanSweep` 的最小化工具项目条目（`src/content/projects/<slug>.md`），本地无令牌运行 `node scripts/sync-github-projects.mjs` 实测生成快照、二次运行确认 `git diff` 为空，再于 GitHub Actions 手动触发 `workflow_dispatch` 验证 `sync-github-projects.yml` → `ci.yml` 全链路部署。

--------------------------------------------------------------------------------

<!-- Provenance: Indicates initial structural drafting via EGM. -->

*Drafted with EGM*
