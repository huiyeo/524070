#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

echo "[1/4] Checking shell script syntax..."
bash -n deploy.sh scripts/check.sh

echo "[2/4] Checking JS syntax..."
if command -v node >/dev/null 2>&1; then
  node --check src/assets/board.js
else
  echo "  (node not installed; skipping JS syntax check)"
fi

echo "[3/4] Checking GLSL safety and JS/GLSL constant parity..."
python3 - <<'PY'
import re
from pathlib import Path

src = Path("src/assets/board.js").read_text(encoding="utf-8")

# 1. Verify JS and GLSL share identical board geometry constants
js_vals = {
    "GRID_STEP": float(re.search(r"const GRID_STEP\s*=\s*([0-9.]+)", src).group(1)),
    "PERIOD_CELLS": int(re.search(r"const PERIOD_CELLS\s*=\s*([0-9]+)", src).group(1)),
    "STONE_R": float(re.search(r"const STONE_R\s*=\s*([0-9.]+)", src).group(1)),
    "STONE_H": float(re.search(r"const STONE_H\s*=\s*([0-9.]+)", src).group(1)),
}
js_vals["PERIOD"] = round(js_vals["PERIOD_CELLS"] * js_vals["GRID_STEP"], 4)

frag = re.search(r"const FRAG_SRC\s*=\s*`(.*?)`;", src, re.S).group(1)
for key in ("GRID_STEP", "PERIOD", "STONE_R", "STONE_H"):
    m = re.search(rf"const float {key}\s*=\s*([0-9.]+)", frag)
    if not m:
        raise SystemExit(f"Missing GLSL const float {key}")
    glsl_val = float(m.group(1))
    if abs(glsl_val - js_vals[key]) > 1e-4:
        raise SystemExit(f"Constant drift for {key}: JS={js_vals[key]} vs GLSL={glsl_val}")

# 2. Verify every GLSL pow() base is guarded against negative/zero NaN in WebGL 1
for idx, line in enumerate(frag.splitlines(), 1):
    for m in re.finditer(r"\bpow\(([^,\n]+),", line):
        base = m.group(1).strip()
        if not any(guard in base for guard in ("max(", "clamp(", "abs(")):
            raise SystemExit(f"Unguarded GLSL pow() base on FRAG_SRC line {idx}: {line.strip()}")

# 3. Verify GitHub workflows use actions/checkout@v7+ (required by SHA-256 repo)
for wf in sorted(Path(".github/workflows").glob("*.y*ml")):
    for idx, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
        m = re.search(r"actions/checkout@v(\d+)", line)
        if m and int(m.group(1)) < 7:
            raise SystemExit(
                f"{wf}:{idx} uses actions/checkout@v{m.group(1)}; SHA-256 repo requires @v7+"
            )

print("  GLSL and workflow checks passed.")
PY

echo "[4/4] Running test suite..."
python3 -m unittest discover -s tests -v
