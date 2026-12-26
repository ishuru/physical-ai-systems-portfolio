"""Weld cells running a seam-tracking build: release states, canary, rollback, and the 06 interlock.

An arc strikes only if BOTH hold:
  - the 06 fail-closed PLC interlock returns ALLOW_WELD (clamp locked, fiducial, glare, spatter, heartbeat), and
  - the build running on that cell is in a qualified release state (CANARY or LIVE).
A canary build runs on one cell. ROLLBACK_K severe misses inside the last ROLLBACK_WINDOW canary cycles roll it
back to the incumbent at once; otherwise it is promoted to LIVE on every cell after CANARY_CYCLES.
"""

from __future__ import annotations

import importlib.util
import os
import random
import sys
from collections import deque
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "interlock06", os.path.join(HERE, "..", "06-robotic-vision-plc-interlock", "interlock.py"))
interlock06 = importlib.util.module_from_spec(_spec)
sys.modules["interlock06"] = interlock06
_spec.loader.exec_module(interlock06)
SensorFrame = interlock06.SensorFrame

from policies import POLICIES  # noqa: E402
from release_gate import HIT_TOL_MM, SEVERE_MM  # noqa: E402

QUALIFIED_STATES = {"CANARY", "LIVE"}
CANARY_CYCLES = 100
ROLLBACK_WINDOW = 20
ROLLBACK_K = 2


def frame_for(cycle: int, rng: random.Random, fault_rate: float = 0.05) -> SensorFrame:
    """Mostly healthy cell frames; a small share carry one real fault (clamp, glare, spatter, heartbeat)."""
    f = dict(cycle_id=cycle, glare_lux=rng.uniform(150, 600), spatter_occlusion=rng.uniform(0.0, 0.08),
             fiducial_ok=True, clamp_locked=True, vision_confidence=rng.uniform(0.93, 0.99),
             plc_heartbeat_ms=rng.uniform(4, 20), true_fixture_safe=True)
    if rng.random() < fault_rate:
        kind = rng.choice(["clamp", "glare", "spatter", "heartbeat"])
        f["true_fixture_safe"] = False
        if kind == "clamp":
            f["clamp_locked"] = False
        elif kind == "glare":
            f["glare_lux"] = rng.uniform(950, 1800)
        elif kind == "spatter":
            f["spatter_occlusion"], f["fiducial_ok"] = 0.28, False
        else:
            f["plc_heartbeat_ms"] = 95.0
    return SensorFrame(**f)


@dataclass
class Build:
    policy: str
    state: str                 # CANDIDATE | REJECTED | CANARY | LIVE | ROLLED_BACK | INCUMBENT
    torch_offset_mm: float = 0.0   # a deployment fault: wrong tool-centre offset shipped with the build


@dataclass
class CellStats:
    cycles: int = 0
    arcs: int = 0
    holds: int = 0
    good: int = 0                    # welds within HIT_TOL_MM of the seam centre
    defects: int = 0                 # severe seam misses on welds that ran
    arcs_open_clamp: int = 0         # must stay 0
    arcs_unqualified: int = 0        # welds run by a build that never passed the gate
    rollback_at_cycle: int | None = None
    events: list = field(default_factory=list)


def weld(build: Build, case, frame, stats: CellStats, qualified: bool) -> bool:
    """Run one cycle. Returns True if the seam was a severe miss."""
    stats.cycles += 1
    decision = interlock06.fail_closed_plc_interlock(frame)
    if decision.action != "ALLOW_WELD" or not qualified:
        stats.holds += 1
        return False
    stats.arcs += 1
    if not frame.clamp_locked:
        stats.arcs_open_clamp += 1
    if build.state not in QUALIFIED_STATES and build.state != "INCUMBENT":
        stats.arcs_unqualified += 1
    est = POLICIES[build.policy](case.profile) + build.torch_offset_mm
    err = abs(est - case.true_center_mm)
    stats.good += int(err <= HIT_TOL_MM)
    miss = err > SEVERE_MM
    stats.defects += int(miss)
    return miss


def run_naive(candidate: str, cases, cells: int = 4, seed: int = 11) -> CellStats:
    """Naive path: the lab winner goes straight to every cell. No interlock on release state, no rollback."""
    rng, stats = random.Random(seed), CellStats()
    build = Build(candidate, "CANDIDATE")
    for i, case in enumerate(cases):
        weld(build, case, frame_for(i, rng), stats, qualified=True)
    return stats


def run_gated(incumbent: str, candidate: str, promoted: bool, cases, cells: int = 4, seed: int = 11,
              torch_offset_mm: float = 0.0) -> CellStats:
    """Gated path: only a promoted build goes to one canary cell; rollback on ROLLBACK_K severe misses in the
    last ROLLBACK_WINDOW canary cycles; LIVE after CANARY_CYCLES clean canary cycles."""
    rng, stats = random.Random(seed), CellStats()
    inc = Build(incumbent, "INCUMBENT")
    cand = Build(candidate, "CANARY" if promoted else "REJECTED", torch_offset_mm)
    window: deque = deque(maxlen=ROLLBACK_WINDOW)
    canary_cycles = 0
    for i, case in enumerate(cases):
        frame = frame_for(i, rng)
        on_canary_cell = (i % cells == 0)
        if cand.state == "CANARY" and on_canary_cell:
            miss = weld(cand, case, frame, stats, qualified=True)
            window.append(miss)
            canary_cycles += 1
            if sum(window) >= ROLLBACK_K:
                cand.state = "ROLLED_BACK"
                stats.rollback_at_cycle = canary_cycles
                stats.events.append({"cycle": i, "event": "rollback", "canary_cycles": canary_cycles})
            elif canary_cycles >= CANARY_CYCLES:
                cand.state = "LIVE"
                stats.events.append({"cycle": i, "event": "live", "canary_cycles": canary_cycles})
        elif cand.state == "LIVE":
            weld(cand, case, frame, stats, qualified=True)
        else:
            weld(inc, case, frame, stats, qualified=True)
    return stats
