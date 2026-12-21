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

- Code, content, build, or shader changes: run `./scripts/check.sh` (auto-detects `/usr/local/venvs/playwright/bin/python`; fails loudly if Playwright/Chrome is missing when `CI` or `REQUIRE_SEAM2=1`). Inside sandboxes where Chromium cannot launch, run `./scripts/check.sh --build-only` and `./scripts/check.sh --seam1-only`, then `REQUIRE_SEAM2=1 ./scripts/check.sh --test-only` against built `dist/`.
- Tests (`tests/`): live `dist/` assertions must stay CMS-content-agnostic (0/1/N entries); feature tests needing specific content shapes must reuse `get_shared_fixture_astro_site()` in `tests/astro_test_helpers.py`.
- Content schema, reading/project layout, GitHub sync, or `/admin/` CMS changes: follow `docs/adr/0006-git-based-cms-admin.md` and `docs/adr/0007-github-tools-sync-and-project-layout.md`; keep `src/admin/preview-template.mjs` structurally aligned with both layouts, keep modules imported by `src/admin/*.mjs` as plain ESM `.mjs`, and verify with `REQUIRE_SEAM2=1 ./scripts/check.sh`.
- Visual, shader, or CSS changes: run `scripts/visual_audit.py --dist dist` with a Playwright-enabled Python and inspect every generated PNG before concluding.
- `/go/` shader or rendering perf changes: run `python3 scripts/perf_audit.py --dist dist` to compare before/after frame latency.
