"""Toy seam-tracking policies. Each takes a height profile and returns the estimated seam centre in mm.

v1   incumbent: smooth, threshold the groove, return the midpoint of the groove region. Robust on wide
     gaps, but the lap-joint step pulls the midpoint off centre.
v1b  v1 with a wider smoothing window. A change too small to matter: it should read as noise.
v2   candidate: light smoothing, then the minimum plus a parabolic sub-sample fit. Fixes the lap-joint
     bias on tight fit-up, but wanders across a flat-bottomed wide gap. The planted trap: it wins on lab
     coupons and loses in production.
v3   first fix: use v2 on narrow grooves, v1's midpoint on wide ones. Looked like +5.5 points on the tune
     split; the sealed set read it as noise (threshold picked on tune overfitted). Refused.
v4   second fix, designed after v3 was refused: use v2 only on lap joints (one-sided plate step) with a
     narrow groove, v1 everywhere else. Released against a fresh production lot, not the set v3 saw.
"""

from __future__ import annotations

from statistics import median

from seams import PITCH_MM, x_of


def _smooth(p, w):
    h = w // 2
    out = []
    for i in range(len(p)):
        lo, hi = max(0, i - h), min(len(p), i + h + 1)
        out.append(sum(p[lo:hi]) / (hi - lo))
    return out


def _groove_region(p, w):
    s = _smooth(p, w)
    i_min = min(range(len(s)), key=s.__getitem__)
    thr = s[i_min] + 0.5 * (median(s) - s[i_min])
    lo = i_min
    while lo > 0 and s[lo - 1] <= thr:
        lo -= 1
    hi = i_min
    while hi < len(s) - 1 and s[hi + 1] <= thr:
        hi += 1
    return lo, hi


def v1(p, w=5):
    lo, hi = _groove_region(p, w)
    return x_of((lo + hi) / 2.0)


def v1b(p):
    return v1(p, w=7)


def v2(p, w=3):
    s = _smooth(p, w)
    i = min(range(len(s)), key=s.__getitem__)
    if 0 < i < len(s) - 1:
        a, b, c = s[i - 1], s[i], s[i + 1]
        den = a - 2 * b + c
        off = 0.5 * (a - c) / den if den > 1e-9 else 0.0
        off = max(-0.5, min(0.5, off))
    else:
        off = 0.0
    return x_of(i + off)


def groove_width_mm(p, w=5):
    lo, hi = _groove_region(p, w)
    return (hi - lo + 1) * PITCH_MM


WIDE_GROOVE_MM = 1.4  # picked on the production tune split only: best hit rate with zero severe misses (sweep 1.0 to 1.8)


def v3(p):
    return v1(p) if groove_width_mm(p) > WIDE_GROOVE_MM else v2(p)


LAP_STEP_MM = 0.25   # picked on the tune split: lap/fillet detection 98.3 % correct (sweep 0.15 to 0.35)
LAP_NARROW_MM = 1.4  # picked on the tune split (sweep 1.2 to 2.0)


def plate_step_mm(p, n=10):
    return abs(sum(p[-n:]) / n - sum(p[:n]) / n)


def v4(p):
    if plate_step_mm(p) > LAP_STEP_MM and groove_width_mm(p) <= LAP_NARROW_MM:
        return v2(p)
    return v1(p)


POLICIES = {"v1": v1, "v1b": v1b, "v2": v2, "v3": v3, "v4": v4}
