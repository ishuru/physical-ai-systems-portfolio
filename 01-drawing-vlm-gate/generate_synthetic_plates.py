"""Generate 3 crisp synthetic mechanical drawing plates and ground_truth.json."""

import json
import os
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIXTURES_DIR = os.path.join(BASE_DIR, "fixtures")


PLATES = [
    {
        "plate_id": "plate_01_bearing_housing",
        "filename": "plate_01_bearing_housing.png",
        "title_block": {
            "part_number": "ME-40120-A",
            "revision": "B",
            "material": "AL-6061-T6",
            "units": "mm",
        },
        "bom_rows": [
            {"balloon_id": 1, "part_number": "ME-40120-A", "qty": 1, "desc": "HOUSING MAIN"},
            {"balloon_id": 2, "part_number": "BR-20410", "qty": 2, "desc": "BALL BEARING"},
            {"balloon_id": 3, "part_number": "SH-10085-B", "qty": 4, "desc": "SOCKET CAP SCREW"},
            {"balloon_id": 4, "part_number": "GS-30012", "qty": 1, "desc": "END CAP SEAL"},
        ],
        "balloons": [1, 2, 3, 4],
        "tolerances": [
            {"label": "bore_dia", "tolerance": "±0.02 mm"},
            {"label": "flange_flat", "tolerance": "±0.05 mm"},
            {"label": "chamfer_ang", "tolerance": "±0.5 deg"},
        ],
    },
    {
        "plate_id": "plate_02_mounting_bracket",
        "filename": "plate_02_mounting_bracket.png",
        "title_block": {
            "part_number": "BK-88210-C",
            "revision": "C",
            "material": "STEEL-4140",
            "units": "mm",
        },
        "bom_rows": [
            {"balloon_id": 1, "part_number": "BK-88210-C", "qty": 1, "desc": "BRACKET WELDMENT"},
            {"balloon_id": 2, "part_number": "PN-51002", "qty": 2, "desc": "DOWEL PIN 8MM"},
            {"balloon_id": 3, "part_number": "WT-90411-A", "qty": 6, "desc": "LOCK WASHER M8"},
            {"balloon_id": 4, "part_number": "NT-33020", "qty": 6, "desc": "HEX NUT M8"},
            {"balloon_id": 5, "part_number": "SP-77104", "qty": 2, "desc": "ISOLATOR BUSHING"},
        ],
        "balloons": [1, 2, 3, 4, 5],
        "tolerances": [
            {"label": "pin_true_pos", "tolerance": "±0.03 mm"},
            {"label": "slot_width", "tolerance": "±0.10 mm"},
            {"label": "bend_angle", "tolerance": "±1.0 deg"},
        ],
    },
    {
        "plate_id": "plate_03_coldplate_manifold",
        "filename": "plate_03_coldplate_manifold.png",
        "title_block": {
            "part_number": "TH-60550-R1",
            "revision": "A",
            "material": "AL-3003",
            "units": "mm",
        },
        "bom_rows": [
            {"balloon_id": 1, "part_number": "TH-60550-R1", "qty": 1, "desc": "COLDPLATE BASE"},
            {"balloon_id": 2, "part_number": "FT-11902", "qty": 2, "desc": "COOLANT BARB"},
            {"balloon_id": 3, "part_number": "OR-44210-V", "qty": 2, "desc": "VITON O-RING"},
            {"balloon_id": 4, "part_number": "CV-60551", "qty": 1, "desc": "BRAZED TOP COVER"},
        ],
        "balloons": [1, 2, 3, 4],
        "tolerances": [
            {"label": "flatness_tim", "tolerance": "±0.04 mm"},
            {"label": "port_pitch", "tolerance": "±0.08 mm"},
            {"label": "thread_axis", "tolerance": "±0.25 deg"},
        ],
    },
]


def draw_plate(plate: dict, out_path: str) -> dict:
    """Render a 2400x1600 synthetic engineering drawing plate and return box_2d regions."""
    w, h = 2400, 1600
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    # Outer border
    draw.rectangle([30, 30, w - 30, h - 30], outline="black", width=4)

    # Schematic geometry in main viewport (top-left)
    vx1, vy1, vx2, vy2 = 80, 90, 1450, 1080
    draw.rectangle([vx1, vy1, vx2, vy2], outline="#334155", width=2)
    draw.rectangle([260, 280, 980, 760], outline="black", width=3)
    draw.ellipse([480, 390, 760, 670], outline="black", width=3)
    draw.line([620, 340, 620, 720], fill="#64748b", width=1)
    draw.line([430, 530, 810, 530], fill="#64748b", width=1)

    # Numbered balloons
    for i, bid in enumerate(plate["balloons"]):
        bx = 320 + i * 190
        by = 190 if i % 2 == 0 else 860
        draw.ellipse([bx - 28, by - 28, bx + 28, by + 28], outline="black", width=3, fill="white")
        draw.text((bx - 6, by - 6), str(bid), fill="black", font=font)
        target_y = 280 if i % 2 == 0 else 760
        draw.line([bx, by + (28 if i % 2 == 0 else -28), bx, target_y], fill="black", width=2)

    # Tolerance notes box (bottom-left)
    nx1, ny1, nx2, ny2 = 80, 1120, 1200, 1520
    draw.rectangle([nx1, ny1, nx2, ny2], outline="black", width=2)
    draw.text((nx1 + 20, ny1 + 18), "GENERAL & GD&T NOTES", fill="black", font=font)
    for idx, t in enumerate(plate["tolerances"]):
        draw.text((nx1 + 20, ny1 + 58 + idx * 36), f"{t['label']}: {t['tolerance']}", fill="black", font=font)

    # BOM Table (top-right)
    bx1, by1, bx2, by2 = 1500, 90, 2340, 760
    draw.rectangle([bx1, by1, bx2, by2], outline="black", width=3)
    draw.text((bx1 + 18, by1 + 16), "BILL OF MATERIALS", fill="black", font=font)
    for idx, row in enumerate(plate["bom_rows"]):
        ry = by1 + 60 + idx * 48
        draw.line([bx1, ry - 10, bx2, ry - 10], fill="#94a3b8", width=1)
        line_txt = f"{row['balloon_id']} | {row['part_number']} | QTY {row['qty']} | {row['desc']}"
        draw.text((bx1 + 18, ry), line_txt, fill="black", font=font)

    # Title Block (bottom-right)
    tx1, ty1, tx2, ty2 = 1500, 1180, 2340, 1520
    draw.rectangle([tx1, ty1, tx2, ty2], outline="black", width=3)
    tb = plate["title_block"]
    draw.text((tx1 + 20, ty1 + 24), f"PART NO: {tb['part_number']}", fill="black", font=font)
    draw.text((tx1 + 20, ty1 + 68), f"REV: {tb['revision']}   MAT: {tb['material']}", fill="black", font=font)
    draw.text((tx1 + 20, ty1 + 112), f"UNITS: {tb['units']}   SCALE 1:1", fill="black", font=font)

    img.save(out_path)

    # Normalized [ymin, xmin, ymax, xmax] boxes in 0..1000 coordinates
    def norm_box(x1, y1, x2, y2):
        return [round(y1 * 1000 / h), round(x1 * 1000 / w), round(y2 * 1000 / h), round(x2 * 1000 / w)]

    return {
        "image_size": [w, h],
        "regions": {
            "balloon_view": norm_box(vx1, vy1, vx2, vy2),
            "general_notes": norm_box(nx1, ny1, nx2, ny2),
            "bom_table": norm_box(bx1, by1, bx2, by2),
            "title_block": norm_box(tx1, ty1, tx2, ty2),
        },
    }


def generate_all() -> dict:
    os.makedirs(FIXTURES_DIR, exist_ok=True)
    gt = {}
    for p in PLATES:
        out_path = os.path.join(FIXTURES_DIR, p["filename"])
        layout = draw_plate(p, out_path)
        gt[p["plate_id"]] = {
            **p,
            **layout,
        }
    gt_path = os.path.join(FIXTURES_DIR, "ground_truth.json")
    with open(gt_path, "w") as f:
        json.dump(gt, f, indent=2)
    return gt


if __name__ == "__main__":
    data = generate_all()
    print(f"Generated {len(data)} synthetic drawing plates in {FIXTURES_DIR}")
