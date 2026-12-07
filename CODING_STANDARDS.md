# Coding Standards

Judgement-call rules for code review. Mechanical checks (shell & JS syntax, `/go/` GLSL `pow()` guards, JS/GLSL constant parity, SHA-256 `actions/checkout@v7+` guard, Astro type check & static build, and Seam 1 / Seam 2 tests) live in `scripts/check.sh` and CI. Align domain terminology with `GLOSSARY.md` and architectural constraints with `docs/adr/0001..0005`.

## Visual & Shader

- **Cyclic wrap invisibility (`/go/`)**: Any element wrapped across the toroidal period (stones, cast shadows, refracted lens caustics, HUD callouts) must reach zero visibility strictly inside `PERIOD / 2 - STONE_R` so wraps occur invisibly in fog.
- **Static-dynamic shader split (`/go/`)**: Pre-bake time-invariant terrain and periodic pattern math into startup GPU textures (`BAKE_*_FRAG`); keep `FRAG_SRC` limited to texture lookups, bounded loops with early distance/visibility culls, and dynamic lighting/interaction, and keep `backdrop-filter` blur radii modest over the live WebGL canvas.
- **Reduced-motion specificity (Bamboo Grove & `/go/`)**: `@media (prefers-reduced-motion: reduce)` selectors must match or exceed the specificity of every animated or stateful selector across both the main site and `/go/` (e.g., `#go-board-egg[data-egg-state="revealed"] .egg-shoot-l`, `.bamboo-slat.is-open`, `.culm-node-item.sprouted`, `.stone-card.in-view:hover`, and `#panel.open` — not only their base classes). Do not expose a manual motion-toggle UI button on the main site (`ADR-0004`).

## Interaction & State

- **History coherence (`/go/`)**: Leaving the inline article reader by any path (Esc, browser back button, picking up another stone directly, brand reset) must restore `data.ui.homePath` (`"/go/"`) whenever an article URL was pushed.
- **Graceful fallback & static output**: Astro outputs pure static HTML/CSS/JS (`dist/`) with zero runtime backend (`ADR-0005`). The Bamboo Grove main site must keep zero first-paint WebGL (`ADR-0004`). Every interactive enhancement (Bamboo Slats, Growing Culm, Bamboo Sidenotes, Bamboo Shoot Egg, and `/go/` WebGL board) must degrade cleanly to readable semantic HTML when WebGL or JS is unavailable, and browser-only Playwright tests must skip cleanly when Chrome or Playwright is absent.
