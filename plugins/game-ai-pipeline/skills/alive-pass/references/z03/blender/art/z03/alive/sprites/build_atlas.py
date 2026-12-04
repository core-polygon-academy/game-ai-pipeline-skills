#!/usr/bin/env python3
"""Pack the cut crowd sprites into crowd_atlas.png + crowd_atlas.json and render contact.png (T-007).

- One uniform pixel density (px per metre) for every sprite, the largest that fits the atlas (<= 4096^2).
- Sheet scale: the tallest figure of a sheet = the person's height (walk frames bob a little below it);
  waist crops span height_m - bottom_m; seated sprites span 0.805 * height_m (sitting height 0.52 H + lower leg 0.285 H).
- Resampled in premultiplied space; every rect keeps a PAD px transparent gutter and the RGB of all transparent texels
  is bled from the nearest opaque texel, so straight-alpha, premultiplied and mipmapped sampling show no dark or green halo.
JSON rects are pixels with a top-left origin; uv = [u0, v0, u1, v1] also top-left (for three.js flipY=true use 1 - v).
"""
import json, os, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
CUT = os.path.join(HERE, "cut")
MAX = 4096
PAD = 4            # transparent texels around every rect (8 between neighbours)
SIT, LEG = 0.52, 0.285
cast = json.load(open(os.path.join(HERE, "cast.json")))["identities"]

VIEWS = {"walker": [("front", 4), ("back", 4)], "standing": [("front", 1), ("q34", 1), ("back", 1)], "seated": [("front", 1)]}


def load():
    sprites = []
    for ident in cast:
        i, kind, H = ident["id"], ident["kind"], ident["height_m"]
        groups = {}
        for view, n in VIEWS[kind]:
            for k in range(n):
                fn = os.path.join(CUT, f"{i}__{view}_{k}.png")
                if not os.path.exists(fn):
                    raise SystemExit(f"missing {fn}")
                im = np.asarray(Image.open(fn).convert("RGBA"), np.float32) / 255.0
                sheet = "views" if kind == "standing" else view
                groups.setdefault(sheet, []).append((view, k, im))
        if ident["crop"] == "waist":
            span, bottom = H - ident["bottom_m"], ident["bottom_m"]
        elif kind == "seated":
            span, bottom = (SIT + LEG) * H, max(0.0, ident["seat_m"] - LEG * H)
        else:
            span, bottom = H, 0.0
        for sheet, items in groups.items():
            ref_px = max(im.shape[0] for _, _, im in items)
            for view, k, im in items:
                sprites.append({"id": i, "view": view, "frame": k, "img": im,
                                "h_m": span * im.shape[0] / ref_px, "w_m": span * im.shape[1] / ref_px, "bottom_m": bottom})
    return sprites


def shelf_pack(sizes, side):
    order = sorted(range(len(sizes)), key=lambda j: -sizes[j][1])
    x = y = row_h = 0
    pos = [None] * len(sizes)
    for j in order:
        w, h = sizes[j][0] + 2 * PAD, sizes[j][1] + 2 * PAD
        if x + w > side:
            x, y, row_h = 0, y + row_h, 0
        if y + h > side or w > side:
            return None
        pos[j] = (x + PAD, y + PAD)
        x += w
        row_h = max(row_h, h)
    return pos


def resize_premul(im, w, h):
    a = im[..., 3:4]
    pm = np.concatenate([im[..., :3] * a, a], -1)
    out = np.stack([np.asarray(Image.fromarray(pm[..., c]).resize((w, h), Image.LANCZOS)) for c in range(4)], -1)
    out = np.clip(out, 0, 1)
    a2 = out[..., 3:4]
    rgb = np.where(a2 > 1e-4, out[..., :3] / np.maximum(a2, 1e-4), 0)
    return np.concatenate([np.clip(rgb, 0, 1), a2], -1)


def pivot_x(alpha):
    top = alpha[: max(1, int(alpha.shape[0] * 0.10))]
    cols = top.sum(0)
    return float((cols * np.arange(len(cols))).sum() / max(cols.sum(), 1e-6) + 0.5) / alpha.shape[1]


def main():
    sprites = load()
    lo, hi = 50.0, 600.0
    best = None
    for _ in range(30):
        d = (lo + hi) / 2
        sizes = [(max(1, round(s["w_m"] * d)), max(1, round(s["h_m"] * d))) for s in sprites]
        pos = shelf_pack(sizes, MAX)
        if pos:
            lo, best = d, (d, sizes, pos)
        else:
            hi = d
    d, sizes, pos = best
    d = float(int(d))  # whole px per metre, repack for clean numbers
    sizes = [(max(1, round(s["w_m"] * d)), max(1, round(s["h_m"] * d))) for s in sprites]
    pos = shelf_pack(sizes, MAX)
    used_h = max(p[1] + s[1] + PAD for p, s in zip(pos, sizes))
    used_w = max(p[0] + s[0] + PAD for p, s in zip(pos, sizes))
    W = MAX if used_w > MAX // 2 else MAX // 2
    Hh = 1 << int(np.ceil(np.log2(used_h)))
    atlas = np.zeros((Hh, W, 4), np.float32)
    meta = {}
    for s, (w, h), (x, y) in zip(sprites, sizes, pos):
        r = resize_premul(s["img"], w, h)
        atlas[y:y + h, x:x + w] = r
        e = meta.setdefault(s["id"], {})
        e.setdefault(s["view"], []).append({
            "frame": s["frame"], "x": x, "y": y, "w": w, "h": h,
            "uv": [round(x / W, 6), round(y / Hh, 6), round((x + w) / W, 6), round((y + h) / Hh, 6)],
            "height_m": round(h / d, 4), "width_m": round(w / d, 4),
            "pivot": [round(pivot_x(r[..., 3]), 4), 1.0]})
    # bleed colour into every transparent texel (nearest opaque texel)
    solid = atlas[..., 3] > 0.5
    _, (iy, ix) = ndi.distance_transform_edt(~solid, return_indices=True)
    bled = atlas[iy, ix, :3]
    clear = atlas[..., 3] < 1e-3
    atlas[..., :3] = np.where(clear[..., None], bled, atlas[..., :3])
    out = (np.clip(atlas, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(HERE, "crowd_atlas.png"), optimize=True)

    ids = []
    for ident in cast:
        e = {k: ident[k] for k in ("kind", "height_m", "crop")}
        e["bottom_m"] = round(sprites[[s["id"] for s in sprites].index(ident["id"])]["bottom_m"], 3)
        if "seat_m" in ident:
            e["seat_m"] = ident["seat_m"]
        e["views"] = {v: sorted(fr, key=lambda f: f["frame"]) for v, fr in meta[ident["id"]].items()}
        ids.append((ident["id"], e))
    doc = {
        "atlas": {"file": "crowd_atlas.png", "width": W, "height": Hh, "alpha": "straight; RGB bled into transparent texels",
                  "pad_px": PAD, "uv_origin": "top-left (three.js flipY=true: v_gl = 1 - v)"},
        "px_per_m": d,
        "notes": ("height_m is the world height of the quad; place its bottom edge at bottom_m above the floor "
                  "(0 for feet; waist line for crop=waist; hanging feet for high seats). pivot = [x, y] in the rect, "
                  "normalised, top-left origin: x under the head, y = 1 bottom edge. Walk frames 0-3: L contact, pass, R contact, pass "
                  "(as generated); views: front faces the camera, back faces away, q34 faces image-right."),
        "identities": dict(ids)}
    json.dump(doc, open(os.path.join(HERE, "crowd_atlas.json"), "w"), indent=1)
    print(f"atlas {W}x{Hh} px_per_m={d} sprites={len(sprites)} identities={len(ids)} used={used_w}x{used_h}")
    contact(out, doc)


def contact(atlas, doc, scale=0.5, cols=3):
    font = None
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(f):
            font = ImageFont.truetype(f, 20)
            break
    font = font or ImageFont.load_default()
    blocks = []
    for iid, e in doc["identities"].items():
        tiles = []
        for v, frs in e["views"].items():
            for f in frs:
                t = Image.fromarray(atlas[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]], "RGBA")
                tiles.append(t.resize((max(1, int(t.width * scale)), max(1, int(t.height * scale))), Image.LANCZOS))
        bh = int(1.9 * doc["px_per_m"] * scale) + 34
        label = f"{iid}  ({e['kind']}, {e['height_m']} m)"
        bw = max(sum(t.width + 8 for t in tiles) + 16, int(font.getlength(label)) + 24)
        blk = Image.new("RGBA", (bw, bh), (128, 128, 128, 255))
        x = 8
        for t, (v, f) in zip(tiles, [(v, f) for v, frs in e["views"].items() for f in frs]):
            yb = bh - 6 - int(e["bottom_m"] * doc["px_per_m"] * scale)
            blk.alpha_composite(t, (x, yb - t.height))
            x += t.width + 8
        ImageDraw.Draw(blk).text((8, 4), label, fill=(235, 235, 235, 255), font=font)
        blocks.append(blk)
    rows = [blocks[i:i + cols] for i in range(0, len(blocks), cols)]
    W = max(sum(b.width for b in r) for r in rows)
    Hc = sum(max(b.height for b in r) for r in rows)
    sheet = Image.new("RGBA", (W, Hc), (128, 128, 128, 255))
    y = 0
    for r in rows:
        x = 0
        for b in r:
            sheet.alpha_composite(b, (x, y))
            x += b.width
        y += max(b.height for b in r)
    sheet.convert("RGB").save(os.path.join(HERE, "contact.png"), optimize=True)
    print(f"contact {W}x{Hc}")


if __name__ == "__main__":
    main()
