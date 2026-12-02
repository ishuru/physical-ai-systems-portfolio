"""Aspect-preserving adaptive-DPI cropping and letterboxing for VLM inputs."""

from typing import List, Tuple
from PIL import Image


def letterbox_crop(
    image: Image.Image,
    box_2d: List[int],
    target_major_px: int = 1800,
    pad_ratio: float = 0.02,
) -> Tuple[Image.Image, dict]:
    """
    Crop normalized [ymin, xmin, ymax, xmax] (0..1000) region and upscale/normalize
    its major axis to `target_major_px` on a white square canvas without aspect distortion.
    """
    w, h = image.size
    ymin, xmin, ymax, xmax = box_2d
    if not (0 <= ymin < ymax <= 1000 and 0 <= xmin < xmax <= 1000):
        raise ValueError(f"Invalid box_2d bounds: {box_2d}")

    px1 = max(0, int((xmin / 1000.0 - pad_ratio) * w))
    py1 = max(0, int((ymin / 1000.0 - pad_ratio) * h))
    px2 = min(w, int((xmax / 1000.0 + pad_ratio) * w))
    py2 = min(h, int((ymax / 1000.0 + pad_ratio) * h))

    cropped = image.crop((px1, py1, px2, py2))
    cw, ch = cropped.size
    scale = target_major_px / max(cw, ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.BICUBIC)

    canvas = Image.new("RGB", (target_major_px, target_major_px), "white")
    ox = (target_major_px - nw) // 2
    oy = (target_major_px - nh) // 2
    canvas.paste(resized, (ox, oy))

    meta = {
        "source_crop_size": (cw, ch),
        "resized_size": (nw, nh),
        "aspect_before": round(cw / ch, 4),
        "aspect_after": round(nw / nh, 4),
        "canvas_size": (target_major_px, target_major_px),
    }
    return canvas, meta
