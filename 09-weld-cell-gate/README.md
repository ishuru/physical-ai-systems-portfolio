# 09 – Weld-cell release gate: sealed production set, canary rollback, TLA+ proof

A learned seam-tracking build reaches a (simulated) weld cell only through a release gate. The gate scores the candidate on a sealed set of production seams it never tuned on, refuses it unless the paired gain is real and no safety floor breaks, runs it on one canary cell, and rolls it back on live misses. A TLA+ spec proves the cell never strikes an arc with an open clamp or on an unqualified build. All data is synthetic. Stdlib Python, no dependencies; reuses the `06` PLC interlock and `10-climbstat`.

## Verify

```bash
python3 -m unittest discover -s tests -v   # 15 tests (3 need Java + TLC)
python3 benchmark.py                        # JSON receipt with a SHA-256; same input gives the same hash
python3 release_gate.py v1 v4 2027          # one release decision, every stage shown
```

## The setup

- **Seams** (`seams.py`): 64-point laser-line profiles at 0.1 mm pitch. Flat-bottomed groove as wide as the root gap, 0.8 mm chamfers, sensor noise, spatter spikes, glare dropouts, and a one-sided step on lap joints.
- **Two data sources.** *Lab coupons* are what a developer tunes on: tight fit-up (gap 0 to 0.8 mm), half lap joints. *Production lots* are what the cell sees: gap 0 to 2 mm, about one third lap joints. Each production lot is split by case-id hash: 70 % tune, 30 % sealed.
- **A hit** is a seam centre within 0.15 mm. **A severe miss** is more than 0.6 mm off: the torch misses the joint.

| Build | Idea |
|---|---|
| `v1` (incumbent) | Midpoint of the thresholded groove. Robust on wide gaps; the lap step pulls it off centre. |
| `v1b` | v1 with a wider smoothing window. A change too small to matter. |
| `v2` | Minimum plus parabolic fit. Fixes the lap bias on tight fit-up; wanders across wide flat-bottomed gaps. |
| `v3` | v2 on narrow grooves, v1 on wide ones. Threshold picked on the tune split. |
| `v4` | v2 only on narrow lap joints (detected by the plate step), v1 elsewhere. Designed after v3 was refused. |

## Gate stages (`release_gate.py`)

1. **unit**: every output is a finite centre inside the sensor window.
2. **tune**: on the production tune split, no more severe misses than the incumbent.
3. **sealed**: the sealed split is opened once (a second open is refused, a changed file is refused), and the paired bootstrap of hits must read `gain`.
4. **floors**: on the sealed split, no more severe misses than the incumbent and a max error of 0.6 mm or less.

The naive path promotes whichever build wins on lab coupons.

## Results (from `benchmark.py`)

| Candidate | Lot | Lab hit rate v1 → cand | Naive | Gate | Where the gate stopped |
|---|---|---|---|---|---|
| v2 | 2026 | 0.675 → 0.785 | promote | **refuse** | tune: 28 severe misses vs 1 |
| v1b | 2026 | 0.675 → 0.660 | refuse | refuse | sealed: +0.5 pts, 95 % CI −2.0 to +3.6, noise |
| v3 | 2026 | 0.675 → 0.845 | promote | **refuse** | sealed: +0.5 pts, 95 % CI −4.6 to +5.6, noise |
| v4 | 2027 (fresh) | 0.675 → 0.900 | promote | **promote** | passed: +5.1 pts, 95 % CI +1.5 to +9.1, gain, 0 severe |

Naive promotions the gate refused: **2** (v2, v3). Gate promotions without a sealed gain: **0**.

**Live lot** (1,000 fresh production cycles, 4 cells, 5 % of cycles carry a real cell fault):

| Path | Good welds | Defects | Arcs on an unqualified build | Arcs with open clamp |
|---|---|---|---|---|
| v1 only (incumbent) | 757 | 1 | 0 | 0 |
| Naive: v2 to every cell | 453 | 76 | 957 | 0 |
| Gated: v4 canary for 100 cycles, then live | **800** | 1 | 0 | 0 |
| Gated v4 shipped with a 0.7 mm torch offset | 755 | 3 | 0 | 0 |

The bad deployment was **rolled back at canary cycle 5**, after 2 severe misses in the window. The other three cells never ran it. 43 cycles were held by the 06 interlock on every path.

## Formal check (`specs/`)

`WeldCellRelease.tla` (TLC, K = 2, 60 distinct states) holds five invariants: `TypeOK`, `NoArcWithOpenClamp`, `ArcOnlyOnQualifiedBuild`, `OnlyQualifiedRunsLive` (canary or live only after a sealed gain with floors met), and `NoWeldPastRollbackLimit`. Two planted mutants each fail TLC:

- `WeldCellReleaseTuneBuggy`: promotes on the tune score. Violates `OnlyQualifiedRunsLive`.
- `WeldCellReleaseNoRollbackBuggy`: drops the rollback-limit guard on arc strike. Violates `NoWeldPastRollbackLimit`.

## Negative result kept on purpose

v3 looked like a +5.5 point gain on the tune split (0.784 → 0.839), and its threshold was chosen there. On the sealed split the gain was +0.5 points with an interval across zero. The selection overfitted, and the gate refused it. v4 was designed after seeing that verdict, so it was released against a new production lot (2027) rather than the sealed set v3 had already used. Re-reading a sealed set after it has shaped a design is peeking.

## Limits

Synthetic seams, toy policies, and a simple cell model. The point is the release discipline (sealed set, paired statistics, floors, canary, rollback, proof), not seam-tracking accuracy. No real weld data, part numbers, process parameters or controller code.
