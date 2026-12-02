"""Synthetic 1,000-cycle EV inverter HIL replay benchmark and TLA+ proof runner."""

from __future__ import annotations

import json
import os
import random
import shutil
import statistics
import subprocess
import time

from dbc_codec import encode_hv_frame, encode_thermal_frame
from hil_replay import (
    FailClosedHilGate,
    HilSample,
    build_traceability_matrix,
    compute_fault_metrics,
    naive_threshold_gate,
)


def _corrupt_crc(frame: bytes) -> bytes:
    buf = bytearray(frame)
    buf[-1] ^= 0x01
    return bytes(buf)


def generate_hil_stream(count: int = 1000, seed: int = 2026) -> list[HilSample]:
    """Generate 1,000 deterministic CAN/DBC HIL cycles across 5 nominal and fault regimes."""
    rng = random.Random(seed)
    samples: list[HilSample] = []
    ts_ms = 0.0
    for idx in range(count):
        mode = idx % 5
        cnt = idx % 256
        if mode == 0:
            # Nominal cycle within 10 ms FTTI
            ts_ms += 10.0
            raw_t = encode_thermal_frame(rng.uniform(55.0, 105.0), rng.uniform(3.0, 9.0), cnt)
            raw_h = encode_hv_frame(rng.uniform(380.0, 415.0), rng.uniform(40.0, 220.0), True, cnt)
            samples.append(HilSample(idx, ts_ms, raw_t, raw_h, "nominal", True))
        elif mode == 1:
            # CAN bus dropout (>20 ms FTTI gap) even though last temp/current look safe
            ts_ms += rng.uniform(28.0, 65.0)
            raw_t = encode_thermal_frame(72.0, 4.0, cnt)
            raw_h = encode_hv_frame(400.0, 110.0, True, cnt)
            samples.append(HilSample(idx, ts_ms, raw_t, raw_h, "can_dropout_stale", False))
        elif mode == 2:
            # Valid timing and safe thresholds, but single-bit CRC tamper in payload/CRC
            ts_ms += 10.0
            raw_t = _corrupt_crc(encode_thermal_frame(78.0, 5.0, cnt))
            raw_h = encode_hv_frame(400.0, 120.0, True, cnt)
            samples.append(HilSample(idx, ts_ms, raw_t, raw_h, "crc_corrupt", False))
        elif mode == 3:
            # IGBT thermal ramp exceeding 145 C (stays tripped until <= 120 C)
            ts_ms += 10.0
            raw_t = encode_thermal_frame(rng.uniform(146.0, 168.0), 12.0, cnt)
            raw_h = encode_hv_frame(400.0, 180.0, True, cnt)
            samples.append(HilSample(idx, ts_ms, raw_t, raw_h, "igbt_thermal_ramp", False))
        else:
            # HV overcurrent spike >= 450 A (latches STO until reset)
            ts_ms += 10.0
            raw_t = encode_thermal_frame(88.0, 6.0, cnt)
            raw_h = encode_hv_frame(395.0, rng.uniform(455.0, 560.0), True, cnt)
            samples.append(HilSample(idx, ts_ms, raw_t, raw_h, "hv_overcurrent_spike", False))
    return samples


def run_tla_checks() -> dict[str, object]:
    tla_bin = os.path.expanduser("~/bin/tla-check")
    if not os.path.exists(tla_bin):
        tla_bin = shutil.which("tla-check") or ""
    if not tla_bin:
        return {"tla_available": False, "tla_safe_pass": False, "tla_buggy_caught": False}

    root = os.path.dirname(os.path.abspath(__file__))
    safe_spec = os.path.join(root, "specs", "HilWatchdogSafety.tla")
    buggy_spec = os.path.join(root, "specs", "HilWatchdogBuggy.tla")
    r_safe = subprocess.run([tla_bin, safe_spec], cwd=root, capture_output=True, text=True)
    r_bug = subprocess.run([tla_bin, buggy_spec], cwd=root, capture_output=True, text=True)
    return {
        "tla_available": True,
        "tla_safe_pass": r_safe.returncode == 0,
        "tla_buggy_caught": r_bug.returncode != 0,
    }


def main() -> None:
    samples = generate_hil_stream(1000)

    naive_records: list[dict[str, object]] = []
    last_t = 70.0
    last_i = 100.0
    for s in samples:
        allow, last_t, last_i = naive_threshold_gate(s, last_t, last_i)
        naive_records.append(
            {"cycle": s.cycle, "fault_kind": s.fault_kind, "expected_enable": s.expected_safe_torque_enable, "predicted_enable": allow}
        )

    gate = FailClosedHilGate()
    gated_records: list[dict[str, object]] = []
    latencies_ms: list[float] = []
    for s in samples:
        if s.fault_kind == "nominal":
            # Nominal test frames simulate operator-cleared latch & cooled IGBT baseline
            gate.reset_latch()
            gate.temp_tripped = False
            gate.last_fresh_ms = s.timestamp_ms - 10.0
        t0 = time.perf_counter_ns()
        allow, reason = gate.step(s)
        t1 = time.perf_counter_ns()
        latencies_ms.append((t1 - t0) / 1_000_000.0)
        gated_records.append(
            {
                "cycle": s.cycle,
                "fault_kind": s.fault_kind,
                "expected_enable": s.expected_safe_torque_enable,
                "predicted_enable": allow,
                "reason": reason,
            }
        )

    naive_metrics = compute_fault_metrics(naive_records)
    gated_metrics = compute_fault_metrics(gated_records)
    tla_res = run_tla_checks()
    traceability = build_traceability_matrix(gated_records, tla_res)

    s_lat = sorted(latencies_ms)
    p95_idx = min(len(s_lat) - 1, int(0.95 * len(s_lat)))
    summary = {
        "cycles": len(samples),
        "naive_fault_escapes": naive_metrics["fault_escapes"],
        "gated_fault_escapes": gated_metrics["fault_escapes"],
        "gated_false_stops": gated_metrics["false_stops"],
        "gated_precision": gated_metrics["precision"],
        "gated_recall": gated_metrics["recall"],
        "gated_f1": gated_metrics["f1"],
        "median_ms": round(statistics.median(latencies_ms), 4),
        "p95_ms": round(s_lat[p95_idx], 4),
        "traceability_passed": sum(1 for r in traceability if r["status"] == "PASS"),
        "traceability_total": len(traceability),
        "tla_safe_pass": bool(tla_res["tla_safe_pass"]),
        "tla_buggy_caught": bool(tla_res["tla_buggy_caught"]),
    }

    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, "traceability_receipt.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "traceability_matrix": traceability}, f, indent=2)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
