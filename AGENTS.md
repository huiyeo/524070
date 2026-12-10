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

- Code, content, build, or shader changes: run `./scripts/check.sh` (runs shell/JS/MJS syntax checks, `/go/` GLSL safety & constant parity, workflow checkout guard, `npm run check && npm run build`, and Seam 1/Seam 2 tests; fails loudly if Playwright/Chrome is missing when `CI` or `REQUIRE_SEAM2=1` is set).
- Content schema or `/admin/` CMS changes (`src/content.config.ts`, `public/admin/config.yml`, `src/pages/admin/`, `src/admin/`, `src/plugins/markdown-pipeline.mjs`, `@sveltia/cms` version): follow `docs/adr/0006-git-based-cms-admin.md` and verify with `REQUIRE_SEAM2=1 ./scripts/check.sh` (runs CMS field parity, preview/build HTML parity, real-YAML fixtures, and Seam 2 Sveltia config + preview validator in `tests/test_astro_admin.py`).
- Visual, shader, or CSS changes: run `python3 scripts/visual_audit.py --dist dist` (covers Bamboo Grove home/mobile, Bamboo Shoot Egg revealed state, article/project pages, `/go/`, and `/admin/` live preview) and visually inspect every generated PNG before concluding.
- `/go/` shader or rendering perf changes: run `python3 scripts/perf_audit.py --dist dist` to compare before/after `/go/` WebGL frame latency.
