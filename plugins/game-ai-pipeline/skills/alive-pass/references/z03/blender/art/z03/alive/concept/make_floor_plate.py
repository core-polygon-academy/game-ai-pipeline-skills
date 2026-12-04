"""Rebuild floor_plate.png as a truly seamless 2x2-plate tile from the raw codex output floor_plate_src.png.

The raw image has one joint cross in the middle but only a thin rim at its edges, so it would show a seam when tiled.
Here the four plate interiors are cut from the raw image and re-laid as [plate | joint | plate | joint] on both axes,
using the raw image's own joint strips, so every plate edge meets a full-width joint, also across the wrap.
Result: 1024x1024, 2 x 2 plates of 1.2 m each, i.e. the texture repeats every 2.4 m.
Run: python3 make_floor_plate.py
"""
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
src = np.asarray(Image.open(HERE / "floor_plate_src.png").convert("RGB"))
# measured on the raw 1254 px image: vertical joint cols 614..639, horizontal joint rows 615..640, edge rim ~14 px
IX = [(14, 614), (640, 1240)]
IY = [(14, 614), (641, 1241)]
JX, JY = (614, 640), (615, 641)

def block(ys, xs):
    return src[ys[0]:ys[1], xs[0]:xs[1]]

rows = []
for iy in IY:
    rows.append(np.concatenate([block(iy, IX[0]), block(iy, JX), block(iy, IX[1]), block(iy, JX)], 1))
    rows.append(np.concatenate([block(JY, IX[0]), block(JY, JX), block(JY, IX[1]), block(JY, JX)], 1))
tile = np.concatenate(rows, 0)                      # 1252 x 1252, seamless by construction
n = tile.shape[0]
# resize with wrap-around (tile 3x3, resize, crop the centre) so the edge pixels stay seamless
big = Image.fromarray(np.tile(tile, (3, 3, 1))).resize((3072, 3072), Image.LANCZOS)
big.crop((1024, 1024, 2048, 2048)).save(HERE / "floor_plate.png")
print("floor_plate.png 1024x1024 from", n, "px tile")
