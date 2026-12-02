# 03-formal-agent-gate

Formal Z3 SMT policy verifier (`7/7` `unsat` invariants + `2/2` `sat` planted-bug mutants), `144/144` Lean 4 parity table exporter, and `480`-fixture stratified hill-climb harness.

## Run Tests & Hill-Climb
```bash
python3 -m unittest tests/test_formal_gate.py -v
python3 formal_verify.py
python3 eval_hill_climb.py
```
