# AGENTS.md

## Agent skills

### Issue tracker

Issues 存放在 GitHub Issues（`huiyeo/524070`），通过 `gh` CLI 读写。See `docs/agents/issue-tracker.md`.

### Triage labels

使用默认的五个 canonical labels：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。See `docs/agents/triage-labels.md`.

### Domain docs

Single-context：repo 根目录一个 `GLOSSARY.md` + `docs/adr/`（按需懒创建）。See `docs/agents/domain.md`.

## Verification

- Code, build, or shader changes: run `./scripts/check.sh`.
- Visual, shader, or CSS changes: run `python3 scripts/visual_audit.py` and visually inspect every generated PNG before concluding.
- Shader or rendering perf changes: run `python3 scripts/perf_audit.py` to compare before/after frame latency.
