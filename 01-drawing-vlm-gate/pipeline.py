"""Five-stage verification-gated VLM engineering drawing pipeline."""

from typing import Protocol, Dict, Any, List
from PIL import Image

from vlm_image import letterbox_crop
from verify_read import BomRow, DimSpec, verify_and_reconcile


class RegionReader(Protocol):
    def ground_regions(self, image: Image.Image) -> Dict[str, List[int]]: ...
    def read_region(self, region_name: str, cropped_img: Image.Image) -> Dict[str, Any]: ...


class DeterministicFixtureReader:
    """Offline clean-room reader backed by ground-truth plate metadata + optional perturbations."""

    def __init__(self, plate_truth: dict, override: dict | None = None):
        self.truth = plate_truth
        self.override = override or {}

    def ground_regions(self, image: Image.Image) -> Dict[str, List[int]]:
        return self.truth["regions"]

    def read_region(self, region_name: str, cropped_img: Image.Image) -> Dict[str, Any]:
        # Verify cropped_img meets 1800px canvas expectation before returning read payload
        assert cropped_img.size == (1800, 1800)
        if region_name == "title_block":
            tb = dict(self.truth["title_block"])
            tb.update(self.override.get("title_block", {}))
            return {"title_block": tb, "confidence": self.override.get("title_conf", 0.96)}
        if region_name == "bom_table":
            rows = self.override.get("bom_rows", self.truth["bom_rows"])
            return {"bom_rows": rows}
        if region_name == "balloon_view":
            balloons = self.override.get("balloons", self.truth["balloons"])
            return {"balloons": balloons}
        if region_name == "general_notes":
            tols = self.override.get("tolerances", self.truth["tolerances"])
            return {"tolerances": tols}
        return {}


def run_pipeline(image_path: str, reader: RegionReader, min_conf: float = 0.88) -> Dict[str, Any]:
    """Execute: 1.ground -> 2.adaptive letterbox crop -> 3.region read -> 4.verify -> 5.reconcile."""
    img = Image.open(image_path).convert("RGB")
    regions = reader.ground_regions(img)

    extracted: Dict[str, Any] = {}
    crop_metrics: Dict[str, dict] = {}
    for name, box in regions.items():
        cropped, meta = letterbox_crop(img, box, target_major_px=1800)
        crop_metrics[name] = meta
        extracted[name] = reader.read_region(name, cropped)

    tb_data = extracted["title_block"]["title_block"]
    title_conf = float(extracted["title_block"].get("confidence", 0.95))
    bom_objs = [
        BomRow(
            balloon_id=int(r["balloon_id"]),
            part_number=str(r["part_number"]),
            qty=int(r["qty"]),
            confidence=float(r.get("confidence", 0.95)),
        )
        for r in extracted["bom_table"]["bom_rows"]
    ]
    balloons = [int(b) for b in extracted["balloon_view"]["balloons"]]
    dim_objs = [
        DimSpec(
            label=str(d["label"]),
            tolerance=str(d["tolerance"]),
            confidence=float(d.get("confidence", 0.95)),
        )
        for d in extracted["general_notes"]["tolerances"]
    ]

    gate = verify_and_reconcile(
        title_part_number=tb_data["part_number"],
        revision=tb_data["revision"],
        title_conf=title_conf,
        bom_rows=bom_objs,
        detected_balloons=balloons,
        dims=dim_objs,
        min_conf=min_conf,
    )
    return {
        "gate": gate,
        "crop_metrics": crop_metrics,
        "title_block": tb_data,
    }
