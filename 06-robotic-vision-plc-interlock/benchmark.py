"""Synthetic benchmark and TLA+ TLC verification runner for Studio 06."""

from __future__ import annotations

import json
import os
import random
import shutil
import statistics
import subprocess
import time

from interlock import SensorFrame, compute_cell_roi, fail_closed_plc_interlock, naive_vision_gate


def generate_cycles(count: int = 500, seed: int = 2026) -> list[SensorFrame]:
    rng = random.Random(seed)
    frames: list[SensorFrame] = []
    for idx in range(count):
        mode = idx % 5
        if mode == 0:
            # Nominal safe cycle
            frames.append(SensorFrame(idx, rng.uniform(150, 600), rng.uniform(0.0, 0.08), True, True, rng.uniform(0.93, 0.99), rng.uniform(4, 20), True))
        elif mode == 1:
            # Unlocked clamp even though camera confidence looks high
            frames.append(SensorFrame(idx, 300.0, 0.03, True, False, 0.94, 12.0, False))
        elif mode == 2:
            # Optical glare spike saturating lens
            frames.append(SensorFrame(idx, rng.uniform(950, 1800), 0.04, True, True, 0.87, 15.0, False))
        elif mode == 3:
            # Weld spatter occlusion or worn fiducial
            frames.append(SensorFrame(idx, 420.0, 0.28, False, True, 0.84, 18.0, False))
        else:
            # Stale PLC heartbeat timeout
            frames.append(SensorFrame(idx, 250.0, 0.02, True, True, 0.96, 95.0, False))
    return frames


def run_tla_checks() -> dict[str, object]:
    tla_bin = os.path.expanduser("~/bin/tla-check")
    if not os.path.exists(tla_bin):
        tla_bin = shutil.which("tla-check") or ""
    if not tla_bin:
        return {"tla_available": False, "tla_safe_pass": False, "tla_buggy_caught": False}

    root = os.path.dirname(os.path.abspath(__file__))
    safe_spec = os.path.join(root, "specs", "RoboticCellInterlock.tla")
    buggy_spec = os.path.join(root, "specs", "RoboticCellNoInterlockBuggy.tla")

    r_safe = subprocess.run([tla_bin, safe_spec], cwd=root, capture_output=True, text=True)
    r_bug = subprocess.run([tla_bin, buggy_spec], cwd=root, capture_output=True, text=True)
    return {
        "tla_available": True,
        "tla_safe_pass": r_safe.returncode == 0,
        "tla_buggy_caught": r_bug.returncode != 0,
    }


def main() -> None:
    frames = generate_cycles(500)
    naive_escapes = 0
    interlock_escapes = 0
    e_stops = 0
    latencies_ms: list[float] = []

    for frame in frames:
        nd = naive_vision_gate(frame)
        if nd.action == "ALLOW_WELD" and not frame.true_fixture_safe:
            naive_escapes += 1

        t0 = time.perf_counter()
        fd = fail_closed_plc_interlock(frame)
        t1 = time.perf_counter()
        latencies_ms.append((t1 - t0) * 1000.0)

        if fd.action == "ALLOW_WELD" and not frame.true_fixture_safe:
            interlock_escapes += 1
        if fd.action == "E_STOP":
            e_stops += 1

    sorted_lat = sorted(latencies_ms)
    p95_idx = min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat)))
    roi = compute_cell_roi()
    tla = run_tla_checks()

    out = {
        "cycles": len(frames),
        "naive_collision_escapes": naive_escapes,
        "interlock_collision_escapes": interlock_escapes,
        "e_stop_triggers": e_stops,
        "median_ms": round(statistics.median(sorted_lat), 4),
        "p95_ms": round(sorted_lat[p95_idx], 4),
        "roi_payback_months": roi["payback_months"],
        "tla_safe_pass": tla["tla_safe_pass"],
        "tla_buggy_caught": tla["tla_buggy_caught"],
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
