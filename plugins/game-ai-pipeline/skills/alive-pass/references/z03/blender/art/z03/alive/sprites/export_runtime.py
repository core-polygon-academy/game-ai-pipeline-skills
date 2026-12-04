#!/usr/bin/env python3
"""Zone 03 crowd (T-008): export the runtime copy of the crowd atlas for the walkable demo.

  python3 blender/art/z03/alive/sprites/export_runtime.py [--size 2048] [--quality 90]

Reads crowd_atlas.png + crowd_atlas.json (T-007, 4096^2 RGBA, gitignored) and writes
walkable-demo/public/crowd/crowd_atlas.webp (downscaled, WebP with lossless alpha) and
walkable-demo/public/crowd/crowd_atlas.json (UVs are normalised, so they carry over unchanged;
only the fields src/crowd.js reads are kept). Both outputs are committed; rerun after build_atlas.py.
"""
import argparse
import json
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
C = HERE.parents[4]  # central-city
OUT = C / "walkable-demo" / "public" / "crowd"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--quality", type=int, default=90)
    a = ap.parse_args()
    src = json.loads((HERE / "crowd_atlas.json").read_text())
    im = Image.open(HERE / src["atlas"]["file"]).convert("RGBA")
    if im.width != a.size:
        im = im.resize((a.size, a.size), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    webp = OUT / "crowd_atlas.webp"
    im.save(webp, "WEBP", quality=a.quality, alpha_quality=100, method=6, exact=True)
    ids = {}
    for iid, d in src["identities"].items():
        ids[iid] = {
            "kind": d["kind"], "height_m": d["height_m"], "bottom_m": d.get("bottom_m", 0.0), "crop": d.get("crop", "full"),
            "views": {v: [{"frame": f["frame"], "uv": f["uv"], "height_m": f["height_m"], "width_m": f["width_m"], "pivot": f["pivot"]}
                          for f in frames] for v, frames in d["views"].items()},
        }
    out = {
        "_doc": "Runtime copy of blender/art/z03/alive/sprites/crowd_atlas.json (T-007) for src/crowd.js; written by export_runtime.py. "
                "uv = [u0, v0, u1, v1] normalised, top-left origin (load the texture with flipY false). pivot = [x, y] in the rect, "
                "top-left origin (x under the head, y = 1 bottom edge). bottom_m: the quad's bottom edge above the floor.",
        "image": webp.name, "size": a.size, "px_per_m": src["px_per_m"] * a.size / src["atlas"]["width"],
        "identities": ids,
    }
    (OUT / "crowd_atlas.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{webp}: {webp.stat().st_size / 1e6:.2f} MB ({a.size}^2, q{a.quality}); json {(OUT / 'crowd_atlas.json').stat().st_size / 1e3:.1f} kB")


if __name__ == "__main__":
    main()
