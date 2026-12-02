# 08-dc-800v-liquid-cooling-gate

Clean-room `130 kW` AI rack liquid-cooling CDU and `800V DC` bus safety verification gate.

## What It Checks

- **`rack_physics.py`**: Models lumped-parameter water-glycol outlet/cold-plate junction temperatures (`130 kW`, `105-125 L/min`), and compares a naive inlet/power check against `FailClosedCduGate` enforcing dielectric/coolant leak latching, `85 L/min` flow floor, `180 kPa` manifold clogging ceiling, `85 C / 70 C` junction hysteresis, `740-840 V` DC bus bounds, and `<= 50 ms` telemetry watchdog.
- **`specs/RackCoolingSafety.tla` & `RackCoolingBuggy.tla`**: Proves `SafePowerDelivery` in TLC 2.19 and verifies that bypassing `leakLatched` fails model checking.
- **`Dockerfile`**: Reproducible container executing `unittest` and `benchmark.py`.

## Run Locally

```bash
python3 -m unittest discover -s tests -v
python3 benchmark.py
```
