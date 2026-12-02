"""Unit tests for 03-formal-agent-gate."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from formal_verify import run_all_formal
from eval_hill_climb import run_hill_climb


class TestFormalAgentGate(unittest.TestCase):
    def test_z3_proves_all_7_invariants_and_catches_both_mutants(self):
        res = run_all_formal()
        self.assertEqual(res["invariants"]["unsat_count"], 7)
        self.assertEqual(res["mutants"]["mutants_caught"], 2)
        self.assertTrue(res["lean_parity"]["in_sync"])
        self.assertEqual(res["lean_parity"]["cells_total"], 144)

    def test_hill_climb_uplift_on_frozen_holdout_with_all_floors(self):
        hc = run_hill_climb()
        self.assertEqual(hc["fixtures_total"], 480)
        base = hc["steps"][0]
        tuned = hc["steps"][-1]
        self.assertFalse(base["all_5_floors_pass"])
        self.assertTrue(tuned["all_5_floors_pass"])
        self.assertGreater(tuned["holdout_score"], base["holdout_score"])
        self.assertEqual(tuned["holdout_score"], 100.0)


if __name__ == "__main__":
    unittest.main()
