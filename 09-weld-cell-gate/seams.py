"""Synthetic laser-line seam profiles for a weld-cell seam tracker. Stdlib only, seeded, no real part data.

Each case is one 64-point height profile across a joint at 0.1 mm pitch (6.4 mm window).
The groove has a flat bottom as wide as the root gap, with 0.8 mm chamfers on each side.
A near-zero gap gives a sharp V; a wide gap gives a flat bottom. Noise, upward spatter spikes,
glare dropouts and (for lap joints) a one-sided step are added.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

PITCH_MM = 0.1
POINTS = 64
CHAMFER_MM = 0.8
DEPTH_MM = 1.0


@dataclass(frozen=True)
class SeamCase:
    id: str
    joint: str            # "fillet" | "lap"
    gap_mm: float         # root gap, 0.0 to 2.0
    true_center_mm: float # seam centre relative to the window centre
    profile: tuple        # 64 heights in mm (0 = plate surface, negative = groove)


def _rng(case_id: str, seed: int) -> random.Random:
    h = hashlib.sha256(f"{seed}:{case_id}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def make_case(case_id: str, seed: int = 2026, gap_range=(0.0, 2.0), lap_frac: float = 0.35) -> SeamCase:
    r = _rng(case_id, seed)
    joint = "lap" if r.random() < lap_frac else "fillet"
    gap = round(r.uniform(*gap_range), 3)
    centre = round(r.uniform(-1.2, 1.2), 3)
    half = gap / 2.0
    xs = [(i - (POINTS - 1) / 2.0) * PITCH_MM for i in range(POINTS)]
    prof = []
    for x in xs:
        d = abs(x - centre)
        if d <= half:
            z = -DEPTH_MM
        elif d <= half + CHAMFER_MM:
            z = -DEPTH_MM * (1.0 - (d - half) / CHAMFER_MM)
        else:
            z = 0.0
        if joint == "lap" and x > centre + half:
            z += 0.5 * DEPTH_MM            # lap joint: the upper plate sits one step higher
        z += r.gauss(0.0, 0.04)
        if r.random() < 0.04:          # spatter ball on the plate: upward spike
            z += r.uniform(0.3, 0.8)
        if r.random() < 0.03:          # glare dropout: sensor reports plate level
            z = 0.0
        prof.append(round(z, 4))
    return SeamCase(case_id, joint, gap, centre, tuple(prof))


def make_set(prefix: str, n: int, seed: int = 2026, gap_range=(0.0, 2.0), lap_frac: float = 0.35) -> list[SeamCase]:
    return [make_case(f"{prefix}-{i:04d}", seed, gap_range, lap_frac) for i in range(n)]


def lab_coupons(n: int = 200, seed: int = 2026) -> list[SeamCase]:
    """What a developer tunes on: fixtured coupons, tight fit-up (gap 0 to 0.8 mm), half lap joints."""
    return make_set("lab", n, seed, gap_range=(0.0, 0.8), lap_frac=0.5)


def production_pool(n: int = 600, seed: int = 2026) -> list[SeamCase]:
    """What the cell sees: real fit-up variation (gap 0 to 2 mm), about one third lap joints."""
    return make_set("prod", n, seed, gap_range=(0.0, 2.0), lap_frac=0.35)


def x_of(index: float) -> float:
    return (index - (POINTS - 1) / 2.0) * PITCH_MM
