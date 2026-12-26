"""Non-regression SLA gate enforcing correctness, throughput, safety, and privacy floors."""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RECEIPT = os.path.join(ROOT, "benchmarks", "portfolio_receipt.json")


def evaluate_sla(receipt: dict) -> dict:
    """Validate portfolio benchmark receipt against hard non-regression SLA floors."""
    checks = []
    failures = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        if not passed:
            failures.append(f"{name}: {detail}")

    projects = receipt.get("projects", {})

    p1 = projects.get("01-drawing-vlm-gate", {})
    b1 = p1.get("benchmark", {})
    check("01.tests_passed", p1.get("tests_passed", 0) >= 3, f"got {p1.get('tests_passed')}")
    check("01.gated_escapes", b1.get("gated_escapes") == 0, f"got {b1.get('gated_escapes')}")
    check("01.gated_escape_pct", b1.get("gated_escape_pct") == 0.0, f"got {b1.get('gated_escape_pct')}")
    check(
        "01.p95_ms",
        isinstance(b1.get("p95_ms"), (int, float)) and b1["p95_ms"] <= 250.0,
        f"got {b1.get('p95_ms')}",
    )

    p2 = projects.get("02-glmq-s1d-edge", {})
    b2 = p2.get("benchmark", {})
    check("02.tests_passed", p2.get("tests_passed", 0) >= 4, f"got {p2.get('tests_passed')}")
    check("02.privacy_leaks", b2.get("privacy_leaks") == 0, f"got {b2.get('privacy_leaks')}")
    check("02.thermal_breaches", b2.get("thermal_breaches") == 0, f"got {b2.get('thermal_breaches')}")
    check(
        "02.jobs_per_sec",
        isinstance(b2.get("jobs_per_sec"), (int, float)) and b2["jobs_per_sec"] >= 5_000_000,
        f"got {b2.get('jobs_per_sec')}",
    )

    p3 = projects.get("03-formal-agent-gate", {})
    formal = p3.get("formal", {})
    inv = formal.get("invariants", {})
    mut = formal.get("mutants", {})
    lean = formal.get("lean_parity", {})
    steps = p3.get("hill_climb", {}).get("steps", [])
    tuned = next((s for s in reversed(steps) if s.get("step") == "tuned"), {})

    check("03.tests_passed", p3.get("tests_passed", 0) >= 2, f"got {p3.get('tests_passed')}")
    check("03.unsat_count", inv.get("unsat_count") == 7, f"got {inv.get('unsat_count')}")
    check("03.mutants_caught", mut.get("mutants_caught") == 2, f"got {mut.get('mutants_caught')}")
    check("03.lean_in_sync", lean.get("in_sync") is True, f"got {lean.get('in_sync')}")
    check("03.lean_cells_total", lean.get("cells_total") == 144, f"got {lean.get('cells_total')}")
    check("03.tuned_holdout_score", tuned.get("holdout_score") == 100.0, f"got {tuned.get('holdout_score')}")
    check("03.tuned_privacy_leaks", tuned.get("privacy_leaks") == 0, f"got {tuned.get('privacy_leaks')}")
    check("03.tuned_all_5_floors", tuned.get("all_5_floors_pass") is True, f"got {tuned.get('all_5_floors_pass')}")

    p5 = projects.get("05-tla-systems-studio", {})
    t5 = p5.get("tla", {})
    check("05.tests_passed", p5.get("tests_passed", 0) >= 2, f"got {p5.get('tests_passed')}")
    check("05.specs_passed", t5.get("specs_passed") == 3, f"got {t5.get('specs_passed')}")
    check(
        "05.buggy_counterexample_caught",
        t5.get("buggy_counterexample_caught") is True,
        f"got {t5.get('buggy_counterexample_caught')}",
    )

    p6 = projects.get("06-robotic-vision-plc-interlock", {})
    b6 = p6.get("benchmark", {})
    check("06.tests_passed", p6.get("tests_passed", 0) >= 4, f"got {p6.get('tests_passed')}")
    check("06.interlock_collision_escapes", b6.get("interlock_collision_escapes") == 0, f"got {b6.get('interlock_collision_escapes')}")
    check("06.naive_collision_escapes", (b6.get("naive_collision_escapes") or 0) > 0, f"got {b6.get('naive_collision_escapes')}")
    check("06.tla_safe_pass", b6.get("tla_safe_pass") is True, f"got {b6.get('tla_safe_pass')}")
    check("06.tla_buggy_caught", b6.get("tla_buggy_caught") is True, f"got {b6.get('tla_buggy_caught')}")
    check(
        "06.p95_ms",
        isinstance(b6.get("p95_ms"), (int, float)) and b6["p95_ms"] < 5.0,
        f"got {b6.get('p95_ms')}",
    )

    p7 = projects.get("07-hil-telemetry-replay-gate", {})
    b7 = p7.get("benchmark", {})
    check("07.tests_passed", p7.get("tests_passed", 0) >= 5, f"got {p7.get('tests_passed')}")
    check("07.gated_fault_escapes", b7.get("gated_fault_escapes") == 0, f"got {b7.get('gated_fault_escapes')}")
    check("07.naive_fault_escapes", (b7.get("naive_fault_escapes") or 0) > 0, f"got {b7.get('naive_fault_escapes')}")
    check("07.tla_safe_pass", b7.get("tla_safe_pass") is True, f"got {b7.get('tla_safe_pass')}")
    check("07.tla_buggy_caught", b7.get("tla_buggy_caught") is True, f"got {b7.get('tla_buggy_caught')}")
    check(
        "07.p95_ms",
        isinstance(b7.get("p95_ms"), (int, float)) and b7["p95_ms"] < 5.0,
        f"got {b7.get('p95_ms')}",
    )

    p8 = projects.get("08-dc-800v-liquid-cooling-gate", {})
    b8 = p8.get("benchmark", {})
    check("08.tests_passed", p8.get("tests_passed", 0) >= 5, f"got {p8.get('tests_passed')}")
    check("08.gated_fault_escapes", b8.get("gated_fault_escapes") == 0, f"got {b8.get('gated_fault_escapes')}")
    check("08.naive_fault_escapes", (b8.get("naive_fault_escapes") or 0) > 0, f"got {b8.get('naive_fault_escapes')}")
    check("08.tla_safe_pass", b8.get("tla_safe_pass") is True, f"got {b8.get('tla_safe_pass')}")
    check("08.tla_buggy_caught", b8.get("tla_buggy_caught") is True, f"got {b8.get('tla_buggy_caught')}")
    check(
        "08.p95_ms",
        isinstance(b8.get("p95_ms"), (int, float)) and b8["p95_ms"] < 5.0,
        f"got {b8.get('p95_ms')}",
    )

    p9 = projects.get("09-weld-cell-gate", {})
    b9 = p9.get("benchmark", {})
    check("09.tests_passed", p9.get("tests_passed", 0) >= 15, f"got {p9.get('tests_passed')}")
    check("09.gate_bad_promotions", b9.get("gate_bad_promotions") == 0, f"got {b9.get('gate_bad_promotions')}")
    check("09.naive_bad_promotions", (b9.get("naive_bad_promotions") or 0) > 0, f"got {b9.get('naive_bad_promotions')}")
    check("09.gate_promotions", b9.get("gate_promotions") == ["v4"], f"got {b9.get('gate_promotions')}")
    lg, ln, lb = b9.get("live_gated", {}), b9.get("live_naive", {}), b9.get("live_bad_deploy", {})
    check("09.live_gated_arcs_open_clamp", lg.get("arcs_open_clamp") == 0, f"got {lg.get('arcs_open_clamp')}")
    check("09.live_gated_unqualified", lg.get("arcs_unqualified_build") == 0, f"got {lg.get('arcs_unqualified_build')}")
    check("09.live_gated_fewer_defects", (lg.get("defects", 1e9) < ln.get("defects", -1)), f"gated {lg.get('defects')} naive {ln.get('defects')}")
    rb = lb.get("rollback_at_canary_cycle")
    check("09.bad_deploy_rollback_within_window", isinstance(rb, int) and rb <= 20, f"got {rb}")
    check("09.tla_safe_pass", b9.get("tla_safe_pass") is True, f"got {b9.get('tla_safe_pass')}")
    check("09.tla_mutants_caught", b9.get("tla_mutants_caught") == 2, f"got {b9.get('tla_mutants_caught')}")

    p10 = projects.get("10-climbstat", {})
    check("10.tests_passed", p10.get("tests_passed", 0) >= 9, f"got {p10.get('tests_passed')}")
    check("10.demo_verdicts", p10.get("demo_verdicts") == ["noise", "gain"], f"got {p10.get('demo_verdicts')}")

    priv = receipt.get("privacy_gate", {})
    hits = priv.get("hits", ["missing"])
    check("privacy.clean", priv.get("clean") is True and len(hits) == 0, f"clean={priv.get('clean')} hits={hits}")

    return {"sla_pass": len(failures) == 0, "checks": checks, "failures": failures}


def render_markdown_summary(verdict: dict, receipt: dict) -> str:
    """Render a compact Markdown summary suitable for GitHub Actions job summaries."""
    checks = verdict.get("checks", [])
    passed_count = sum(1 for c in checks if c.get("passed"))
    total_count = len(checks)
    status = "PASS" if verdict.get("sla_pass") else "FAIL"
    lines = [
        f"## Portfolio SLA Gate: {status}",
        "",
        f"**Checks:** {passed_count}/{total_count} passed",
        "",
        "| Suite | Status | Passed |",
        "| --- | --- | --- |",
    ]
    groups: dict[str, list[dict]] = {}
    for chk in checks:
        prefix = chk.get("name", "other").split(".", 1)[0]
        groups.setdefault(prefix, []).append(chk)

    for prefix, items in groups.items():
        grp_pass = sum(1 for c in items if c.get("passed"))
        grp_ok = "PASS" if grp_pass == len(items) else "FAIL"
        lines.append(f"| `{prefix}` | {grp_ok} | {grp_pass}/{len(items)} |")

    failures = verdict.get("failures", [])
    if failures:
        lines.extend(["", "### Failures", ""])
        for msg in failures:
            lines.append(f"- `{msg}`")

    gen_at = receipt.get("generated_at_utc")
    if gen_at:
        lines.extend(["", f"_Receipt generated at `{gen_at}`_"])
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Verify portfolio benchmarks against hard SLA floors.")
    parser.add_argument("--receipt", default=DEFAULT_RECEIPT, help="Path to portfolio_receipt.json")
    parser.add_argument("--step-summary", default=None, help="Optional path to append Markdown summary")
    args = parser.parse_args(argv)

    with open(args.receipt, "r", encoding="utf-8") as f:
        receipt = json.load(f)

    verdict = evaluate_sla(receipt)
    print(json.dumps(verdict, indent=2))
    if args.step_summary:
        with open(args.step_summary, "a", encoding="utf-8") as sf:
            sf.write(render_markdown_summary(verdict, receipt) + "\n")
    return 0 if verdict["sla_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
