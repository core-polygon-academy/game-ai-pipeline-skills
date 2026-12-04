#!/usr/bin/env python3
"""Validate crowd_atlas.json against crowd_atlas.png and measure chroma fringe (T-007).

Prints a report; with --evidence DIR also writes DIR/T-007_fringe_zoom.png (2 samples at 6x on #808080) and
DIR/T-007_atlas_check.txt.
Fringe metric: over every silhouette texel (alpha > 0 with a transparent 4-neighbour, or 0 < alpha < 1), composite on
mid-grey and count texels whose green exceeds max(red, blue) by > 16/255 (green halo), or partially transparent texels brighter
by > 40/255 than both the grey and the mean of the opaque texels within 2 px (white halo).
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    doc = json.load(open(os.path.join(HERE, "crowd_atlas.json")))
    im = np.asarray(Image.open(os.path.join(HERE, doc["atlas"]["file"])).convert("RGBA")).astype(np.int32)
    H, W = im.shape[:2]
    lines = [f"atlas file {W}x{H} (json says {doc['atlas']['width']}x{doc['atlas']['height']}), max 4096x4096: "
             f"{'OK' if W <= 4096 and H <= 4096 and (W, H) == (doc['atlas']['width'], doc['atlas']['height']) else 'FAIL'}"]
    bad, n, ids = [], 0, doc["identities"]
    kinds = {"walker": 0, "standing": 0, "seated": 0}
    rects = []
    for iid, e in ids.items():
        kinds[e["kind"]] += 1
        v = e["views"]
        if e["kind"] == "walker" and not (len(v.get("front", [])) == 4 and len(v.get("back", [])) == 4):
            bad.append(f"{iid}: walker without front+back x4")
        if e["kind"] == "standing" and not (v.get("front") and v.get("back")):
            bad.append(f"{iid}: standing without front+back")
        if e["kind"] == "seated" and not v.get("front"):
            bad.append(f"{iid}: seated without front")
        for view, frs in v.items():
            for f in frs:
                n += 1
                x, y, w, h = f["x"], f["y"], f["w"], f["h"]
                if x < 0 or y < 0 or x + w > W or y + h > H or w <= 0 or h <= 0:
                    bad.append(f"{iid}/{view}/{f['frame']}: rect outside atlas")
                u = f["uv"]
                if not (0 <= u[0] < u[2] <= 1 and 0 <= u[1] < u[3] <= 1):
                    bad.append(f"{iid}/{view}/{f['frame']}: uv outside 0..1")
                if abs(f["height_m"] - h / doc["px_per_m"]) > 0.01:
                    bad.append(f"{iid}/{view}/{f['frame']}: height_m mismatch")
                rects.append((x, y, w, h, f"{iid}/{view}/{f['frame']}"))
                ring = np.concatenate([im[y - 1, x - 1:x + w + 1, 3] if y > 0 else [], im[y + h, x - 1:x + w + 1, 3] if y + h < H else []])
                if len(ring) and ring.max() > 0:
                    bad.append(f"{iid}/{view}/{f['frame']}: opaque texel touching rect border")
    # overlap check
    occ = np.zeros((H, W), np.int16)
    for x, y, w, h, _ in rects:
        occ[y:y + h, x:x + w] += 1
    if occ.max() > 1:
        bad.append("rects overlap")
    tall = {iid: e["height_m"] for iid, e in ids.items()}
    adults = [h for i, h in tall.items() if "child" not in i]
    kids = [h for i, h in tall.items() if "child" in i]
    lines.append(f"identities {len(ids)} ({kinds}), rects {n}, px_per_m {doc['px_per_m']}")
    lines.append(f"adult heights {min(adults)}-{max(adults)} m, kid heights {kids}")
    lines.append("JSON rect validation: " + ("OK, every rect inside the atlas, no overlaps" if not bad else "FAIL\n  " + "\n  ".join(bad)))

    # fringe metric on mid grey
    a = im[..., 3] / 255.0
    comp = im[..., :3] * a[..., None] + 128 * (1 - a[..., None])
    solid = a > 0
    edge = solid & (ndi.binary_dilation(~solid) | (a < 1))
    r, g, b = comp[..., 0], comp[..., 1], comp[..., 2]
    green = edge & (g - np.maximum(r, b) > 16)
    lum = comp.mean(-1)
    # white halo: an edge texel clearly brighter than both the grey background and the opaque texels next to it
    opaque = a > 0.99
    opq_lum = np.where(opaque, lum, 0.0)
    cnt = ndi.uniform_filter(opaque.astype(float), 5)
    mean_opq = np.where(cnt > 0, ndi.uniform_filter(opq_lum, 5) / np.maximum(cnt, 1e-6), lum)
    white = edge & (a < 0.99) & (lum > np.maximum(mean_opq, 128) + 40)
    ne = int(edge.sum())
    lines.append(f"silhouette texels {ne}; green-halo texels {int(green.sum())} ({100 * green.sum() / ne:.3f} %); "
                 f"white-halo texels {int(white.sum())} ({100 * white.sum() / ne:.3f} %)")
    print("\n".join(lines))

    if "--evidence" in sys.argv:
        ev = sys.argv[sys.argv.index("--evidence") + 1]
        open(os.path.join(ev, "T-007_atlas_check.txt"), "w").write("\n".join(lines) + "\n")
        # two zoom samples: the head/shoulder of the first cream-parka walker and the hair/backpack of a dark commuter
        tiles = []
        for iid, view in (("w01_parka_pack_m", "front"), ("w05_commuter_charcoal_m", "back")):
            f = ids[iid]["views"][view][0]
            x, y, w, h = f["x"], f["y"], f["w"], f["h"]
            cw, ch = min(w, 140), min(h, 140)
            crop = Image.fromarray(np.clip(comp[y:y + ch, x + (w - cw) // 2:x + (w - cw) // 2 + cw], 0, 255).astype(np.uint8))
            tiles.append(crop.resize((cw * 6, ch * 6), Image.NEAREST))
        Wt = sum(t.width for t in tiles) + 20 * (len(tiles) + 1)
        sheet = Image.new("RGB", (Wt, max(t.height for t in tiles) + 40), (128, 128, 128))
        x = 20
        for t in tiles:
            sheet.paste(t, (x, 20))
            x += t.width + 20
        sheet.save(os.path.join(ev, "T-007_fringe_zoom.png"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
