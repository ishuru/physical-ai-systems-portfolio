import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from cell import ROLLBACK_K, frame_for, run_gated, run_naive  # noqa: E402
from policies import POLICIES  # noqa: E402
from release_gate import SealedSplit, run_release  # noqa: E402
from seams import lab_coupons, make_case, production_pool  # noqa: E402
import random  # noqa: E402


def stopped_at(r):
    return next((s["stage"] for s in r["gate"]["stages"] if not s["pass"]), None)


class Seams(unittest.TestCase):
    def test_cases_are_deterministic(self):
        self.assertEqual(make_case("x-1"), make_case("x-1"))
        self.assertNotEqual(make_case("x-1").profile, make_case("x-2").profile)

    def test_lab_is_tight_fit_up(self):
        self.assertTrue(all(c.gap_mm <= 0.8 for c in lab_coupons()))


class Gate(unittest.TestCase):
    def test_lab_winner_with_wide_gap_misses_is_refused(self):
        r = run_release("v1", "v2", 2026)
        self.assertTrue(r["naive"]["promote"])
        self.assertFalse(r["gate"]["promote"])
        self.assertEqual(stopped_at(r), "tune")

    def test_noise_only_change_is_refused(self):
        r = run_release("v1", "v1b", 2026)
        self.assertFalse(r["gate"]["promote"])
        sealed = next(s for s in r["gate"]["stages"] if s["stage"] == "sealed")
        self.assertEqual(sealed["verdict"], "noise")

    def test_tune_overfit_is_refused_on_sealed_set(self):
        r = run_release("v1", "v3", 2026)
        self.assertTrue(r["naive"]["promote"])
        self.assertEqual(stopped_at(r), "sealed")

    def test_real_gain_on_fresh_lot_is_promoted(self):
        r = run_release("v1", "v4", 2027)
        self.assertTrue(r["gate"]["promote"])
        sealed = next(s for s in r["gate"]["stages"] if s["stage"] == "sealed")
        self.assertEqual(sealed["verdict"], "gain")
        self.assertGreater(sealed["ci95"][0], 0)

    def test_sealed_set_opens_once(self):
        with tempfile.TemporaryDirectory() as d:
            s = SealedSplit.create(production_pool(120), d)
            s.open_sealed("first")
            with self.assertRaises(PermissionError):
                s.open_sealed("peek")

    def test_tampered_sealed_set_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            s = SealedSplit.create(production_pool(120), d)
            with open(os.path.join(s.directory, "sealed.jsonl"), "a") as f:
                f.write('{"id": "planted"}\n')
            with self.assertRaises(RuntimeError):
                s.open_sealed("after tamper")


class Cell(unittest.TestCase):
    lot = production_pool(400, seed=2028)

    def test_bad_deploy_rolls_back_within_window(self):
        s = run_gated("v1", "v4", True, self.lot, torch_offset_mm=0.7)
        self.assertIsNotNone(s.rollback_at_cycle)
        self.assertLessEqual(s.rollback_at_cycle, 20)
        self.assertLessEqual(s.defects, ROLLBACK_K + 2)

    def test_no_arc_with_open_clamp_and_no_unqualified_build_on_gated_path(self):
        s = run_gated("v1", "v4", True, self.lot)
        self.assertEqual(s.arcs_open_clamp, 0)
        self.assertEqual(s.arcs_unqualified, 0)
        self.assertGreater(s.holds, 0)

    def test_naive_path_runs_unqualified_build(self):
        s = run_naive("v2", self.lot)
        self.assertEqual(s.arcs_unqualified, s.arcs)

    def test_interlock_holds_on_open_clamp(self):
        rng = random.Random(1)
        faults = [frame_for(i, rng, fault_rate=1.0) for i in range(50)]
        self.assertTrue(any(not f.clamp_locked for f in faults))


@unittest.skipUnless(shutil.which("java") or os.path.exists("/usr/bin/java"), "java not installed")
class Formal(unittest.TestCase):
    def tlc(self, spec):
        tlc = os.path.expanduser("~/bin/tla-check")
        if not os.path.exists(tlc):
            self.skipTest("tla-check not installed")
        r = subprocess.run([tlc, os.path.join("specs", spec)], cwd=HERE, capture_output=True, text=True)
        shutil.rmtree(os.path.join(HERE, "states"), ignore_errors=True)
        return r.stdout + r.stderr

    def test_safe_spec_passes(self):
        self.assertIn("No error has been found", self.tlc("WeldCellRelease.tla"))

    def test_tune_promotion_mutant_is_caught(self):
        self.assertIn("Invariant OnlyQualifiedRunsLive is violated", self.tlc("WeldCellReleaseTuneBuggy.tla"))

    def test_missing_rollback_guard_mutant_is_caught(self):
        self.assertIn("Invariant NoWeldPastRollbackLimit is violated", self.tlc("WeldCellReleaseNoRollbackBuggy.tla"))


if __name__ == "__main__":
    unittest.main()
