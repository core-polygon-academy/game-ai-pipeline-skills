#!/usr/bin/env python3
"""Zone 03 alive pass: lay demo shots beside their concept views.

  python3 blender/art/z03/alive/compare.py <outdir> [<outdir2> ...] [--dest DIR] [--views v1,v2]

For every view in alive/views.json that has a `concept` (v1 -> z03-concept-view1_1.png,
v2 -> z03-concept-view2_1.png) and a shot <outdir>/<id>.png, writes <dest>/compare_<id>.jpg:
one row per outdir, each row = demo shot | concept, both at the shot's height, with a label
(look and fps from <outdir>/shoot.json when present). dest defaults to the first outdir.
Several outdirs stack as rows, e.g. `compare.py new/ baseline/bright` for before/after.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
C = HERE.parents[3]  # central-city
IMAGES = C / "images"
GAP = 8


def font(size):
    for f in ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def label(img, text, f):
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
    pad = 10
    d.rectangle((0, 0, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), fill=(0, 0, 0, 170))
    d.text((pad - x0, pad - y0), text, font=f, fill=(255, 255, 255, 255))


def row_label(outdir, vid):
    meta = outdir / "shoot.json"
    txt = f"demo · {outdir.name} · {vid}"
    if meta.exists():
        try:
            j = json.loads(meta.read_text())
            st = next((v for v in j.get("views", []) if v.get("id") == vid), {})
            txt = f"demo · look {j.get('look', '?')} · {vid}"
            if st.get("fps") is not None:
                txt += f" · {st['fps']} fps"
            if st.get("calls") is not None:
                txt += f" · {st['calls']} calls · {st['tris'] / 1e6:.2f} M tris"
        except (ValueError, KeyError, TypeError):
            pass
    return txt


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdirs", nargs="+", type=Path)
    ap.add_argument("--dest", type=Path)
    ap.add_argument("--views", help="comma list of view ids (default: every view with a concept)")
    ap.add_argument("--views-file", type=Path, default=HERE / "views.json")
    ap.add_argument("--quality", type=int, default=88)
    a = ap.parse_args()

    views = json.loads(a.views_file.read_text())
    views = views["views"] if isinstance(views, dict) else views
    want = set(a.views.split(",")) if a.views else None
    views = [v for v in views if v.get("concept") and (want is None or v["id"] in want)]
    dest = a.dest or a.outdirs[0]
    dest.mkdir(parents=True, exist_ok=True)
    written = 0
    for v in views:
        concept_path = IMAGES / v["concept"]
        if not concept_path.exists():
            print(f"{v['id']}: concept {concept_path} missing", file=sys.stderr)
            continue
        rows = []
        for od in a.outdirs:
            shot = od / f"{v['id']}.png"
            if not shot.exists():                      # committed baselines are JPG
                shot = od / f"{v['id']}.jpg"
            if not shot.exists():
                print(f"{v['id']}: no shot in {od}", file=sys.stderr)
                continue
            demo = Image.open(shot).convert("RGB")
            h = demo.height
            con = Image.open(concept_path).convert("RGB")
            con = con.resize((round(con.width * h / con.height), h), Image.LANCZOS)
            f = font(max(16, h // 32))
            label(demo, row_label(od, v["id"]), f)
            label(con, f"concept · {v['concept']}", f)
            row = Image.new("RGB", (demo.width + GAP + con.width, h), (20, 20, 20))
            row.paste(demo, (0, 0))
            row.paste(con, (demo.width + GAP, 0))
            rows.append(row)
        if not rows:
            continue
        W = max(r.width for r in rows)
        H = sum(r.height for r in rows) + GAP * (len(rows) - 1)
        sheet = Image.new("RGB", (W, H), (20, 20, 20))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height + GAP
        out = dest / f"compare_{v['id']}.jpg"
        sheet.save(out, quality=a.quality)
        written += 1
        print(f"wrote {out} ({W}x{H}, {len(rows)} row{'s' if len(rows) > 1 else ''})")
    if not written:
        print("no compare sheets written", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
