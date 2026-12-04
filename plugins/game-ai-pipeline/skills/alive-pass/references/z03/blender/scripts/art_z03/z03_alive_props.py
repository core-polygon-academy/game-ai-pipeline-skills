"""ART-Z03 alive pass (T-011): queue belts, luggage trolleys and luggage, after alive/concept/trolley_cases.png and the
mid-ground clutter of concept view V1_1.

Called by ART-Z03_build.run() after z03_alive_counter.run(). Everything lands in Z03_prop (AO-baked, exported):

    a03_queue_belts   retractable-belt stanchions (black weighted base and post, chrome belt head and cap, orange belt):
                      the 8 gate-line posts PR-STAN-1..8 restyled in place with their 4 lane belts (rows 1-4 belted to
                      5-8, as z03_model built them), and a new zig-zag queue at the Permit Counter (COUNTER_POSTS /
                      COUNTER_BELTS in the W-SO-FACE frame): three switchback lanes A / B / C feeding window 2 and a
                      straight lane at window 3 (window 1 is shuttered, D T-010.2)
    a03_trolleys      the 12 kago-cart placements PR-CART-1..12 rebuilt as loaded luggage trolleys: orange tube frame,
                      black push bar, wire basket, castor wheels; loads of 2-4 cases (ribbed upright suitcases, grey hard
                      cases) with a duffel or a backpack on top (TROLLEY_LOADS, picked per cart)
    a03_luggage       6 stacks of grey hard cases (black corner guards and latches, triangle logo) and 10 loose suitcases
                      by the walls, the Board Island, the gate line and one pile in front of the counter (STACKS / LOOSE),
                      clear of every walk route and crowd path (checked by alive/check_crowd.mjs and walk.mjs)

The crowd queues pc_q2 / pc_q3 in walkable-demo/public/crowd.json run down the middle of the counter lanes (lane centres
LANE_S below), so the people stand between the belts. z03_model.build_props no longer builds PR-STAN / PR-CART.
Frames: wall items use z03_alive_counter.WallFrame (s along the wall centre line, d out toward the concourse); free items
use plan (x, y) and a Blender Z rotation. Every item stands on the floor found by a downward ray (mats, raised floors).
"""
import math

import bpy
from mathutils import Matrix, Vector

import bc_lib
import z03_materials as zm
import z03_shapes as S
from z03_alive_counter import WallFrame
from z03_model import MB, P

B = None
COLL = "Z03_prop"

# ------------------------------------------------------------------ layout

# Permit Counter zig-zag, W-SO-FACE frame (s from the window-1 end, d out of the wall centre line; the face is d 0.1,
# the counter ledge reaches d 0.45). Windows: 1 s 1.0-2.8 (shut), 2 s 5.0-6.8, 3 s 7.6-9.4.
COUNTER_POSTS = {
    "a": (3.25, 1.0), "b": (3.25, 2.8), "c": (3.25, 4.6),          # outer belt of lane C
    "e": (5.35, 1.0), "f": (5.35, 3.3),                             # divider A | B (open at the far end: U-turn)
    "g": (4.3, 1.9), "h": (4.3, 4.6),                               # divider B | C (open at the near end: U-turn)
    "i": (6.45, 1.1), "j": (6.45, 2.85), "k": (6.45, 4.6),          # outer belt of lane A (window 2)
    "m": (7.95, 1.1), "n": (7.95, 3.4), "o": (9.05, 1.1), "p": (9.05, 3.4),   # window-3 lane
}
COUNTER_BELTS = [("a", "b"), ("b", "c"), ("a", "e"), ("e", "f"), ("g", "h"), ("h", "k"), ("i", "j"), ("j", "k"),
                 ("m", "n"), ("o", "p")]
LANE_S = {"A": 5.9, "B": 4.825, "C": 3.775, "W3": 8.5}             # lane centres (crowd.json queue lines)
GATE_BELTS = [(i, i + 4) for i in range(1, 5)]                      # PR-STAN-i (1.2 m before the gate noses) -> i + 4

BELT_Z = 0.9                         # belt centre height; belt 50 mm high
POST_TOP = 1.0

# 6 hard-case stacks of n cases: ("wall", wall id, s, n), ("seg", wall id, segment index, s, n) or ("xy", x, y, rot_deg, n)
STACKS = [
    ("wall", "W-SO-FACE", 10.55, 3),             # counter, between the fascia end and column C155 (s 11.6)
    ("wall", "W-SO-B301", 11.4, 2),              # concourse wall between its window (s 6-9) and the notice board (13.2)
    ("seg", "W-ST-R186", 1, 1.55, 3),            # unpaid vestibule wall, beside TM-7 1 (gate queue side)
    ("seg", "W-ST-R186", 2, 3.95, 2),            # paid side of the gate line, by the west gate end
    ("xy", 450.45, 285.55, 42.0, 3),             # Board Island: west of the UR-R riser pillar (ND-2 stall is east)
    ("xy", 464.55, 305.05, 58.0, 3),             # concourse in front of the counter, east of the v1_family path: the
                                                 # concept V1_1 right-foreground pile, on no route (D T-011.3)
]
# 10 loose cases: same addressing with a kind instead of n, "up" (upright spinner) or "flat" (hard case lying down),
# and for wall items an extra d (m) further out
LOOSE = [
    ("wall", "W-SO-FACE", 9.8, "up", 0.14),     # clear of the window-3 ledge and the end pilaster
    ("wall", "W-SO-FACE", 10.5, "flat", 0.65),   # in front of the counter stack (extra d)
    ("wall", "W-SO-B301", 12.35, "up", 0.0),
    ("seg", "W-ST-R186", 1, 2.35, "up", 0.0),
    ("seg", "W-ST-R186", 2, 4.75, "up", 0.0),
    ("xy", 450.95, 286.75, 70.0, "up"),
    ("xy", 459.55, 287.45, 15.0, "up"),          # with the pod_luggage group at the Board Island
    ("xy", 459.0, 286.85, 35.0, "flat"),
    ("xy", 465.25, 305.75, 30.0, "up"),         # beside the concourse pile
    ("xy", 489.35, 299.75, 120.0, "up"),         # beside the loose avenue trolley PR-CART-12
]
# PR-CART-11 ("loose", R-ESCC) stands on walk route C (Long Steps -> Ram Court) and between it and the crowd path
# nave_r203: its trolley is moved 1.9 m to the nearest clear spot (D T-011.2)
CART_MOVE = {"PR-CART-11": (457.15, 250.55)}
# trolley loads: (items bottom-up, top bag). items: "S" tall upright suitcase, "s" small upright, "H" flat hard case
TROLLEY_LOADS = [
    (["S", "s"], "duffel"),
    (["H", "H", "H"], "backpack"),
    (["S", "s", "H"], "duffel"),
    (["H", "H"], None),
    (["S", "S", "H", "H"], "backpack"),
    (["s", "s"], "duffel"),
]


def log(*a):
    B.log("props:", *a)


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)

# ------------------------------------------------------------------ frames


def floor_z(x, y):
    """floor under plan (x, y): a downward ray from +1.2 (mats, raised vestibule floors); 0 when nothing near 0"""
    dg = bpy.context.evaluated_depsgraph_get()
    o = P(x, y, 1.2)
    hit, loc, *_ = bpy.context.scene.ray_cast(dg, o, Vector((0, 0, -1)), distance=1.5)
    if hit and -0.05 < loc.z < 0.12:
        return loc.z
    return 0.0


def frame_xy(x, y, rot_deg):
    w = P(x, y, 0.0)
    w.z = floor_z(x, y)
    return Matrix.Translation(w) @ Matrix.Rotation(math.radians(rot_deg), 4, "Z")


def frame_wall(F, s, d):
    """item frame against a wall: X along +s, Y out of the wall (item front faces the room)"""
    w = F.W(s, d, 0.0)
    m = Matrix((F.U, F.OUT, Vector((0, 0, 1)))).transposed().to_4x4()
    if m.determinant() < 0:                         # keep it a rotation (X x Y = Z)
        m = Matrix((-F.U, F.OUT, Vector((0, 0, 1)))).transposed().to_4x4()
    plan = Vector((w.x, 800.0 - w.y))
    w.z = floor_z(plan.x, plan.y)
    m.translation = w
    return m


def wall_frame(wid, seg=None):
    w = B.WALLS[wid]
    line = w["line"]
    if seg is not None:
        line = [line[seg], line[seg + 1]]
    return WallFrame(*line), w.get("thickness_m", 0.2) / 2


def place(spec, depth):
    """item frame for a STACKS / LOOSE address; depth = item depth (back 5 cm off the wall face)"""
    if spec[0] == "xy":
        return frame_xy(spec[1], spec[2], spec[3])
    if spec[0] == "wall":
        F, half = wall_frame(spec[1])
        s, extra = spec[2], 0.0
    else:
        F, half = wall_frame(spec[1], spec[2])
        s, extra = spec[3], 0.0
    if isinstance(spec[-1], float):
        extra = spec[-1]
    return frame_wall(F, s, half + 0.05 + depth / 2 + extra)


def pt(M, x, y, z):
    return M @ Vector((x, y, z))


def at(M, x, y, z, rot_deg=0.0):
    return M @ Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(math.radians(rot_deg), 4, "Z")

# ------------------------------------------------------------------ stanchions


def post(mb, c):
    """retractable-belt stanchion at world base point c"""
    z = Vector((0, 0, 1))
    mb.cyl(c, c + z * 0.025, 0.17, "composite_black", segs=16)                          # weighted base
    mb.cyl(c + z * 0.025, c + z * 0.06, 0.17, "composite_black", segs=16, r2=0.05)      # base dome
    mb.cyl(c + z * 0.06, c + z * 0.07, 0.05, "chrome", segs=10, r2=0.032)               # collar
    mb.cyl(c + z * 0.07, c + z * 0.86, 0.031, "composite_black", segs=10, caps=False)   # post
    mb.cyl(c + z * 0.86, c + z * 0.955, 0.042, "chrome", segs=12)                       # belt head
    mb.cyl(c + z * 0.955, c + z * POST_TOP, 0.042, "chrome", segs=12, r2=0.024)         # cap


def belt(mb, a, b):
    """belt from post a to post b (world base points): pulled out of a's head, clipped into b's"""
    a = Vector((a.x, a.y, BELT_Z))
    b = Vector((b.x, b.y, BELT_Z))
    d = (b - a).normalized()
    mb.beam(a + d * 0.04, b - d * 0.05, 0.004, 0.05, "belt_orange")
    mb.beam(b - d * 0.07, b - d * 0.035, 0.012, 0.055, "composite_black")                # end clip


def build_belts():
    mb = MB()
    rows = {r["id"]: r for r in bc_lib.read_placements(zone="03")}
    gate = {i: P(rows[f"PR-STAN-{i}"]["x"], rows[f"PR-STAN-{i}"]["y"], 0.0) for i in range(1, 9)}
    for i, c in gate.items():
        c.z = floor_z(rows[f"PR-STAN-{i}"]["x"], rows[f"PR-STAN-{i}"]["y"])
        post(mb, c)
    for i, j in GATE_BELTS:
        belt(mb, gate[i], gate[j])
    F, _ = wall_frame("W-SO-FACE")
    cp = {}
    for k, (s, d) in COUNTER_POSTS.items():
        c = F.W(s, d, 0.0)
        c.z = floor_z(c.x, 800.0 - c.y)
        cp[k] = c
        post(mb, c)
    for a, b in COUNTER_BELTS:
        belt(mb, cp[a], cp[b])
    ob = mb.obj("a03_queue_belts", COLL)
    log(f"stanchions: gate {len(gate)} posts / {len(GATE_BELTS)} belts restyled, counter {len(cp)} posts / "
        f"{len(COUNTER_BELTS)} belts; lane centres s {LANE_S}")
    return tri_count(ob.data)

# ------------------------------------------------------------------ luggage pieces (frame M: base centre, X right, Y front)


def triangle_logo(mb, F, cx, cy, size, d=0.002):
    """outline triangle (logo) on a face frame F (x right, y up, z out): three thin bars"""
    h = size * math.sqrt(3) / 2
    p = [Vector((cx - size / 2, cy - h / 3, d)), Vector((cx + size / 2, cy - h / 3, d)), Vector((cx, cy + 2 * h / 3, d))]
    n = (F.to_3x3() @ Vector((0, 0, 1))).normalized()
    for a, b in zip(p, p[1:] + p[:1]):
        mb.beam(F @ a, F @ b, size * 0.11, 0.003, "case_logo", up=n)


def hard_case(mb, M, w=0.62, d=0.42, h=0.28, top_logo=True):
    """grey hard case lying flat: moulded shell, lid seam, black corner guards, two latches, handle, triangle logo"""
    S.soft_box(mb, M, w / 2, d / 2, 0.0, h, 0.025, "case_grey", segs=1)
    S.soft_box(mb, M, w / 2 + 0.004, d / 2 + 0.004, h * 0.6, h * 0.6 + 0.014, 0.027, "composite_black", top=None, segs=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(at(M, sx * (w / 2 - 0.016), sy * (d / 2 - 0.016), 0.0), (0.05, 0.05, h + 0.006), "composite_black",
                   base=True, keys={"-z": None})
    Ff = S.face_frame(M, (0, d / 2, 0), (-1, 0, 0), (0, 0, 1))         # front face (+Y): Z out of the face, y up
    for u in (-w * 0.3, w * 0.3):
        S.plate(mb, Ff, u, h * 0.6, 0.05, 0.075, 0.0, 0.016, "composite_black")
    S.plate(mb, Ff, 0, h * 0.6 + 0.045, 0.16, 0.025, 0.0, 0.03, "composite_black")    # handle on the lid
    triangle_logo(mb, Ff, 0, h * 0.27, min(0.12, h * 0.42))
    if top_logo:
        Ft = S.face_frame(M, (0, 0, h), (1, 0, 0), (0, 1, 0))
        triangle_logo(mb, Ft, 0, 0, 0.16)
    if w > 0.5:
        S.plate(mb, Ff, -w * 0.3 + 0.07, h * 0.6, 0.03, 0.03, 0.0, 0.02, "orange")      # orange latch tab


def suitcase(mb, M, w=0.42, d=0.26, h=0.66, shell="case_grey", handle_up=False):
    """upright spinner suitcase: moulded shell with raised ribs front and back, black zip seam, orange stripe, corner
    guards, top handle, telescopic handle, 4 spinner wheels"""
    z0 = 0.07
    S.soft_box(mb, M, w / 2, d / 2, z0, z0 + h, 0.04, shell, segs=2, bottom="composite_black")
    # zip seam around the sides at mid depth: thin black band on the two sides and the top
    for sx in (-1, 1):
        mb.box(at(M, sx * (w / 2 + 0.002), 0.0, z0), (0.008, 0.03, h), "composite_black", base=True, keys={"-z": None})
    mb.box(at(M, 0.0, 0.0, z0 + h - 0.002), (w - 0.06, 0.03, 0.008), "composite_black", base=True, keys={"-z": None})
    for side in (1, -1):
        Ff = S.face_frame(M, (0, side * d / 2, 0), (-side, 0, 0), (0, 0, 1))         # Z out of the face
        for u in (-0.3 * w, -0.1 * w, 0.1 * w):                                                   # shell ribs
            S.plate(mb, Ff, u, z0 + h / 2, 0.035, h - 0.1, 0.0, 0.007, shell)
        S.plate(mb, Ff, w * 0.3, z0 + h / 2, 0.03, h - 0.08, 0.0, 0.004, "orange")              # stripe
        for sx in (-1, 1):                                                                        # corner guards
            S.plate(mb, Ff, sx * (w / 2 - 0.03), z0 + 0.05, 0.06, 0.1, 0.0, 0.01, "composite_black")
    mb.box(at(M, 0.0, 0.0, z0 + h), (0.15, 0.03, 0.025), "composite_black", base=True)           # top handle
    ext = 0.38 if handle_up else 0.04
    for sx in (-1, 1):                                                                            # telescopic handle
        a = pt(M, sx * 0.09, -d / 2 + 0.03, z0 + h - 0.02)
        mb.cyl(a, a + Vector((0, 0, ext)), 0.009, "steel_dark", segs=6, caps=False)
    mb.beam(pt(M, -0.11, -d / 2 + 0.03, z0 + h + ext), pt(M, 0.11, -d / 2 + 0.03, z0 + h + ext), 0.03, 0.025,
            "composite_black")
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = pt(M, sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), 0.035)
            ax = M.to_3x3() @ Vector((0.012, 0, 0))
            mb.cyl(c - ax, c + ax, 0.033, "composite_black", segs=8)
            mb.box(at(M, sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), 0.035), (0.03, 0.03, 0.035), "composite_black",
                   base=True, keys={"-z": None})


def duffel(mb, M, w=0.56, d=0.3, h=0.28):
    """black duffel bag with orange straps and a carry handle"""
    S.soft_box(mb, M, w / 2, d / 2, 0.0, h, 0.11, "cable_black", rt=0.09, rb=0.04, segs=2, tsegs=2,
               bottom="cable_black")
    for u in (-w * 0.27, w * 0.27):
        a, b = pt(M, u, -d / 2 - 0.004, 0.02), pt(M, u, -d / 2 - 0.004, h - 0.07)
        c, e = pt(M, u, d / 2 + 0.004, h - 0.07), pt(M, u, d / 2 + 0.004, 0.02)
        top = pt(M, u, 0.0, h + 0.004)
        for p0, p1 in ((a, b), (b, top), (top, c), (c, e)):
            mb.beam(p0, p1, 0.035, 0.006, "orange", up=(M.to_3x3() @ Vector((1, 0, 0))).normalized().cross(p1 - p0))
    for u in (-0.09, 0.09):
        mb.beam(pt(M, u, 0.0, h - 0.01), pt(M, u * 0.8, 0.0, h + 0.09), 0.03, 0.012, "composite_black")
    mb.beam(pt(M, -0.08, 0.0, h + 0.09), pt(M, 0.08, 0.0, h + 0.09), 0.035, 0.03, "composite_black")


def backpack(mb, M, w=0.34, d=0.22, h=0.46):
    """black backpack lying on its back: body, front pocket, orange zip pulls, top grab loop"""
    S.soft_box(mb, M, w / 2, h / 2, 0.0, d, 0.07, "cable_black", rt=0.05, segs=2, tsegs=2, bottom="cable_black")
    S.soft_box(mb, at(M, 0.0, -0.06, d - 0.02), w / 2 - 0.05, h / 4, 0.0, 0.08, 0.05, "composite_black", rt=0.03,
               segs=2, tsegs=1)
    for u in (-0.05, 0.05):
        mb.box(at(M, u, -0.06 + h / 4, d + 0.05), (0.02, 0.04, 0.01), "orange", base=True)
    mb.beam(pt(M, -0.04, h / 2 - 0.02, d - 0.03), pt(M, 0.04, h / 2 + 0.03, d - 0.03), 0.03, 0.012, "composite_black")

# ------------------------------------------------------------------ trolley


def trolley(mb, M, load, seed):
    """luggage trolley in frame M (X right, +Y toward the push bar, base on the floor), after trolley_cases.png"""
    o = "orange"
    zb, zr = 0.17, 0.45                      # basket floor, top rail
    hx, hy = 0.28, 0.45
    # castors: black tyres with orange hubs, forks
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 0.23, sy * 0.35
            ax = M.to_3x3() @ Vector((0.022, 0, 0))
            c = pt(M, cx, cy, 0.075)
            mb.cyl(c - ax, c + ax, 0.075, "composite_black", segs=12)
            mb.cyl(c - ax * 1.25, c + ax * 1.25, 0.03, o, segs=8)
            mb.box(at(M, cx, cy, 0.075), (0.065, 0.05, zb - 0.075), "steel_dark", base=True, keys={"-z": None})
    # base frame and basket
    for a, b in (((-hx, -hy), (hx, -hy)), ((hx, -hy), (hx, hy)), ((hx, hy), (-hx, hy)), ((-hx, hy), (-hx, -hy))):
        mb.cyl(pt(M, *a, zb), pt(M, *b, zb), 0.02, o, segs=8, caps=False)
    mb.box(at(M, 0, 0, zb - 0.005), (2 * hx - 0.02, 2 * hy - 0.02, 0.01), "grating", base=True)
    for sx in (-1, 1):                                                       # basket sides / front (wire mesh)
        mb.face([pt(M, sx * (hx - 0.01), -hy, zb), pt(M, sx * (hx - 0.01), hy, zb), pt(M, sx * (hx - 0.01), hy, zr),
                 pt(M, sx * (hx - 0.01), -hy, zr)], "grating", toward=pt(M, sx, 0, 0.3))
    mb.face([pt(M, -hx, -hy + 0.01, zb), pt(M, hx, -hy + 0.01, zb), pt(M, hx, -hy + 0.01, zr), pt(M, -hx, -hy + 0.01, zr)],
            "grating", toward=pt(M, 0, -1, 0.3))
    # front uprights + top rail round the basket, rear uprights up to the push bar
    for sx in (-1, 1):
        mb.cyl(pt(M, sx * hx, -hy, zb), pt(M, sx * hx, -hy, zr), 0.018, o, segs=8, caps=False)
        mb.cyl(pt(M, sx * hx, -hy, zr), pt(M, sx * hx, hy, zr), 0.016, o, segs=8, caps=False)
        mb.cyl(pt(M, sx * hx, hy, zb), pt(M, sx * hx, hy + 0.02, 1.0), 0.022, o, segs=8, caps=False)
        mb.cyl(pt(M, sx * hx, hy + 0.02, 1.0), pt(M, sx * (hx - 0.06), hy + 0.04, 1.07), 0.022, o, segs=8, caps=False)
        for zc in (zr, 0.78):                                                # black clamp collars
            mb.cyl(pt(M, sx * hx, hy + 0.02 * (zc - zb) / 0.83, zc - 0.03), pt(M, sx * hx, hy + 0.02 * (zc - zb) / 0.83, zc + 0.03),
                   0.03, "composite_black", segs=8)
    mb.cyl(pt(M, -hx, -hy, zr), pt(M, hx, -hy, zr), 0.016, o, segs=8, caps=False)
    mb.cyl(pt(M, -hx, hy + 0.012, 0.62), pt(M, hx, hy + 0.012, 0.62), 0.014, o, segs=6, caps=False)   # back cross bar
    mb.cyl(pt(M, -(hx - 0.04), hy + 0.04, 1.07), pt(M, hx - 0.04, hy + 0.04, 1.07), 0.03, "composite_black", segs=10)
    # load
    items, bag = load
    z = zb + 0.005
    ups = [it for it in items if it in "Ss"]
    flats = [it for it in items if it == "H"]
    x = -hx + 0.03
    tall = 0.0
    for it in ups:                                                           # upright suitcases side by side
        w, d, h = (0.3, 0.42, 0.62) if it == "S" else (0.22, 0.36, 0.48)
        if x + w > hx - 0.02:
            break
        suitcase(mb, at(M, x + w / 2, -0.02, z - 0.07, 90.0 if seed % 2 else -90.0), w=d, d=w, h=h,
                 shell="case_grey" if (seed + x * 10) % 3 > 0.5 else "composite_black")
        x += w + 0.015
        tall = max(tall, h)
    zf = z if not ups else z + tall + 0.0
    if ups and x < 0:                                                        # room left beside them: one flat case
        pass
    for k, it in enumerate(flats):                                           # flat hard cases stacked (on top of uprights)
        hard_case(mb, at(M, 0.0, -0.03, zf, 90.0 + (4 if k % 2 else -3)), w=0.62 if not ups else 0.6, d=0.42, h=0.24,
                  top_logo=(k == len(flats) - 1))
        zf += 0.24
    top = max(zf, z + tall)
    if bag == "duffel":
        duffel(mb, at(M, 0.0, -0.05, top, 90.0 + (seed % 3 - 1) * 6))
    elif bag == "backpack":
        backpack(mb, at(M, 0.04, -0.04, top, 180.0 + (seed % 3 - 1) * 15))


def build_trolleys():
    mb = MB()
    rows = sorted((r for r in bc_lib.read_placements(zone="03") if r["id"].startswith("PR-CART-")),
                  key=lambda r: int(r["id"].rsplit("-", 1)[1]))
    for k, r in enumerate(rows):
        if r["id"] in CART_MOVE:
            r = dict(r, x=CART_MOVE[r["id"]][0], y=CART_MOVE[r["id"]][1])
        M, _ = bc_lib.placement_box(r)
        M = M.copy()
        M.translation.z = floor_z(r["x"], r["y"])
        trolley(mb, M, TROLLEY_LOADS[k % len(TROLLEY_LOADS)], k)
    ob = mb.obj("a03_trolleys", COLL)
    log(f"trolleys: {len(rows)} at {[r['id'] for r in rows]}")
    return tri_count(ob.data)

# ------------------------------------------------------------------ stacks and loose luggage


def build_luggage():
    mb = MB()
    for k, sp in enumerate(STACKS):
        n = sp[-1]
        M = place(sp, 0.42)
        z = 0.0
        for i in range(n):
            jit = ((k * 7 + i * 3) % 5 - 2) * 2.0                     # a few degrees of untidiness
            dx = ((k + i) % 3 - 1) * 0.015
            hard_case(mb, at(M, dx, 0.0, z, jit), w=0.66, d=0.42, h=0.3, top_logo=(i == n - 1))
            z += 0.3
    for k, sp in enumerate(LOOSE):
        kind = next(v for v in sp[1:] if v in ("up", "flat"))
        if kind == "up":
            M = place(sp, 0.26)
            suitcase(mb, at(M, 0, 0, 0, (k % 3 - 1) * 8.0), shell="composite_black" if k % 4 == 3 else "case_grey",
                     handle_up=(k % 2 == 0))
        else:
            M = place(sp, 0.42)
            hard_case(mb, at(M, 0, 0, 0, 12.0 if k % 2 else -9.0), w=0.6, d=0.4, h=0.24)
    ob = mb.obj("a03_luggage", COLL)
    log(f"luggage: {len(STACKS)} hard-case stacks, {len(LOOSE)} loose cases")
    return tri_count(ob.data)


def footprints():
    """plan (x, y, radius, what) of every new floor item (for the clearance checks)"""
    out = []
    F, _ = wall_frame("W-SO-FACE")
    for k, (s, d) in COUNTER_POSTS.items():
        w = F.W(s, d, 0)
        out.append((round(w.x, 2), round(800 - w.y, 2), 0.17, f"post {k}"))
    for i, sp in enumerate(STACKS):
        M = place(sp, 0.42)
        out.append((round(M.translation.x, 2), round(800 - M.translation.y, 2), 0.4, f"stack {i}"))
    for i, sp in enumerate(LOOSE):
        M = place(sp, 0.3)
        out.append((round(M.translation.x, 2), round(800 - M.translation.y, 2), 0.3, f"loose {i}"))
    for r in bc_lib.read_placements(zone="03"):
        if r["id"].startswith("PR-CART-"):
            x, y = CART_MOVE.get(r["id"], (r["x"], r["y"]))
            out.append((x, y, 0.6, r["id"]))
    return out


def run(build_module):
    global B
    B = build_module
    t_b = build_belts()
    t_t = build_trolleys()
    t_l = build_luggage()
    log(f"added triangles: belts {t_b}, trolleys {t_t}, luggage {t_l}, total {t_b + t_t + t_l}")
