"""Studio 09 benchmark: release decisions, live-cell simulation, and TLC checks. Prints one JSON receipt."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time

from cell import CANARY_CYCLES, ROLLBACK_K, ROLLBACK_WINDOW, run_gated, run_naive
from release_gate import run_release
from seams import production_pool

HERE = os.path.dirname(os.path.abspath(__file__))

# Release log. Lot 2026 is the first production lot; v4 was designed after v3's refusal, so it is released
# against a fresh lot (2027) instead of re-reading the sealed set v3 already used.
RELEASES = [("v1", "v2", 2026), ("v1", "v1b", 2026), ("v1", "v3", 2026), ("v1", "v4", 2027)]
LIVE_LOT_SEED = 2028
LIVE_CYCLES = 1000


def tla(spec: str) -> dict:
    tlc = os.path.expanduser("~/bin/tla-check")
    tlc = tlc if os.path.exists(tlc) else (shutil.which("tla-check") or "")
    if not tlc:
        return {"available": False}
    r = subprocess.run([tlc, os.path.join("specs", spec)], cwd=HERE, capture_output=True, text=True)
    out = r.stdout + r.stderr
    shutil.rmtree(os.path.join(HERE, "states"), ignore_errors=True)
    return {"available": True, "clean": "No error has been found" in out, "violated": "is violated" in out}


def summarize_release(r: dict) -> dict:
    stages = {s["stage"]: s for s in r["gate"]["stages"]}
    sealed = stages.get("sealed", {})
    return {
        "candidate": r["gate"]["candidate"], "lot": r["pool_seed"], "sealed_n": r["sealed_n"],
        "lab_hit": [r["naive"]["lab_incumbent"], r["naive"]["lab_candidate"]],
        "naive_promote": r["naive"]["promote"], "gate_promote": r["gate"]["promote"],
        "stopped_at": next((s["stage"] for s in r["gate"]["stages"] if not s["pass"]), None),
        "sealed_delta": sealed.get("delta"), "sealed_ci95": sealed.get("ci95"), "sealed_verdict": sealed.get("verdict"),
        "tune_severe": [stages["tune"].get("severe_incumbent"), stages["tune"].get("severe_candidate")] if "tune" in stages else None,
    }


def live(stats) -> dict:
    return {"arcs": stats.arcs, "holds": stats.holds, "good_welds": stats.good, "defects": stats.defects,
            "arcs_open_clamp": stats.arcs_open_clamp, "arcs_unqualified_build": stats.arcs_unqualified,
            "rollback_at_canary_cycle": stats.rollback_at_cycle}


def main() -> None:
    t0 = time.perf_counter()
    releases = [summarize_release(run_release(i, c, s)) for i, c, s in RELEASES]
    lot = production_pool(LIVE_CYCLES, seed=LIVE_LOT_SEED)
    naive_pick = next(r["candidate"] for r in releases if r["naive_promote"])  # first lab winner: v2
    receipt = {
        "releases": releases,
        "naive_bad_promotions": sum(1 for r in releases if r["naive_promote"] and not r["gate_promote"]),
        "gate_promotions": [r["candidate"] for r in releases if r["gate_promote"]],
        "gate_bad_promotions": sum(1 for r in releases if r["gate_promote"] and r["sealed_verdict"] != "gain"),
        "live_lot": {"seed": LIVE_LOT_SEED, "cycles": LIVE_CYCLES, "canary_cycles": CANARY_CYCLES,
                     "rollback_rule": f"{ROLLBACK_K} severe misses in last {ROLLBACK_WINDOW} canary cycles"},
        "live_incumbent": {"build": "v1 only", **live(run_gated("v1", "v1", False, lot))},
        "live_naive": {"build": naive_pick, **live(run_naive(naive_pick, lot))},
        "live_gated": {"build": "v4 (canary then live)", **live(run_gated("v1", "v4", True, lot))},
        "live_bad_deploy": {"build": "v4 shipped with a 0.7 mm torch offset",
                            **live(run_gated("v1", "v4", True, lot, torch_offset_mm=0.7))},
        "tla": {
            "safe": tla("WeldCellRelease.tla"),
            "tune_mutant": tla("WeldCellReleaseTuneBuggy.tla"),
            "rollback_mutant": tla("WeldCellReleaseNoRollbackBuggy.tla"),
        },
    }
    receipt["tla_safe_pass"] = receipt["tla"]["safe"].get("clean", False)
    receipt["tla_mutants_caught"] = sum(1 for k in ("tune_mutant", "rollback_mutant") if receipt["tla"][k].get("violated"))
    receipt["runtime_s"] = round(time.perf_counter() - t0, 2)
    core = json.dumps({k: v for k, v in receipt.items() if k not in ("runtime_s",)}, sort_keys=True)
    receipt["receipt_sha256"] = hashlib.sha256(core.encode()).hexdigest()
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
