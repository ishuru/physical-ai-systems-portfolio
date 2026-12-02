"""Unit and property tests verifying TLA+ TLC state-space proofs and counterexamples."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verify_tla


class TestTlaStudio(unittest.TestCase):
    def test_all_valid_state_machines_pass_tlc(self) -> None:
        receipt = verify_tla.verify_all()
        self.assertEqual(receipt["specs_passed"], receipt["specs_total"])
        for spec in receipt["specs"]:
            self.assertTrue(spec["passed"], msg=f"Spec failed: {spec}")
            self.assertGreater(spec["distinct_states"], 0)
            self.assertIsNone(spec["violated_invariant"])

    def test_buggy_router_produces_privacy_counterexample(self) -> None:
        receipt = verify_tla.verify_all()
        self.assertTrue(receipt["buggy_counterexample_caught"])
        self.assertNotEqual(receipt["buggy_result"]["exit_code"], 0)
        self.assertEqual(receipt["buggy_result"]["violated_invariant"], "PrivacyFence")


if __name__ == "__main__":
    unittest.main()
