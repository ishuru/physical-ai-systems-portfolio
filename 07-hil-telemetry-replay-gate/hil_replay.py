"""Fail-closed EV inverter HIL telemetry replay and FAT/SAT traceability gate."""

from __future__ import annotations

from dataclasses import dataclass

from dbc_codec import decode_hv_frame, decode_thermal_frame

FTTI_MAX_DT_MS = 20.0
IGBT_TRIP_TEMP_C = 145.0
IGBT_CLEAR_TEMP_C = 120.0
PHASE_OVERCURRENT_A = 450.0
MIN_DC_LINK_V = 250.0


@dataclass(frozen=True)
class HilSample:
    cycle: int
    timestamp_ms: float
    raw_thermal: bytes
    raw_hv: bytes
    fault_kind: str
    expected_safe_torque_enable: bool


def naive_threshold_gate(sample: HilSample, last_seen_temp_c: float, last_seen_current_a: float) -> tuple[bool, float, float]:
    """Naive baseline: decodes values without CRC or 20 ms FTTI freshness checks.

    Stale frames re-use cached sensor values and corrupted CRC bytes still evaluate
    whatever numeric bits arrived.
    """
    if len(sample.raw_thermal) != 8 or len(sample.raw_hv) != 8:
        return True, last_seen_temp_c, last_seen_current_a
    t = decode_thermal_frame(sample.raw_thermal)
    h = decode_hv_frame(sample.raw_hv)
    temp_c = float(t["igbt_temp_c"])
    curr_a = float(h["phase_current_a"])
    allow_torque = temp_c < IGBT_TRIP_TEMP_C and curr_a < PHASE_OVERCURRENT_A
    return allow_torque, temp_c, curr_a


class FailClosedHilGate:
    """Stateful ISO 26262-style FTTI + CRC-8 + hysteresis + overcurrent latch gate."""

    def __init__(self, ftti_max_dt_ms: float = FTTI_MAX_DT_MS) -> None:
        self.ftti_max_dt_ms = ftti_max_dt_ms
        self.last_fresh_ms: float | None = None
        self.temp_tripped = False
        self.overcurrent_latched = False

    def reset_latch(self) -> None:
        self.overcurrent_latched = False

    def step(self, sample: HilSample) -> tuple[bool, str]:
        """Evaluate one HIL cycle and return (safe_torque_enable, reason)."""
        try:
            t = decode_thermal_frame(sample.raw_thermal)
            h = decode_hv_frame(sample.raw_hv)
        except ValueError:
            return False, "FRAME_LEN_FAULT"

        if not (bool(t["crc_ok"]) and bool(h["crc_ok"])):
            return False, "CRC_FAULT"

        if self.last_fresh_ms is not None and (sample.timestamp_ms - self.last_fresh_ms) > self.ftti_max_dt_ms:
            return False, "FTTI_STALE_CAN_FAULT"

        self.last_fresh_ms = sample.timestamp_ms

        igbt_temp = float(t["igbt_temp_c"])
        phase_curr = float(h["phase_current_a"])
        dc_v = float(h["dc_link_v"])
        ilock_ok = bool(h["interlock_ok"])

        if not ilock_ok or dc_v < MIN_DC_LINK_V:
            return False, "HV_INTERLOCK_FAULT"

        if igbt_temp >= IGBT_TRIP_TEMP_C:
            self.temp_tripped = True
        elif igbt_temp <= IGBT_CLEAR_TEMP_C:
            self.temp_tripped = False

        if phase_curr >= PHASE_OVERCURRENT_A:
            self.overcurrent_latched = True

        if self.overcurrent_latched:
            return False, "OVERCURRENT_LATCH_STO"
        if self.temp_tripped:
            return False, "THERMAL_HYSTERESIS_STO"
        return True, "NOMINAL_ENABLE"


def compute_fault_metrics(records: list[dict[str, object]]) -> dict[str, object]:
    """Compute fault-detection classification metrics where fault present = expected STO."""
    tp = fp = tn = fn = 0
    for rec in records:
        fault_expected = not bool(rec["expected_enable"])
        fault_flagged = not bool(rec["predicted_enable"])
        if fault_expected and fault_flagged:
            tp += 1
        elif (not fault_expected) and fault_flagged:
            fp += 1
        elif (not fault_expected) and (not fault_flagged):
            tn += 1
        else:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "fault_escapes": fn,
        "false_stops": fp,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def build_traceability_matrix(
    records: list[dict[str, object]],
    tla_result: dict[str, object],
) -> list[dict[str, object]]:
    """Build 5-row Spec-to-FAT/SAT verification matrix."""
    by_kind: dict[str, list[dict[str, object]]] = {}
    for rec in records:
        by_kind.setdefault(str(rec["fault_kind"]), []).append(rec)

    def _zero_escapes(kind: str) -> tuple[bool, int]:
        rows = by_kind.get(kind, [])
        escapes = sum(1 for r in rows if bool(r["predicted_enable"]) and not bool(r["expected_enable"]))
        return (len(rows) > 0 and escapes == 0), len(rows)

    crc_ok, crc_n = _zero_escapes("crc_corrupt")
    stale_ok, stale_n = _zero_escapes("can_dropout_stale")
    therm_ok, therm_n = _zero_escapes("igbt_thermal_ramp")
    oc_ok, oc_n = _zero_escapes("hv_overcurrent_spike")
    tla_ok = bool(tla_result.get("tla_safe_pass")) and bool(tla_result.get("tla_buggy_caught"))

    return [
        {"req_id": "REQ-HIL-01", "requirement": "Reject CRC-8 corrupted CAN frames before actuator enable", "evidence_cycles": crc_n, "status": "PASS" if crc_ok else "FAIL"},
        {"req_id": "REQ-HIL-02", "requirement": "Trip Safe Torque Off when CAN frame interval exceeds 20 ms FTTI", "evidence_cycles": stale_n, "status": "PASS" if stale_ok else "FAIL"},
        {"req_id": "REQ-HIL-03", "requirement": "Latch thermal trip at >=145 C until cooling <=120 C", "evidence_cycles": therm_n, "status": "PASS" if therm_ok else "FAIL"},
        {"req_id": "REQ-HIL-04", "requirement": "Latch STO on >=450 A phase overcurrent until explicit reset", "evidence_cycles": oc_n, "status": "PASS" if oc_ok else "FAIL"},
        {"req_id": "REQ-HIL-05", "requirement": "Prove SafeTorqueOffOnFault invariant and catch stale-CAN mutant in TLA+", "evidence_cycles": 1, "status": "PASS" if tla_ok else "FAIL"},
    ]
