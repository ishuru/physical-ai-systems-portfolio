"""Release gate for a seam-tracking policy: sealed production set, paired statistics, safety floors.

Stages, in order. A candidate is promoted only if it passes every stage.
  1. unit     : the policy returns a finite centre inside the sensor window for every lab coupon.
  2. tune     : on the production tune split, no more severe misses than the incumbent (cheap early stop).
  3. sealed   : the sealed production split is opened once; paired bootstrap of hits must read "gain".
  4. floors   : on the sealed split, severe misses <= incumbent and max error <= MAX_ERROR_MM.
The naive path promotes on the lab-coupon mean alone. Both paths are reported so the difference is visible.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "10-climbstat"))
import climbstat  # noqa: E402

from policies import POLICIES  # noqa: E402
from seams import POINTS, PITCH_MM, SeamCase, lab_coupons, production_pool  # noqa: E402

HIT_TOL_MM = 0.15       # centre within 0.15 mm: a good seam
SEVERE_MM = 0.60        # centre off by more than 0.6 mm: the torch misses the joint, a defect
MAX_ERROR_MM = 0.60
SEALED_FRAC = 0.3


def errors(policy, cases: list[SeamCase]) -> dict[str, float]:
    return {c.id: abs(policy(c.profile) - c.true_center_mm) for c in cases}


def hits(errs: dict[str, float]) -> list[dict]:
    return [{"id": k, "score": 1.0 if e <= HIT_TOL_MM else 0.0} for k, e in errs.items()]


def severe(errs: dict[str, float]) -> int:
    return sum(1 for e in errs.values() if e > SEVERE_MM)


def mean_hit(errs: dict[str, float]) -> float:
    return round(sum(1 for e in errs.values() if e <= HIT_TOL_MM) / len(errs), 4)


@dataclass
class SealedSplit:
    """Production pool split by case-id hash (climbstat). The sealed half is read once per release."""
    tune: list
    sealed_ids: list
    _sealed: list = field(repr=False, default_factory=list)
    directory: str = ""
    sha: str = ""

    @classmethod
    def create(cls, pool: list[SeamCase], directory: str) -> "SealedSplit":
        by_id = {c.id: c for c in pool}
        rows = [{"id": c.id} for c in pool]
        src = os.path.join(directory, "cases.jsonl")
        with open(src, "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = climbstat.main(["seal", src, "--dir", os.path.join(directory, "split"), "--frac", str(SEALED_FRAC)])
        if rc != 0:
            raise RuntimeError("seal failed")
        info = json.loads(out.getvalue())
        split_dir = os.path.join(directory, "split")
        def ids(name):
            with open(os.path.join(split_dir, name)) as f:
                return [json.loads(line)["id"] for line in f if line.strip()]
        tune_ids, sealed_ids = ids("tune.jsonl"), ids("sealed.jsonl")
        s = cls([by_id[i] for i in tune_ids], sealed_ids, [by_id[i] for i in sealed_ids], split_dir, info["sha"])
        return s

    def open_sealed(self, reason: str) -> list[SeamCase]:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = climbstat.main(["open", self.directory, "--reason", reason])
        if rc == 4:
            raise PermissionError("sealed set already opened for this release")
        if rc != 0:
            raise RuntimeError(f"sealed set failed its integrity check (exit {rc})")
        return list(self._sealed)


def unit_check(policy, cases: list[SeamCase]) -> bool:
    half = (POINTS - 1) / 2.0 * PITCH_MM
    for c in cases:
        x = policy(c.profile)
        if not (isinstance(x, float) and math.isfinite(x) and -half <= x <= half):
            return False
    return True


def naive_promote(incumbent: str, candidate: str, lab: list[SeamCase]) -> dict:
    a, b = mean_hit(errors(POLICIES[incumbent], lab)), mean_hit(errors(POLICIES[candidate], lab))
    return {"promote": b > a, "lab_incumbent": a, "lab_candidate": b}


def gate(incumbent: str, candidate: str, lab: list[SeamCase], split: SealedSplit) -> dict:
    inc, cand = POLICIES[incumbent], POLICIES[candidate]
    out = {"incumbent": incumbent, "candidate": candidate, "stages": []}

    def stage(name, ok, **detail):
        out["stages"].append({"stage": name, "pass": bool(ok), **detail})
        return ok

    if not stage("unit", unit_check(cand, lab)):
        out["promote"] = False
        return out
    t_inc, t_cand = errors(inc, split.tune), errors(cand, split.tune)
    if not stage("tune", severe(t_cand) <= severe(t_inc), severe_incumbent=severe(t_inc), severe_candidate=severe(t_cand),
                 hit_incumbent=mean_hit(t_inc), hit_candidate=mean_hit(t_cand)):
        out["promote"] = False
        return out
    sealed = split.open_sealed(f"release {incumbent}->{candidate}")
    s_inc, s_cand = errors(inc, sealed), errors(cand, sealed)
    cmp = climbstat.paired([(r["id"], r["score"]) for r in hits(s_inc)], [(r["id"], r["score"]) for r in hits(s_cand)])
    stage("sealed", cmp["verdict"] == "gain", n=cmp["n"], delta=cmp["mean"], ci95=cmp["ci95"], verdict=cmp["verdict"],
          hit_incumbent=cmp["before_mean"], hit_candidate=cmp["after_mean"])
    floors_ok = severe(s_cand) <= severe(s_inc) and max(s_cand.values()) <= MAX_ERROR_MM
    stage("floors", floors_ok, severe_incumbent=severe(s_inc), severe_candidate=severe(s_cand),
          max_error_mm=round(max(s_cand.values()), 3))
    out["promote"] = all(s["pass"] for s in out["stages"])
    return out


def run_release(incumbent: str, candidate: str, pool_seed: int = 2026, workdir: str | None = None) -> dict:
    """One release decision. pool_seed names the production lot; a candidate designed after seeing a lot's
    sealed verdict must be released against a new lot."""
    lab = lab_coupons()
    with tempfile.TemporaryDirectory() as tmp:
        split = SealedSplit.create(production_pool(seed=pool_seed), workdir or tmp)
        return {"naive": naive_promote(incumbent, candidate, lab), "gate": gate(incumbent, candidate, lab, split),
                "pool_seed": pool_seed, "sealed_sha": split.sha, "tune_n": len(split.tune), "sealed_n": len(split.sealed_ids)}


if __name__ == "__main__":
    inc = sys.argv[1] if len(sys.argv) > 1 else "v1"
    cand = sys.argv[2] if len(sys.argv) > 2 else "v2"
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 2026
    print(json.dumps(run_release(inc, cand, seed), indent=2))
