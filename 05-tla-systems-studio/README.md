# 05-tla-systems-studio: Spec-Driven TLA+ State Machines & Loop Proofs

Models core agent routing, 6-phase SDLC loops, and VLM inspection flows in **TLA+** and verifies exhaustive reachable states using **TLC**.

## Specs
- `specs/AgentRouterLoop.tla` – Proves `TypeOK`, `PrivacyFence`, and `ThermalCeiling` across queue -> local/cloud/deferred -> cooldown -> idle recovery loops.
- `specs/SdlcSixPhaseLoop.tla` – Proves `NoShipWithoutVerify`, `NoShipWithoutApprove`, `CrossModelReview`, and `PrivacyCleanAtShip` across forward gates and verify/review rejection loops.
- `specs/VlmDrawingGateLoop.tla` – Proves `ZeroSilentEscapes` across ingest -> ground -> 1800px crop -> verify -> auto-pass or human queue recovery loops.
- `specs/AgentRouterBuggy.tla` – Negative mutant omitting the public-job guard on cloud dispatch; TLC fails with a real `PrivacyFence` counterexample trace.

## Run Locally
```bash
python3 -m unittest tests/test_tla_studio.py -v
python3 verify_tla.py
```
