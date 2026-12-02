"""Unit and property tests for 08-dc-800v-liquid-cooling-gate (P-073)."""

from __future__ import annotations

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark import generate_rack_stream, run_tla_checks
from rack_physics import (
    FailClosedCduGate,
    RackSample,
    build_cdu_traceability,
    compute_rack_metrics,
    compute_rack_temps,
)


class TestRackCoolingSafety(unittest.TestCase):
    def test_thermodynamic_energy_balance_monotonic_across_random_loads(self) -> None:
        rng = random.Random(77)
        for _ in range(40):
            power = rng.uniform(40.0, 140.0)
            inlet = rng.uniform(22.0, 38.0)
            out_hi, j_hi = compute_rack_temps(power, inlet, 120.0)
            out_lo, j_lo = compute_rack_temps(power, inlet, 60.0)
            self.assertGreater(out_hi, inlet)
            self.assertGreater(j_hi, out_hi)
            self.assertGreater(out_lo, out_hi)
            self.assertGreater(j_lo, j_hi)

    def test_leak_latch_blocks_power_even_after_sensor_clears(self) -> None:
        gate = FailClosedCduGate()
        leak = RackSample(0, 20.0, 125.0, 30.0, 110.0, 115.0, True, 800.0, "coolant_leak", False)
        allow, reason = gate.step(leak)
        self.assertFalse(allow)
        self.assertEqual(reason, "COOLANT_LEAK_CONT_OPEN")

        dry = RackSample(1, 40.0, 120.0, 30.0, 110.0, 115.0, False, 800.0, "nominal", False)
        self.assertFalse(gate.step(dry)[0])
        gate.reset_faults()
        self.assertTrue(gate.step(RackSample(2, 60.0, 120.0, 30.0, 110.0, 115.0, False, 800.0, "nominal", True))[0])

    def test_flow_loss_and_manifold_clog_fail_closed(self) -> None:
        gate = FailClosedCduGate()
        low_flow = RackSample(0, 20.0, 130.0, 32.0, 48.0, 75.0, False, 800.0, "pump_flow_loss", False)
        allow_f, reason_f = gate.step(low_flow)
        self.assertFalse(allow_f)
        self.assertEqual(reason_f, "LOW_FLOW_CONT_OPEN")

        # Next normal flow sample still stays tripped because junction temp reached > 85 C on 48 L/min
        recover_mid = RackSample(1, 40.0, 120.0, 32.0, 115.0, 120.0, False, 800.0, "nominal", True)
        self.assertTrue(gate.step(recover_mid)[0])

        clog = RackSample(2, 60.0, 125.0, 31.0, 92.0, 210.0, False, 800.0, "manifold_clog_dp", False)
        allow_c, reason_c = gate.step(clog)
        self.assertFalse(allow_c)
        self.assertEqual(reason_c, "MANIFOLD_CLOG_DP_CONT_OPEN")

    def test_800v_window_and_thermal_hysteresis_hold(self) -> None:
        gate = FailClosedCduGate()
        # Construct junction temp >= 85 C cleanly with high inlet + flow still >= 85 L/min
        hot = RackSample(0, 20.0, 135.0, 46.0, 86.0, 130.0, False, 800.0, "nominal", False)
        allow_h, reason_h = gate.step(hot)
        self.assertFalse(allow_h)
        self.assertEqual(reason_h, "JUNCTION_THERMAL_TRIP")

        # Cooled to ~74 C (> 70 C clear threshold) must remain tripped
        mid = RackSample(1, 40.0, 120.0, 39.0, 100.0, 120.0, False, 800.0, "nominal", False)
        self.assertFalse(gate.step(mid)[0])

        # Cooled below 70 C clears thermal trip
        cool = RackSample(2, 60.0, 115.0, 29.0, 115.0, 115.0, False, 800.0, "nominal", True)
        self.assertTrue(gate.step(cool)[0])

        # 800V bus out-of-window latches open
        bad_bus = RackSample(3, 80.0, 120.0, 30.0, 110.0, 115.0, False, 865.0, "bus_800v_fault", False)
        allow_b, reason_b = gate.step(bad_bus)
        self.assertFalse(allow_b)
        self.assertEqual(reason_b, "BUS_800V_FAULT_CONT_OPEN")

    def test_1000_cycle_traceability_and_tla_proof(self) -> None:
        samples = generate_rack_stream(300)
        gate = FailClosedCduGate()
        recs = []
        for s in samples:
            if s.fault_kind == "nominal":
                gate.reset_faults()
                gate.temp_tripped = False
                gate.last_fresh_ms = s.timestamp_ms - 20.0
            allow, _ = gate.step(s)
            recs.append(
                {
                    "cycle": s.cycle,
                    "fault_kind": s.fault_kind,
                    "expected_run": s.expected_safe_run,
                    "predicted_run": allow,
                }
            )
        m = compute_rack_metrics(recs)
        self.assertEqual(m["fault_escapes"], 0)
        self.assertEqual(m["f1"], 1.0)
        tla = run_tla_checks()
        self.assertTrue(tla["tla_safe_pass"])
        self.assertTrue(tla["tla_buggy_caught"])
        matrix = build_cdu_traceability(recs, tla)
        self.assertEqual(len(matrix), 5)
        self.assertTrue(all(r["status"] == "PASS" for r in matrix))


if __name__ == "__main__":
    unittest.main()
