"""Unit and property tests for 01-drawing-vlm-gate."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image
from generate_synthetic_plates import BASE_DIR, generate_all
from vlm_image import letterbox_crop
from verify_read import BomRow, DimSpec, verify_and_reconcile
from pipeline import DeterministicFixtureReader, run_pipeline


class TestDrawingVlmGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt = generate_all()

    def test_letterbox_preserves_aspect_ratio_without_stretch(self):
        plate = self.gt["plate_01_bearing_housing"]
        img = Image.open(os.path.join(BASE_DIR, "fixtures", plate["filename"]))
        for name, box in plate["regions"].items():
            canvas, meta = letterbox_crop(img, box, target_major_px=1800)
            self.assertEqual(canvas.size, (1800, 1800))
            self.assertLess(abs(meta["aspect_before"] - meta["aspect_after"]), 0.01, name)

    def test_clean_plates_auto_pass(self):
        for plate in self.gt.values():
            img_path = os.path.join(BASE_DIR, "fixtures", plate["filename"])
            res = run_pipeline(img_path, DeterministicFixtureReader(plate))
            self.assertEqual(res["gate"]["status"], "AUTO_PASS")
            self.assertEqual(res["gate"]["bom_count"], res["gate"]["balloon_count"])

    def test_catches_bom_balloon_mismatch_and_corrupt_tolerance(self):
        plate = self.gt["plate_02_mounting_bracket"]
        img_path = os.path.join(BASE_DIR, "fixtures", plate["filename"])

        # Missing balloon must fail closed
        res_mismatch = run_pipeline(
            img_path, DeterministicFixtureReader(plate, override={"balloons": [1, 2, 3, 4]})
        )
        self.assertEqual(res_mismatch["gate"]["status"], "HUMAN_VERIFY_QUEUE")
        self.assertTrue(any("structural_count_mismatch" in r for r in res_mismatch["gate"]["reasons"]))

        # Low confidence or malformed tolerance must fail closed
        gate_bad = verify_and_reconcile(
            title_part_number="BK-88210-C",
            revision="C",
            title_conf=0.95,
            bom_rows=[BomRow(1, "BK-88210-C", 1, 0.95)],
            detected_balloons=[1],
            dims=[DimSpec("pin", "0.03", 0.80)],
        )
        self.assertEqual(gate_bad["status"], "HUMAN_VERIFY_QUEUE")
        self.assertGreaterEqual(len(gate_bad["reasons"]), 2)


if __name__ == "__main__":
    unittest.main()
