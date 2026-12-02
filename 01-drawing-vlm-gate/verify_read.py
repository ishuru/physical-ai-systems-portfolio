"""Deterministic pattern, syntax, and confidence verification for drawing fields."""

import re
from dataclasses import dataclass
from typing import List, Dict, Any

PART_RE = re.compile(r"^[A-Z]{2,4}-\d{4,6}(?:-[A-Z0-9]{1,3})?$")
TOL_RE = re.compile(r"^(?:±|\+/-)\s*\d+(?:\.\d+)?\s*(?:mm|deg)$")
REV_RE = re.compile(r"^[A-Z0-9]{1,3}$")


@dataclass(frozen=True)
class BomRow:
    balloon_id: int
    part_number: str
    qty: int
    confidence: float


@dataclass(frozen=True)
class DimSpec:
    label: str
    tolerance: str
    confidence: float


def verify_and_reconcile(
    title_part_number: str,
    revision: str,
    title_conf: float,
    bom_rows: List[BomRow],
    detected_balloons: List[int],
    dims: List[DimSpec],
    min_conf: float = 0.88,
) -> Dict[str, Any]:
    """
    Validate syntax, confidence thresholds, and exact BOM-vs-balloon set parity.
    Fail closed to HUMAN_VERIFY_QUEUE on any mismatch or low-confidence field.
    """
    reasons: List[str] = []

    if title_conf < min_conf:
        reasons.append(f"low_conf_title:{title_conf:.2f}")
    if not PART_RE.match(title_part_number):
        reasons.append(f"invalid_title_part:{title_part_number}")
    if not REV_RE.match(revision):
        reasons.append(f"invalid_revision:{revision}")

    bom_ids = sorted(r.balloon_id for r in bom_rows)
    balloon_ids = sorted(detected_balloons)
    if len(bom_rows) != len(detected_balloons) or bom_ids != balloon_ids:
        reasons.append(f"structural_count_mismatch:bom={bom_ids},balloons={balloon_ids}")

    for row in bom_rows:
        if row.confidence < min_conf:
            reasons.append(f"low_conf_bom:{row.balloon_id}:{row.confidence:.2f}")
        if not PART_RE.match(row.part_number):
            reasons.append(f"invalid_bom_part:{row.part_number}")
        if row.qty <= 0:
            reasons.append(f"invalid_qty:{row.balloon_id}:{row.qty}")

    for dim in dims:
        if dim.confidence < min_conf:
            reasons.append(f"low_conf_dim:{dim.label}:{dim.confidence:.2f}")
        if not TOL_RE.match(dim.tolerance):
            reasons.append(f"invalid_tolerance:{dim.label}:{dim.tolerance}")

    status = "AUTO_PASS" if not reasons else "HUMAN_VERIFY_QUEUE"
    return {
        "status": status,
        "bom_count": len(bom_rows),
        "balloon_count": len(detected_balloons),
        "reasons": reasons,
    }
