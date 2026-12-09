# Coding Standards

Judgement-call rules for code review. Mechanical checks (shell/JS/MJS syntax, `/go/` GLSL `pow()` guards, JS/GLSL constant parity, SHA-256 `actions/checkout@v7+` guard, Astro type check & static build, and Seam 1 / Seam 2 tests including `prefers-reduced-motion` computed-style assertions) live in `scripts/check.sh` and CI. Align domain terminology with `GLOSSARY.md` and architectural constraints with `docs/adr/0001..0006`.

## Visual & Shader

- **Cyclic wrap invisibility (`/go/`)**: Any element wrapped across the toroidal period (stones, cast shadows, refracted lens caustics, HUD callouts) must reach zero visibility strictly inside `PERIOD / 2 - STONE_R` so wraps occur invisibly in fog.
- **Static-dynamic shader split (`/go/`)**: Pre-bake time-invariant terrain and periodic pattern math into startup GPU textures (`BAKE_*_FRAG`); keep `FRAG_SRC` limited to texture lookups, bounded loops with early distance/visibility culls, and dynamic lighting/interaction, and keep `backdrop-filter` blur radii modest over the live WebGL canvas.
- **Reduced-motion specificity (Bamboo Grove & `/go/`)**: `@media (prefers-reduced-motion: reduce)` selectors must match or exceed the specificity of every animated or stateful selector across both the main site and `/go/` (not only base classes), verified by Seam 2 computed-style assertions. Do not expose a manual motion-toggle UI button on the main site (`ADR-0004`).

## Interaction & State

- **History coherence (`/go/`)**: Leaving the inline article reader by any path (Esc, browser back button, picking up another stone directly, brand reset, or switching to plain reader via `#plain-toggle`) must restore `data.ui.homePath` (`"/go/"`) whenever an article URL was pushed.
- **Graceful fallback & static output**: Astro outputs pure static HTML/CSS/JS (`dist/`) with zero runtime backend (`ADR-0005`). The Bamboo Grove main site must keep zero first-paint WebGL (`ADR-0004`). Every interactive enhancement (Bamboo Slats, Growing Culm, Bamboo Sidenotes, Bamboo Shoot Egg, and `/go/` WebGL board) must degrade cleanly to readable semantic HTML when WebGL or JS is unavailable. Browser-only Playwright tests may skip only in bare local shells without Chrome/Playwright and must fail loudly in CI (`CI=true` or `REQUIRE_SEAM2=1`).
- **Realistic external-writer fixtures (`/admin/`)**: Test fixtures covering content written by external tools (such as Sveltia CMS in `tests/test_astro_admin.py`) must mirror the tool's actual serialized YAML/frontmatter (unquoted dates/years, explicit `null` for empty optional numbers, `''` for empty optional text), not idealized hand-written Markdown.
