# Clean-Room Physical AI & Distributed Systems Portfolio

Four self-contained, zero-confidentiality reference implementations demonstrating production patterns across VLM engineering-drawing verification, Rust heterogeneous multi-agent scheduling + local System-1 inference, Z3 SMT + Lean 4 formal policy verification, and C11 embedded BLE protocol safety + WireGuard-in-Durable-Object routing.

## Projects

1. **`01-drawing-vlm-gate/`** (Python 3, PIL, NumPy) — Layout-agnostic `box_2d` grounding, aspect-preserving `1800px` letterbox cropping, regex/tolerance validation, and programmatic BOM-vs-balloon reconciliation gate.
2. **`02-glmq-s1d-edge/`** (Pure Rust `std` Cargo Workspace) — Zero-dependency quota-paced multi-agent job router with strict local privacy fencing + thermal hysteresis, paired with a single-inference-at-a-time loopback HTTP daemon (`s1d-loopback`).
3. **`03-formal-agent-gate/`** (Python 3, `z3-solver`, Lean 4) — Formal `unsat` proofs for 7 routing/safety invariants, `2/2` planted-bug mutant detection (`sat`), `144/144` Lean 4 decision-table parity (`TABLE_SHA256`), and a `480`-fixture stratified hill-climb harness.
4. **`04-edge-ble-tailnet-bridge/`** (C11 `clang -Werror` + Node ESM) — Guarded BLE binary protocol (`CRC-16/CCITT`, clamped gains, `"RST1"`-gated destructive reset) + Tailscale identity-enforcing Cloudflare Durable Object router reference.

## Verify All 4 Flagships + Privacy Gate

```bash
python3 run_portfolio_verify.py
```

Outputs verified benchmarks and SHA-256 receipts to `benchmarks/portfolio_receipt.json`.
