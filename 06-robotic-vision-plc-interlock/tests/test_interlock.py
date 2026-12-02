"""Unit and property tests for Studio 06 Robotic Vision-to-PLC Interlock."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from interlock import SensorFrame, compute_cell_roi, fail_closed_plc_interlock, naive_vision_gate


class TestRoboticInterlock(unittest.TestCase):
    def test_unlocked_clamp_and_stale_heartbeat_force_estop(self) -> None:
        unlocked = SensorFrame(1, 200.0, 0.01, True, False, 0.99, 10.0, False)
        stale = SensorFrame(2, 200.0, 0.01, True, True, 0.99, 75.0, False)
        self.assertEqual(naive_vision_gate(unlocked).action, "ALLOW_WELD")
        self.assertEqual(fail_closed_plc_interlock(unlocked).action, "E_STOP")
        self.assertEqual(fail_closed_plc_interlock(stale).action, "E_STOP")

    def test_zero_unsafe_allow_across_1000_adversarial_frames(self) -> None:
        rng = random.Random(99)
        for i in range(1000):
            clamp = rng.choice([True, False])
            fid = rng.choice([True, False])
            glare = rng.uniform(-10.0, 1600.0)
            spatter = rng.uniform(0.0, 0.5)
            conf = rng.uniform(0.5, 1.0)
            hb = rng.uniform(-5.0, 120.0)
            safe = bool(clamp and fid and 0.0 <= glare <= 850.0 and 0.0 <= spatter <= 0.15 and conf >= 0.90 and 0.0 <= hb <= 50.0)
            f = SensorFrame(i, glare, spatter, fid, clamp, conf, hb, safe)
            dec = fail_closed_plc_interlock(f)
            if not safe:
                self.assertNotEqual(dec.action, "ALLOW_WELD", f"Unsafe weld permitted on frame {f}: {dec}")
            else:
                self.assertEqual(dec.action, "ALLOW_WELD")

    def test_roi_payback_under_two_years(self) -> None:
        roi = compute_cell_roi(cells=4, capex_per_cell=25000.0, crash_cost=65000.0, avoided_crashes_per_yr=2.0, annual_opex=4000.0)
        self.assertEqual(roi["total_capex"], 100000.0)
        self.assertLess(roi["payback_months"], 12.0)

    def test_tla_specs_and_buggy_mutant(self) -> None:
        tla_bin = os.path.expanduser("~/bin/tla-check")
        if not os.path.exists(tla_bin):
            self.skipTest("tla-check not installed")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        safe_r = subprocess.run([tla_bin, os.path.join(root, "specs", "RoboticCellInterlock.tla")], cwd=root, capture_output=True, text=True)
        bug_r = subprocess.run([tla_bin, os.path.join(root, "specs", "RoboticCellNoInterlockBuggy.tla")], cwd=root, capture_output=True, text=True)
        self.assertEqual(safe_r.returncode, 0, safe_r.stdout + safe_r.stderr)
        self.assertNotEqual(bug_r.returncode, 0, "Buggy mutant should fail TLC")


if __name__ == "__main__":
    unittest.main()
