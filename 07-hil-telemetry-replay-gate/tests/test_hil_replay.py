"""Unit and property tests for 07-hil-telemetry-replay-gate (P-073)."""

from __future__ import annotations

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark import generate_hil_stream, run_tla_checks
from dbc_codec import decode_hv_frame, decode_thermal_frame, encode_hv_frame, encode_thermal_frame
from hil_replay import FailClosedHilGate, HilSample, build_traceability_matrix, compute_fault_metrics


class TestHilTelemetryReplayGate(unittest.TestCase):
    def test_dbc_roundtrip_property_across_random_operating_points(self) -> None:
        rng = random.Random(42)
        for idx in range(50):
            temp = round(rng.uniform(-25.0, 185.0), 1)
            coolant = round(rng.uniform(-10.0, 35.0), 1)
            dc_v = round(rng.uniform(0.0, 900.0), 1)
            curr = round(rng.uniform(0.0, 800.0), 1)
            ilock = (idx % 2) == 0

            raw_t = encode_thermal_frame(temp, coolant, idx)
            raw_h = encode_hv_frame(dc_v, curr, ilock, idx)
            dt = decode_thermal_frame(raw_t)
            dh = decode_hv_frame(raw_h)

            self.assertTrue(dt["crc_ok"])
            self.assertTrue(dh["crc_ok"])
            self.assertEqual(dt["igbt_temp_c"], temp)
            self.assertEqual(dh["dc_link_v"], dc_v)
            self.assertEqual(dh["phase_current_a"], curr)
            self.assertEqual(dh["interlock_ok"], ilock)

    def test_single_bit_crc_tamper_trips_safe_torque_off(self) -> None:
        gate = FailClosedHilGate()
        good = HilSample(
            cycle=0,
            timestamp_ms=10.0,
            raw_thermal=encode_thermal_frame(70.0, 4.0, 0),
            raw_hv=encode_hv_frame(400.0, 100.0, True, 0),
            fault_kind="nominal",
            expected_safe_torque_enable=True,
        )
        ok, _ = gate.step(good)
        self.assertTrue(ok)

        tampered = bytearray(good.raw_hv)
        tampered[2] ^= 0x04
        bad = HilSample(
            cycle=1,
            timestamp_ms=20.0,
            raw_thermal=encode_thermal_frame(70.0, 4.0, 1),
            raw_hv=bytes(tampered),
            fault_kind="crc_corrupt",
            expected_safe_torque_enable=False,
        )
        allow, reason = gate.step(bad)
        self.assertFalse(allow)
        self.assertEqual(reason, "CRC_FAULT")

    def test_ftti_stale_can_interval_fails_closed(self) -> None:
        gate = FailClosedHilGate(ftti_max_dt_ms=20.0)
        s0 = HilSample(0, 100.0, encode_thermal_frame(65.0, 4.0, 0), encode_hv_frame(400.0, 90.0, True, 0), "nominal", True)
        self.assertTrue(gate.step(s0)[0])

        s_stale = HilSample(1, 121.0, encode_thermal_frame(65.0, 4.0, 1), encode_hv_frame(400.0, 90.0, True, 1), "can_dropout_stale", False)
        allow, reason = gate.step(s_stale)
        self.assertFalse(allow)
        self.assertEqual(reason, "FTTI_STALE_CAN_FAULT")

    def test_igbt_thermal_hysteresis_and_overcurrent_latch_invariants(self) -> None:
        gate = FailClosedHilGate()
        hot = HilSample(0, 10.0, encode_thermal_frame(146.0, 10.0, 0), encode_hv_frame(400.0, 100.0, True, 0), "igbt_thermal_ramp", False)
        self.assertFalse(gate.step(hot)[0])

        # Cooling to 130 C stays tripped due to 120 C hysteresis floor
        mid = HilSample(1, 20.0, encode_thermal_frame(130.0, 6.0, 1), encode_hv_frame(400.0, 100.0, True, 1), "nominal", False)
        allow_mid, reason_mid = gate.step(mid)
        self.assertFalse(allow_mid)
        self.assertEqual(reason_mid, "THERMAL_HYSTERESIS_STO")

        # Cooling to <= 120 C clears thermal trip
        cool = HilSample(2, 30.0, encode_thermal_frame(119.5, 4.0, 2), encode_hv_frame(400.0, 100.0, True, 2), "nominal", True)
        self.assertTrue(gate.step(cool)[0])

        # Overcurrent latches even after current recovers until explicit reset
        spike = HilSample(3, 40.0, encode_thermal_frame(80.0, 4.0, 3), encode_hv_frame(400.0, 460.0, True, 3), "hv_overcurrent_spike", False)
        self.assertFalse(gate.step(spike)[0])
        after = HilSample(4, 50.0, encode_thermal_frame(80.0, 4.0, 4), encode_hv_frame(400.0, 90.0, True, 4), "nominal", False)
        self.assertFalse(gate.step(after)[0])
        gate.reset_latch()
        rec = HilSample(5, 60.0, encode_thermal_frame(80.0, 4.0, 5), encode_hv_frame(400.0, 90.0, True, 5), "nominal", True)
        self.assertTrue(gate.step(rec)[0])

    def test_traceability_matrix_and_tla_proof(self) -> None:
        samples = generate_hil_stream(250)
        gate = FailClosedHilGate()
        recs = []
        for s in samples:
            if s.fault_kind == "nominal":
                gate.reset_latch()
                gate.temp_tripped = False
                gate.last_fresh_ms = s.timestamp_ms - 10.0
            allow, _ = gate.step(s)
            recs.append(
                {
                    "cycle": s.cycle,
                    "fault_kind": s.fault_kind,
                    "expected_enable": s.expected_safe_torque_enable,
                    "predicted_enable": allow,
                }
            )
        m = compute_fault_metrics(recs)
        self.assertEqual(m["fault_escapes"], 0)
        self.assertEqual(m["f1"], 1.0)
        tla = run_tla_checks()
        self.assertTrue(tla["tla_safe_pass"])
        self.assertTrue(tla["tla_buggy_caught"])
        matrix = build_traceability_matrix(recs, tla)
        self.assertEqual(len(matrix), 5)
        self.assertTrue(all(row["status"] == "PASS" for row in matrix))


if __name__ == "__main__":
    unittest.main()
