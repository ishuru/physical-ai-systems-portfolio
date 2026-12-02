# 07-hil-telemetry-replay-gate

Clean-room EV inverter CAN/DBC telemetry replay, fault-injection watchdog, and FAT/SAT requirement traceability gate.

## What It Checks

- **`dbc_codec.py`**: Packs and unpacks synthetic `0x100 INVERTER_THERMAL` and `0x101 HV_BUS_STATE` 8-byte CAN frames with CRC-8/SAE-J1850 integrity bytes.
- **`hil_replay.py`**: Compares a naive threshold check (no CRC or freshness check) against `FailClosedHilGate` enforcing CRC-8, `<= 20 ms` ISO 26262 FTTI freshness, HV interlock, `145 C / 120 C` IGBT hysteresis, and `450 A` latched Safe Torque Off (`STO`).
- **`specs/HilWatchdogSafety.tla` & `HilWatchdogBuggy.tla`**: Proves `SafeTorqueOffOnFault` in TLC 2.19 and verifies that omitting `canFresh` fails model checking.
- **`Dockerfile`**: Reproducible container running `unittest` and `benchmark.py`.

## Run Locally

```bash
python3 -m unittest discover -s tests -v
python3 benchmark.py
```
