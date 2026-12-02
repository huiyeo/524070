# Coding Standards

Judgement-call rules for code review. Mechanical checks (syntax, GLSL `pow()` guards, JS/GLSL constant parity, tests) live in `scripts/check.sh` and CI.

## Visual & Shader

- **Cyclic wrap invisibility**: Any element wrapped across the toroidal period (stones, cast shadows, refracted lens caustics, HUD callouts) must reach zero visibility strictly inside `PERIOD / 2 - STONE_R` so wraps occur invisibly in fog.
- **Static-dynamic shader split**: Pre-bake time-invariant terrain and periodic pattern math into startup GPU textures (`BAKE_*_FRAG`); keep `FRAG_SRC` limited to texture lookups, bounded loops with early distance/visibility culls, and dynamic lighting/interaction, and keep `backdrop-filter` blur radii modest over the live WebGL canvas.
- **Reduced-motion specificity**: `@media (prefers-reduced-motion: reduce)` selectors must match or exceed the specificity of every animated state selector (e.g., `#panel.open`, not only `#panel`).

## Interaction & State

- **History coherence**: Leaving the inline article reader by any path (Esc, back button, picking up another stone directly, brand reset) must restore `data.ui.homePath` whenever an article URL was pushed.
- **Graceful fallback**: Keep the site zero-dependency static HTML/CSS/ES module. Any interactive feature must degrade to readable semantic HTML when WebGL or JS fails, and browser-only tests must skip cleanly when Chrome or Playwright is absent so minimal VPS deploys pass.
