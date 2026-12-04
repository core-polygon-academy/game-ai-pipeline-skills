#!/usr/bin/env python3
"""Cut the crowd sprite sheets (src/*.png on #00FF00) into trimmed RGBA sprites in cut/ (T-007).

Per sheet: chroma key on green dominance, edge despill, 1 px alpha erode, speck removal, split into figures by
connected components (sorted left to right), trim each figure so the feet (or the waist cut) sit on the bottom edge.

Output names: cut/<identity>__<view>_<frame>.png with view in front|back (walkers, frames 0-3),
front|q34|back (standing, frame 0), front (seated, frame 0). Writes cut/_cut_report.json.
Usage: python3 cut_sprites.py [sheet-name ...]   (default: every sheet of cast.json that exists in src/)
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, CUT = os.path.join(HERE, "src"), os.path.join(HERE, "cut")
cast = json.load(open(os.path.join(HERE, "cast.json")))["identities"]

# green dominance d = g - max(r, b): background ~1.0, figures <= ~0.05
KEY_LO, KEY_HI = 0.10, 0.42   # d <= LO -> opaque, d >= HI -> transparent
SPILL_BAND = 6                # px from background where despill is applied fully


def sheet_plan():
    for ident in cast:
        i = ident["id"]
        if ident["kind"] == "walker":
            yield f"{i}_front", ident, [("front", k) for k in range(4)]
            yield f"{i}_back", ident, [("back", k) for k in range(4)]
        elif ident["kind"] == "standing":
            yield f"{i}_views", ident, [("front", 0), ("q34", 0), ("back", 0)]
        else:
            yield f"{i}_seated", ident, [("front", 0)]


def key(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = g - np.maximum(r, b)
    alpha = 1.0 - np.clip((d - KEY_LO) / (KEY_HI - KEY_LO), 0.0, 1.0)
    bg = alpha < 0.5
    # distance (px) from the background: spill is strongest right at the silhouette
    dist = ndi.distance_transform_edt(~bg)
    w = np.clip(1.0 - (dist - 1.0) / SPILL_BAND, 0.0, 1.0)          # 1 at the edge, 0 inside
    w = np.maximum(w, (d > 0.04).astype(np.float32))                 # any visibly green pixel gets despilled
    lim = np.maximum(r, b)
    g2 = np.where(g > lim, g * (1 - w) + lim * w, g)
    out = rgb.copy()
    out[..., 1] = g2
    # where the key left partial alpha, the colour is a mix with green: un-mix toward the figure colour
    a = alpha[..., None]
    green = np.array([0.0, 1.0, 0.0], np.float32)
    part = (alpha > 0.02) & (alpha < 0.98)
    unmix = np.clip((rgb - (1 - a) * green) / np.maximum(a, 0.05), 0, 1)
    lo_rb = np.minimum(unmix[..., 0], unmix[..., 2])
    hi_rb = np.maximum(unmix[..., 0], unmix[..., 2])
    # keep green between min(r,b) and max(r,b): no green fringe, and no magenta from over-subtraction
    unmix[..., 1] = np.clip(unmix[..., 1], lo_rb, hi_rb)
    out[part] = unmix[part]
    # 1 px alpha erode, then a light 3x3 blur of the eroded edge only for anti-aliasing
    alpha = ndi.grey_erosion(alpha, size=(3, 3))
    return out, alpha


def split(alpha, n, waist):
    mask = alpha > 0.35
    lab, nl = ndi.label(ndi.binary_closing(mask, iterations=2))
    if nl == 0:
        return []
    areas = ndi.sum(mask, lab, range(1, nl + 1))
    big = [k + 1 for k in np.argsort(-areas)[:n] if areas[k] > 0.01 * mask.size]
    if len(big) < n:
        return split_columns(mask, n)
    objs = ndi.find_objects(lab)
    cx = {k: (objs[k - 1][1].start + objs[k - 1][1].stop) / 2 for k in range(1, nl + 1)}
    big.sort(key=lambda k: cx[k])
    # assign every other blob (detached hands, straps, bag wheels) to the nearest big blob if it is close enough
    owner = {k: k for k in big}
    for k in range(1, nl + 1):
        if k in owner or areas[k - 1] < 30:
            continue
        sl = objs[k - 1]
        best, bd = None, 1e9
        for b in big:
            bs = objs[b - 1]
            dx = max(0, bs[1].start - sl[1].stop, sl[1].start - bs[1].stop)
            dy = max(0, bs[0].start - sl[0].stop, sl[0].start - bs[0].stop)
            if dx + dy < bd:
                best, bd = b, dx + dy
        if bd < 25:
            owner[k] = best
    figs = []
    for b in big:
        m = np.isin(lab, [k for k, o in owner.items() if o == b])
        m = ndi.binary_dilation(m, iterations=3)
        figs.append(m)
    return figs


def split_columns(mask, n):
    """Fallback when figures touch: cut at the emptiest column near each expected boundary."""
    W = mask.shape[1]
    prof = ndi.uniform_filter1d(mask.sum(0).astype(np.float32), 9)
    cuts, cols = [0], np.arange(W)
    for k in range(1, n):
        c, r = k * W / n, 0.3 * W / n
        lo, hi = int(c - r), int(c + r)
        cuts.append(lo + int(np.argmin(prof[lo:hi])))
    cuts.append(W)
    figs = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        m = mask & (cols[None, :] >= a) & (cols[None, :] < b)
        lab, nl = ndi.label(m)
        if nl == 0:
            return None
        areas = ndi.sum(m, lab, range(1, nl + 1))
        keep = [k + 1 for k in range(nl) if areas[k] > 0.02 * areas.max()]
        figs.append(ndi.binary_dilation(np.isin(lab, keep), iterations=3) & (cols[None, :] >= a) & (cols[None, :] < b))
    return figs


def cut_sheet(name, ident, frames):
    path = os.path.join(SRC, name + ".png")
    if not os.path.exists(path):
        return {"sheet": name, "error": "missing"}
    rgb = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255.0
    out, alpha = key(rgb)
    waist = ident["crop"] == "waist"
    figs = split(alpha, len(frames), waist)
    if not figs:
        return {"sheet": name, "error": f"expected {len(frames)} figures, found fewer"}
    H = rgb.shape[0]
    rep = {"sheet": name, "figures": []}
    for (view, k), m in zip(frames, figs):
        a = np.where(m, alpha, 0.0)
        a[a < 0.03] = 0.0
        ys, xs = np.nonzero(a > 0.03)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        if waist:
            y1 = H  # waist cut = sheet bottom edge; keep the straight cut
        rgba = np.dstack([out[y0:y1, x0:x1], a[y0:y1, x0:x1]])
        rgba = (np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8)
        rgba[rgba[..., 3] == 0, :3] = 0
        fn = f"{ident['id']}__{view}_{k}.png"
        Image.fromarray(rgba, "RGBA").save(os.path.join(CUT, fn), optimize=True)
        rep["figures"].append({"file": fn, "w": int(x1 - x0), "h": int(y1 - y0),
                               "touches_bottom": bool(y1 >= H - 1), "touches_side": bool(x0 == 0 or x1 >= rgb.shape[1])})
    return rep


if __name__ == "__main__":
    os.makedirs(CUT, exist_ok=True)
    want = set(sys.argv[1:])
    rpath = os.path.join(CUT, "_cut_report.json")
    report = json.load(open(rpath)) if os.path.exists(rpath) else {}
    for name, ident, frames in sheet_plan():
        if want and name not in want:
            continue
        r = cut_sheet(name, ident, frames)
        report[name] = r
        print(name, r.get("error") or " ".join(f"{f['w']}x{f['h']}" for f in r["figures"]))
    json.dump(report, open(rpath, "w"), indent=1)
