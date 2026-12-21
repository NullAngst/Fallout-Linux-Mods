#!/usr/bin/env python3
"""Draws FLM-Manager's icon, manager/flm-manager.png: a radiation trefoil on a
dark rounded square in Pip-Boy green. Run from the repository root:

    python3 art/make_icon.py

Needs Pillow (pip install pillow).
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 256
SCALE = 4  # drawn large and scaled down for smooth edges
BG = (14, 18, 14, 255)
RING = (43, 58, 43, 255)
GREEN = (63, 207, 95, 255)


def main() -> None:
    s = SIZE * SCALE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 8 * SCALE
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=46 * SCALE, fill=BG, outline=RING, width=6 * SCALE)
    c = s / 2
    outer, inner, hub = 92 * SCALE, 30 * SCALE, 20 * SCALE
    for k in range(3):
        start = -90 + k * 120 - 30
        d.pieslice((c - outer, c - outer, c + outer, c + outer), start, start + 60, fill=GREEN)
    d.ellipse((c - inner, c - inner, c + inner, c + inner), fill=BG)
    d.ellipse((c - hub, c - hub, c + hub, c + hub), fill=GREEN)
    out = Path(__file__).resolve().parents[1] / "manager/flm-manager.png"
    img.resize((SIZE, SIZE), Image.LANCZOS).save(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
