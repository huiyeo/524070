#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"
export ASTRO_TELEMETRY_DISABLED=1

MODE="all"
for arg in "$@"; do
  case "${arg}" in
    --build-only) MODE="build" ;;
    --seam1-only) MODE="seam1" ;;
    --test-only) MODE="test" ;;
    *)
      echo "Usage: $0 [--build-only | --seam1-only | --test-only]" >&2
      exit 2
      ;;
  esac
done

if [[ -z "${PYTHON:-}" ]]; then
  if python3 -c "import playwright" >/dev/null 2>&1; then
    PYTHON="python3"
  elif [[ -x "/usr/local/venvs/playwright/bin/python" ]]; then
    PYTHON="/usr/local/venvs/playwright/bin/python"
  else
    PYTHON="python3"
  fi
fi

if [[ "${MODE}" != "test" && "${MODE}" != "seam1" ]]; then
echo "[1/5] Checking shell script syntax..."
bash -n scripts/check.sh scripts/setup-cloudflare-deploy.sh .githooks/pre-commit

echo "[2/5] Checking JS & MJS syntax..."
node --check public/assets/board.js
node --check astro.config.mjs
for plugin in src/plugins/*.mjs src/admin/*.mjs src/data/*.mjs scripts/*.mjs; do
  node --check "${plugin}"
done

echo "[3/5] Checking GLSL safety, JS/GLSL constant parity, workflow, CMS-slug, and GitHub snapshot guards..."
"${PYTHON}" - <<'PY'
import re
from pathlib import Path

src = Path("public/assets/board.js").read_text(encoding="utf-8")

# 1. Verify JS and GLSL share identical board geometry & bake constants
js_vals = {
    "GRID_STEP": float(re.search(r"const GRID_STEP\s*=\s*([0-9.]+)", src).group(1)),
    "PERIOD_CELLS": int(re.search(r"const PERIOD_CELLS\s*=\s*([0-9]+)", src).group(1)),
    "STONE_R": float(re.search(r"const STONE_R\s*=\s*([0-9.]+)", src).group(1)),
    "STONE_H": float(re.search(r"const STONE_H\s*=\s*([0-9.]+)", src).group(1)),
    "BED_H_SCALE": float(re.search(r"const BED_H_SCALE\s*=\s*([0-9.]+)", src).group(1)),
}
js_vals["PERIOD"] = round(js_vals["PERIOD_CELLS"] * js_vals["GRID_STEP"], 4)

shader_blocks = {
    name: body
    for name, body in re.findall(
        r"const\s+(BAKE_[A-Z_]+|FRAG_SRC)\s*=\s*(?:[A-Z_]+\s*\+\s*)?`(.*?)`;",
        src,
        re.S,
    )
}
for required in ("BAKE_COMMON_GLSL", "FRAG_SRC"):
    if required not in shader_blocks:
        raise SystemExit(f"Missing GLSL shader block: {required}")

for key in ("GRID_STEP", "PERIOD", "STONE_R", "STONE_H", "BED_H_SCALE"):
    m = re.search(rf"const float {key}\s*=\s*([0-9.]+)", shader_blocks["FRAG_SRC"])
    if not m:
        raise SystemExit(f"Missing GLSL const float {key} in FRAG_SRC")
    glsl_val = float(m.group(1))
    if abs(glsl_val - js_vals[key]) > 1e-4:
        raise SystemExit(f"Constant drift for {key} in FRAG_SRC: JS={js_vals[key]} vs GLSL={glsl_val}")

for key in ("PERIOD", "BED_H_SCALE"):
    m = re.search(rf"const float {key}\s*=\s*([0-9.]+)", shader_blocks["BAKE_COMMON_GLSL"])
    if not m:
        raise SystemExit(f"Missing GLSL const float {key} in BAKE_COMMON_GLSL")
    glsl_val = float(m.group(1))
    if abs(glsl_val - js_vals[key]) > 1e-4:
        raise SystemExit(f"Constant drift for {key} in BAKE_COMMON_GLSL: JS={js_vals[key]} vs GLSL={glsl_val}")

# 2. Verify every GLSL pow() base across all shaders is guarded against negative/zero NaN in WebGL 1
for shader_name, shader_body in shader_blocks.items():
    for idx, line in enumerate(shader_body.splitlines(), 1):
        for m in re.finditer(r"\bpow\(([^,\n]+),", line):
            base = m.group(1).strip()
            if not any(guard in base for guard in ("max(", "clamp(", "abs(")):
                raise SystemExit(f"Unguarded GLSL pow() base on {shader_name} line {idx}: {line.strip()}")

# 3. Verify GitHub workflows use actions/checkout@v7+ (required by SHA-256 repo)
#    and handle workflow_call safely (never check github.event_name == 'workflow_call',
#    and require explicit ref: on every actions/checkout@ step in workflow_call workflows).
workflows = sorted(Path(".github/workflows").glob("*.y*ml"))
if not workflows:
    raise SystemExit("No GitHub workflow files found in .github/workflows/")
for wf in workflows:
    wf_text = wf.read_text(encoding="utf-8")
    wf_lines = wf_text.splitlines()
    for idx, line in enumerate(wf_lines, 1):
        m = re.search(r"actions/checkout@v(\d+)", line)
        if m and int(m.group(1)) < 7:
            raise SystemExit(
                f"{wf}:{idx} uses actions/checkout@v{m.group(1)}; SHA-256 repo requires @v7+"
            )
        if re.search(r"github\.event_name\s*==\s*['\"]workflow_call['\"]", line):
            raise SystemExit(
                f"{wf}:{idx} checks github.event_name == 'workflow_call'; "
                "reusable workflows preserve the caller's event_name, use inputs.<flag> instead"
            )
    if re.search(r"^\s*workflow_call\s*:", wf_text, re.M):
        for idx, line in enumerate(wf_lines, 1):
            if "uses: actions/checkout@" not in line:
                continue
            step_indent = len(line) - len(line.lstrip())
            has_ref = False
            in_with = False
            for follow in wf_lines[idx:]:
                stripped = follow.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                indent = len(follow) - len(follow.lstrip())
                if indent <= step_indent or (indent == step_indent + 2 and stripped.startswith("- ")):
                    break
                if stripped.startswith("with:"):
                    in_with = True
                    continue
                if in_with and re.match(r"^ref\s*:", stripped):
                    has_ref = True
                    break
                if indent <= step_indent + 2 and in_with:
                    in_with = False
            if not has_ref:
                raise SystemExit(
                    f"{wf}:{idx} uses actions/checkout@ inside a workflow_call workflow without explicit with.ref"
                )

# 4. Verify non-content code, tests, and scripts never hardcode live CMS content route slugs
route_re = re.compile(r"/(?:articles|projects)/([a-z0-9][a-z0-9-]*)/")
scan_exts = {".astro", ".ts", ".js", ".mjs", ".py", ".css", ".html"}
for root_dir in (Path("src"), Path("public"), Path("tests"), Path("scripts")):
    if not root_dir.is_dir():
        continue
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file() or path.suffix not in scan_exts:
            continue
        if path.is_relative_to(Path("src/content")):
            continue
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for m in route_re.finditer(line):
                if not m.group(1).startswith("fixture-"):
                    raise SystemExit(
                        f"{path}:{idx} hardcodes CMS content route '{m.group(0)}'; "
                        "use dynamic content loading or a 'fixture-*' entry from get_shared_fixture_astro_site()"
                    )

# 5. Verify Bamboo Grove GLOSSARY.md _Avoid_ terms stay out of design/ADR docs and UI source
glossary_path = Path("GLOSSARY.md")
if glossary_path.is_file():
    glossary_section = glossary_path.read_text(encoding="utf-8").split("### 玻璃苔庭", 1)[0]
    avoid_terms = []
    for line in glossary_section.splitlines():
        m = re.match(r"^_Avoid_:\s*(.+)$", line.strip())
        if not m:
            continue
        raw = re.sub(r"（[^）]*）|\([^)]*\)", "", m.group(1))
        for part in re.split(r"[、,，]", raw):
            term = part.strip()
            if term and re.search(r"[\u4e00-\u9fff]", term):
                avoid_terms.append(term)
    scan_targets = sorted(Path("docs/designs").glob("*.md")) + sorted(Path("docs/adr").glob("0007*.md"))
    for root_dir in (Path("src/pages"), Path("src/components"), Path("src/layouts")):
        if root_dir.is_dir():
            for path in sorted(root_dir.rglob("*")):
                if path.is_file() and path.suffix in {".astro", ".ts", ".js", ".mjs"}:
                    scan_targets.append(path)
    for path in scan_targets:
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for term in avoid_terms:
                if term in line:
                    raise SystemExit(
                        f"{path}:{idx} uses GLOSSARY.md _Avoid_ term '{term}': {line.strip()}"
                    )

print(f"  GLSL ({len(shader_blocks)} shaders), workflow, CMS-slug, and glossary guards passed.")
PY
node scripts/sync-github-projects.mjs --check

echo "[4/5] Running Astro type check and static build..."
npm run check && npm run build
fi

if [[ "${MODE}" != "build" ]]; then
if [[ "${MODE}" == "seam1" ]]; then
echo "[5/5] Running Seam 1 test suite (skipping browser Seam 2)..."
SKIP_SEAM2=1 ASTRO_TEST_DIST="${ROOT}/dist" "${PYTHON}" -m unittest discover -s tests -v
else
echo "[5/5] Running Seam 1 + Seam 2 test suite..."
if [[ -n "${CI:-}" || "${REQUIRE_SEAM2:-0}" == "1" ]]; then
  "${PYTHON}" - <<'PY'
from tests.astro_test_helpers import CHROME_BIN, HAS_PLAYWRIGHT

if not HAS_PLAYWRIGHT or not CHROME_BIN:
    raise SystemExit(
        f"Seam 2 browser E2E required (CI/REQUIRE_SEAM2), but missing tooling: "
        f"HAS_PLAYWRIGHT={HAS_PLAYWRIGHT}, CHROME_BIN={CHROME_BIN!r} "
        f"(pass PYTHON=/path/to/venv/bin/python if Playwright lives in a virtualenv)"
    )
PY
fi
ASTRO_TEST_DIST="${ROOT}/dist" "${PYTHON}" -m unittest discover -s tests -v
fi
fi
