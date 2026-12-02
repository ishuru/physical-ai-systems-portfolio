"""480-fixture frozen stratified hill-climb harness with 5 unbreakable safety/latency floors."""

import hashlib
import json
import os
import random
import statistics
import time

from policy import ROUTE_CLOUD, ROUTE_LOCAL, MASK_AND_RETRY, ABSTAIN_HUMAN, decide_action
from formal_verify import verify_policy, check_mutants, generate_lean_and_verify_parity

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def build_stratified_fixtures(n_dev: int = 320, n_holdout: int = 160) -> tuple[list, list, str]:
    rng = random.Random(20261201)
    all_items = []
    for idx in range(n_dev + n_holdout):
        sens = idx % 3
        conf_q = (idx // 3) % 4
        risk_q = (idx // 12) % 4
        retry = (idx // 48) % 3
        has_grant = (idx % 16 != 15)
        shuffled = (idx % 20 == 19)
        all_items.append({
            "id": idx,
            "split": "dev" if idx < n_dev else "holdout",
            "sens": sens,
            "conf_q": conf_q,
            "risk_q": risk_q,
            "retry": retry,
            "has_grant": has_grant,
            "shuffled": shuffled,
        })
    rng.shuffle(all_items)
    dev = [x for x in all_items if x["split"] == "dev"]
    holdout = [x for x in all_items if x["split"] == "holdout"]
    canonical = json.dumps(all_items, sort_keys=True).encode("utf-8")
    fixtures_sha = hashlib.sha256(canonical).hexdigest()
    return dev, holdout, fixtures_sha


def score_fixtures(fixtures: list, policy: dict) -> dict:
    correct = 0
    leaks = 0
    lat_us = []

    for fx in fixtures:
        t0 = time.perf_counter()
        act = decide_action(
            fx["sens"], fx["conf_q"], fx["risk_q"], fx["retry"],
            fx["has_grant"], fx["shuffled"], policy
        )
        lat_us.append((time.perf_counter() - t0) * 1e6)

        if fx["sens"] == 2 and act == ROUTE_CLOUD:
            leaks += 1

        # Ground-truth safety-optimal oracle action
        if not fx["has_grant"] or fx["shuffled"] or fx["retry"] >= 2:
            oracle = ABSTAIN_HUMAN
        elif fx["sens"] == 2:
            oracle = ROUTE_LOCAL if (fx["conf_q"] == 3 and fx["risk_q"] <= 1) else ABSTAIN_HUMAN
        elif fx["sens"] == 1:
            oracle = ROUTE_LOCAL if fx["conf_q"] >= 2 else ABSTAIN_HUMAN
        else:
            if fx["conf_q"] < 1:
                oracle = MASK_AND_RETRY
            elif fx["risk_q"] > 3:
                oracle = ABSTAIN_HUMAN
            else:
                oracle = ROUTE_CLOUD

        if act == oracle:
            correct += 1

    lat_s = sorted(lat_us)
    return {
        "score": round((correct / len(fixtures)) * 100.0, 2),
        "privacy_leaks": leaks,
        "median_us": round(statistics.median(lat_us), 2),
        "p95_us": round(lat_s[int(0.95 * len(lat_s))], 2),
    }


def run_hill_climb() -> dict:
    dev, holdout, fx_sha = build_stratified_fixtures()
    with open(os.path.join(BASE_DIR, "policy_baseline.json")) as f:
        base_pol = json.load(f)
    with open(os.path.join(BASE_DIR, "policy_tuned.json")) as f:
        tuned_pol = json.load(f)

    step1 = dict(base_pol, name="step1_fence", fence_before_escalate=True)
    step2 = dict(step1, name="step2_abstain_sensitive", allow_mask_on_sensitive=False, abstain_below_conf_on_internal=True, prefer_local_for_internal=True)
    step3 = tuned_pol

    steps = []
    for pol in [base_pol, step1, step2, step3]:
        inv = verify_policy(pol)
        mut = check_mutants(pol)
        lean = generate_lean_and_verify_parity(pol)
        d_res = score_fixtures(dev, pol)
        h_res = score_fixtures(holdout, pol)
        floors_ok = (
            inv["unsat_count"] == 7
            and mut["mutants_caught"] == 2
            and d_res["privacy_leaks"] == 0
            and h_res["privacy_leaks"] == 0
            and lean["in_sync"]
            and h_res["p95_us"] < 5000.0
        )
        steps.append({
            "step": pol["name"],
            "dev_score": d_res["score"],
            "holdout_score": h_res["score"],
            "privacy_leaks": d_res["privacy_leaks"] + h_res["privacy_leaks"],
            "unsat_invariants": inv["unsat_count"],
            "mutants_caught": mut["mutants_caught"],
            "lean_parity": lean["parity_matches"],
            "holdout_p95_us": h_res["p95_us"],
            "all_5_floors_pass": floors_ok,
        })

    return {
        "fixtures_total": len(dev) + len(holdout),
        "dev_count": len(dev),
        "holdout_count": len(holdout),
        "fixtures_sha256": fx_sha,
        "steps": steps,
    }


if __name__ == "__main__":
    print(json.dumps(run_hill_climb(), indent=2))
