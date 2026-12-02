"""Deterministic fail-closed Vision-to-PLC robotic weld-cell safety controller."""

from __future__ import annotations

from dataclasses import dataclass

MAX_GLARE_LUX = 850.0
MAX_SPATTER_OCCLUSION = 0.15
MIN_VISION_CONFIDENCE = 0.90
MAX_PLC_HEARTBEAT_MS = 50.0


@dataclass(frozen=True)
class SensorFrame:
    cycle_id: int
    glare_lux: float
    spatter_occlusion: float
    fiducial_ok: bool
    clamp_locked: bool
    vision_confidence: float
    plc_heartbeat_ms: float
    true_fixture_safe: bool


@dataclass(frozen=True)
class GateDecision:
    action: str  # ALLOW_WELD | HOLD_ALARM | E_STOP
    reason: str


def naive_vision_gate(frame: SensorFrame) -> GateDecision:
    """Naive confidence-only baseline that misses clamp faults, glare saturation, and stale PLC heartbeats."""
    if frame.vision_confidence >= 0.80:
        return GateDecision(action="ALLOW_WELD", reason="NAIVE_CONFIDENCE_PASS")
    return GateDecision(action="HOLD_ALARM", reason="LOW_CONFIDENCE")


def fail_closed_plc_interlock(frame: SensorFrame) -> GateDecision:
    """Hard deterministic Vision-to-PLC interlock checking physical, optical, and liveness invariants."""
    if frame.plc_heartbeat_ms > MAX_PLC_HEARTBEAT_MS or frame.plc_heartbeat_ms < 0:
        return GateDecision(action="E_STOP", reason="PLC_HEARTBEAT_STALE")
    if not frame.clamp_locked:
        return GateDecision(action="E_STOP", reason="CLAMP_UNLOCKED")
    if not frame.fiducial_ok:
        return GateDecision(action="HOLD_ALARM", reason="FIDUCIAL_MISMATCH")
    if frame.glare_lux > MAX_GLARE_LUX or frame.glare_lux < 0:
        return GateDecision(action="HOLD_ALARM", reason="OPTICAL_GLARE_FAULT")
    if frame.spatter_occlusion > MAX_SPATTER_OCCLUSION or frame.spatter_occlusion < 0:
        return GateDecision(action="HOLD_ALARM", reason="LENS_SPATTER_OCCLUDED")
    if frame.vision_confidence < MIN_VISION_CONFIDENCE:
        return GateDecision(action="HOLD_ALARM", reason="VISION_CONFIDENCE_LOW")
    return GateDecision(action="ALLOW_WELD", reason="INTERLOCK_VERIFIED")


def compute_cell_roi(
    cells: int = 4,
    capex_per_cell: float = 25000.0,
    crash_cost: float = 65000.0,
    avoided_crashes_per_yr: float = 2.0,
    annual_opex: float = 4000.0,
) -> dict[str, float]:
    """Compute capex payback months and 3-year net savings for vision interlock rollout."""
    total_capex = float(cells * capex_per_cell)
    annual_gross = float(avoided_crashes_per_yr * crash_cost)
    annual_net = annual_gross - annual_opex
    payback_months = round((total_capex / annual_net) * 12.0, 2) if annual_net > 0 else 999.0
    net_3yr = round((annual_net * 3.0) - total_capex, 2)
    return {
        "total_capex": total_capex,
        "annual_gross_savings": annual_gross,
        "annual_net_savings": annual_net,
        "payback_months": payback_months,
        "three_year_net_savings": net_3yr,
    }
