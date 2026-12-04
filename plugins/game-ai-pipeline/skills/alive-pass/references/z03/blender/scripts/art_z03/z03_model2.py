"""ART-Z03 phase 2b: second modelling pass (called by ART-Z03_build.run after z03_model.run).

    Great Board legs (GB-COF/COR/CIF/CIR)  moulded off-white columns: rounded section, steel plinth, proud
                                           hazard-stripe sleeve, panel joints, service panel with vent and pull tab
    Jack-leg casings (C-JL326, C-JL304)    ribbed teal-grey casing: corner angles, ribs at 0.3 m, stiffener bands
                                           every 3 m, floor flange with bolts, hazard sleeve (326), turquoise LED
                                           pressure bar meter and stroke roller counter (zone.md)
    Bucket top station (V-BKT)             slotted off-white housing: kerb, panelled body, corner posts, louvre
                                           bands on four sides, cap lip
    Board soffit (GB-V1 at +5.0)           two rows of recessed downlights over the walk-under
Same conventions as z03_model.py (MB builder, a03_* objects in the zone collections, replaced greybox parked).
"""
import math

import bpy
from mathutils import Matrix, Vector

import bc_lib
from z03_model import MB, P

B = None


def rec(i):
    """build.json record by id (any section)"""
    for v in B.BUILD.values():
        if isinstance(v, list):
            for r in v:
                if isinstance(r, dict) and r.get("id") == i:
                    return r
    raise KeyError(i)


def frame(x, y, z, rot_deg=0.0):
    return Matrix.Translation(P(x, y, z)) @ Matrix.Rotation(bc_lib.rot_z_for(rot_deg), 4, "Z")


def frame_quad(footprint, z):
    """local frame of a 4-point plan footprint: origin at the centre (base z), X along edge 0-1, Y along 0-3"""
    p = [P(x, y, z) for x, y in footprint]
    c = sum(p, Vector()) / 4
    ex, ey = (p[1] - p[0]), (p[3] - p[0])
    X = ex.normalized()
    Y = (ey - X * ey.dot(X)).normalized()
    M = Matrix((X, Y, Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = c
    return M, ex.length, ey.length


def at(M, x=0.0, y=0.0, z=0.0):
    m = M.copy()
    m.translation = M @ Vector((x, y, z))
    return m


def rounded_rect(hx, hy, r, segs=4):
    """CCW outline of a rectangle (half sizes hx, hy) with corner radius r"""
    out = []
    for cx, cy, a0 in ((hx - r, -hy + r, -90), (hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def prism(mb, M, outline, z0, z1, key, top=None, bottom=None):
    """extrude a convex local outline between z0 and z1; top / bottom cap keys (None = open)"""
    lo = [M @ Vector((x, y, z0)) for x, y in outline]
    hi = [M @ Vector((x, y, z1)) for x, y in outline]
    mid = M @ Vector((0, 0, (z0 + z1) / 2))
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        mb.face([lo[i], lo[j], hi[j], hi[i]], key, inside=mid)
    if top:
        mb.face(hi, top, inside=mid)
    if bottom:
        mb.face(list(reversed(lo)), bottom, inside=mid)


def ring(mb, M, outer, inner, z, key, up=True):
    """flat ring between two outlines with the same point count at height z, facing up or down"""
    o = [M @ Vector((x, y, z)) for x, y in outer]
    i_ = [M @ Vector((x, y, z)) for x, y in inner]
    ref = M @ Vector((0, 0, z + (1 if up else -1)))
    n = len(outer)
    for a in range(n):
        b = (a + 1) % n
        mb.face([o[a], o[b], i_[b], i_[a]], key, toward=ref)


# ------------------------------------------------------------------ Great Board legs


def build_board_legs():
    mb = MB()
    n = 0
    for lid in ("GB-COF", "GB-COR", "GB-CIF", "GB-CIR"):
        r = rec(lid)
        x, y = r["pos"]
        z0, z1 = r["base_z"], r["top_z"]
        hx, hy = r["size_m"][0] / 2, r["size_m"][1] / 2
        M = frame(x, y, z0, r.get("rot_deg", 0.0))
        core = rounded_rect(hx, hy, 0.14)
        sleeve = rounded_rect(hx + 0.025, hy + 0.025, 0.16)
        plinth = rounded_rect(hx + 0.07, hy + 0.07, 0.2)
        prism(mb, M, plinth, 0.0, 0.05, "steel_dark", top="steel_dark")
        prism(mb, M, sleeve, 0.05, 1.15, "hazard_stripes")
        ring(mb, M, sleeve, core, 1.15, "composite_black")
        prism(mb, M, core, 0.05, z1 - z0, "shell_white", top="shell_white")
        # panel joints: dark bands 2 mm proud, 15 mm tall
        for zj in (2.4, 4.8, 16.3):
            if zj < z1 - z0:
                prism(mb, M, rounded_rect(hx + 0.002, hy + 0.002, 0.142), zj, zj + 0.015, "composite_black")
        # service panel on the front face (local -Y), vent slats, latch, orange pull tab
        f = -hy - 0.004
        mb.box(at(M, 0, f + 0.002, 1.45), (0.52, 0.008, 1.1), "shell_white", base=True)
        for k in range(7):
            mb.box(at(M, 0, f - 0.004, 2.18 + k * 0.045), (0.34, 0.012, 0.018), "composite_black", base=True)
        mb.box(at(M, 0.2, f - 0.008, 1.62), (0.06, 0.02, 0.1), "orange", base=True)
        for zz in (1.5, 2.48):
            mb.box(at(M, -0.23, f - 0.004, zz), (0.03, 0.01, 0.06), "steel_dark", base=True)
        ob = bpy.data.objects.get(f"z03_structure_{lid}")
        if ob:
            B.park(ob)
        n += 1
    mb.obj("a03_board_legs", "Z03_structure", smooth_angle=35, weld=True)
    B.log(f"board legs: {n}")

# ------------------------------------------------------------------ jack-leg casings


def jack_leg(mb, jid, face_toward, sleeve):
    r = rec(jid)
    x, y = r["pos"]
    z0, z1 = r["base_z"], r["top_z"]
    s = r["size_m"][0]
    M = frame(x, y, 0.0, r.get("rot_deg", 0.0))
    h = s / 2
    core = h - 0.06
    mb.box(at(M, 0, 0, z0), (2 * core, 2 * core, z1 - z0), "steel_teal", base=True)
    # corner angles and ribs every ~0.3 m on each face (full height)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(at(M, sx * (h - 0.06), sy * (h - 0.06), z0), (0.12, 0.12, z1 - z0), "steel_teal", base=True)
    nr = max(1, int(round(2 * core / 0.3)) - 1)
    for i in range(nr):
        t = -core + 2 * core * (i + 1) / (nr + 1)
        for (px, py, w, d) in ((t, -h + 0.03, 0.04, 0.06), (t, h - 0.03, 0.04, 0.06),
                               (-h + 0.03, t, 0.06, 0.04), (h - 0.03, t, 0.06, 0.04)):
            mb.box(at(M, px, py, z0), (w, d, z1 - z0), "steel_teal", base=True)
    # stiffener bands every 3 m from the hall floor (and below it in the well)
    zb = math.floor(z0 / 3.0) * 3.0 + 3.0
    while zb < z1 - 0.5:
        if abs(zb) > 0.5:
            mb.box(at(M, 0, 0, zb), (s + 0.03, s + 0.03, 0.12), "steel_teal", base=True)
        zb += 3.0
    if sleeve:
        mb.box(at(M, 0, 0, 0.0), (s + 0.36, s + 0.36, 0.04), "steel_dark", base=True)
        for k in range(-2, 3):
            t = k * (s + 0.2) / 5
            for (px, py) in ((t, -(h + 0.1)), (t, h + 0.1), (-(h + 0.1), t), (h + 0.1, t)):
                mb.cyl(M @ Vector((px, py, 0.04)), M @ Vector((px, py, 0.07)), 0.025, "steel_dark", segs=6)
        mb.box(at(M, 0, 0, 0.04), (s + 0.04, s + 0.04, 1.16), "hazard_stripes", base=True,
               keys={"+z": "composite_black", "-z": None})
    # LED pressure bar meter + stroke roller counter on the face nearest face_toward
    d = (face_toward - P(x, y)).normalized()
    loc = M.to_3x3().inverted() @ d
    if abs(loc.x) > abs(loc.y):
        ax, sign = "x", (1 if loc.x > 0 else -1)
    else:
        ax, sign = "y", (1 if loc.y > 0 else -1)
    off = (h + 0.025) * sign

    def place(along, out, z, size):
        # size given as (width along the face, depth out of the face, height)
        if ax == "y":
            mb.box(at(M, along, off + out * sign, z), (size[0], size[1], size[2]), size[3], base=True)
        else:
            mb.box(at(M, off + out * sign, along, z), (size[1], size[0], size[2]), size[3], base=True)
    place(0.0, 0.0, 1.35, (0.2, 0.05, 1.82, "composite_black"))
    for k in range(10):
        place(0.0, 0.03, 1.4 + k * 0.175, (0.13, 0.012, 0.14, "led_turq" if k < 6 else "steel_dark"))
    place(0.0, 0.0, 1.22 - 0.2, (0.38, 0.1, 0.18, "composite_black"))
    place(0.0, 0.055, 1.07, (0.28, 0.012, 0.08, "paper"))


def build_jack_legs():
    mb = MB()
    esc = rec("V-ESC2")
    jack_leg(mb, "C-JL326", P(*esc["from"]["pos"]), sleeve=True)
    jack_leg(mb, "C-JL304", P(440.5, 276.5), sleeve=False)          # toward the Level Bob rail
    for jid in ("C-JL326", "C-JL304"):
        ob = bpy.data.objects.get(f"z03_structure_{jid}")
        if ob:
            B.park(ob)
    mb.obj("a03_jack_legs", "Z03_structure")
    B.log("jack-leg casings: 2")

# ------------------------------------------------------------------ the Bucket top station


def build_bucket_station():
    r = rec("V-BKT")
    mb = MB()
    M, w, d = frame_quad(r["footprint"], r["base_z"])
    H = r["top_z"] - r["base_z"]
    mb.box(M, (w + 0.06, d + 0.06, 0.12), "steel_dark", base=True)
    mb.box(at(M, z=0.12), (w - 0.04, d - 0.04, H - 0.12), "frp_wall", base=True, keys={"+z": "shell_white"})
    mb.box(at(M, z=H - 0.08), (w + 0.08, d + 0.08, 0.12), "composite_black", base=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(at(M, sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), 0.12), (0.14, 0.14, H - 0.2), "shell_white", base=True)
    # louvre bands: dark recess panel with proud off-white slats (the "slots")
    for side, L in (("-y", w), ("+y", w), ("-x", d), ("+x", d)):
        span = L * 0.7
        nsl = int(span / 0.14)
        for k in range(-1, nsl + 1):
            if k == -1:
                wid, dep, key, t = span, 0.012, "composite_black", 0.0
            else:
                wid, dep, key, t = 0.05, 0.035, "shell_white", -span / 2 + (k + 0.5) * span / nsl
            if side in ("-y", "+y"):
                sg = -1 if side == "-y" else 1
                mb.box(at(M, t, sg * (d / 2 - 0.02 + dep / 2), 1.75), (wid, dep, 0.8), key, base=True)
            else:
                sg = -1 if side == "-x" else 1
                mb.box(at(M, sg * (w / 2 - 0.02 + dep / 2), t, 1.75), (dep, wid, 0.8), key, base=True)
    ob = bpy.data.objects.get("z03_volume_V-BKT")
    if ob:
        B.park(ob)
    mb.obj("a03_bucket_station", "Z03_volume")
    B.log("bucket top station")

# ------------------------------------------------------------------ Board soffit downlights


def build_board_soffit():
    r = rec("GB-V1")
    M, w, d = frame_quad(r["footprint"], r["base_z"])
    if d > w:                                       # make X the long axis
        M = M @ Matrix.Rotation(math.radians(90), 4, "Z")
        w, d = d, w
    mb = MB()
    n = 0
    for row in (-0.6, 0.6):
        for k in range(10):
            x = -w / 2 + w * (k + 0.5) / 10
            c = M @ Vector((x, row * d / 2.4, 0.0))
            mb.cyl(c + Vector((0, 0, -0.035)), c + Vector((0, 0, 0.0)), 0.17, "composite_black", segs=16)
            mb.cyl(c + Vector((0, 0, -0.042)), c + Vector((0, 0, -0.035)), 0.12, "lamp_white", segs=16)
            n += 1
    mb.obj("a03_board_soffit", "Z03_structure")
    B.log(f"board soffit downlights: {n}")


def run(build_module):
    global B
    B = build_module
    build_board_legs()
    build_jack_legs()
    build_bucket_station()
    build_board_soffit()
