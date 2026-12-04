"""ART-Z03: procedural PBR textures for the zone 03 art pass (plain Python: numpy + Pillow, no Blender).

    python3 blender/scripts/art_z03/tex_gen.py            # writes blender/art/z03/tex/*.png
    python3 blender/scripts/art_z03/tex_gen.py floor_rubber board_face   # only these sets

Every tiling set is seamless (FFT noise, wrap-around gradients, features laid on an integer grid).
Per set:  <name>_col.png (sRGB base colour, RGBA when the set has a cut-out alpha)
          <name>_nrm.png (tangent-space normal, OpenGL +Y, as glTF expects)
          <name>_orm.png (R occlusion = 1, G roughness, B metallic: the glTF metallicRoughness layout)
          <name>_emi.png (emissive colour, only for lit sets)
The tile size in metres of each set is in MATERIALS (art_z03/materials.json, written here) and is what the
Blender pass uses to scale the UVs. Palette follows zones/03-ticket-hall/zone.md "Materials".
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "blender", "art", "z03", "tex")
RNG = np.random.default_rng(303)

# ------------------------------------------------------------------ helpers


def srgb(c):
    """'#rrggbb' or (r, g, b) 0-255 -> float array 0..1 (sRGB, stays sRGB: written straight to PNG)"""
    if isinstance(c, str):
        c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return np.array(c, dtype=np.float32) / 255.0


def fbm(n, beta=2.0, lo=2, hi=None, seed=None, m=None):
    """seamless n x m fractal noise (power spectrum 1/f^beta, band lo..hi cycles per tile), normalised 0..1"""
    m = m or n
    rng = np.random.default_rng(seed) if seed is not None else RNG
    w = rng.standard_normal((n, m))
    F = np.fft.fft2(w)
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.fftfreq(m)[None, :] * m
    f = np.sqrt(fx * fx + fy * fy)
    filt = np.where(f > 0, 1.0 / np.maximum(f, 1e-6) ** (beta / 2), 0.0)
    filt[f < lo] = 0
    if hi:
        filt[f > hi] *= np.exp(-(f[f > hi] - hi) / max(hi * 0.25, 1))
    r = np.real(np.fft.ifft2(F * filt))
    r -= r.min()
    return (r / max(r.max(), 1e-9)).astype(np.float32)


def normal_from_height(h, strength):
    """h: height 0..1 (rows top->bottom). OpenGL tangent space: +U right, +V up (= row - 1)."""
    du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5
    nx, ny, nz = -du * strength, -dv * strength, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / l, ny / l, nz / l], axis=-1)
    return n * 0.5 + 0.5


def blur(a, r):
    """seamless box-ish blur via FFT gaussian (r in px)"""
    if r <= 0:
        return a
    n, m = a.shape[:2]
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(m)[None, :]
    g = np.exp(-2 * (math.pi ** 2) * (r ** 2) * (fx * fx + fy * fy))
    if a.ndim == 2:
        return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)
    return np.stack([np.real(np.fft.ifft2(np.fft.fft2(a[..., i]) * g)) for i in range(a.shape[2])], -1).astype(np.float32)


def lerp(a, b, t):
    t = np.asarray(t, dtype=np.float32)
    if t.ndim == 2 and (np.ndim(a) == 3 or np.ndim(b) == 3):
        t = t[..., None]
    return a + (b - a) * t


def grid_coords(n, m=None):
    m = m or n
    y, x = np.mgrid[0:n, 0:m].astype(np.float32)
    return x, y


def disc_field(n, pitch, radius, offset_rows=False, m=None):
    """height field of domes on a grid (pitch px, integer count per tile), 0..1"""
    m = m or n
    x, y = grid_coords(n, m)
    cy = (y / pitch) % 1.0
    row = np.floor(y / pitch)
    xx = x / pitch + (0.5 * (row % 2) if offset_rows else 0)
    cx = xx % 1.0
    d = np.sqrt((cx - 0.5) ** 2 + (cy - 0.5) ** 2) * pitch
    return np.clip(1 - (d / radius) ** 2, 0, 1) ** 0.5


def save(name, kind, arr, mode=None):
    os.makedirs(OUT, exist_ok=True)
    a = np.clip(arr, 0, 1)
    a = (a * 255 + 0.5).astype(np.uint8)
    if a.ndim == 2:
        im = Image.fromarray(a, "L")
    elif a.shape[2] == 4:
        im = Image.fromarray(a, "RGBA")
    else:
        im = Image.fromarray(a, "RGB")
    if mode:
        im = im.convert(mode)
    p = os.path.join(OUT, f"{name}_{kind}.png")
    im.save(p, optimize=True)
    return p


def orm(rough, metal=None):
    r = np.asarray(rough, dtype=np.float32)
    mt = np.zeros_like(r) if metal is None else np.broadcast_to(np.asarray(metal, dtype=np.float32), r.shape)
    return np.stack([np.ones_like(r), r, mt], -1)


def tint(base, var, amt):
    """base colour (3,) * (1 + amt*(var-0.5))"""
    return base[None, None, :] * (1 + amt * (var[..., None] - 0.5))


def font(size, bold=True, mono=False):
    cands = (["/System/Library/Fonts/Menlo.ttc"] if mono else []) + [
        "/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Avenir Next Condensed.ttc"]
    for c in cands:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size, index=1 if bold else 0)
            except Exception:
                try:
                    return ImageFont.truetype(c, size)
                except Exception:
                    pass
    return ImageFont.load_default()

# ------------------------------------------------------------------ sets
# each returns its material record (tile size, constants) for materials.json


def floor_rubber(name="floor_rubber", wet=False, grates=False):
    """black studded rubber tiles 1.2 m (2 x 2 per texture tile, 2.4 m), patched squares in a bluer black"""
    N = 1024
    tile_px = N // 2
    x, y = grid_coords(N)
    studs = disc_field(N, N / 48, 6.2, offset_rows=True)          # 50 mm pitch
    seam = ((x % tile_px) < 2) | ((y % tile_px) < 2)
    big = fbm(N, 2.2, 1, 24, seed=11)
    fine = fbm(N, 1.0, 64, None, seed=12)
    scuff = np.clip((fbm(N, 2.6, 2, 40, seed=13) - 0.55) * 3, 0, 1)
    base = srgb((30, 32, 36))
    col = tint(base, big, 0.5)
    # per-tile tone + one bluer patched tile
    tx, ty = (x // tile_px).astype(int), (y // tile_px).astype(int)
    tone = np.array([[1.0, 0.96], [1.03, 0.985]], dtype=np.float32)[ty, tx]
    col *= tone[..., None]
    patch = (tx == 1) & (ty == 0)
    col[patch] = col[patch] * np.array([0.95, 0.98, 1.07], dtype=np.float32)
    col = lerp(col, srgb((70, 70, 72))[None, None, :] * (0.8 + 0.4 * fine[..., None]), scuff * 0.35)
    col *= (1 - 0.25 * studs)[..., None] * 0 + 1
    col = col * (1 + 0.18 * studs[..., None])                       # stud tops catch a touch more light
    col[seam] *= 0.45
    h = studs * 0.6 + fine * 0.05 - seam * 0.6
    rough = 0.72 - 0.12 * studs + 0.1 * scuff + 0.05 * (fine - 0.5)
    if grates:
        # slotted drainage grate band across each 1.2 m tile (0.3 m wide)
        band = ((y % tile_px) > tile_px * 0.35) & ((y % tile_px) < tile_px * 0.6)
        slots = band & (((x % 16) < 9))
        frame = band & ~slots
        col[band] = srgb((52, 54, 56))
        col[slots] = srgb((8, 8, 9))
        h = np.where(band, 0.15, h)
        h = np.where(slots, -0.6, h)
        rough = np.where(frame, 0.45, rough)
    if wet:
        wetm = np.clip((fbm(N, 2.4, 2, 30, seed=14) - 0.45) * 2.5, 0, 1)
        salt = np.clip((fbm(N, 1.6, 8, 120, seed=15) - 0.7) * 6, 0, 1) * (1 - wetm)
        col = col * (1 - 0.35 * wetm[..., None])
        col = lerp(col, srgb((120, 118, 112))[None, None, :], salt * 0.45)
        rough = rough * (1 - 0.65 * wetm) + 0.1 * salt
    save(name, "col", col)
    save(name, "nrm", normal_from_height(blur(h, 0.7), 6.0))
    save(name, "orm", orm(np.clip(rough, 0.05, 1)))
    return {"tile_m": 2.4, "normal_strength": 1.0}


def vinyl_grey():
    N = 512
    big = fbm(N, 2.2, 1, 20, seed=21)
    speck = (fbm(N, 0.3, 100, None, seed=22) > 0.62).astype(np.float32)
    col = tint(srgb((132, 136, 138)), big, 0.12)
    col = lerp(col, srgb((90, 94, 98))[None, None, :], speck * 0.5)
    save("vinyl_grey", "col", col)
    save("vinyl_grey", "orm", orm(0.55 + 0.1 * big))
    return {"tile_m": 3.0}


def tactile_yellow():
    """matte yellow tactile strip: 6 x 6 truncated domes per 0.6 m"""
    N = 512
    domes = disc_field(N, N / 8, 20)
    domes = np.minimum(domes * 1.4, 1.0)
    wear = np.clip((fbm(N, 2.0, 2, 60, seed=31) - 0.6) * 4, 0, 1)
    col = tint(srgb((228, 178, 24)), fbm(N, 2, 2, 30, seed=32), 0.15)
    col = lerp(col, srgb((140, 136, 120))[None, None, :], wear * 0.5 * (1 - domes))
    col = col * (1 + 0.12 * domes[..., None])
    save("tactile_yellow", "col", col)
    save("tactile_yellow", "nrm", normal_from_height(blur(domes, 1), 8))
    save("tactile_yellow", "orm", orm(0.7 - 0.15 * domes))
    return {"tile_m": 0.6}


def fibreglass_wall():
    """off-white moulded shell panels 1.2 x 2.4 m with rounded seams: 4 x 4 panels per 4.8 x 9.6 m tile,
    subtle per-panel tone (a few newer, cooler panels), two vent grilles with faint grime below them"""
    W, H = 1024, 2048
    x, y = grid_coords(H, W)
    pw, ph = W // 4, H // 4                    # 1.2 m x 2.4 m panels
    sy = (y % ph) / ph
    gx = np.minimum(x % pw, pw - x % pw)
    gy = np.minimum(y % ph, ph - y % ph)
    seam_h = np.clip(np.minimum(gx, gy) / 6.0, 0, 1) ** 0.5
    px_, py_ = (x // pw).astype(int), (y // ph).astype(int)
    rnd = np.random.default_rng(41).random((4, 4))
    tone = rnd[py_, px_]
    base = np.broadcast_to(srgb((228, 226, 219)), (H, W, 3)).copy()
    cool = np.broadcast_to(srgb((224, 228, 231)), (H, W, 3))
    col = lerp(base, cool, (tone > 0.8).astype(np.float32) * 0.8)
    col *= (0.985 + 0.03 * tone)[..., None]
    n1 = fbm(H, 2.0, 2, 60, seed=42, m=W)
    col *= (0.975 + 0.05 * n1)[..., None]
    vent = np.zeros((H, W), np.float32)
    grime = np.zeros((H, W), np.float32)
    for (i, j) in [(0, 1), (2, 3)]:
        x0, y0 = j * pw + pw * 0.3, i * ph + ph * 0.12
        inx = (x > x0) & (x < x0 + pw * 0.4)
        iny = (y > y0) & (y < y0 + ph * 0.05)
        vent[inx & iny & (((y - y0) % 8) < 4)] = 1
        streak = inx & (y > y0 + ph * 0.05) & (y < y0 + ph * 0.45)
        fall = np.clip(1 - (y - (y0 + ph * 0.05)) / (ph * 0.4), 0, 1)
        grime += streak * fall * (0.3 + 0.7 * fbm(H, 1.0, 30, 200, seed=43 + j, m=W))
    grime = blur(grime, 4)
    foot = np.clip(1 - (1 - sy) * 10, 0, 1) * 0.15 * n1
    dirt = np.clip(grime * 0.35 + foot, 0, 1)
    col = lerp(col, srgb((160, 154, 142))[None, None, :], dirt * 0.5)
    col[vent > 0] = srgb((46, 48, 50))
    col *= (0.6 + 0.4 * seam_h)[..., None]
    h = seam_h * 0.8 - vent * 0.5 + n1 * 0.03
    rough = 0.42 + 0.2 * dirt + 0.1 * (1 - seam_h)
    save("fibreglass_wall", "col", col)
    save("fibreglass_wall", "nrm", normal_from_height(blur(h, 1.0), 5))
    save("fibreglass_wall", "orm", orm(rough))
    return {"tile_m": [4.8, 9.6]}


def shell_white():
    """kit shells: clean moulded off-white, orange-peel micro normal"""
    N = 512
    n1 = fbm(N, 2.0, 2, 40, seed=51)
    peel = fbm(N, 1.0, 40, 160, seed=52)
    col = tint(srgb((232, 230, 222)), n1, 0.06)
    save("shell_white", "col", col)
    save("shell_white", "nrm", normal_from_height(peel, 0.8))
    save("shell_white", "orm", orm(0.38 + 0.1 * n1))
    return {"tile_m": 1.0}


def steel_teal():
    """teal-grey painted ribbed steel, worn bright at the edges of ribs"""
    N = 512                                    # 2 m tile
    x, y = grid_coords(N)
    rib = (np.sin(x / N * 2 * math.pi * 20) * 0.5 + 0.5) ** 6       # 20 ribs per 2 m (vertical)
    n1 = fbm(N, 2.1, 2, 50, seed=61)
    chips = np.clip((fbm(N, 1.2, 20, 200, seed=62) - 0.72) * 8, 0, 1)
    col = tint(srgb((86, 110, 112)), n1, 0.2)
    bare = srgb((150, 152, 150))
    col = lerp(col, bare[None, None, :] * (0.8 + 0.3 * n1[..., None]), chips)
    rough = 0.5 + 0.15 * n1 - 0.2 * chips
    save("steel_teal", "col", col)
    save("steel_teal", "nrm", normal_from_height(rib * 0.7 + chips * -0.2, 3))
    save("steel_teal", "orm", orm(rough, chips * 0.9))
    return {"tile_m": 2.0}


def composite_black():
    N = 512
    n1 = fbm(N, 2.0, 2, 40, seed=71)
    grain = fbm(N, 0.8, 60, None, seed=72)
    scuff = np.clip((fbm(N, 2.4, 2, 30, seed=73) - 0.6) * 3, 0, 1)
    col = tint(srgb((24, 25, 27)), n1, 0.3)
    col = lerp(col, srgb((70, 70, 72))[None, None, :], scuff * 0.4)
    save("composite_black", "col", col)
    save("composite_black", "nrm", normal_from_height(grain, 0.6))
    save("composite_black", "orm", orm(0.62 + 0.12 * scuff))
    return {"tile_m": 1.0}


def hazard_stripes():
    """yellow-black 45 deg stripes, 0.1 m bands, chipped to grey primer"""
    N = 512                                    # 0.8 m tile -> 8 bands of yellow + 8 black along the diagonal
    x, y = grid_coords(N)
    band = (((x + y) / (N / 4)) % 1.0) < 0.5
    chips = np.clip((fbm(N, 1.3, 10, 180, seed=81) - 0.7) * 7, 0, 1)
    n1 = fbm(N, 2, 2, 40, seed=82)
    yel = srgb((232, 182, 22))
    blk = srgb((26, 26, 28))
    col = np.where(band[..., None], yel, blk) * (0.94 + 0.12 * n1[..., None])
    col = lerp(col, srgb((128, 128, 124))[None, None, :], chips * 0.85)
    save("hazard_stripes", "col", col)
    save("hazard_stripes", "nrm", normal_from_height(-chips * 0.4, 2))
    save("hazard_stripes", "orm", orm(0.6 + 0.1 * chips))
    return {"tile_m": 0.8}


def paint_yellow():
    N = 256
    chips = np.clip((fbm(N, 1.3, 6, 90, seed=91) - 0.74) * 8, 0, 1)
    n1 = fbm(N, 2, 2, 30, seed=92)
    col = tint(srgb((230, 180, 20)), n1, 0.08)
    col = lerp(col, srgb((120, 120, 116))[None, None, :], chips * 0.8)
    save("paint_yellow", "col", col)
    save("paint_yellow", "orm", orm(0.55 + 0.15 * chips))
    return {"tile_m": 1.0}


def grating():
    """galvanised steel bar grating: bearing bars 33 mm, cross bars 100 mm, alpha cut-out"""
    N = 512                                    # 1 m tile
    x, y = grid_coords(N)
    bear = (x % (N / 30)) < 2.4                # 30 bars per metre
    cross = (y % (N / 10)) < 3.0               # 10 per metre
    solid = bear | cross
    n1 = fbm(N, 1.8, 2, 60, seed=101)
    col = tint(srgb((150, 154, 156)), n1, 0.25)
    col = np.concatenate([col, solid[..., None].astype(np.float32)], -1)
    h = bear * 1.0 + cross * 0.6
    save("grating", "col", col)
    save("grating", "nrm", normal_from_height(blur(h.astype(np.float32), 0.8), 4))
    save("grating", "orm", orm(0.45 + 0.2 * n1, 0.8))
    return {"tile_m": 1.0, "alpha": "MASK"}


def aluminium_ribbed():
    """escalator steps / treads: ribbed aluminium, ribs along V"""
    N = 512                                    # 0.4 m tile
    x, y = grid_coords(N)
    rib = (np.sin(x / N * 2 * math.pi * 48) * 0.5 + 0.5) ** 2
    n1 = fbm(N, 1.5, 2, 80, seed=111)
    col = tint(srgb((176, 180, 184)), n1, 0.12) * (0.75 + 0.25 * rib[..., None])
    save("aluminium_ribbed", "col", col)
    save("aluminium_ribbed", "nrm", normal_from_height(rib, 4))
    save("aluminium_ribbed", "orm", orm(0.32 + 0.12 * n1, 1.0))
    return {"tile_m": 0.4}


def steel_dark():
    N = 256
    n1 = fbm(N, 1.6, 2, 60, seed=121)
    col = tint(srgb((62, 66, 70)), n1, 0.25)
    save("steel_dark", "col", col)
    save("steel_dark", "orm", orm(0.45 + 0.2 * n1, 0.6))
    return {"tile_m": 1.0}


def roof_deck():
    """trapezoidal steel roof deck seen from below, pale teal-grey"""
    N = 512                                    # 2 m tile, ribs along V (0.25 m pitch)
    x, y = grid_coords(N)
    t = (x % (N / 8)) / (N / 8)
    prof = np.clip(np.minimum(t, 1 - t) * 6 - 0.6, 0, 1)
    n1 = fbm(N, 2, 2, 40, seed=131)
    col = tint(srgb((150, 162, 164)), n1, 0.15) * (0.7 + 0.3 * prof[..., None])
    save("roof_deck", "col", col)
    save("roof_deck", "nrm", normal_from_height(blur(prof, 2), 6))
    save("roof_deck", "orm", orm(0.55 + 0.1 * n1, 0.3))
    return {"tile_m": 2.0}


def ceiling_panels():
    N = 512                                    # 2.4 m tile, 0.6 m acoustic tiles
    x, y = grid_coords(N)
    p = N / 4
    seam = ((x % p) < 2) | ((y % p) < 2)
    perf = (disc_field(N, N / 64, 1.6) > 0.2) & ~seam
    n1 = fbm(N, 2, 2, 30, seed=141)
    col = tint(srgb((214, 214, 208)), n1, 0.06)
    col[perf] *= 0.8
    col[seam] = srgb((120, 124, 126))
    save("ceiling_panels", "col", col)
    save("ceiling_panels", "nrm", normal_from_height(-seam.astype(np.float32) * 0.6 - perf * 0.2, 3))
    save("ceiling_panels", "orm", orm(0.85 * np.ones((N, N), np.float32)))
    return {"tile_m": 2.4}


def concrete():
    N = 512                                    # 4 m tile
    n1 = fbm(N, 2.2, 1, 60, seed=151)
    n2 = fbm(N, 0.9, 30, None, seed=152)
    pores = (fbm(N, 0.4, 120, None, seed=153) > 0.68).astype(np.float32)
    col = tint(srgb((120, 122, 122)), n1, 0.3) * (0.93 + 0.07 * n2[..., None])
    col *= (1 - 0.3 * pores)[..., None]
    save("concrete", "col", col)
    save("concrete", "nrm", normal_from_height(n2 * 0.5 - pores * 0.3, 1.5))
    save("concrete", "orm", orm(0.85 + 0.1 * n1))
    return {"tile_m": 4.0}


def glass_hex():
    """hex laminated glass: thin black hex mullion lines (opaque) on clear glass (alpha low).
    Non-square tile: 4 hex columns x 4 rows; u tile 2.4 m, v tile 2.4 * 0.866 m."""
    W = 512
    dx = W / 4
    dy = dx * math.sqrt(3) / 2
    H = int(round(4 * dy))
    x, y = grid_coords(H, W)
    d1 = np.full((H, W), 1e9, np.float32)
    d2 = np.full((H, W), 1e9, np.float32)
    for j in range(-1, 6):
        for i in range(-1, 6):
            px = i * dx + (0.5 * dx if j % 2 else 0)
            py = j * dy
            d = np.sqrt((x - px) ** 2 + (y - py) ** 2)
            d2 = np.minimum(d2, np.maximum(d, d1))
            d1 = np.minimum(d1, d)
    edge = (d2 - d1) < 4.0
    line = edge.astype(np.float32)
    rgb = np.where(line[..., None] > 0, srgb((18, 18, 20)), srgb((206, 222, 228)))
    alpha = 0.18 + 0.82 * line
    col = np.concatenate([rgb, alpha[..., None]], -1)
    save("glass_hex", "col", col)
    save("glass_hex", "orm", orm(0.06 + 0.5 * line))
    return {"tile_m": [2.4, round(2.4 * H / W, 4)], "alpha": "BLEND"}


# ------------------------------------------------------------------ unique sheets


DEST = [("CRAWLER 7  WEST GATE", "06:40", "ON TIME"), ("CLIMBER 2  TETHER UP", "06:55", "BOARDING"),
        ("VTOL 3  SOUTH PAD", "07:10", "DELAYED"), ("CRAWLER 4  FROSTFIRE", "07:25", "ON TIME"),
        ("BALLOON RELEASE  B-2", "07:30", "WIND 12"), ("CLIMBER 5  TETHER UP", "07:40", "ON TIME"),
        ("CRAWLER 9  ORE ROAD", "07:55", "ON TIME"), ("VTOL 1  RIM DECK", "08:05", "ON TIME"),
        ("SHIFT CHIME", "08:00", "B SHIFT"), ("CRAWLER 2  NORRLAND", "08:20", "HOLD"),
        ("CLIMBER 1  TETHER DN", "08:30", "ON TIME"), ("CRAWLER 11  WEST GATE", "08:45", "ON TIME"),
        ("BALLOON RELEASE  B-4", "09:00", "WIND 9"), ("VTOL 4  SOUTH PAD", "09:10", "ON TIME"),
        ("CRAWLER 6  KRASNY", "09:25", "ON TIME"), ("CLIMBER 3  TETHER UP", "09:40", "ON TIME")]


def board_face():
    """The Great Board split-flap face: 40 rows x 32 modules on black, header, turquoise status LED column.
    One texture over the whole face (u across 26 m, v over the 11 m face height)."""
    W, H = 2048, 1024
    im = Image.new("RGB", (W, H), (14, 14, 16))
    em = Image.new("RGB", (W, H), (0, 0, 0))
    d, de = ImageDraw.Draw(im), ImageDraw.Draw(em)
    rows, cols = 40, 64        # 32 flap modules of 2 characters
    top = 40
    rh = (H - top - 8) / rows
    led_w = 46
    cw = (W - led_w - 24) / cols
    f = font(int(rh * 0.92), bold=True, mono=True)
    fh = font(28, bold=True)
    d.rectangle([0, 0, W, top - 6], fill=(26, 26, 28))
    title = "DEPARTURES  /  ARRIVALS          BOREALIS CENTRAL  NW-3          LOCAL 06:38"
    d.text((20, 4), title, font=fh, fill=(236, 232, 220))
    de.text((20, 4), title, font=fh, fill=(90, 88, 80))
    lines = []
    for i in range(rows):
        if i % 10 == 9:
            lines.append("")
        else:
            dst, t, st = DEST[i % len(DEST)]
            hh, mm = divmod(int(t[:2]) * 60 + int(t[3:]) + (i // len(DEST)) * 150, 60)
            plat = f"P{(i * 7) % 9 + 1}"
            lines.append(f" {hh % 24:02d}:{mm:02d}  {dst:<24} {plat:<4} {st:>10}  {'*' if i % 3 == 0 else ' '}"[:cols])
    for r in range(rows):
        y0 = top + r * rh
        txt = lines[r].ljust(cols)
        for c in range(cols):
            x0 = 12 + c * cw
            # flap module: dark card with a hairline split
            d.rectangle([x0 + 2, y0 + 1, x0 + cw - 2, y0 + rh - 1], fill=(30, 30, 33))
            d.line([x0 + 2, y0 + rh / 2, x0 + cw - 2, y0 + rh / 2], fill=(8, 8, 9), width=1)
            ch = txt[c]
            if ch.strip():
                stat = 38 <= c <= 50
                fill = (240, 200, 60) if (stat and ("DELAY" in txt or "HOLD" in txt)) else (236, 234, 226)
                bb = d.textbbox((0, 0), ch, font=f)
                tx = x0 + (cw - (bb[2] - bb[0])) / 2 - bb[0]
                ty = y0 + (rh - (bb[3] - bb[1])) / 2 - bb[1]
                d.text((tx, ty), ch, font=f, fill=fill)
                de.text((tx, ty), ch, font=f, fill=tuple(int(v * 0.35) for v in fill))
        # status LED column at the right
        lx = W - led_w - 6
        on = lines[r].strip() != ""
        lc = (40, 230, 210) if on else (20, 60, 58)
        d.rectangle([lx, y0 + 3, lx + led_w - 8, y0 + rh - 3], fill=lc)
        de.rectangle([lx, y0 + 3, lx + led_w - 8, y0 + rh - 3], fill=lc if on else (0, 0, 0))
    a = np.asarray(im).astype(np.float32) / 255
    save("board_face", "col", a)
    save("board_face", "emi", np.asarray(em).astype(np.float32) / 255)
    save("board_face", "orm", orm(np.full((H, W), 0.35, np.float32)))
    return {"tile_m": None, "unique": True, "emissive_strength": 1.0}


def rivet_wall():
    """Founders' Rivet Wall: old off-white panels, rows of domed rivets each with a stamped aluminium tag"""
    N = 1024                                   # 2 m tile; rivet pitch 0.125 m -> 16 x 16
    x, y = grid_coords(N)
    p = N / 16
    cx, cy = (x % p) / p, (y % p) / p
    d = np.sqrt((cx - 0.5) ** 2 + (cy - 0.3) ** 2) * p
    rivet = np.clip(1 - (d / 7.5) ** 2, 0, 1) ** 0.5
    tag = (np.abs(cx - 0.5) < 0.2) & (np.abs(cy - 0.62) < 0.07)
    seam = (x % (N / 2) < 3) | (y % (N / 2) < 3)
    n1 = fbm(N, 2.0, 2, 50, seed=161)
    aged = srgb((214, 206, 186))
    col = tint(aged, n1, 0.12)
    rub = np.clip(1 - np.abs(y / N - 0.5) * 3, 0, 1)        # rubbed band (repeats per tile: shoulder height set by UV)
    rcol = lerp(np.broadcast_to(srgb((96, 94, 90)), (N, N, 3)), np.broadcast_to(srgb((190, 188, 182)), (N, N, 3)), rub)
    col = np.where((rivet > 0)[..., None], rcol * (0.6 + 0.4 * rivet[..., None]), col)
    col = np.where(tag[..., None], srgb((170, 174, 178)) * (0.85 + 0.2 * n1[..., None]), col)
    col[seam] *= 0.6
    h = rivet * 1.0 + tag * 0.15 - seam * 0.4
    met = np.where(rivet > 0, 0.9, np.where(tag, 0.8, 0.0)).astype(np.float32)
    save("rivet_wall", "col", col)
    save("rivet_wall", "nrm", normal_from_height(blur(h, 0.6), 5))
    save("rivet_wall", "orm", orm(np.where(rivet > 0, 0.35, 0.6).astype(np.float32), met))
    return {"tile_m": 2.0}


def permit_wall():
    """Paper Permit Wall face: black panels, 14 hazard-yellow clip rails, cream slips; REVOKED column; Fah's slip"""
    W, H = 2048, 576                           # 11 m x 3 m
    im = Image.new("RGB", (W, H), (22, 22, 24))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(171)
    rows = 14
    rh = H / rows
    fsm = font(9, bold=True)
    for r in range(rows):
        y = r * rh
        d.rectangle([0, y + rh - 5, W, y + rh - 2], fill=(226, 178, 24))
        xx = 6
        while xx < W - 30:
            w = int(rng.integers(22, 34))
            if rng.random() < 0.85:
                fade = 1 - 0.25 * (1 - r / rows)
                c = tuple(int(v * fade) for v in ((236, 228, 206) if rng.random() < 0.7 else (246, 244, 238)))
                ang = rng.normal(0, 0.03)
                d.rectangle([xx, y + 4, xx + w, y + rh - 6], fill=c)
                for k in range(3):
                    ly = y + 8 + k * 7
                    d.line([xx + 3, ly, xx + w - 4 - rng.integers(0, 8), ly], fill=(110, 110, 120), width=1)
                if rng.random() < 0.15:
                    d.ellipse([xx + w - 14, y + rh - 22, xx + w - 3, y + rh - 11], outline=(170, 40, 40), width=2)
                if 1180 < xx < 1240:   # the Y-2 REVOKED column
                    d.line([xx + 2, y + rh - 10, xx + w - 2, y + 8], fill=(190, 30, 30), width=3)
                    d.text((xx + 2, y + rh / 2 - 6), "REV", font=fsm, fill=(190, 30, 30))
            xx += w + int(rng.integers(3, 8))
    # Fah's slip at eye height: K-17
    fy = H - int(1.6 / 3.0 * H)
    d.rectangle([1400, fy, 1440, fy + rh - 8], fill=(250, 246, 230))
    d.text((1404, fy + 6), "K-17", font=font(11), fill=(30, 30, 40))
    a = np.asarray(im).astype(np.float32) / 255
    save("permit_wall", "col", a)
    save("permit_wall", "orm", orm(np.full((H, W), 0.75, np.float32)))
    return {"tile_m": None, "unique": True}


def floor_target():
    """Level Bob floor target: black plate, concentric turquoise LED rings, crosshair, 7-segment readout"""
    N = 512
    im = Image.new("RGB", (N, N), (14, 15, 16))
    em = Image.new("RGB", (N, N), (0, 0, 0))
    d, de = ImageDraw.Draw(im), ImageDraw.Draw(em)
    c = N / 2
    for i, r in enumerate(range(40, 250, 34)):
        w = 5 if i % 2 == 0 else 3
        col = (40, 230, 210) if i < 4 else (30, 150, 140)
        for dd in (d, de):
            dd.ellipse([c - r, c - r, c + r, c + r], outline=col, width=w)
    for dd in (d, de):
        dd.line([c, 20, c, N - 20], fill=(200, 200, 190), width=2)
        dd.line([20, c, N - 20, c], fill=(200, 200, 190), width=2)
    d.rectangle([c + 60, c + 150, c + 200, c + 200], fill=(4, 4, 4))
    for dd in (d, de):
        dd.text((c + 68, c + 152), "0.02°", font=font(40, mono=True), fill=(40, 230, 210))
    save("floor_target", "col", np.asarray(im).astype(np.float32) / 255)
    save("floor_target", "emi", np.asarray(em).astype(np.float32) / 255)
    save("floor_target", "orm", orm(np.full((N, N), 0.4, np.float32)))
    return {"tile_m": None, "unique": True, "emissive_strength": 2.0}


SIGNS = ["B", "C", "L", "NW-3", "W-3", "S-36"]
SIGN_W, SIGN_H = 2048, 1024
# column ID labels (alive pass T-012): r155 frame columns read C-<bearing>, r195 frame columns D-<bearing>
# (C155-303 and C195-303 share a bearing), the UR-R riser pillar S-36 (concept V2); 16 cells of 256 x 128 px
SIGN_IDS = ["C-303", "C-307", "C-317", "C-321", "C-325", "D-303", "D-307", "D-311", "D-315", "D-319", "D-323", "D-327",
            "S-36"]
# hanging-sign glyph faces (alive pass T-012, after alive/concept/hanging_signs.png and concept view V1_1 / V2_2):
# cyan arrows and hall glyphs on a black panel, 6 strips of 1024 x 170 px (6:1, the 3.6 x 0.6 m sign face)
SIGN_FACES = [
    ["up", "|", "LAM", "TAU", "DIA", "|", "right"],          # concept sheet: up arrow, glyphs, right arrow
    ["left", "|", "XI", "LAM", "SL", "GAM", "|", "txt:B"],     # back toward link B / the gates
    ["txt:C", "|", "PERP", "LAM", "TAU", "|", "up"],         # link C, escalator court
    ["txt:L", "|", "DIA", "GAM", "PERP", "|", "down"],       # link L, Long Steps
    ["plus", "|", "LAM", "ALPHA", "PI", "|", "right"],       # concept V1_1: + glyphs
    ["txt:3", "tri", "|", "XI", "XI", "XI", "|", "left"],    # concept V2_1: 3 > glyphs
]


def sign_cells():
    """atlas cells (x0, y0, x1, y1) in px, y down: the original 4 x 2 grid of 256 px (B C L NW-3 / W-3 S-36 . ticker),
    ID labels right of it, glyph faces in the bottom half"""
    cells = {}
    for i, s in enumerate(SIGNS + ["spare", "ticker"]):
        x, y = (i % 4) * 256, (i // 4) * 256
        cells[s] = [x, y, x + 256, y + 256]
    for i, s in enumerate(SIGN_IDS):
        x, y = 1024 + (i % 4) * 256, (i // 4) * 128
        cells["id:" + s] = [x, y, x + 256, y + 128]
    for i in range(len(SIGN_FACES)):
        x, y = (i % 2) * 1024, 512 + (i // 2) * 170
        cells[f"face{i}"] = [x, y, x + 1024, y + 170]
    return cells


from z03_glyphs import GLYPHS  # noqa: E402  (shared with z03_alive_signs.py: floor stencils)
ARROWS = {"up": 90, "right": 0, "left": 180, "down": 270}


def _sign_face(d, de, box, tokens, cyan, panel):
    """one hanging-sign face: black panel, inner frame, cyan glyphs / arrows / letters; d draws colour, de emission"""
    x0, y0, x1, y1 = box
    W, H = x1 - x0, y1 - y0
    d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=panel)
    d.rectangle([x0 + 6, y0 + 6, x1 - 7, y1 - 7], outline=(38, 44, 48), width=3)
    gh = H * 0.56                          # glyph height
    lw = max(10, int(H * 0.085))           # stroke width
    slant = 0.2
    widths = {"|": 0.35}
    seq = [(t, widths.get(t, 0.62 if t.startswith(("txt:", "tri", "plus")) or t in ARROWS else 0.72)) for t in tokens]
    total = sum(w for _, w in seq) * gh + 0.18 * gh * (len(seq) - 1)
    x = x0 + (W - total) / 2
    cy = y0 + H / 2
    for t, w in seq:
        gw = w * gh
        ox, oy = x, cy + gh / 2               # glyph box bottom-left in px (y down)

        def P(u, v):
            return (ox + u * gw + slant * v * gh, oy - v * gh)
        for dd, col in ((d, cyan), (de, cyan)):
            if t in GLYPHS:
                for pl in GLYPHS[t]:
                    pts = [P(u, v) for u, v in pl]
                    dd.line(pts, fill=col, width=lw, joint="curve")
                    for p in (pts[0], pts[-1]):
                        dd.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=col)
            elif t in ARROWS:
                a = math.radians(ARROWS[t])
                c = (ox + gw / 2, cy)
                ca, sa = math.cos(a), -math.sin(a)

                def R(u, v):
                    return (c[0] + (u * ca - v * sa) * gh / 2, c[1] + (u * sa + v * ca) * gh / 2)
                dd.polygon([R(-0.95, -0.17), R(0.15, -0.17), R(0.15, -0.6), R(0.95, 0.0), R(0.15, 0.6), R(0.15, 0.17),
                            R(-0.95, 0.17)], fill=col)
            elif t == "plus":
                c = (ox + gw / 2, cy)
                dd.rectangle([c[0] - gh * 0.42, c[1] - lw / 2, c[0] + gh * 0.42, c[1] + lw / 2], fill=col)
                dd.rectangle([c[0] - lw / 2, c[1] - gh * 0.42, c[0] + lw / 2, c[1] + gh * 0.42], fill=col)
            elif t == "tri":
                dd.polygon([P(0.15, 0.15), P(0.85, 0.5), P(0.15, 0.85)], fill=col)
            elif t.startswith("txt:"):
                f = font(int(gh * 1.25))
                s = t[4:]
                bb = dd.textbbox((0, 0), s, font=f)
                dd.text((ox + (gw - (bb[2] - bb[0])) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), s, font=f, fill=col)
            elif t == "|":
                dd.rectangle([ox + gw / 2 - 2, cy - gh * 0.55, ox + gw / 2 + 2, cy + gh * 0.55], fill=(18, 92, 86) if dd is d else (10, 50, 46))
        x += gw + 0.18 * gh


def signs():
    """sign atlas, 2048 x 1024 (cells: sign_cells()). Top-left 4 x 2 cells of 256 px: hex plates B / C / L, zone blade
    NW-3 (backlit: its white plate is emissive), door plate W-3, jack-leg serial S-36, spare, ticker text; top-right: 13
    column ID labels (T-012); bottom half: 6 hanging-sign glyph faces (T-012). Unlit cells have no emission; meshes that
    show only unlit cells use the non-emissive twin material signs_print (pool-light rule, D T-010.3)"""
    W, H = SIGN_W, SIGN_H
    cells = sign_cells()
    im = Image.new("RGB", (W, H), (20, 20, 22))
    em = Image.new("RGB", (W, H), (0, 0, 0))
    d, de = ImageDraw.Draw(im), ImageDraw.Draw(em)
    big = font(170)
    for i, s in enumerate(SIGNS):
        cx, cy = (i % 4) * 256 + 128, (i // 4) * 256 + 128
        if i < 3:   # hex link plates: off-white with black letter, yellow-black edge
            pts = [(cx + 118 * math.cos(math.radians(a)), cy + 118 * math.sin(math.radians(a))) for a in range(30, 390, 60)]
            d.polygon(pts, fill=(232, 230, 222), outline=(226, 178, 24), width=10)
            f = big
        else:
            d.rectangle([cx - 124, cy - 70, cx + 124, cy + 70], fill=(232, 230, 222))
            d.rectangle([cx - 124, cy + 50, cx + 124, cy + 70], fill=(240, 110, 20))
            f = font(84)
            if s == "NW-3":    # backlit lightbox: the plate glows, the letters and the orange bar stay dark-ish
                de.rectangle([cx - 124, cy - 70, cx + 124, cy + 50], fill=(78, 82, 80))     # dim: letters must survive bloom
                de.rectangle([cx - 124, cy + 50, cx + 124, cy + 70], fill=(40, 18, 4))
        bb = d.textbbox((0, 0), s, font=f)
        tx, ty = cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1] - (8 if i >= 3 else 0)
        d.text((tx, ty), s, font=f, fill=(20, 20, 22))
        if s == "NW-3":
            de.text((tx, ty), s, font=f, fill=(0, 0, 0))
    # cell 7: turquoise dot-matrix ticker text
    cx, cy = 3 * 256, 256
    d.rectangle([cx, cy, cx + 256, cy + 256], fill=(10, 12, 12))
    tf = font(30, mono=True)
    for k, t in enumerate(["PAID AREA >", "GATES 1-7", "BOARD 39m", "C  RIM MKT", "L  PIT"]):
        for dd in (d, de):
            dd.text((cx + 10, cy + 12 + k * 48), t, font=tf, fill=(40, 230, 210))
    # column ID labels: black on off-white, orange tag, dark border (unlit)
    idf = font(64)
    for s in SIGN_IDS:
        x0, y0, x1, y1 = cells["id:" + s]
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(26, 28, 30))
        d.rectangle([x0 + 5, y0 + 5, x1 - 6, y1 - 6], fill=(232, 230, 222))
        d.rectangle([x0 + 14, y0 + 12, x0 + 50, y0 + 22], fill=(240, 110, 20))
        bb = d.textbbox((0, 0), s, font=idf)
        d.text(((x0 + x1) / 2 - (bb[2] - bb[0]) / 2 - bb[0], (y0 + y1) / 2 + 4 - (bb[3] - bb[1]) / 2 - bb[1]), s, font=idf,
               fill=(18, 18, 20))
    # hanging-sign glyph faces
    cyan, panel = (40, 230, 210), (10, 13, 15)
    for i, toks in enumerate(SIGN_FACES):
        _sign_face(d, de, cells[f"face{i}"], toks, cyan, panel)
    a = np.asarray(im).astype(np.float32) / 255
    save("signs", "col", a)
    save("signs", "emi", np.asarray(em).astype(np.float32) / 255)
    return {"tile_m": None, "unique": True, "size": [W, H], "cells": cells}


SETS = {
    "floor_rubber": lambda: floor_rubber(),
    "floor_vest": lambda: floor_rubber("floor_vest", wet=True, grates=True),
    "vinyl_grey": vinyl_grey, "tactile_yellow": tactile_yellow, "fibreglass_wall": fibreglass_wall,
    "shell_white": shell_white, "steel_teal": steel_teal, "composite_black": composite_black,
    "hazard_stripes": hazard_stripes, "paint_yellow": paint_yellow, "grating": grating,
    "aluminium_ribbed": aluminium_ribbed, "steel_dark": steel_dark, "roof_deck": roof_deck,
    "ceiling_panels": ceiling_panels, "concrete": concrete, "glass_hex": glass_hex,
    "board_face": board_face, "rivet_wall": rivet_wall, "permit_wall": permit_wall,
    "floor_target": floor_target, "signs": signs,
}

if __name__ == "__main__":
    want = sys.argv[1:] or list(SETS)
    mp = os.path.join(OUT, "sets.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    for k in want:
        meta[k] = SETS[k]()
        files = sorted(f for f in os.listdir(OUT) if f.startswith(k + "_") and f[len(k) + 1:-4] in ("col", "nrm", "orm", "emi"))
        meta[k]["files"] = files
        print(k, meta[k])
    json.dump(meta, open(mp, "w"), indent=1)
