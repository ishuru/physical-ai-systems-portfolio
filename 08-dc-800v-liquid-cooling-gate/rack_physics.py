"""Lumped-parameter 130 kW liquid-cooled AI rack + 800V bus safety monitor."""

from __future__ import annotations

from dataclasses import dataclass

COOLANT_DENSITY_KG_PER_L = 1.03
COOLANT_CP_KJ_PER_KG_K = 3.85
COLDPLATE_RTH_K_PER_KW = 0.14

MIN_FLOW_LPM = 85.0
MAX_MANIFOLD_DP_KPA = 180.0
MIN_BUS_800V_V = 740.0
MAX_BUS_800V_V = 840.0
JUNCTION_TRIP_TEMP_C = 85.0
JUNCTION_CLEAR_TEMP_C = 70.0
MAX_TELEMETRY_DT_MS = 50.0


@dataclass(frozen=True)
class RackSample:
    cycle: int
    timestamp_ms: float
    rack_power_kw: float
    inlet_temp_c: float
    flow_lpm: float
    delta_p_kpa: float
    leak_detected: bool
    bus_voltage_v: float
    fault_kind: str
    expected_safe_run: bool


def compute_rack_temps(rack_power_kw: float, inlet_temp_c: float, flow_lpm: float) -> tuple[float, float]:
    """Compute steady-state coolant outlet temperature and cold-plate junction temperature."""
    safe_flow = max(flow_lpm, 1.0)
    m_dot_kg_s = (safe_flow * COOLANT_DENSITY_KG_PER_L) / 60.0
    delta_t_c = rack_power_kw / (m_dot_kg_s * COOLANT_CP_KJ_PER_KG_K)
    outlet_temp_c = inlet_temp_c + delta_t_c
    junction_temp_c = outlet_temp_c + rack_power_kw * COLDPLATE_RTH_K_PER_KW
    return round(outlet_temp_c, 2), round(junction_temp_c, 2)


def naive_rack_monitor(sample: RackSample) -> bool:
    """Naive baseline: checks only inlet supply temp and total power limit.

    Ignores coolant leaks, pump flow loss, manifold pressure clogging, and 800V DC over/under-voltage.
    """
    return sample.inlet_temp_c < 45.0 and sample.rack_power_kw <= 140.0


class FailClosedCduGate:
    """Stateful CDU hydraulic, junction thermal hysteresis, leak latch, and 800V bus contactor gate."""

    def __init__(self, max_dt_ms: float = MAX_TELEMETRY_DT_MS) -> None:
        self.max_dt_ms = max_dt_ms
        self.last_fresh_ms: float | None = None
        self.leak_latched = False
        self.bus_latched = False
        self.temp_tripped = False

    def reset_faults(self) -> None:
        self.leak_latched = False
        self.bus_latched = False

    def step(self, sample: RackSample) -> tuple[bool, str]:
        """Evaluate one CDU telemetry sample and return (power_enabled, status_code)."""
        if self.last_fresh_ms is not None and (sample.timestamp_ms - self.last_fresh_ms) > self.max_dt_ms:
            return False, "CDU_WATCHDOG_STALE"

        self.last_fresh_ms = sample.timestamp_ms

        if sample.leak_detected:
            self.leak_latched = True
        if not (MIN_BUS_800V_V <= sample.bus_voltage_v <= MAX_BUS_800V_V):
            self.bus_latched = True

        _, junction_c = compute_rack_temps(sample.rack_power_kw, sample.inlet_temp_c, sample.flow_lpm)
        if junction_c >= JUNCTION_TRIP_TEMP_C:
            self.temp_tripped = True
        elif junction_c <= JUNCTION_CLEAR_TEMP_C:
            self.temp_tripped = False

        if self.leak_latched:
            return False, "COOLANT_LEAK_CONT_OPEN"
        if self.bus_latched:
            return False, "BUS_800V_FAULT_CONT_OPEN"
        if sample.flow_lpm < MIN_FLOW_LPM:
            return False, "LOW_FLOW_CONT_OPEN"
        if sample.delta_p_kpa > MAX_MANIFOLD_DP_KPA:
            return False, "MANIFOLD_CLOG_DP_CONT_OPEN"
        if self.temp_tripped:
            return False, "JUNCTION_THERMAL_TRIP"
        return True, "POWER_ON_NOMINAL"


def compute_rack_metrics(records: list[dict[str, object]]) -> dict[str, object]:
    """Compute fault-detection precision, recall, F1, fault escapes, and false stops."""
    tp = fp = tn = fn = 0
    for rec in records:
        fault_expected = not bool(rec["expected_run"])
        fault_flagged = not bool(rec["predicted_run"])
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


def build_cdu_traceability(
    records: list[dict[str, object]],
    tla_result: dict[str, object],
) -> list[dict[str, object]]:
    """Build 5-row Spec-to-CDU-SAT traceability matrix."""
    by_kind: dict[str, list[dict[str, object]]] = {}
    for rec in records:
        by_kind.setdefault(str(rec["fault_kind"]), []).append(rec)

    def _zero_escapes(kind: str) -> tuple[bool, int]:
        rows = by_kind.get(kind, [])
        escapes = sum(1 for r in rows if bool(r["predicted_run"]) and not bool(r["expected_run"]))
        return (len(rows) > 0 and escapes == 0), len(rows)

    leak_ok, leak_n = _zero_escapes("coolant_leak")
    flow_ok, flow_n = _zero_escapes("pump_flow_loss")
    clog_ok, clog_n = _zero_escapes("manifold_clog_dp")
    bus_ok, bus_n = _zero_escapes("bus_800v_fault")
    tla_ok = bool(tla_result.get("tla_safe_pass")) and bool(tla_result.get("tla_buggy_caught"))

    return [
        {"req_id": "REQ-CDU-01", "requirement": "Latch 800V contactor open immediately on dielectric/water-glycol leak", "evidence_cycles": leak_n, "status": "PASS" if leak_ok else "FAIL"},
        {"req_id": "REQ-CDU-02", "requirement": "Trip power delivery on CDU flow loss below 85 L/min or junction >= 85 C", "evidence_cycles": flow_n, "status": "PASS" if flow_ok else "FAIL"},
        {"req_id": "REQ-CDU-03", "requirement": "Trip power delivery when manifold pressure drop exceeds 180 kPa clog bound", "evidence_cycles": clog_n, "status": "PASS" if clog_ok else "FAIL"},
        {"req_id": "REQ-CDU-04", "requirement": "Latch 800V DC bus off outside 740-840 V operating window", "evidence_cycles": bus_n, "status": "PASS" if bus_ok else "FAIL"},
        {"req_id": "REQ-CDU-05", "requirement": "Prove SafePowerDelivery invariant and catch leak-bypass mutant in TLA+", "evidence_cycles": 1, "status": "PASS" if tla_ok else "FAIL"},
    ]
