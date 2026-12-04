"""ART-Z03: AI-sourced surface detail fused into the procedural layouts (runs after tex_gen.py).

    python3 blender/scripts/art_z03/tex_ai.py            # rewrites the sets below in blender/art/z03/tex
    python3 blender/scripts/art_z03/tex_ai.py floor_rubber

Sources are albedo photos generated with codex-image-gen into blender/art/z03/ai_src (prompts in
ai_src/gen_batch*.sh). Every source was checked seamless (roll test). The layouts that carry real dimensions
(1.2 m floor tile joints, 1.2 x 2.4 m wall panels, vents, 0.1 m hazard bands, steel ribs) stay procedural;
the photos supply colour detail, wear and the micro normal. Normal maps: tangent space, OpenGL +Y.
The floor sets (floor_rubber, floor_vest) are wet studded steel plate from alive/concept/floor_plate.png; their ORM.R holds
the wetness map (also written to tex/floor_wet.png), see blender/art/z03/README.md "Floor".
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tex_gen import (OUT, ROOT, blur, fbm, grid_coords, lerp, normal_from_height, orm, save, srgb)  # noqa: E402

SRC = os.path.join(ROOT, "blender", "art", "z03", "ai_src")


def load(name, n, m=None):
    """AI source as float sRGB (n rows x m cols), resampled with wrap-around padding so it stays seamless"""
    m = m or n
    im = np.asarray(Image.open(os.path.join(SRC, f"{name}.png")).convert("RGB"), dtype=np.float32) / 255.0
    H, W = im.shape[:2]
    p = 32
    pad = np.pad(im, ((p, p), (p, p), (0, 0)), mode="wrap")
    sx, sy = m / W, n / H
    big = Image.fromarray((pad * 255 + 0.5).astype(np.uint8)).resize(
        (round(pad.shape[1] * sx), round(pad.shape[0] * sy)), Image.LANCZOS)
    a = np.asarray(big, dtype=np.float32) / 255.0
    oy, ox = round(p * sy), round(p * sx)
    return np.ascontiguousarray(a[oy:oy + n, ox:ox + m])


def lum(c):
    return c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722


def highpass(a, r):
    return a - blur(a, r)


def recolour(c, target, contrast=1.0):
    """keep the photo's detail, move its mean to the palette colour target (sRGB 0..1)"""
    mean = c.reshape(-1, 3).mean(0)
    d = c / np.maximum(mean, 1e-4)
    return target[None, None, :] * (1 + (d - 1) * contrast)


def sat(c):
    mx, mn = c.max(-1), c.min(-1)
    return (mx - mn) / np.maximum(mx, 1e-4)


# ------------------------------------------------------------------ wet steel plate floor

PLATE_SRC = os.path.join(ROOT, "blender", "art", "z03", "alive", "concept", "floor_plate.png")
FLOOR_TILE_M = 4.8          # one texture repeat = 4 x 4 plates of 1.2 m (wetness and wear repeat every 4.8 m)
STUDS = 20                  # round studs per plate edge: 60 mm pitch


def half(a):
    """2 x 2 box downsample (seamless: the size is even)"""
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def blur_xy(a, rx, ry):
    """seamless anisotropic gaussian: rx px along x (columns), ry px along y (rows)"""
    n, m = a.shape
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(m)[None, :]
    g = np.exp(-2 * (math.pi ** 2) * ((rx * fx) ** 2 + (ry * fy) ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def norm01(a):
    return (a - a.min()) / max(float(a.max() - a.min()), 1e-6)


def plate_sources(P):
    """colour of the four 1.2 m plate interiors of the concept sheet alive/concept/floor_plate.png (1024 px = 2 x 2
    plates; joint strips at rows 494-510 / 1006-1022, cols 492-506 / 1004-1018). The sheet's diamond tread is blurred
    out: it gives the steel colour and mottling only, the round studs are built here (the concepts show studs)."""
    im = np.asarray(Image.open(PLATE_SRC).convert("RGB"), dtype=np.float32) / 255.0
    im = blur(np.roll(im, (1, 5), (0, 1)), 9.0)            # interiors -> [0, 495) and [512, 1007) on both axes
    out = []
    for y0 in (6, 518):
        for x0 in (6, 518):
            c = np.clip(im[y0:y0 + 482, x0:x0 + 482], 0, 1)
            big = Image.fromarray((c * 255 + 0.5).astype(np.uint8)).resize((P, P), Image.LANCZOS)
            out.append(np.asarray(big, dtype=np.float32) / 255.0)
    return out


def boot_prints(N, px_m, lanes, rng):
    """boot prints along walking lanes on a seamless N x N (4.8 m) tile. lanes: (axis 'x'|'y' = walking direction,
    position 0..1 across, walkers). Each walker: lateral offset, direction, phase, strength and kind (wet: dark
    water print; dusty: light grey grime print). Steps every 0.8 m (6 per tile, so the trail wraps), feet 0.18 m
    apart. Returns (wet, dusty) 0..1."""
    wet = np.zeros((N, N), np.float32)
    dusty = np.zeros((N, N), np.float32)
    step = N / 6
    R = int(0.2 * px_m) + 2
    o = np.arange(-R, R + 1, dtype=np.float32)
    dy, dx = np.meshgrid(o, o, indexing="ij")
    for axis, pos, walkers in lanes:
        for _ in range(walkers):
            lat = (pos + rng.normal(0, 0.05)) * N
            fwd = 1 if rng.random() < 0.5 else -1
            phase = rng.random() * step
            s = 0.45 + 0.55 * rng.random()
            kind = dusty if rng.random() < 0.45 else wet
            th0 = (0.0 if axis == "x" else math.pi / 2) + (0 if fwd > 0 else math.pi)
            for i in range(6):
                if rng.random() < 0.18:
                    continue                                   # missing / dried print
                side = 1 if i % 2 else -1
                along = phase + i * step
                th = th0 + rng.normal(0, 0.08) + side * 0.06
                cl, cs = math.cos(th0), math.sin(th0)
                ox, oy = cl * along, cs * along                # along the lane
                if axis == "x":
                    cx, cy = (ox % N), lat + side * 0.09 * px_m
                else:
                    cx, cy = lat + side * 0.09 * px_m, (oy % N)
                u = (dx * math.cos(th) + dy * math.sin(th)) / px_m          # m along the foot (toe = +u)
                v = (-dx * math.sin(th) + dy * math.cos(th)) / px_m * side   # m across, mirrored for the other foot
                fore = ((u - 0.055) / 0.10) ** 2 + ((v - 0.006) / 0.05) ** 2
                heel = ((u + 0.095) / 0.05) ** 2 + (v / 0.043) ** 2
                sole = np.maximum(smooth(1.0, 0.75, fore), smooth(1.0, 0.7, heel))
                lug = ((u / 0.022) % 1 < 0.62) & (((v / 0.019) + 0.5 * np.floor(u / 0.022)) % 1 < 0.6)
                ink = sole * (0.3 + 0.7 * lug) * s * (0.75 + 0.25 * rng.random())
                ys = (np.round(cy).astype(int) + np.arange(-R, R + 1)) % N
                xs = (np.round(cx).astype(int) + np.arange(-R, R + 1)) % N
                blk = kind[np.ix_(ys, xs)]
                kind[np.ix_(ys, xs)] = np.maximum(blk, ink.astype(np.float32))
    return wet, dusty


def steel_plate(name, N, seed, puddles, damp, lanes):
    """dark studded steel floor plates, wet and walked (concept views V1/V2): 1.2 m plates in a 4.8 m texture (4 x 4
    plates, each a quarter-turned / flipped copy of one of the concept sheet's four plates), 20 x 20 round studs per
    plate, 14 mm recessed joints with a bevel and grime. Wetness W (0 dry .. 1 standing water): puddles in the low spots
    (plate sag + broad dips), a damp film, boot trails along the lanes and wet boot prints; W darkens the albedo, drops the roughness
    and flattens the normal (water fills between the studs), and is stored in ORM.R (glTF leaves R unused: occlusion comes from the AO atlas) and in
    floor_wet.png. puddles / damp: area fractions. Returns (record, W at ORM resolution)."""
    P = N // 4
    px_m = N / FLOOR_TILE_M
    rng = np.random.default_rng(seed)
    X, Y = grid_coords(N)
    lx, ly = X % P, Y % P
    # ---- geometry: joints, studs, plate sag, hammer marks
    g = np.minimum(np.minimum(lx, P - lx), np.minimum(ly, P - ly)) + 0.5      # px to the nearest plate edge
    gw, bw = 0.007 * px_m, 0.012 * px_m
    groove = 1 - smooth(gw * 0.7, gw + 0.6, g)
    bevel = smooth(gw, gw + bw, g)
    p = P / STUDS
    sx = (lx + 0.5) % p - p / 2
    sy = (ly + 0.5) % p - p / 2
    d = np.sqrt(sx * sx + sy * sy) / (0.29 * p)
    stud = np.sqrt(np.clip(1 - d * d, 0, 1)) * smooth(gw + bw, gw + bw + 0.5 * p, g)
    cu, cv = lx / P * 2 - 1, ly / P * 2 - 1
    sag = 1 - np.clip((cu * cu + cv * cv) / 2, 0, 1)                         # 1 at the plate centre
    hammer = fbm(N, 2.0, 8, 160, seed=seed + 1)
    # ---- colour from the concept sheet plates
    src = plate_sources(P)
    col = np.zeros((N, N, 3), np.float32)
    for ty in range(4):
        for tx in range(4):
            c = np.rot90(src[int(rng.integers(0, 4))], int(rng.integers(0, 4)))
            if rng.random() < 0.5:
                c = c[:, ::-1]
            c = c * (0.9 + 0.18 * rng.random()) * (np.array([0.97, 1.0, 1.04], np.float32) if rng.random() < 0.3 else 1)
            col[ty * P:(ty + 1) * P, tx * P:(tx + 1) * P] = c
    col = recolour(col, srgb((44, 47, 50)), 1.0)
    col = col * (0.94 + 0.12 * fbm(N, 1.6, 60, 600, seed=seed + 4))[..., None]      # fine mill grain
    grime = 1 - lum(load("grime_mask", N))
    # ---- wetness
    broad = norm01(fbm(N, 3.0, 1, 10, seed=seed + 2))
    low = 0.7 * broad + 0.3 * sag
    q = float(np.quantile(low, 1 - puddles))
    puddle = smooth(q, q + 0.035, low)
    film_n = fbm(N, 2.2, 2, 40, seed=seed + 3)
    qd = float(np.quantile(film_n, 1 - damp))
    film = smooth(qd - 0.06, qd + 0.08, film_n) * (0.6 + 0.4 * norm01(blur(film_n, 6)))
    streak = np.zeros((N, N), np.float32)
    for axis, pos, walkers in lanes:
        w = rng.standard_normal((N, N)).astype(np.float32)
        if axis == "y":
            sn, dist = norm01(blur_xy(w, 0.05 * px_m, 0.5 * px_m)), (X - pos * N + N / 2) % N - N / 2
        else:
            sn, dist = norm01(blur_xy(w, 0.5 * px_m, 0.05 * px_m)), (Y - pos * N + N / 2) % N - N / 2
        lane = np.exp(-(dist / (0.45 * px_m)) ** 2)
        streak = np.maximum(streak, smooth(0.5, 0.72, sn) * lane * min(1.0, walkers / 3))
    wetp, dustp = boot_prints(N, px_m, lanes, rng)
    W = np.maximum.reduce([puddle, 0.5 * film, 0.55 * streak, 0.85 * wetp, 0.6 * groove * film])
    W = np.clip(W * (1 - 0.3 * stud * (1 - puddle)), 0, 1)                   # stud tops stand out of thin water
    W = blur(W, 0.7)
    # ---- albedo
    col = col * (1 + 0.16 * stud)[..., None]                                 # foot-polished stud tops
    col = lerp(col, srgb((72, 68, 61))[None, None, :] * (0.8 + 0.4 * grime[..., None]), blur(grime, 5) * 0.16)
    edge = (1 - bevel) * (1 - groove)
    col = lerp(col, srgb((76, 71, 62))[None, None, :], np.clip(edge * (0.25 + 0.5 * grime), 0, 1) * 0.6)
    col = lerp(col, srgb((24, 22, 20))[None, None, :], groove * 0.85)         # grime-filled joints
    col = lerp(col, srgb((104, 100, 92))[None, None, :], dustp * 0.75)           # dusty prints
    col = col * (1 - 0.15 * W)[..., None]
    # ---- roughness / metal
    rough = 0.7 + 0.12 * (hammer - 0.5) - 0.2 * stud + 0.2 * groove + 0.15 * dustp + 0.08 * grime
    rough = rough * (1 - W) + 0.16 * W
    metal = np.clip(0.35 + 0.3 * stud - 0.3 * groove - 0.2 * dustp, 0, 1) * (1 - 0.4 * W)
    # ---- normal: studs, joints, sag, hammer marks; standing water flattens the plate between studs
    h = stud * 1.0 + (bevel - 1) * 0.9 - groove * 0.4 + 0.25 * sag + 0.12 * hammer
    h = h * (1 - 0.8 * puddle - 0.3 * film * (1 - puddle))                  # water surface over the studs
    Wo = half(W)
    save(name, "col", col)
    save(name, "nrm", normal_from_height(blur(h, 0.5), 1.6 * N / 2048 * 2.0))
    save(name, "orm", np.stack([Wo, half(np.clip(rough, 0.04, 1)), half(metal)], -1))
    rec = {"tile_m": FLOOR_TILE_M, "normal_strength": 1.0, "src": "alive/concept/floor_plate.png + procedural studs",
           "wet": "orm.R", "plates": 1.2, "studs_per_plate": STUDS}
    return rec, Wo


WET = {}


def floor_set(name, **kw):
    rec, w = steel_plate(name, **kw)
    WET[name] = w
    return rec


def floor_wet():
    """tex/floor_wet.png, 1024^2, tiles at 4.8 m like the floor sets: R = hall wetness (= floor_rubber_orm.R),
    G = vestibule wetness (= floor_vest_orm.R, upsampled), B = 0. Reads the ORM files, so it stays in sync."""
    def r_of(name, n):
        a = np.asarray(Image.open(os.path.join(OUT, f"{name}_orm.png")).convert("RGB"))[..., 0]
        im = Image.fromarray(a)
        if im.size[0] != n:
            im = Image.fromarray(np.tile(a, (3, 3))).resize((3 * n, 3 * n), Image.BILINEAR).crop((n, n, 2 * n, 2 * n))
        return np.asarray(im, dtype=np.float32) / 255.0
    n = 1024
    rg = np.stack([r_of("floor_rubber", n), r_of("floor_vest", n), np.zeros((n, n), np.float32)], -1)
    save("floor", "wet", rg)
    return {"tile_m": FLOOR_TILE_M, "files": ["floor_wet.png"], "channels": {"R": "floor_rubber", "G": "floor_vest"}}


# hall lanes: two along v (the long walking lines), one along u; vestibule: busier, wetter (people come in from outside)
HALL_LANES = [("y", 0.28, 3), ("y", 0.71, 2), ("x", 0.52, 2)]
VEST_LANES = [("y", 0.22, 4), ("y", 0.62, 4), ("x", 0.4, 3), ("x", 0.86, 2)]

# ------------------------------------------------------------------ walls and shells


def fibreglass_wall():
    """off-white moulded shell panels 1.2 x 2.4 m (4 x 4 per 4.8 x 9.6 m tile): each panel a different crop of the
    fibreglass photo, a few newer cooler panels, rounded seams, two vent grilles with grime streaks, dirt band at the
    foot (v = 0 is the floor datum: the Blender pass maps v = z / 9.6)"""
    W, H = 1024, 2048
    x, y = grid_coords(H, W)
    pw, ph = W // 4, H // 4
    src = load("frp_offwhite", ph, ph)                          # 1.2 m photo -> 512 px; panel uses a 256 x 512 crop
    src2 = np.tile(src, (2, 2, 1))
    rng = np.random.default_rng(41)
    base = srgb((228, 226, 219))
    cool = srgb((222, 227, 231))
    col = np.zeros((H, W, 3), np.float32)
    for i in range(4):
        for j in range(4):
            oy_, ox_ = int(rng.integers(0, ph)), int(rng.integers(0, ph))
            crop = src2[oy_:oy_ + ph, ox_:ox_ + pw]
            t = rng.random()
            tgt = lerp(base, cool, 0.85) if t > 0.8 else base * (0.985 + 0.03 * t)
            col[i * ph:(i + 1) * ph, j * pw:(j + 1) * pw] = recolour(crop, tgt, 0.8)
    sy = (y % ph) / ph
    gx = np.minimum(x % pw, pw - x % pw)
    gy = np.minimum(y % ph, ph - y % ph)
    seam_h = np.clip(np.minimum(gx, gy) / 6.0, 0, 1) ** 0.5
    vent = np.zeros((H, W), np.float32)
    streak = np.zeros((H, W), np.float32)
    n1 = fbm(H, 1.0, 30, 200, seed=43, m=W)
    for (i, j) in [(0, 1), (2, 3)]:
        x0, y0 = j * pw + pw * 0.3, i * ph + ph * 0.12
        inx = (x > x0) & (x < x0 + pw * 0.4)
        iny = (y > y0) & (y < y0 + ph * 0.05)
        vent[inx & iny & (((y - y0) % 8) < 4)] = 1
        below = inx & (y > y0 + ph * 0.05) & (y < y0 + ph * 0.5)
        fall = np.clip(1 - (y - (y0 + ph * 0.05)) / (ph * 0.45), 0, 1)
        streak += below * fall * (0.3 + 0.7 * n1)
    streak = blur(streak, 3)
    grime = 1 - lum(load("grime_mask", H, W))
    foot = np.clip(1 - (H - 1 - y) / (H * 0.035), 0, 1) ** 1.5 * (0.5 + 0.5 * grime)   # bottom rows = floor level
    dirt = np.clip(streak * 0.45 + foot * 0.7 + grime * 0.06, 0, 1)
    col = lerp(col, srgb((150, 143, 130))[None, None, :], dirt * 0.55)
    col[vent > 0] = srgb((44, 46, 48))
    col *= (0.58 + 0.42 * seam_h)[..., None]
    detail = highpass(lum(col), 4)
    h = seam_h * 0.8 - vent * 0.5 + detail * 1.5
    rough = 0.4 + 0.25 * dirt + 0.1 * (1 - seam_h)
    save("fibreglass_wall", "col", col)
    save("fibreglass_wall", "nrm", normal_from_height(blur(h, 0.8), 5))
    save("fibreglass_wall", "orm", orm(rough))
    return {"tile_m": [4.8, 9.6], "src": "frp_offwhite"}


def shell_white():
    """kit shells (1 m): clean moulded off-white from the fibreglass photo at reduced contrast, orange-peel normal"""
    N = 1024
    c = recolour(load("frp_offwhite", N), srgb((232, 230, 222)), 0.55)
    peel = fbm(N, 1.0, 60, 260, seed=52)
    detail = highpass(lum(c), 3)
    save("shell_white", "col", c)
    save("shell_white", "nrm", normal_from_height(peel * 0.6 + detail * 2.0, 1.0))
    save("shell_white", "orm", orm(0.36 + 0.6 * np.clip(-detail * 4, 0, 0.3)))
    return {"tile_m": 1.0, "src": "frp_offwhite"}


def steel_teal():
    """teal-grey painted ribbed steel (2 m tile, 2 x 2 photos of 1 m): photo paint with chips, 20 vertical ribs,
    chips are bare metal (metallic, smoother)"""
    N = 1024
    ph = load("steel_teal", N // 2)
    c = recolour(np.tile(ph, (2, 2, 1)), srgb((88, 112, 114)), 1.0)
    x, y = grid_coords(N)
    rib = (np.sin(x / N * 2 * math.pi * 20) * 0.5 + 0.5) ** 6
    s = sat(c)
    chips = np.clip((0.22 - s) * 8, 0, 1) * np.clip((0.55 - lum(c)) * 6, 0, 1)
    c = c * (0.92 + 0.12 * rib[..., None])
    detail = highpass(lum(c), 2)
    save("steel_teal", "col", c)
    save("steel_teal", "nrm", normal_from_height(rib * 0.7 - chips * 0.25 + detail * 1.2, 3))
    save("steel_teal", "orm", orm(0.52 - 0.2 * chips + 0.1 * np.clip(detail * 4, -1, 1), chips * 0.9))
    return {"tile_m": 2.0, "src": "steel_teal"}


def composite_black():
    N = 1024
    c = recolour(load("composite_black", N), srgb((26, 27, 29)), 1.0)
    l = lum(c)
    scuff = np.clip((l - l.mean()) * 10, 0, 1)
    detail = highpass(l, 2)
    save("composite_black", "col", c)
    save("composite_black", "nrm", normal_from_height(detail * 3.0, 1.0))
    save("composite_black", "orm", orm(0.6 + 0.2 * scuff))
    return {"tile_m": 1.0, "src": "composite_black"}


def concrete():
    N = 1024                                    # 2 m photo
    c = recolour(load("concrete", N), srgb((122, 124, 124)), 1.0)
    l = lum(c)
    pores = np.clip((l.mean() - l - 0.12) * 8, 0, 1)
    detail = highpass(l, 3)
    save("concrete", "col", c)
    save("concrete", "nrm", normal_from_height(detail * 1.5 - pores * 0.4, 1.5))
    save("concrete", "orm", orm(0.86 + 0.1 * np.clip(detail * 4, -1, 1)))
    return {"tile_m": 2.0, "src": "concrete"}


def hazard_stripes():
    """yellow-black 45 deg stripes, 0.1 m bands (procedural, exact), scratches from the worn-stripes photo, chips to
    grey primer from the grime photo's splatter"""
    N = 1024                                    # 0.8 m tile
    x, y = grid_coords(N)
    band = (((x + y) / (N / 4)) % 1.0) < 0.5
    ph = load("hazard_worn", N)
    grit = np.clip(highpass(lum(ph), 1.5), -0.035, 0.035)   # scratches and grime (its own stripe edges sit elsewhere: no chips)
    g = 1 - lum(np.roll(load("grime_mask", N), (N // 3, N // 5), (0, 1)))
    primer = blur(np.clip((highpass(g, 6) - 0.10) * 9, 0, 1), 0.6)   # splatter specks -> paint chips
    n1 = fbm(N, 2, 2, 40, seed=82)
    yel = srgb((232, 182, 22))
    blk = srgb((26, 26, 28))
    col = np.where(band[..., None], yel, blk) * (0.93 + 0.12 * n1[..., None] + 0.6 * grit[..., None])
    col = lerp(col, srgb((132, 132, 128))[None, None, :] * (0.85 + 0.3 * n1[..., None]), np.clip(primer, 0, 1) * 0.9)
    save("hazard_stripes", "col", np.clip(col, 0, 1))
    save("hazard_stripes", "nrm", normal_from_height(-primer * 0.5 + grit * 1.5, 2))
    save("hazard_stripes", "orm", orm(0.58 + 0.15 * primer))
    return {"tile_m": 0.8, "src": "hazard_worn + grime_mask"}


def screens():
    """lit screen atlas 2048 x 1024 for the prop polish pass (z03_shapes.SCREEN_CELLS): ticket machine touch UI and
    totem hall map (768 x 1024 each), gate fare / arrow display (512 x 512), vending LED header (512 x 128).
    Sources ai_src/screen_*.png (codex-image-gen, prompts in ai_src/gen_screens.sh). Albedo is the screen dimmed,
    emission the screen itself"""
    W, H = 2048, 1024
    atlas = Image.new("RGB", (W, H), (6, 10, 14))

    def put(name, box):
        x0, y0, x1, y1 = box
        im = Image.open(os.path.join(SRC, f"{name}.png")).convert("RGB")
        tw, th = x1 - x0, y1 - y0
        sw, sh = im.size                       # centre-crop to the cell aspect, then fit
        if sw / sh > tw / th:
            nw = round(sh * tw / th)
            im = im.crop(((sw - nw) // 2, 0, (sw - nw) // 2 + nw, sh))
        else:
            nh = round(sw * th / tw)
            im = im.crop((0, (sh - nh) // 2, sw, (sh - nh) // 2 + nh))
        atlas.paste(im.resize((tw, th), Image.LANCZOS), (x0, y0))
    put("screen_tvm", (0, 0, 768, 1024))
    put("screen_map", (768, 0, 1536, 1024))
    put("screen_gate", (1536, 0, 2048, 512))
    put("screen_vend", (1536, 512, 2048, 640))
    a = np.asarray(atlas, dtype=np.float32) / 255.0
    save("screens", "col", a * 0.35)
    save("screens", "emi", a)
    save("screens", "orm", orm(np.full(a.shape[:2], 0.25, np.float32)))
    return {"tile_m": None, "unique": True, "src": "screen_tvm / screen_map / screen_gate / screen_vend",
            "cells": {"tvm": [0, 0, 768, 1024], "map": [768, 0, 1536, 1024], "gate": [1536, 0, 2048, 512],
                      "vend": [1536, 512, 2048, 640]}}


# counter atlas cells (x0, y0, x1, y1) in px of the 2048 x 1024 image, y down (z03_alive_counter.py maps faces to them)
COUNTER_CELLS = {"fascia": (0, 0, 2048, 226), "interior": (0, 240, 900, 840), "notices": (900, 240, 1800, 840),
                 "fire": (1800, 240, 2048, 612), "led01": (1800, 620, 2048, 713), "led02": (1800, 716, 2048, 809),
                 "led03": (1800, 812, 2048, 905)}


def seven_seg(d, x0, y0, w, h, digit, on, off):
    """one 7-segment digit in the box (x0, y0, w, h), PIL draw d"""
    segs = {"a": (0.15, 0.0, 0.85, 0.1), "b": (0.82, 0.06, 0.95, 0.48), "c": (0.82, 0.52, 0.95, 0.94),
            "d": (0.15, 0.9, 0.85, 1.0), "e": (0.05, 0.52, 0.18, 0.94), "f": (0.05, 0.06, 0.18, 0.48), "g": (0.15, 0.45, 0.85, 0.55)}
    lit = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg"}[digit]
    for k, (a, b, c, e) in segs.items():
        sk = 0.08 * w                                   # italic slant like the concept's LED boxes
        ya, yb = y0 + b * h, y0 + e * h
        xa, xb = x0 + a * w, x0 + c * w
        poly = [(xa + sk * (1 - b), ya), (xb + sk * (1 - b), ya), (xb + sk * (1 - e), yb), (xa + sk * (1 - e), yb)]
        d.polygon(poly, fill=on if k in lit else off)


def counter():
    """Permit Counter atlas (alive pass T-010), 2048 x 1024, cells COUNTER_CELLS: fascia sign band with cyan glyphs
    (ai_src/counter_fascia.png, widened with its own plain ribbed ends to the 10.0 x 1.1 m fascia), warm-lit clerk office
    back wall (ai_src/counter_interior.png), notice board with pinned papers (alive/concept/notices.png), fire-equipment
    cabinet front (ai_src/fire_cabinet.png), red LED queue numbers 01 / 02 / 03 (drawn). Emission: glyphs, interior
    (dimmed: a lit room, not a screen), LED digits"""
    from PIL import ImageDraw
    W, H = 2048, 1024
    col = np.zeros((H, W, 3), np.float32)
    emi = np.zeros((H, W, 3), np.float32)
    rough = np.full((H, W), 0.6, np.float32)

    def src(p):
        return np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0

    def fit(a, box):
        x0, y0, x1, y1 = box
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0

    def put(name, a, e_gain=0.0, r=0.6, emask=None):
        x0, y0, x1, y1 = COUNTER_CELLS[name]
        f = fit(a, COUNTER_CELLS[name])
        col[y0:y1, x0:x1] = f
        rough[y0:y1, x0:x1] = r
        if emask is not None:
            emi[y0:y1, x0:x1] = fit(emask, COUNTER_CELLS[name])
        elif e_gain:
            emi[y0:y1, x0:x1] = f * e_gain
    # fascia: crop the band, widen with tiled plain ribbed slices to the 10.0 x 1.1 m face (aspect 9.09)
    fa = src(os.path.join(SRC, "counter_fascia.png"))
    rows = np.where(fa.mean(axis=(1, 2)) > 0.08)[0]
    band = fa[rows.min():rows.max() + 1]
    bh, bw = band.shape[:2]
    need = int(round(bh * 10.0 / 1.1)) - bw
    plain = band[:, 30:280]
    side = need // 2
    reps = int(math.ceil(side / plain.shape[1]))
    left = np.concatenate([plain] * reps, axis=1)[:, :side]
    right = np.concatenate([plain] * reps, axis=1)[:, :need - side]
    wide = np.concatenate([band[:, :20], left, band[:, 20:-20], right, band[:, -20:]], axis=1)
    glow = np.clip((np.minimum(wide[..., 1], wide[..., 2]) - 0.42) / 0.4, 0, 1)[..., None]
    put("fascia", wide, r=0.45, emask=wide * glow)
    put("interior", src(os.path.join(SRC, "counter_interior.png")), e_gain=0.5, r=0.6)
    put("notices", src(os.path.join(ROOT, "blender", "art", "z03", "alive", "concept", "notices.png")), r=0.85)
    put("fire", src(os.path.join(SRC, "fire_cabinet.png")), r=0.35)
    for i in (1, 2, 3):
        x0, y0, x1, y1 = COUNTER_CELLS[f"led0{i}"]
        im = Image.new("RGB", (x1 - x0, y1 - y0), (14, 8, 8))
        d = ImageDraw.Draw(im)
        dw, dh = (x1 - x0) * 0.3, (y1 - y0) * 0.7
        for k, ch in enumerate(f"0{i}"):
            seven_seg(d, (x1 - x0) * (0.17 + 0.36 * k), (y1 - y0) * 0.15, dw, dh, ch, (255, 42, 30), (52, 14, 12))
        a = np.asarray(im, dtype=np.float32) / 255.0
        col[y0:y1, x0:x1] = a
        emi[y0:y1, x0:x1] = np.where(a[..., :1] > 0.5, a, 0.0)
        rough[y0:y1, x0:x1] = 0.3
    save("counter_atlas", "col", col)
    save("counter_atlas", "emi", emi)
    save("counter_atlas", "orm", orm(rough))
    return {"tile_m": None, "unique": True, "src": "ai_src/counter_fascia, counter_interior, fire_cabinet; alive/concept/notices",
            "size": [W, H], "cells": COUNTER_CELLS}


def floor_paint():
    """worn white floor paint for the T-012 floor markings (chevron arrows, zone stencils): 1024^2, tiles at 4.8 m with
    the same world UVs as floor_rubber. ORM.R = the hall wetness (floor_rubber_orm.R, + a thin film), so the paint is wet where
    the plate under it is (puddles run across the markings, T-006 water film via userData.wet_tex); G roughness drops
    where wet; B metal 0. Colour: off-white with scuffs and worn-through patches (dark plate showing), darkened when wet.
    The normal map is floor_rubber's own (shared image, z03_materials nrm_tex): the studs show through the paint."""
    N = 1024
    W = np.asarray(Image.open(os.path.join(OUT, "floor_rubber_orm.png")).convert("RGB"), dtype=np.float32)[..., 0] / 255.0
    if W.shape[0] != N:
        W = np.asarray(Image.fromarray((W * 255).astype(np.uint8)).resize((N, N), Image.BILINEAR), dtype=np.float32) / 255.0
    big = fbm(N, 2.2, 1, 20, seed=2101)
    fine = fbm(N, 1.2, 40, None, seed=2102)
    wear = np.clip((fbm(N, 2.4, 3, 90, seed=2103) - 0.62) * 4.0, 0, 1)            # worn-through patches
    scuff = np.clip((fbm(N, 1.8, 10, 160, seed=2104) - 0.6) * 3.0, 0, 1)
    # T-016: faded grey paint as in concept V2_2 (was a clean 228 off-white that out-shone the wet floor), more of the
    # plate showing through, darker when wet; the paint holds a thin film everywhere (ORM.R lifted by PAINT_FILM, still
    # following the hall puddles) and is smoother, so it takes more of the T-006 water-film reflection
    PAINT_FILM = 0.22
    paint = srgb((168, 168, 162))[None, None, :] * (0.88 + 0.14 * big[..., None]) * (0.95 + 0.07 * fine[..., None])
    plate = srgb((42, 44, 47))[None, None, :] * (0.85 + 0.3 * fine[..., None])
    col = lerp(paint, plate, wear * 0.65)
    col = lerp(col, srgb((96, 96, 92))[None, None, :], scuff * 0.45)
    Wp = np.clip(W + PAINT_FILM * (1 - W), 0, 1)
    col = col * (1 - 0.3 * Wp[..., None])                                           # wet paint reads darker
    rough = (0.5 + 0.12 * wear + 0.06 * (fine - 0.5)) * (1 - 0.8 * Wp) + 0.04
    o = orm(np.clip(rough, 0.04, 1))
    o[..., 0] = Wp
    save("floor_paint", "col", col)
    save("floor_paint", "orm", o)
    return {"tile_m": 4.8, "wet": "orm.R (= floor_rubber_orm.R lifted by a 0.22 film)", "nrm": "floor_rubber_nrm.png (shared)"}


STALL_CELLS = {"menu": (0, 0, 1536, 512), "lantern": (1536, 0, 2048, 512), "sign": (0, 512, 1536, 768),
               "kitchen": (0, 768, 768, 1024)}


def stall():
    """Board Island noodle stall atlas (alive pass T-013), 2048 x 1024, cells STALL_CELLS, all from codex-image-gen art in
    alive/concept: menu = stall_menu.png (row of 4 backlit menu boards), lantern = stall_lantern.png (unrolled paper with
    the noodle-bowl emblem), sign = stall_sign.png (fascia band, cropped out of its white margin), kitchen = top 2/3 of
    stall_kitchen.png (shelves, hood, utensil rail above the worktop). Emission: menu boards (backlit, dimmed so the food
    reads under bloom), lantern paper (full), sign glyphs + emblem only (masked), kitchen wall (dim: a lit room)"""
    W, H = 2048, 1024
    CON = os.path.join(ROOT, "blender", "art", "z03", "alive", "concept")
    col = np.zeros((H, W, 3), np.float32)
    emi = np.zeros((H, W, 3), np.float32)
    rough = np.full((H, W), 0.6, np.float32)

    def src(n):
        return np.asarray(Image.open(os.path.join(CON, n)).convert("RGB"), dtype=np.float32) / 255.0

    def fit(a, box):
        x0, y0, x1, y1 = box
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0

    def put(name, a, emask, r):
        x0, y0, x1, y1 = STALL_CELLS[name]
        col[y0:y1, x0:x1] = fit(a, STALL_CELLS[name])
        emi[y0:y1, x0:x1] = fit(emask, STALL_CELLS[name])
        rough[y0:y1, x0:x1] = r
    menu = src("stall_menu.png")
    put("menu", menu, menu * 0.55, 0.3)
    lan = src("stall_lantern.png")
    put("lantern", lan, lan * 0.4, 0.8)                                      # dimmed: stays orange under exposure + bloom
    sg = src("stall_sign.png")
    rows = np.where(sg.mean(axis=(1, 2)) < 0.85)[0]                  # the band, without the white margin
    cols = np.where(sg[rows.min():rows.max() + 1].mean(axis=(0, 2)) < 0.85)[0]
    band = sg[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
    lum_ = band.mean(axis=2)
    red = np.clip((band[..., 0] - band[..., 1] - 0.3) / 0.3, 0, 1)             # emblem disc (red, not yellow)
    glyph = np.clip((lum_ - 0.6) / 0.25, 0, 1) * np.clip((band[..., 2] - 0.4) / 0.2, 0, 1)   # warm-white neon glyphs (not hazard yellow)
    cyan = np.clip((band[..., 2] - band[..., 0] - 0.25) / 0.3, 0, 1)            # LED dots
    m = np.maximum(np.maximum(glyph, red * 0.7), cyan)[..., None]
    put("sign", band, band * m, 0.5)
    k = src("stall_kitchen.png")
    k = k[: int(k.shape[0] * 0.68)]
    put("kitchen", k, k * 0.3, 0.35)
    save("stall_atlas", "col", col)
    save("stall_atlas", "emi", emi)
    save("stall_atlas", "orm", orm(rough))
    return {"tile_m": None, "unique": True, "src": "alive/concept/stall_menu, stall_lantern, stall_sign, stall_kitchen",
            "size": [W, H], "cells": STALL_CELLS}


# ------------------------------------------------------------------ alive pass T-014: wall grime band, banner, night backdrop


def frp_grime():
    """the bottom 2.4 m of fibreglass_wall (one panel row: rows 1536..2047 of its 2048 px, 4.8 x 2.4 m tile) with a grime band
    at the wall foot: boot-height scuffs and splash, a dark wet line at the skirting and dirt that fades out by ~1.2 m, with
    soft streaks rising from it (the concepts' dirty wall bases). The Blender pass puts it on frp_wall faces below the room
    datum + 2.4 m and maps v = (z - datum) / 2.4, so the band always sits on the floor and the panel seams continue into the
    plain fibreglass_wall above (v = z / 9.6). Reads the fibreglass_wall images on disk (run after fibreglass_wall)."""
    def crop(kind, mode):
        a = np.asarray(Image.open(os.path.join(OUT, f"fibreglass_wall_{kind}.png")).convert(mode), dtype=np.float32) / 255.0
        return np.ascontiguousarray(a[a.shape[0] * 3 // 4:])
    col, nrm, o = crop("col", "RGB"), crop("nrm", "RGB"), crop("orm", "RGB")
    H, W = col.shape[:2]                                    # 512 x 1024 px: 2.4 x 4.8 m, 213 px per metre
    x, y = grid_coords(H, W)
    hm = (H - 1 - y) / (H / 2.4)                            # metres above the floor datum
    n1 = fbm(H, 1.2, 4, 90, seed=1401, m=W)
    n2 = fbm(H, 1.0, 20, 220, seed=1402, m=W)
    streak = blur_xy(fbm(H, 1.0, 30, 400, seed=1403, m=W), 1.5, 40.0)          # vertical streaks
    edge = 0.4 + 0.75 * n1                                  # ragged upper edge of the band (m)
    prof = smooth(edge, 0.0, hm) ** 1.1                     # 1 at the floor, 0 at the edge
    rise = np.clip(streak * 2.2 - 0.8, 0, 1) * smooth(1.7, 0.3, hm)
    scuff = np.clip((blur(n2, 2.0) - 0.6) * 3, 0, 1) * smooth(0.6, 0.1, hm) * (hm > 0.06)
    wet = smooth(0.1, 0.0, hm)                              # dark wet line on the skirting
    dirt = np.clip(prof * (0.7 + 0.3 * blur(n2, 3.0)) + rise * 0.55 + scuff * 0.3 + wet * 0.5, 0, 1)
    gc = srgb((84, 78, 68))
    col = lerp(col, gc[None, None, :], dirt * 0.7)
    col *= (1 - 0.18 * wet)[..., None]
    rough = np.clip(o[..., 1] + 0.18 * dirt - 0.25 * wet, 0.05, 1)
    save("frp_grime", "col", col)
    save("frp_grime", "nrm", nrm)
    save("frp_grime", "orm", orm(rough, o[..., 2]))
    return {"tile_m": [4.8, 2.4], "src": "fibreglass_wall bottom row + grime band (T-014)"}


def banner():
    """chevron banner (alive/concept/banner_chevron.png, codex-image-gen; the cloth fills the frame), 512 x 1536,
    unique UVs (u across, v up the banner); rough cloth, no emission"""
    im = np.asarray(Image.open(os.path.join(ROOT, "blender", "art", "z03", "alive", "concept", "banner_chevron.png")).convert("RGB"),
                    dtype=np.float32) / 255.0
    a = np.asarray(Image.fromarray((im * 255 + 0.5).astype(np.uint8)).resize((512, 1536), Image.LANCZOS), dtype=np.float32) / 255.0
    save("banner", "col", a)
    save("banner", "orm", orm(0.85 + 0.1 * (1 - lum(a))))
    return {"tile_m": None, "unique": True, "src": "alive/concept/banner_chevron.png", "size": [512, 1536]}


def backdrop():
    """night panorama behind the hull rim windows (alive/concept/backdrop_night.png, codex-image-gen, 4:1), 4096 x 1024,
    unique UVs on the backdrop card; the material is unlit (KHR_materials_unlit), colour only"""
    im = Image.open(os.path.join(ROOT, "blender", "art", "z03", "alive", "concept", "backdrop_night.png")).convert("RGB")
    W, H = im.size
    if W < 4 * H:                                   # codex returned 3:1: crop sky and foreground to 4:1 (keeps the spire tips)
        h = W // 4
        top = min(round(H * 0.055), H - h)
        im = im.crop((0, top, W, top + h))
    a = np.asarray(im.resize((4096, 1024), Image.LANCZOS), dtype=np.float32) / 255.0
    save("backdrop_night", "col", a)
    return {"tile_m": None, "unique": True, "src": "alive/concept/backdrop_night.png", "size": [4096, 1024]}


SETS = {
    "floor_rubber": lambda: floor_set("floor_rubber", N=2048, seed=1205, puddles=0.10, damp=0.38, lanes=HALL_LANES),
    "floor_vest": lambda: floor_set("floor_vest", N=1024, seed=1307, puddles=0.24, damp=0.62, lanes=VEST_LANES),
    "fibreglass_wall": fibreglass_wall, "shell_white": shell_white, "steel_teal": steel_teal,
    "composite_black": composite_black, "concrete": concrete, "hazard_stripes": hazard_stripes,
    "screens": screens, "counter_atlas": counter,
    "floor_paint": floor_paint,                      # T-012: after floor_rubber (reads its ORM.R)
    "stall_atlas": stall,                            # T-013: Board Island noodle stall (menu, lantern, sign, kitchen)
    "frp_grime": frp_grime,                          # T-014: wall-foot grime band (after fibreglass_wall)
    "banner": banner,                                # T-014: chevron banners
    "backdrop_night": backdrop,                      # T-014: night panorama behind the hull rim windows
}

if __name__ == "__main__":
    want = sys.argv[1:] or list(SETS)
    mp = os.path.join(OUT, "sets.json")
    meta = json.load(open(mp))
    for k in want:
        meta[k] = SETS[k]()
        files = sorted(f for f in os.listdir(OUT) if f.startswith(k + "_") and f[len(k) + 1:-4] in ("col", "nrm", "orm", "emi"))
        meta[k]["files"] = files
        print(k, meta[k])
    if "floor_rubber" in want or "floor_vest" in want:
        meta["floor_wet"] = floor_wet()
        print("floor_wet", meta["floor_wet"])
    json.dump(meta, open(mp, "w"), indent=1)
