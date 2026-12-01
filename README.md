# 524070.xyz

玄墨宣纸朱砂风格的 3D 抖动像素中国围棋个人门户（中英双语、纯静态零依赖）。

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
│   ├── board.js            # WebGL Raymarched 3D 围棋 + 4x4 Bayer 像素抖动引擎
│   ├── style.css           # 玄墨/宣纸/朱砂视觉样式与响应式布局
│   └── favicon.svg         # 站点图标
└── tests/                  # Python unittest 测试套件（3 个核心 seams）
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

## 发布回服务器

1. 将源码同步到服务器上的任意目录（下称 `<源码目录>`）。
2. 首次部署时创建服务器配置（`deploy.env` 不会入库）：
   ```bash
   cp deploy.env.example deploy.env   # 然后填入 TARGET_DIR / WEB_GROUP / SITE_DOMAIN
   ```
3. 执行：
   ```bash
   <源码目录>/deploy.sh
   ```
