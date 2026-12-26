# Clean-Room Physical AI & Distributed Systems Portfolio

[![Portfolio CI and SLA Gate](https://github.com/ishuru/physical-ai-systems-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/ishuru/physical-ai-systems-portfolio/actions/workflows/ci.yml)

**Author:** Sabarish Duvvuru (`@ishuru` · https://github.com/ishuru)

Nine self-contained, zero-confidentiality reference implementations demonstrating production patterns across VLM engineering-drawing verification, Rust heterogeneous multi-agent scheduling + local System-1 inference, Z3 SMT + Lean 4 formal policy verification, TLA+ system loops, fail-closed Vision-to-PLC robotic interlocks, EV inverter CAN/DBC HIL telemetry replay, 130 kW AI rack liquid-cooling + 800V DC safety verification, a weld-cell release gate with canary rollback, and sealed-holdout eval statistics.

## Verification Matrix

| Studio | Stack | Proof / Gate | Hard SLA Floor |
| --- | --- | --- | --- |
| `01-drawing-vlm-gate` | Python 3, Pillow, NumPy | Layout-agnostic `box_2d` grounding & BOM reconciliation | `0` gated escapes, `p95 <= 250 ms` |
| `02-glmq-s1d-edge` | Pure Rust `std` workspace | Quota-paced router + `s1d-loopback` privacy/thermal fence | `0` leaks, `0` breaches, `>= 5M jobs/s` |
| `03-formal-agent-gate` | Python 3, Z3 SMT, Lean 4 | 7 routing invariants, 2 mutants, 144-cell Lean parity | `7/7 unsat`, `2/2` caught, `100%` holdout |
| `05-tla-systems-studio` | TLA+ TLC (`v1.8.0`) | 3 verified system loops + `AgentRouterBuggy` mutant | `3/3` pass, mutant violated |
| `06-robotic-vision-plc-interlock` | Python 3, TLA+ TLC | Fail-closed Vision-to-PLC interlock + `ZeroCollision` proof | `0` collision escapes, `p95 < 5 ms` |
| `07-hil-telemetry-replay-gate` | Python 3, TLA+ TLC, Docker | CAN/DBC (`0x100`/`0x101`) CRC-8 + `<= 20 ms` watchdog | `0` fault escapes, `p95 < 5 ms` |
| `08-dc-800v-liquid-cooling-gate` | Python 3, TLA+ TLC, Docker | 130 kW CDU hydraulic + 800V DC bus safety gate | `0` fault escapes, `p95 < 5 ms` |
| `09-weld-cell-gate` | Python 3 stdlib, TLA+ TLC | Sealed production gate, canary rollback, 06 interlock | `0` bad promotions, rollback `<= 20` |
| `10-climbstat` | Python 3 stdlib | Hash split, open-once holdout, paired bootstrap verdict | `9+` tests, `["noise", "gain"]` demo |

## Projects

- **`01-drawing-vlm-gate/`** (Python 3, PIL, NumPy) – Layout-agnostic `box_2d` grounding, aspect-preserving `1800px` letterbox cropping, regex/tolerance validation, and programmatic BOM-vs-balloon reconciliation gate (`23.33% -> 0.0%` escapes).
- **`02-glmq-s1d-edge/`** (Pure Rust `std` Cargo Workspace) – Zero-dependency quota-paced multi-agent job router with strict local privacy fencing + thermal hysteresis, paired with a single-inference-at-a-time loopback HTTP daemon (`s1d-loopback`).
- **`03-formal-agent-gate/`** (Python 3, `z3-solver`, Lean 4) – Formal `unsat` proofs for 7 routing/safety invariants, `2/2` planted-bug mutant detection (`sat`), `144/144` Lean 4 decision-table parity (`TABLE_SHA256`), and a `480`-fixture stratified hill-climb harness.
- **`05-tla-systems-studio/`** (Official TLA+ TLC 2.19) – Verified state machines (`AgentRouterLoop`, `SdlcSixPhaseLoop`, `VlmDrawingGateLoop`) plus planted `AgentRouterBuggy` mutant counterexample at depth 2.
- **`06-robotic-vision-plc-interlock/`** (Python 3 + TLA+ TLC 2.19) – Fail-closed Vision-to-PLC robotic cell safety controller (`0` collisions vs `400` naive escapes across 500 synthetic cycles, `<10-mo` capex payback) with `ZeroCollision` TLA+ proof and buggy-mutant detection.
- **`07-hil-telemetry-replay-gate/`** (Python 3 + TLA+ TLC 2.19 + Docker) – EV inverter CAN/DBC (`0x100`/`0x101`) HIL telemetry replay, CRC-8 + `<= 20 ms` FTTI stale-CAN watchdog, thermal hysteresis, overcurrent latch, FAT/SAT traceability matrix, and `SafeTorqueOffOnFault` TLA+ proof (`0` gated fault escapes vs naive escapes across 1,000 cycles).
- **`08-dc-800v-liquid-cooling-gate/`** (Python 3 + TLA+ TLC 2.19 + Docker) – `130 kW` AI rack CDU thermal-hydraulic + `800V DC` bus safety verification gate (`85 L/min` flow floor, `180 kPa` clog ceiling, coolant leak latch, `85 C / 70 C` junction hysteresis, `740-840 V` window, and `SafePowerDelivery` TLA+ proof).
- **`09-weld-cell-gate/`** (Python 3 stdlib + TLA+ TLC) – Release gate for a learned seam-tracking build: sealed production set opened once, paired bootstrap verdict, severe-miss floors, one-cell canary with automatic rollback, reusing the 06 interlock. Gate refuses 2 lab winners (one a tune-set overfit), promotes 1 real gain (+5.1 pts, 95 % CI +1.5 to +9.1); a bad deploy rolls back at canary cycle 5; `5` TLA+ invariants hold and `2/2` mutants fail.
- **`10-climbstat/`** (Python 3 stdlib) – Sealed holdout and bootstrap error bars for any eval: hash split, open-once log, paired `gain` / `noise` / `loss` verdict.

## Verify All 9 Flagships + Privacy Gate + SLA Gate

Prerequisites: Python 3.12 (`z3-solver`, `pillow`, `numpy`), Rust stable toolchain, and Java 21.

```bash
make setup-tla   # installs and SHA-256 verifies tla2tools.jar v1.8.0 into ~/.local/share/tla/
make all         # runs all 9 studios + privacy gate, SLA gate, and SLA regression tests
```

Outputs verified benchmarks and SHA-256 receipts to `benchmarks/portfolio_receipt.json`. `run_portfolio_verify.py` automatically prepends `scripts/` to `PATH` so `scripts/tla-check` is resolved without manual shell setup, and TLC runs with `-noGenerateSpecTE` so no trace files clutter the working tree.
