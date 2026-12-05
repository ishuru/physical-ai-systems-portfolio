# Clean-Room Physical AI & Distributed Systems Portfolio

**Author:** Sabarish Duvvuru (`@ishuru` · https://github.com/ishuru)

Ten self-contained, zero-confidentiality reference implementations demonstrating production patterns across VLM engineering-drawing verification, Rust heterogeneous multi-agent scheduling + local System-1 inference, Z3 SMT + Lean 4 formal policy verification, C11 embedded BLE protocol safety + WireGuard-in-Durable-Object routing, TLA+ system loops, fail-closed Vision-to-PLC robotic interlocks, EV inverter CAN/DBC HIL telemetry replay, and 130 kW AI rack liquid-cooling + 800V DC safety verification.

## Projects

1. **`01-drawing-vlm-gate/`** (Python 3, PIL, NumPy) – Layout-agnostic `box_2d` grounding, aspect-preserving `1800px` letterbox cropping, regex/tolerance validation, and programmatic BOM-vs-balloon reconciliation gate (`23.33% -> 0.0%` escapes).
2. **`02-glmq-s1d-edge/`** (Pure Rust `std` Cargo Workspace) – Zero-dependency quota-paced multi-agent job router with strict local privacy fencing + thermal hysteresis, paired with a single-inference-at-a-time loopback HTTP daemon (`s1d-loopback`).
3. **`03-formal-agent-gate/`** (Python 3, `z3-solver`, Lean 4) – Formal `unsat` proofs for 7 routing/safety invariants, `2/2` planted-bug mutant detection (`sat`), `144/144` Lean 4 decision-table parity (`TABLE_SHA256`), and a `480`-fixture stratified hill-climb harness.
4. **`04-edge-ble-tailnet-bridge/`** (C11 `clang -Werror` + Node ESM) – Guarded BLE binary protocol (`CRC-16/CCITT`, clamped gains, `"RST1"`-gated destructive reset) + Tailscale identity-enforcing Cloudflare Durable Object router reference.
5. **`05-tla-systems-studio/`** (Official TLA+ TLC 2.19) – Verified state machines (`AgentRouterLoop`, `SdlcSixPhaseLoop`, `VlmDrawingGateLoop`) plus planted `AgentRouterBuggy` mutant counterexample at depth 2.
6. **`06-robotic-vision-plc-interlock/`** (Python 3 + TLA+ TLC 2.19) – Fail-closed Vision-to-PLC robotic cell safety controller (`0` collisions vs `400` naive escapes across 500 synthetic cycles, `<10-mo` capex payback) with `ZeroCollision` TLA+ proof and buggy-mutant detection.
7. **`07-hil-telemetry-replay-gate/`** (Python 3 + TLA+ TLC 2.19 + Docker) – EV inverter CAN/DBC (`0x100`/`0x101`) HIL telemetry replay, CRC-8 + `<= 20 ms` FTTI stale-CAN watchdog, thermal hysteresis, overcurrent latch, FAT/SAT traceability matrix, and `SafeTorqueOffOnFault` TLA+ proof (`0` gated fault escapes vs naive escapes across 1,000 cycles).
8. **`08-dc-800v-liquid-cooling-gate/`** (Python 3 + TLA+ TLC 2.19 + Docker) – `130 kW` AI rack CDU thermal-hydraulic + `800V DC` bus safety verification gate (`85 L/min` flow floor, `180 kPa` clog ceiling, coolant leak latch, `85 C / 70 C` junction hysteresis, `740-840 V` window, and `SafePowerDelivery` TLA+ proof).
9. **`09-weld-cell-gate/`** (Python 3 stdlib + TLA+ TLC) – Release gate for a learned seam-tracking build: sealed production set opened once, paired bootstrap verdict, severe-miss floors, one-cell canary with automatic rollback, reusing the 06 interlock. Gate refuses 2 lab winners (one a tune-set overfit), promotes 1 real gain (+5.1 pts, 95 % CI +1.5 to +9.1); a bad deploy rolls back at canary cycle 5; `5` TLA+ invariants hold and `2/2` mutants fail.
10. **`10-climbstat/`** (Python 3 stdlib) – Sealed holdout and bootstrap error bars for any eval: hash split, open-once log, paired `gain` / `noise` / `loss` verdict.

## Verify All 10 Flagships + Privacy Gate + SLA Gate

```bash
make all
```

Outputs verified benchmarks and SHA-256 receipts to `benchmarks/portfolio_receipt.json`.
