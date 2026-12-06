#!/usr/bin/env python3
"""Share of the frame each accent hue covers, shot vs approved concept, per view.

  python3 accent_share.py <views.json> <images_dir> <shot_dir> [<shot_dir> ...] [--hue teal=150-200 --hue amber=25-45]

Counts pixels inside the hue range (degrees) with saturation > 0.35 and value > 0.45, i.e. lit, coloured light
or paint, for every view in views.json that has a `concept` and a <shot_dir>/<id>.png. Prints the percentage
of the frame and the ratio to the concept. A ratio far above 1 flags an accent the demo overdoes (z06's LED
strips: 2.2-3.7x before the fix, 1.1-1.4x after); a ratio far below 1 flags one that does not read.
A flag, not a budget: look at the shots before acting on it, because sky, glass or a graded wall can fall in
the same hue range.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def share(path, lo, hi):
    a = np.asarray(Image.open(path).convert("HSV").resize((640, 360)), dtype=np.float32)
    h, s, v = a[..., 0] * 360 / 255, a[..., 1] / 255, a[..., 2] / 255
    hue = (h >= lo) & (h <= hi) if lo <= hi else (h >= lo) | (h <= hi)
    return 100 * (hue & (s > 0.35) & (v > 0.45)).mean()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("views")
    ap.add_argument("images")
    ap.add_argument("shots", nargs="+")
    ap.add_argument("--hue", action="append", default=[], help="name=lo-hi in degrees, e.g. teal=150-200")
    a = ap.parse_args()
    hues = [(n, *map(float, r.split("-"))) for n, r in (h.split("=") for h in a.hue or ["teal=150-200"])]
    views = json.loads(Path(a.views).read_text(encoding="utf-8"))
    views = views.get("views", views)
    for v in views:
        if not v.get("concept"):
            continue
        concept = Path(a.images) / v["concept"]
        for name, lo, hi in hues:
            c = share(concept, lo, hi)
            cells = []
            for d in a.shots:
                p = Path(d) / f"{v['id']}.png"
                if p.exists():
                    s = share(p, lo, hi)
                    cells.append(f"{Path(d).name} {s:5.2f}% ({s / max(c, 1e-3):.1f}x)")
            print(f"{v['id']:<12} {name:<6} concept {c:5.2f}%   " + "   ".join(cells))


if __name__ == "__main__":
    main()
