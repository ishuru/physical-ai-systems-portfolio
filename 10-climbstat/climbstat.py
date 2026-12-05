#!/usr/bin/env python3
"""climbstat: sealed holdout and error bars for hill-climbs. Stdlib only, deterministic.

  climbstat.py seal CASES.jsonl --dir DIR [--frac 0.3] [--key id]
      Split cases by a hash of each case key. Writes DIR/tune.jsonl, DIR/sealed.jsonl,
      DIR/SEALED.sha256 and an empty DIR/sealed.log. The climbing agent reads tune.jsonl only.
  climbstat.py open DIR --reason TEXT
      Verify sealed.jsonl against SEALED.sha256, log the opening, print the path.
      Open once per climb, after the last step. A second open is refused unless --again.
  climbstat.py ci SCORES.json [--metric NAME]
      Mean, bootstrap 95 % interval and n for one list of per-case scores.
  climbstat.py compare BEFORE.json AFTER.json [--key id]
      Paired bootstrap of AFTER - BEFORE over the same cases. Verdict "gain", "loss" or "noise".

A SCORES file is either a JSON list of numbers, a JSON list of {"id":..,"score":..},
a JSON object {"cases":[...]} holding either, or JSONL with one such object per line.
Exit codes: 0 ok, 2 usage or data error, 3 sealed file changed, 4 sealed set already opened.
"""
import argparse, hashlib, json, random, sys, time
from pathlib import Path

B = 2000      # bootstrap resamples
SEED = 0      # fixed so the same input always gives the same interval


def _bucket(key: str) -> float:
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def split(rows, frac, key):
    tune, sealed = [], []
    for r in rows:
        if key not in r:
            raise SystemExit(f"climbstat: case without '{key}': {str(r)[:80]}")
        (sealed if _bucket(str(r[key])) < frac else tune).append(r)
    return tune, sealed


def _dump(path: Path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def cmd_seal(a):
    src = Path(a.cases)
    rows = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    tune, sealed = split(rows, a.frac, a.key)
    if not sealed or not tune:
        print(f"climbstat: split gave tune={len(tune)} sealed={len(sealed)}; change --frac", file=sys.stderr)
        return 2
    d = Path(a.dir); d.mkdir(parents=True, exist_ok=True)
    if (d / "SEALED.sha256").exists() and not a.force:
        print(f"climbstat: {d} is already sealed; use --force to reseal (new climb only)", file=sys.stderr)
        return 2
    _dump(d / "tune.jsonl", tune); _dump(d / "sealed.jsonl", sealed)
    sha = hashlib.sha256((d / "sealed.jsonl").read_bytes()).hexdigest()
    (d / "SEALED.sha256").write_text(f"{sha}  sealed.jsonl\n")
    (d / "sealed.log").write_text("")
    print(json.dumps({"tune": len(tune), "sealed": len(sealed), "sha": sha[:12], "dir": str(d)}))
    return 0


def cmd_open(a):
    d = Path(a.dir)
    want = (d / "SEALED.sha256").read_text().split()[0]
    got = hashlib.sha256((d / "sealed.jsonl").read_bytes()).hexdigest()
    if got != want:
        print(f"climbstat: sealed.jsonl changed (want {want[:12]}, got {got[:12]})", file=sys.stderr)
        return 3
    log = d / "sealed.log"
    prior = [l for l in log.read_text().splitlines() if l.strip()] if log.exists() else []
    if prior and not a.again:
        print(f"climbstat: sealed set already opened {len(prior)}x; last: {prior[-1]}", file=sys.stderr)
        return 4
    with log.open("a") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "reason": a.reason,
                            "again": bool(prior)}) + "\n")
    print(d / "sealed.jsonl")
    return 0


def load_scores(path, metric="score", key="id"):
    """Return list of (case_id or index, score)."""
    text = Path(path).read_text().strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("cases", data.get("per_case", data))
    except json.JSONDecodeError:
        data = [json.loads(l) for l in text.splitlines() if l.strip()]
    if not isinstance(data, list) or not data:
        raise SystemExit(f"climbstat: no per-case scores in {path}")
    out = []
    for i, x in enumerate(data):
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            out.append((i, float(x)))
        elif isinstance(x, bool):
            out.append((i, 1.0 if x else 0.0))
        elif isinstance(x, dict) and metric in x:
            v = x[metric]
            out.append((x.get(key, i), float(v) if not isinstance(v, bool) else (1.0 if v else 0.0)))
        else:
            raise SystemExit(f"climbstat: case {i} has no '{metric}': {str(x)[:80]}")
    return out


def boot_ci(vals, rng):
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def summarize(vals):
    rng = random.Random(SEED)
    lo, hi = boot_ci(vals, rng)
    return {"n": len(vals), "mean": round(sum(vals) / len(vals), 4),
            "ci95": [round(lo, 4), round(hi, 4)], "half_width": round((hi - lo) / 2, 4)}


def cmd_ci(a):
    vals = [s for _, s in load_scores(a.scores, a.metric)]
    print(json.dumps(summarize(vals)))
    return 0


def paired(before, after):
    b = dict(before); f = dict(after)
    common = [k for k in b if k in f]
    missing = sorted(set(b) ^ set(f), key=str)
    if not common:
        raise SystemExit("climbstat: no shared case ids between BEFORE and AFTER")
    deltas = [f[k] - b[k] for k in common]
    s = summarize(deltas)
    lo, hi = s["ci95"]
    s["verdict"] = "gain" if lo > 0 else "loss" if hi < 0 else "noise"
    s["before_mean"] = round(sum(b[k] for k in common) / len(common), 4)
    s["after_mean"] = round(sum(f[k] for k in common) / len(common), 4)
    if missing:
        s["unpaired_cases"] = [str(m) for m in missing][:20]
    return s


def cmd_compare(a):
    s = paired(load_scores(a.before, a.metric, a.key), load_scores(a.after, a.metric, a.key))
    print(json.dumps(s))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="climbstat", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("seal"); s.add_argument("cases"); s.add_argument("--dir", required=True)
    s.add_argument("--frac", type=float, default=0.3); s.add_argument("--key", default="id")
    s.add_argument("--force", action="store_true")
    o = sp.add_parser("open"); o.add_argument("dir"); o.add_argument("--reason", required=True)
    o.add_argument("--again", action="store_true")
    c = sp.add_parser("ci"); c.add_argument("scores"); c.add_argument("--metric", default="score")
    m = sp.add_parser("compare"); m.add_argument("before"); m.add_argument("after")
    m.add_argument("--metric", default="score"); m.add_argument("--key", default="id")
    a = p.parse_args(argv)
    return {"seal": cmd_seal, "open": cmd_open, "ci": cmd_ci, "compare": cmd_compare}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
