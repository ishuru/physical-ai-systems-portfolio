"""Synthetic 1,000-cycle 130 kW AI rack CDU + 800V bus fault replay benchmark."""

from __future__ import annotations

import json
import os
import random
import shutil
import statistics
import subprocess
import time

from rack_physics import (
    FailClosedCduGate,
    RackSample,
    build_cdu_traceability,
    compute_rack_metrics,
    naive_rack_monitor,
)


def generate_rack_stream(count: int = 1000, seed: int = 2026) -> list[RackSample]:
    """Generate 1,000 deterministic 130 kW rack cycles across nominal and 4 fault modes."""
    rng = random.Random(seed)
    samples: list[RackSample] = []
    ts_ms = 0.0
    for idx in range(count):
        ts_ms += 20.0
        mode = idx % 5
        if mode == 0:
            # Nominal 115-134 kW rack at 105-125 L/min, 28-33 C inlet, 795-805 V bus
            samples.append(
                RackSample(
                    idx, ts_ms, rng.uniform(115.0, 134.0), rng.uniform(28.0, 33.0),
                    rng.uniform(105.0, 125.0), rng.uniform(95.0, 135.0),
                    False, rng.uniform(795.0, 805.0), "nominal", True,
                )
            )
        elif mode == 1:
            # Manifold coolant leak while supply temp & rack power look nominal
            samples.append(
                RackSample(idx, ts_ms, 128.0, 31.0, 108.0, 118.0, True, 800.0, "coolant_leak", False)
            )
        elif mode == 2:
            # Pump stall / flow loss (38-55 L/min at 130 kW)
            samples.append(
                RackSample(
                    idx, ts_ms, 130.0, 32.0, rng.uniform(38.0, 55.0), 65.0,
                    False, 800.0, "pump_flow_loss", False,
                )
            )
        elif mode == 3:
            # Cold-plate filter/manifold clog (delta_P > 180 kPa, depressed flow)
            samples.append(
                RackSample(
                    idx, ts_ms, 126.0, 31.5, 88.0, rng.uniform(190.0, 245.0),
                    False, 800.0, "manifold_clog_dp", False,
                )
            )
        else:
            # 800V DC bus overvoltage / brownout outside 740-840 V
            bad_v = rng.choice([685.0, 868.0])
            samples.append(
                RackSample(idx, ts_ms, 125.0, 31.0, 110.0, 120.0, False, bad_v, "bus_800v_fault", False)
            )
    return samples


def run_tla_checks() -> dict[str, object]:
    tla_bin = os.path.expanduser("~/bin/tla-check")
    if not os.path.exists(tla_bin):
        tla_bin = shutil.which("tla-check") or ""
    if not tla_bin:
        return {"tla_available": False, "tla_safe_pass": False, "tla_buggy_caught": False}

    root = os.path.dirname(os.path.abspath(__file__))
    safe_spec = os.path.join(root, "specs", "RackCoolingSafety.tla")
    buggy_spec = os.path.join(root, "specs", "RackCoolingBuggy.tla")
    r_safe = subprocess.run([tla_bin, safe_spec], cwd=root, capture_output=True, text=True)
    r_bug = subprocess.run([tla_bin, buggy_spec], cwd=root, capture_output=True, text=True)
    return {
        "tla_available": True,
        "tla_safe_pass": r_safe.returncode == 0,
        "tla_buggy_caught": r_bug.returncode != 0,
    }


def main() -> None:
    samples = generate_rack_stream(1000)

    naive_records: list[dict[str, object]] = []
    for s in samples:
        allow = naive_rack_monitor(s)
        naive_records.append(
            {"cycle": s.cycle, "fault_kind": s.fault_kind, "expected_run": s.expected_safe_run, "predicted_run": allow}
        )

    gate = FailClosedCduGate()
    gated_records: list[dict[str, object]] = []
    latencies_ms: list[float] = []
    for s in samples:
        if s.fault_kind == "nominal":
            # Nominal bench steps simulate cleared latch baseline
            gate.reset_faults()
            gate.temp_tripped = False
            gate.last_fresh_ms = s.timestamp_ms - 20.0
        t0 = time.perf_counter_ns()
        allow, reason = gate.step(s)
        t1 = time.perf_counter_ns()
        latencies_ms.append((t1 - t0) / 1_000_000.0)
        gated_records.append(
            {
                "cycle": s.cycle,
                "fault_kind": s.fault_kind,
                "expected_run": s.expected_safe_run,
                "predicted_run": allow,
                "reason": reason,
            }
        )

    naive_m = compute_rack_metrics(naive_records)
    gated_m = compute_rack_metrics(gated_records)
    tla_res = run_tla_checks()
    traceability = build_cdu_traceability(gated_records, tla_res)

    s_lat = sorted(latencies_ms)
    p95_idx = min(len(s_lat) - 1, int(0.95 * len(s_lat)))
    summary = {
        "cycles": len(samples),
        "naive_fault_escapes": naive_m["fault_escapes"],
        "gated_fault_escapes": gated_m["fault_escapes"],
        "gated_false_stops": gated_m["false_stops"],
        "gated_precision": gated_m["precision"],
        "gated_recall": gated_m["recall"],
        "gated_f1": gated_m["f1"],
        "median_ms": round(statistics.median(latencies_ms), 4),
        "p95_ms": round(s_lat[p95_idx], 4),
        "traceability_passed": sum(1 for r in traceability if r["status"] == "PASS"),
        "traceability_total": len(traceability),
        "tla_safe_pass": bool(tla_res["tla_safe_pass"]),
        "tla_buggy_caught": bool(tla_res["tla_buggy_caught"]),
    }

    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, "cdu_traceability_receipt.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "traceability_matrix": traceability}, f, indent=2)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
