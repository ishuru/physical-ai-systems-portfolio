"""Regression tests for the clean-room portfolio SLA gate."""

import copy
import json
import os
import unittest

from sla_gate import DEFAULT_RECEIPT, evaluate_sla, render_markdown_summary


class TestSlaGate(unittest.TestCase):
    def setUp(self) -> None:
        with open(DEFAULT_RECEIPT, "r", encoding="utf-8") as f:
            self.receipt = json.load(f)

    def test_current_receipt_passes_sla(self) -> None:
        verdict = evaluate_sla(self.receipt)
        self.assertTrue(verdict["sla_pass"], msg=f"Unexpected SLA failures: {verdict['failures']}")
        self.assertEqual(verdict["failures"], [])

    def test_vlm_escape_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["01-drawing-vlm-gate"]["benchmark"]["gated_escapes"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("01.gated_escapes" in msg for msg in verdict["failures"]))

    def test_privacy_breach_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["privacy_gate"]["clean"] = False
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("privacy.clean" in msg for msg in verdict["failures"]))

    def test_formal_unsat_drop_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["03-formal-agent-gate"]["formal"]["invariants"]["unsat_count"] = 6
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("03.unsat_count" in msg for msg in verdict["failures"]))

    def test_pacer_throughput_regression_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["02-glmq-s1d-edge"]["benchmark"]["jobs_per_sec"] = 1000
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("02.jobs_per_sec" in msg for msg in verdict["failures"]))

    def test_tla_missed_bug_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["05-tla-systems-studio"]["tla"]["buggy_counterexample_caught"] = False
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("05.buggy_counterexample_caught" in msg for msg in verdict["failures"]))

    def test_studio_06_collision_escape_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["06-robotic-vision-plc-interlock"]["benchmark"]["interlock_collision_escapes"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("06.interlock_collision_escapes" in msg for msg in verdict["failures"]))

    def test_studio_07_hil_escape_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["07-hil-telemetry-replay-gate"]["benchmark"]["gated_fault_escapes"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("07.gated_fault_escapes" in msg for msg in verdict["failures"]))

    def test_studio_08_cdu_escape_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["08-dc-800v-liquid-cooling-gate"]["benchmark"]["gated_fault_escapes"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("08.gated_fault_escapes" in msg for msg in verdict["failures"]))

    def test_studio_09_bad_promotion_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["09-weld-cell-gate"]["benchmark"]["gate_bad_promotions"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("09.gate_bad_promotions" in msg for msg in verdict["failures"]))

    def test_studio_09_missed_tla_mutant_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["09-weld-cell-gate"]["benchmark"]["tla_mutants_caught"] = 1
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("09.tla_mutants_caught" in msg for msg in verdict["failures"]))

    def test_studio_09_slow_rollback_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["09-weld-cell-gate"]["benchmark"]["live_bad_deploy"]["rollback_at_canary_cycle"] = 25
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("09.bad_deploy_rollback_within_window" in msg for msg in verdict["failures"]))

    def test_studio_10_verdict_mismatch_fails_sla(self) -> None:
        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["10-climbstat"]["demo_verdicts"] = ["gain", "gain"]
        verdict = evaluate_sla(mutated)
        self.assertFalse(verdict["sla_pass"])
        self.assertTrue(any("10.demo_verdicts" in msg for msg in verdict["failures"]))

    def test_markdown_summary_renders_pass_and_fail(self) -> None:
        ok_summary = render_markdown_summary(evaluate_sla(self.receipt), self.receipt)
        self.assertIn("## Portfolio SLA Gate: PASS", ok_summary)
        self.assertNotIn("### Failures", ok_summary)

        mutated = copy.deepcopy(self.receipt)
        mutated["projects"]["10-climbstat"]["demo_verdicts"] = ["loss", "gain"]
        fail_summary = render_markdown_summary(evaluate_sla(mutated), mutated)
        self.assertIn("## Portfolio SLA Gate: FAIL", fail_summary)
        self.assertIn("10.demo_verdicts", fail_summary)


if __name__ == "__main__":
    unittest.main()
