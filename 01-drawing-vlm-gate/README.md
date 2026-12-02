# 01-drawing-vlm-gate

Clean-room 5-stage engineering drawing VLM verification pipeline (`ground -> adaptive letterbox crop -> region read -> deterministic verify -> programmatic BOM reconciliation`).

## Run Tests & Benchmark
```bash
python3 -m unittest tests/test_drawing_gate.py -v
python3 benchmark.py
```
