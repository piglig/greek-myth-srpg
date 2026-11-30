"""Bake the small bronze bird (art/originals/bronze_bird.png, 28-art-backlog 0.7.2) for the flock.

The source is 5 x 2 square cells: the top row flies toward the right in front three-quarter
view, the bottom row flies toward the left. Columns: wings up, level, down; the dive; standing.
The game draws four of these per unit (prototype/view/bronze_flock.gd), each about 28 screen
pixels wide, so the sheet is baked at that size: one texel per screen pixel at the default zoom.

    python art/tools/bake_bronze_flock.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "art/originals/bronze_bird.png"
TARGET = ROOT / "prototype/art/pixel/stymphalian_bird/flock.png"
CELL = 48
INK = (24, 22, 52)


def palette(source, count=10):
    """The drawing's own flat colours: gold, saffron, vermilion, lapis, ink, a little green."""
    rgba = np.asarray(source)
    solid = rgba[rgba[:, :, 3] > 200][:, :3]
    strip = Image.fromarray(solid[::7].reshape(1, -1, 3))
    colours = np.array(strip.quantize(count, method=Image.Quantize.MEDIANCUT).getpalette()[:count*3])
    return colours.reshape(-1, 3).astype(np.float32)


def bake():
    source = Image.open(SOURCE).convert("RGBA")
    side = source.width // 5
    colours = palette(source)
    sheet = Image.new("RGBA", (CELL*5, CELL*2))
    for row in range(2):
        for col in range(5):
            cell = source.crop((col*side, row*side, (col+1)*side, (row+1)*side))
            small = cell.resize((CELL, CELL), Image.Resampling.LANCZOS)
            rgba = np.array(small)
            solid = rgba[:, :, 3] > 110
            # Shrinking blends gold with the lapis stripes into olive: put every pixel back on
            # the nearest colour the drawing actually uses.
            rgb = rgba[:, :, :3].astype(np.float32)
            nearest = ((rgb[:, :, None, :]-colours[None, None])**2).sum(-1).argmin(-1)
            out = np.zeros((CELL, CELL, 4), np.uint8)
            out[:, :, :3] = colours[nearest].astype(np.uint8)
            out[:, :, 3] = solid*255
            # Close the figure in one dark line so it reads against water and pale stone.
            grown = solid.copy()
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                grown |= np.roll(solid, (dy, dx), axis=(0, 1))
            rim = grown & ~solid
            out[rim] = (*INK, 255)
            sheet.paste(Image.fromarray(out), (col*CELL, row*CELL))
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(TARGET)
    print(TARGET.relative_to(ROOT), sheet.size)


if __name__ == "__main__":
    bake()
