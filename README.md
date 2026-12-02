# 524070.xyz

「玻璃苔庭」光学玻璃与苔藓寒砂焦散微景观风格的 3D 循环围棋个人门户（中英双语、纯静态零依赖）。

## 目录结构

```text
.
├── build.py                # 零依赖 Python 3 静态站点构建器
├── deploy.sh               # 服务器端一键测试 + 构建 + 同步至 Web 根目录
├── deploy.env.example      # 部署配置模板（复制为 deploy.env 后填写，不入库）
├── content/
│   ├── site.json           # 站点元数据、6 枚棋子布局与中英双语文案
│   └── articles/           # 中英双语 Markdown 文章（<slug>.zh.md / .en.md）
├── src/assets/
│   ├── board.js            # WebGL 双层光学玻璃 + 3D 绒感苔丘 + 水波焦散与周期循环棋盘引擎
│   ├── style.css           # 玻璃苔庭暗室磨砂视觉样式、内嵌阅读器与响应式布局
│   └── favicon.svg         # 站点图标
└── tests/                  # Python unittest 测试套件（静态构建、内容完整性、Markdown 与浏览器冒烟）
```

## 本地开发与预览（只需 Python 3.10+）

1. **运行测试**：
   ```bash
   python3 -m unittest discover -s tests -v
   ```
2. **构建静态产物**（输出到 `dist/`）：
   ```bash
   python3 build.py
   ```
3. **本地启动预览服务器**：
   ```bash
   python3 -m http.server 8000 --directory dist
   ```
   然后浏览器打开 `http://localhost:8000`（英文版 `http://localhost:8000/en/`）。

## 自动发布到 Cloudflare Workers（推荐）

推送到 `main` 后，GitHub Actions（`.github/workflows/ci.yml`）会在 `./scripts/check.sh` 全部通过后自动执行 `python3 build.py` 并通过 `wrangler.jsonc` 发布 `dist/` 到 `524070.xyz` 与 `www.524070.xyz`。

首次接入需配置两个 GitHub Actions Secrets（`CLOUDFLARE_ACCOUNT_ID` 与 `CLOUDFLARE_API_TOKEN`）并清理旧根域名/`www` DNS 记录，可在本地运行交互式引导脚本：

```bash
./scripts/setup-cloudflare-deploy.sh
```

## 备用：发布回自建服务器

1. 将源码同步到服务器上的任意目录（下称 `<源码目录>`）。
2. 首次部署时创建服务器配置（`deploy.env` 不会入库）：
   ```bash
   cp deploy.env.example deploy.env   # 然后填入 TARGET_DIR / WEB_GROUP / SITE_DOMAIN
   ```
3. 执行：
   ```bash
   <源码目录>/deploy.sh
   ```
