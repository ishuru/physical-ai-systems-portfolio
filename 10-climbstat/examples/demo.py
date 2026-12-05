"""Synthetic demo: why a one-case gain is noise and a broad gain is real.

A toy classifier is scored on 24 synthetic cases. Version B fixes one failing case; version C fixes all six.
No real data is used. Run: python3 examples/demo.py
"""
import json, random, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
rng = random.Random(7)
base = [{"id": f"case-{i:02d}", "score": 1 if rng.random() < 0.6 else 0} for i in range(24)]
fails = [r["id"] for r in base if r["score"] == 0]
one = [dict(r, score=1) if r["id"] == fails[0] else r for r in base]
eight = [dict(r, score=1) if r["id"] in fails else r for r in base]

tmp = Path(tempfile.mkdtemp())
for name, rows in (("A", base), ("B", one), ("C", eight)):
    (tmp / f"{name}.json").write_text(json.dumps(rows))

def run(*args):
    return json.loads(subprocess.run([sys.executable, "-I", str(HERE / "climbstat.py"), *args],
                                     capture_output=True, text=True, check=True).stdout)

for name in "ABC":
    s = run("ci", str(tmp / f"{name}.json"))
    print(f"{name}: mean {s['mean']:.3f}  95% CI {s['ci95']}  n={s['n']}")
for a, b in (("A", "B"), ("A", "C")):
    s = run("compare", str(tmp / f"{a}.json"), str(tmp / f"{b}.json"))
    print(f"{a} -> {b}: delta {s['mean']:+.3f}  95% CI {s['ci95']}  verdict {s['verdict']}")
