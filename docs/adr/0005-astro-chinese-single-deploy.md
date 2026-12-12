---
status: accepted
---

# 迁移至 Astro 纯中文静态构建，收口为 Cloudflare Workers 单一发布

将静态站点构建体系从手写零依赖 Python 脚本（`build.py`）迁移至 Astro 统一构建（全站含 `/go/` 均由 Astro 输出静态 `dist/`），语言定位由中英双语收敛为纯中文（`/en/` 保留重定向回 `/`，既有英文稿件归档），并退役旧自建 VPS 脚本（`deploy.sh`、`deploy.env.example`），以 GitHub Actions + Cloudflare Workers 静态资源为唯一生产发布链路；字体采用小体积英文字体自托管、中文字体（霞鹜文楷）走国内友好分片 CDN 异步降级。原因：新主站引入步阶、竹简、拔节、独立项目页、标准 Markdown 脚注转竹叶边注、竹节目录与 RSS，继续用 Python 手工拼 HTML 与正则解析 Markdown 维护成本陡增；生产已迁至 Cloudflare Workers，同步维护双语散文与 VPS Python 环境徒增心智负担。

## Considered Options

- **继续扩展 Python `build.py`**：保持零 Node 构建依赖，但需自研组件模板、脚注边注解析、代码高亮与 RSS，后期维护脆弱。
- **双构建器并存（Astro 管主站 + `build.py` 管 `/go/`）**：省去一次性迁入 `/go/` 的工作，但长期维护两套构建工具链与产物拼接逻辑，增加故障面。
- **保留中英双语与 VPS `deploy.sh`**：覆盖面更广，但中式散文语境的双语维护成本高，且需在低配 VPS 上额外维护 Node 构建环境。
- **直接外链 Google Fonts 或完全使用系统字体**：Google Fonts 在国内直连易超时失真，纯系统字体则明显损失竹林原型的温润纸感。

## Consequences

- 仓库引入 Node.js / Astro 构建依赖与锁文件，但构建产物 `dist/` 仍为纯静态文件，运行期零后端常驻开销。
- Cloudflare Workers Static Assets 静态收口约定：`wrangler.jsonc` 启用 `"not_found_handling": "404-page"` 以返回 `dist/404.html`；`public/_headers` 为 `/_astro/*` 配置不可变长缓存、为全站配置基础安全头，其中 `X-Frame-Options` 须保持 `SAMEORIGIN` 以兼容 `/admin/` 同源预览 iframe；因 Workers Static Assets 的 `_redirects` 仅匹配站内相对路径，`www.524070.xyz` → `524070.xyz` 的 301 规范跳转通过 Cloudflare Zone-level Redirect Rule 在边缘完成，不引入 `run_worker_first` Worker 脚本。
- 原 `CODING_STANDARDS.md` 中“零构建依赖”与“VPS 最小 Python 环境运行”前提随之更新；CI 与验收脚本调整为校验 Astro 构建产物 `dist/` 以及 `/go/` WebGL 行为。
