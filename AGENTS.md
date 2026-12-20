# AGENTS.md

## Agent skills

### Issue tracker

Issues 存放在 GitHub Issues（`huiyeo/524070`），通过 `gh` CLI 读写。See `docs/agents/issue-tracker.md`.

### Triage labels

使用默认的五个 canonical labels：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。See `docs/agents/triage-labels.md`.

### Domain docs

Single-context：repo 根目录一个 `GLOSSARY.md` + `docs/adr/`（按需懒创建）。See `docs/agents/domain.md`.

### Coding standards

注释与 workaround 规范（仅在编写代码或执行 `/code-review` Standards 轴前按需读取）。See `docs/agents/coding-standards.md`.

## Verification

- Code, content, build, or shader changes: run `./scripts/check.sh` (runs shell/JS/MJS syntax checks, `/go/` GLSL safety & constant parity, workflow checkout, CMS-slug & GitHub snapshot guards, `npm run check && npm run build`, and Seam 1/Seam 2 tests; auto-detects `/usr/local/venvs/playwright/bin/python` when `PYTHON` is unset, and fails loudly if Playwright/Chrome is missing when `CI` or `REQUIRE_SEAM2=1` is set). In sandboxed environments where Chromium cannot launch inside the sandbox, split into `./scripts/check.sh --build-only` (sandbox-safe stages 1–4) and `./scripts/check.sh --seam1-only` (sandbox-safe Seam 1 tests), followed by `REQUIRE_SEAM2=1 ./scripts/check.sh --test-only` (full Seam 1 + Seam 2 against built `dist/`).
- Tests (`tests/`): live `dist/` assertions must stay CMS-content-agnostic (compatible with 0/1/N entries); feature tests needing specific content shapes (sidenotes, multi-category filter, pager, multi-project slats, drafts/pinning) must reuse `get_shared_fixture_astro_site()` in `tests/astro_test_helpers.py` (enforced by the CMS-slug guard in `scripts/check.sh`).
- Content schema, reading/project layout, or `/admin/` CMS changes (`src/content.config.ts`, `public/admin/config.yml`, `src/pages/admin/`, `src/admin/`, `src/layouts/ReadingLayout.astro`, `src/layouts/ProjectLayout.astro`, `src/pages/articles/[slug].astro`, `src/pages/projects/[slug].astro`, `src/data/bamboo-shared.mjs`, `src/data/projects-shared.mjs`, `src/plugins/markdown-pipeline.mjs`, `@sveltia/cms` version): follow `docs/adr/0006-git-based-cms-admin.md` and `docs/adr/0007-github-tools-sync-and-project-layout.md`, keep `src/admin/preview-template.mjs` structurally in sync with the reading and project templates, keep modules imported by `src/admin/*.mjs` as plain ESM `.mjs` (executed directly by Node in tests), and verify with `REQUIRE_SEAM2=1 ./scripts/check.sh`.
- Visual, shader, or CSS changes: run `scripts/visual_audit.py --dist dist` using a Playwright-enabled Python (e.g. `/usr/local/venvs/playwright/bin/python scripts/visual_audit.py --dist dist`; covers 18 PNGs across Bamboo Grove home/mobile, Bamboo Shoot Egg, article/project pages, `/articles/` & `/projects/` archives, `404.html`, `/go/`, and `/admin/` live, rich-media & tool-project desktop/mobile preview) and visually inspect every generated PNG before concluding.
- `/go/` shader or rendering perf changes: run `python3 scripts/perf_audit.py --dist dist` to compare before/after `/go/` WebGL frame latency.
