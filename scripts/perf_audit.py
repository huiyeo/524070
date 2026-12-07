#!/usr/bin/env python3
"""Measure /go/ interactive WebGL frame latency in headless Chrome (SwiftShader) for before/after comparisons."""

from __future__ import annotations

import argparse
import contextlib
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.astro_test_helpers import CHROME_BIN, build_astro, start_static_server


def _summarize(deltas: list[float]) -> dict[str, float]:
    if not deltas:
        return {"count": 0, "avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0, "fps": 0.0}
    s = sorted(deltas)
    avg = statistics.fmean(s)
    p50 = s[len(s) // 2]
    p95 = s[min(len(s) - 1, int(len(s) * 0.95))]
    return {
        "count": len(s),
        "avg_ms": round(avg, 2),
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "max_ms": round(s[-1], 2),
        "fps": round(1000.0 / avg, 2) if avg > 0 else 0.0,
    }


def _collect_raf(page, n_frames: int) -> list[float]:
    return page.evaluate(
        """(n) => new Promise((resolve) => {
            const deltas = [];
            let prev = performance.now();
            let count = 0;
            function step(now) {
                if (count > 0) deltas.push(now - prev);
                prev = now;
                count++;
                if (count <= n) requestAnimationFrame(step);
                else resolve(deltas);
            }
            requestAnimationFrame(step);
        })""",
        n_frames,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark 524070 /go/ interactive WebGL frame latency under headless Chrome."
    )
    parser.add_argument(
        "--dist",
        default="",
        help="Optional pre-built Astro dist/ directory to serve instead of running astro build",
    )
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=400)
    parser.add_argument("--dpr", type=float, default=1.0)
    parser.add_argument("--frames", type=int, default=5)
    parser.add_argument("--pan-steps", type=int, default=5)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed.", file=sys.stderr)
        return 1

    chrome = CHROME_BIN
    if not chrome:
        print("Chrome/Chromium not found on PATH or Playwright cache.", file=sys.stderr)
        return 1

    with contextlib.ExitStack() as stack:
        if args.dist:
            dist_dir = Path(args.dist).resolve()
            if not dist_dir.is_dir():
                print(f"--dist directory does not exist: {dist_dir}", file=sys.stderr)
                return 1
        else:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="524070-perf-"))
            dist_dir = build_astro(Path(tmp) / "dist")

        server, base_url = start_static_server(dist_dir)
        stack.callback(server.server_close)
        stack.callback(server.shutdown)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=chrome,
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ],
            )
            try:
                page = browser.new_page(
                    viewport={"width": args.width, "height": args.height},
                    device_scale_factor=args.dpr,
                )
                cdp = page.context.new_cdp_session(page)
                cdp.send("Performance.enable")

                t0 = time.perf_counter()
                page.goto(f"{base_url}/go/", wait_until="domcontentloaded")
                page.wait_for_function("() => window.__boardReady === true", polling=100, timeout=15000)
                boot_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                _collect_raf(page, 2)
                idle_deltas = _collect_raf(page, args.frames)

                page.mouse.move(args.width * 0.5, args.height * 0.5)
                page.mouse.down()
                pan_deltas: list[float] = []
                for i in range(args.pan_steps):
                    page.mouse.move(args.width * 0.5 + (i + 1) * 22, args.height * 0.5 + (i + 1) * 8)
                    pan_deltas.extend(_collect_raf(page, 1))
                page.mouse.up()

                page.locator('#stones-nav button[data-stone="notes"]').focus()
                page.keyboard.press("Enter")
                page.wait_for_function(
                    "() => document.getElementById('panel').classList.contains('open')",
                    polling=100,
                    timeout=10000,
                )
                panel_open_deltas = _collect_raf(page, args.frames)

                page.keyboard.press("Escape")
                ripple_deltas = _collect_raf(page, args.frames)

                metrics_raw = cdp.send("Performance.getMetrics")["metrics"]
                metrics = {
                    m["name"]: round(m["value"], 4)
                    for m in metrics_raw
                    if m["name"] in {"ScriptDuration", "TaskDuration", "LayoutDuration", "RecalcStyleDuration"}
                }
                canvas_info = page.evaluate(
                    """() => {
                        const c = document.getElementById('c');
                        return c ? { cssW: c.clientWidth, cssH: c.clientHeight, bufW: c.width, bufH: c.height } : null;
                    }"""
                )
            finally:
                browser.close()

    report = {
        "route": "/go/",
        "viewport": f"{args.width}x{args.height}@{args.dpr}x",
        "canvas": canvas_info,
        "boot_ms": boot_ms,
        "idle": _summarize(idle_deltas),
        "pan": _summarize(pan_deltas),
        "panel_open": _summarize(panel_open_deltas),
        "ripple": _summarize(ripple_deltas),
        "cdp_metrics": metrics,
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
