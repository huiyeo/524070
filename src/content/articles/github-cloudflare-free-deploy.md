---
title: 如何用 GitHub 和 Cloudflare 免费部署个人网站
date: 2026-12-10
category: INFRA · 基建
summary: 以本站 524070.xyz 为例，拆解一套零服务器维护成本的个人网站发布链路：用 Astro 生成纯静态产物，借 GitHub Actions 自动校验与构建，再发布到 Cloudflare Workers 静态资源。
readingTime: 约 6 分钟
order: null
draft: false
---

如果你只是想安静地维护一座个人网站——写点文章、放几个作品、偶尔折腾一下前端交互——其实并不需要租一台 24 小时开机的云服务器。

本站 `524070.xyz` 最早跑在轻量 VPS 上，后来彻底收口成了一套更轻的组合：**GitHub 存源码与跑自动构建，Cloudflare Workers 托管静态资源并分发全球**。整套链路跑下来，除了域名续费本身，托管、HTTPS 证书、全球 CDN 与自动部署全部落在免费额度之内。[^1]

> 个人网站最昂贵的成本往往不是服务器租金，而是长期维护系统补丁、网关配置和证书续期的注意力。

## 一、先看整体架构：为什么是这套组合

整条发布链路只有三个环节，没有任何常驻后端进程或数据库：

1. **静态站生成器（Astro）**：把 Markdown 文章、页面模板与样式在构建期一次性编译为 `dist/` 目录下的纯静态文件。
2. **GitHub 仓库 + GitHub Actions**：代码与文章全部以纯文本存在 Git 里；每次推送到 `main` 分支，自动执行检查、构建与发布。
3. **Cloudflare Workers Static Assets**：直接托管 `dist/` 里的静态文件，自带全球边缘分发、自动 HTTPS 与自定义域名绑定。[^2]

相比自己维护一台 VPS + Nginx/Caddy，这套方案把「内容生产」和「线上运维」彻底切开了：你只管改代码或写文章，其余全部交给流水线。

## 二、准备静态站点与 `wrangler.jsonc`

无论你用的是 Astro、Hugo、VitePress 还是手写 HTML，只要构建命令能把最终文件输出到一个固定目录（本仓库是 `dist/`），就可以直接接入。

以本仓库为例，在 `astro.config.mjs` 中显式声明纯静态输出：

```js
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://524070.xyz',
  output: 'static',
  trailingSlash: 'always',
});
```

接着在项目根目录新建 `wrangler.jsonc`，告诉 Cloudflare Workers 静态目录在哪里、要绑定哪些域名：

```jsonc
{
  "name": "site-524070",
  "compatibility_date": "2026-12-01",
  "assets": {
    "directory": "./dist"
  },
  "routes": [
    {
      "pattern": "524070.xyz",
      "custom_domain": true
    },
    {
      "pattern": "www.524070.xyz",
      "custom_domain": true
    }
  ]
}
```

这里的 `custom_domain: true` 非常省心：部署时 Cloudflare 会自动为你接管对应域名的 DNS 解析并签发边缘 TLS 证书，不需要手动配 CNAME 或反代。如果你暂时还没买域名，直接删掉 `routes` 字段即可，部署后 Cloudflare 会自动分配一个免费的 `*.workers.dev` 访问地址。

## 三、在 Cloudflare 创建最小权限凭证

为了让 GitHub Actions 替你执行部署，需要准备两个值：`CLOUDFLARE_ACCOUNT_ID` 和 `CLOUDFLARE_API_TOKEN`。

1. **获取 Account ID**：登录 Cloudflare Dashboard，进入任意域名页面，在浏览器地址栏 `https://dash.cloudflare.com/<32位ID>/...` 或右侧栏的 API 区域即可复制 32 位的 Account ID。
2. **创建 API Token**：打开 `Profile → API Tokens → Create Token`，选择官方模板 **Edit Cloudflare Workers**，按最小权限收紧范围：
   - **Account Resources**：只选你自己的 Cloudflare 账号；
   - **Zone Resources**：选 `Specific zone`，仅勾选你要部署的那个域名（若暂未绑定自定义域名可跳过）。
   - 生成后立即复制保存（页面只显示这一次）。
3. **写入 GitHub Secrets**：进入你的 GitHub 仓库 `Settings → Secrets and variables → Actions`，新增 `CLOUDFLARE_ACCOUNT_ID` 与 `CLOUDFLARE_API_TOKEN` 两个 Repository secrets。[^3]

> **迁移避坑**：如果你的域名此前指向过旧服务器或别的托管平台，部署前请先到 Cloudflare 域名的 `DNS → Records` 里，删掉原有的根域名（`@`）和 `www` 的 `A / AAAA / CNAME` 记录，避免与 `custom_domain` 绑定冲突。邮箱用的 `MX / TXT` 记录和其他子域名请原样保留。

## 四、用 GitHub Actions 串起「先校验，再发布」

在 `.github/workflows/ci.yml` 中，把流水线拆成 `check` 和 `deploy` 两个阶段——校验没通过，绝不碰线上环境：

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: "22"
          cache: "npm"
      - run: npm ci
      - run: npm run check && npm run build

  deploy:
    needs: check
    if: github.ref == 'refs/heads/main' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')
    runs-on: ubuntu-latest
    concurrency:
      group: deploy-cloudflare-workers
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: "22"
          cache: "npm"
      - run: npm ci
      - run: npm run build
      - name: Deploy static assets to Cloudflare Workers
        env:
          CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
        run: npx --yes wrangler@4 deploy
```

这段配置里有两个容易忽略但很实用的细节：

- **`concurrency` 串行锁**：把 `cancel-in-progress` 设为 `false`，确保连续提交两次时，不会把正在上传资源的部署任务半路掐断，而是按顺序排队完成。
- **PR 自动体检**：`pull_request` 只会触发 `check` 而不触发 `deploy`，改模板或调样式时可以放心地先提 PR 验证构建是否正常。

推送代码到 `main`（或在 Actions 页面手动点击 `Run workflow`），等绿灯亮起，打开域名就能看到网站已经在全球边缘节点上线了。

## 五、进阶一步：零后端的网页写作后台

纯静态站常被诟病的一点是「发篇文章还得开终端敲 Git 命令」。其实只要往静态目录里放一个纯前端的 Git-based CMS（本站用的是轻量且免自建 OAuth 的 Sveltia CMS，挂在 `/admin/` 路径下），就能补齐最后一块体验拼图。

它的工作方式非常朴素：

- 页面本身只是静态 HTML 和一份描述字段的 `config.yml`，依旧零后端；
- 登录时使用一枚仅授权单仓库 `Contents: Read and write` 的 GitHub Fine-grained PAT；
- 在浏览器里写完文章、上传配图、点击发布，本质上是替你向 `main` 分支提交一次 commit——紧接着 GitHub Actions 自动接棒校验、构建、上线，几分钟内即可生效。

整套方案从写稿、版本控制、自动化测试到全球分发形成了一个闭环：所有内容都牢牢掌握在自己的 Git 仓库里，不绑定任何专有平台，随时可以整包带走。

---

建站这件事，越轻便才越容易写得久。把基础设施收口到 GitHub 与 Cloudflare 之后，留给自己的就只剩下最单纯的事：写点真正想留下的文字。

[^1]: 公开仓库的 GitHub Actions 免费使用，私有仓库每月也有 2,000 分钟免费构建额度；Cloudflare Workers 的静态资源请求在免费套餐下不计入 Worker 调用额度，对个人博客几乎没有触顶风险。
[^2]: Cloudflare 早期曾将静态托管放在 Pages、动态逻辑放在 Workers；目前官方已主推在 Workers 中直接通过 `assets` 配置托管静态资源，配置文件更统一，也方便日后按需叠加轻量边缘逻辑。
[^3]: 本仓库还附带了交互式引导脚本 `scripts/setup-cloudflare-deploy.sh`，若本机已登录 `gh` CLI，运行脚本即可按提示自动把两个密钥写入 GitHub Secrets。
