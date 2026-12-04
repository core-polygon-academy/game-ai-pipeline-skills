#!/usr/bin/env python3
"""Chroma-key a flat green (#00FF00), blue (#0000FF) or magenta (#FF00FF) background to alpha.

Usage: python3 scripts/key.py IN OUT --key green|blue|magenta [--connected] [--trim PAD] [--minh PX] [--split N --names a.png,b.png]
  --connected  key only background connected to the image border (keeps key-coloured areas inside the subject)
  --split N    cut a sheet into its N largest objects, ordered by row then x, saved as --names
Method: key colour K = median of the border pixels that are clearly key-coloured. Per pixel 'keyness' d = K-channel minus max(other two);
alpha = 1 - (d - lo) / (dK - lo), clipped (lo = 25, dK = keyness of K * 0.85).  Edge colours are un-mixed
(C - (1-a) K) / a and the key channel is clamped to max(other two) within 4 px of the background (spill removal),
specks < 200 px are removed, then alpha gets a 1 px choke (alpha' = clip((a - 0.08) / 0.92)).
"""
import argparse, numpy as np
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--key", choices=["green", "blue", "magenta"], required=True)
ap.add_argument("--connected", action="store_true")
ap.add_argument("--trim", type=int, default=-1)
ap.add_argument("--minh", type=int, default=0)
ap.add_argument("--split", type=int, default=0)
ap.add_argument("--names", default="")
a = ap.parse_args()

im = np.asarray(Image.open(a.inp).convert("RGB")).astype(np.float32)
H, W, _ = im.shape
MAG = a.key == "magenta"
ki = {"green": 1, "blue": 2, "magenta": 0}[a.key]
oth = [1] * 2 if MAG else [c for c in range(3) if c != ki]   # magenta: keyness = min(R,B) - G
border = np.concatenate([im[:4].reshape(-1, 3), im[-4:].reshape(-1, 3), im[:, :4].reshape(-1, 3), im[:, -4:].reshape(-1, 3)])
def keyness(x):
    if MAG: return np.minimum(x[..., 0], x[..., 2]) - x[..., 1]
    return x[..., ki] - np.maximum(x[..., oth[0]], x[..., oth[1]])
kb = border[keyness(border) > 100]          # only border pixels that are clearly key colour
K = np.median(kb if len(kb) > 50 else border, axis=0)
dK = float(keyness(K[None, None, :])[0, 0])
d = keyness(im)
lo, hi = 25.0, dK * 0.85
alpha = np.clip(1.0 - (d - lo) / (hi - lo), 0, 1)
if a.connected:   # restore key-coloured pixels that are not reachable from the border
    lab, n = ndi.label(alpha < 0.5)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = ndi.binary_dilation(np.isin(lab, list(edge)), iterations=3)
    alpha[~bg] = 1.0
# remove specks
lab, n = ndi.label(alpha > 0.05)
if n:
    sizes = ndi.sum(np.ones_like(alpha), lab, range(1, n + 1))
    small = np.isin(lab, np.where(sizes < 200)[0] + 1)
    alpha[small] = 0
# unmix edge colours
safe = np.maximum(alpha, 0.05)[..., None]
rgb = np.where(alpha[..., None] < 0.999, (im - (1 - alpha[..., None]) * K) / safe, im)
rgb = np.clip(rgb, 0, 255)
# spill clamp near background
near = ndi.binary_dilation(alpha < 0.5, iterations=4)
mx = np.maximum(rgb[..., oth[0]], rgb[..., oth[1]])
if MAG:
    for c in (0, 2): rgb[..., c] = np.where(near, np.minimum(rgb[..., c], np.maximum(rgb[..., 1], rgb[..., 2 - c])), rgb[..., c])
else:
    rgb[..., ki] = np.where(near, np.minimum(rgb[..., ki], mx), rgb[..., ki])
alpha = np.clip((alpha - 0.08) / 0.92, 0, 1)
rgb[alpha == 0] = 0
out = np.dstack([rgb, alpha * 255]).round().astype(np.uint8)

def save(arr, path):
    img = Image.fromarray(arr, "RGBA")
    if a.trim >= 0:
        ys, xs = np.where(arr[..., 3] > 4)
        y0, y1 = max(ys.min() - a.trim, 0), min(ys.max() + a.trim + 1, arr.shape[0])
        x0, x1 = max(xs.min() - a.trim, 0), min(xs.max() + a.trim + 1, arr.shape[1])
        img = img.crop((x0, y0, x1, y1))
    if a.minh and img.height < a.minh:
        s = a.minh / img.height
        img = img.resize((round(img.width * s), a.minh), Image.LANCZOS)
    img.save(path)
    print(path, img.size, "key", K.round().tolist())

if a.split:
    m = ndi.binary_dilation(out[..., 3] > 10, iterations=6)
    lab, n = ndi.label(m)
    sizes = ndi.sum(np.ones(m.shape), lab, range(1, n + 1))
    keep = (np.argsort(sizes)[::-1][:a.split] + 1).tolist()
    sl = ndi.find_objects(lab)
    items = []
    for k in keep:
        s = sl[k - 1]
        cy, cx = (s[0].start + s[0].stop) / 2, (s[1].start + s[1].stop) / 2
        items.append((int(cy > H / 2), cx, k, s))
    items.sort(key=lambda t: (t[0], t[1]))
    names = a.names.split(",")
    for (row, cx, k, s), nm in zip(items, names):
        sub = out.copy(); sub[lab != k] = 0
        save(sub[s[0], s[1]], nm)
else:
    save(out, a.out)
