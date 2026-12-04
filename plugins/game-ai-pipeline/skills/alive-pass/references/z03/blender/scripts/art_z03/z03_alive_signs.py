"""ART-Z03 alive pass (T-012): overhead wayfinding signs, column wraps and painted floor markings, after
alive/concept/hanging_signs.png and the zone 03 concept views (V1_1 background signs, V2_1 / V2_2 columns, S-36 box,
floor chevrons and zone stencils).

Called by ART-Z03_build.run() after z03_alive_props.run(). Objects:

    a03_signs_hanging  (Z03_roof: the roof cutaway layer, like the ceiling kit they hang from; not AO-baked)
                       HANGING: black sign housings, 3.6 x 0.72 m, with an emissive cyan glyph face (signs atlas cells
                       face0..face5, tex_gen.SIGN_FACES) on the side toward the view they serve, off-white end caps with
                       vents and an orange tag, a top rail and two steel rods with orange collars up to the roof
                       structure. Only the glyph face is emissive (pool-light rule D T-010.3): housing, back, caps, rods
                       and rail are not.
    a03_column_wraps   (Z03_structure, AO-baked) the 12 frame columns (r155 / r195 lines): an off-white ID box on the
                       flange that faces the concourse (black-on-white label C-<bearing> / D-<bearing> from the signs
                       atlas on the unlit twin signs_print, a vent, an orange tag, a hazard band and a cyan LED bar),
                       and a dashed teal LED strip up the shaft above it; the UR-R riser pillar gets the S-36 box of
                       concept V2. The hazard guards at the column bases are z03_model.build_columns' (raised to 1.6 m).
    a03_floor_paint    (Z03_surface) chevron arrow groups and zone stencils (frame + hall glyphs) as flat polygons
                       lifted PAINT_LIFT above the floor found by a downward ray (no decal system), on floor_paint: worn
                       white paint whose ORM.R is the hall wetness (wet_tex at export, T-006 water film), UVs projected
                       exactly like the floor_rubber plates under it (4.8 m tile, rotated -222 deg).

Clearance: a BVH of the zone's evaluated geometry above +1.0 m (kit instances included, CHECKS excluded) built after
the ceiling kit, the counter and the props. A hanging sign is placed only if its housing keeps SIGN_CLEAR from all of
it, the pool-light point (face centre + 0.6 m along the face normal) keeps POOL_CLEAR from walls / the Board / anything,
and each rod, cast straight up from the rail, first meets roof structure (HOST: trusses, ceiling frame, roof deck,
deck soffits) with ROD_CLEAR of free air along its length (no duct, tray, AC unit, LED fixture, Board or catwalk).
A failed spot is retried at small shifts along and across the sign; every result is logged. Column boxes / LED dashes
are checked the same way against everything but the column itself. Floor markings sample the floor under their
polygon corners: every ray must land on floor_rubber within 2 cm of the marking's floor level, with nothing above it.
Frame: Blender world (X = plan x, Y = 800 - plan y, Z up).
"""
import math
import re

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import z03_materials as zm
import z03_shapes as S
from z03_glyphs import GLYPHS
from z03_model import MB, P

B = None

# ------------------------------------------------------------------ layout

# hanging signs: id, plan (x, y), plan point the glyph face turns toward, glyph face cell, housing bottom z (m)
HANGING = [
    ("HS-10", (473.5, 297.5), (452.5, 299.8), 0, 4.3),     # v1 mid-ground, between the Board's inner legs and the counter
    ("HS-1", (483.5, 288.5), (452.5, 299.8), 1, 4.45),     # v1 background row (concept V1_1 left-centre), avenue head
    ("HS-2", (490.5, 291.5), (452.5, 299.8), 4, 4.45),
    ("HS-3", (497.5, 295.0), (452.5, 299.8), 3, 4.45),     # L: Long Steps
    ("HS-4", (470.0, 258.0), (447.9, 298.2), 2, 4.45),     # v2 right: C, escalator court
    ("HS-5", (482.0, 264.0), (447.9, 298.2), 5, 4.45),     # v2 right under the Board end (concept V2 "3 >")
    ("HS-6", (441.0, 262.0), (447.9, 298.2), 1, 4.45),     # v2 left
    ("HS-7", (458.0, 246.0), (447.9, 298.2), 4, 4.45),     # v2 centre, far
    ("HS-8", (449.5, 304.0), (437.6, 321.1), 0, 4.45),     # paid side of the gate line, toward the vestibule
    ("HS-9", (476.0, 236.0), (445.0, 292.0), 2, 4.45),     # escalator court, toward the north_esc approach
]
SIGN_L, SIGN_D, SIGN_H = 4.2, 0.22, 0.84                    # housing length, depth, height
FACE_W, FACE_H = 4.14, 0.69                                 # glyph face (6:1, the atlas strips)
ROD_X = 1.5
SIGN_CLEAR = 0.8                                            # housing to any other geometry
POOL_CLEAR = 3.0                                            # pool-light point (face + 0.6 m) to any geometry
ROD_CLEAR = 0.12
ROD_MAX = 14.0
HOST = re.compile(r"^(a03_trusses|a03_ceil_frame|z03_structure_RF|z03_surface_S-RF|z03_surface_S-(GAL|SO4|ST4|SO-RF|ST-RF|RAM10|LAND)|"
                  r"z03_structure_(BOOTH-RF|GB-RF6))")
SHIFTS = [(0.0, 0.0), (0.6, 0.0), (-0.6, 0.0), (1.2, 0.0), (-1.2, 0.0), (0.0, 1.0), (0.0, -1.0), (1.8, 0.0), (-1.8, 0.0),
          (0.6, 1.0), (-0.6, 1.0), (0.6, -1.0), (-0.6, -1.0), (2.4, 0.0), (-2.4, 0.0), (0.0, 2.0), (0.0, -2.0)]

# column ID boxes: label prefix per frame-column line; box bottom heights tried in order
COL_LINES = {"C155": "C", "C195": "D"}
BOX_W, BOX_H, BOX_D = 0.62, 1.3, 0.24
BOX_Z = [2.5, 4.1, 5.6, 8.6]                                # 8.6: above the +8 Station Office block (C-303)
LED_DASH, LED_PITCH, LED_TOP = 0.35, 0.47, 8.2
GUARD_TOP = 1.64                                            # z03_model.build_columns guard + cap
URR = ("z03_structure_C-URR", "S-36", (447.9, 298.2), 4.0)  # riser pillar, label, viewer (v2), box bottom

# floor markings. Chevron groups: plan (x, y), plan point they point toward, count. Stencils: plan (x, y), plan point
# the glyph tops face (away from the reader), glyphs (tex_gen.GLYPHS keys)
CHEVRONS = [
    ((445.0, 291.2), (440.5, 309.0), 3),    # v2 foreground (concept V2_2): back to the gates / link B
    ((464.5, 298.6), (490.0, 296.0), 3),    # v1 foreground: along the concourse toward the avenue / L
    ((474.5, 283.5), (478.0, 250.0), 3),    # under the Board toward the escalator court (link C), 3.6 m off WF-6
    ((452.6, 267.5), (465.0, 247.0), 3),    # nave toward the escalators
    ((485.2, 294.4), (493.0, 303.0), 2),    # avenue head toward the Long Steps
]
STENCILS = [
    ((442.0, 284.0), (442.0, 250.0), ["XI", "LAM"]),       # v2 mid-left (concept V2_2)
    ((454.4, 281.6), (454.4, 250.0), ["TAU", "DIA"]),      # v2 mid-right, beside the UR-R pillar
    ((470.0, 302.4), (500.0, 302.4), ["GAM", "LAM"]),      # v1 mid-ground
    ((481.5, 247.0), (500.0, 214.0), ["PERP", "PI"]),      # escalator court
]
PAINT_LIFT = 0.003
PAINT = "floor_paint"
FLOOR_UV_ROT = -(312 - 90)                                  # ART-Z03_build.do_surfaces: floor grid square to b312

OBST = None
OBST_NAMES = []


def log(*a):
    B.log("signs:", *a)


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def W3(x, y, z):
    return P(x, y, z)

# ------------------------------------------------------------------ obstacles


def build_obstacles(z0=1.0, z1=17.8):
    """BVH of every evaluated mesh (kit instances included) of the zone area above z0, with a name per triangle"""
    global OBST, OBST_NAMES
    skip = set()
    chk = bpy.data.collections.get("CHECKS")
    if chk:
        skip.add(chk.name)
        skip |= {c.name for c in chk.children_recursive}
    lo = Vector((405.0, 800.0 - 340.0, z0))
    hi = Vector((530.0, 800.0 - 190.0, z1))
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, names, nobj = [], [], [], 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        src = inst.parent.original if (inst.is_instance and inst.parent) else ob.original
        if src.name.startswith("a03_signs") or src.name.startswith("a03_column_wraps") or src.name.startswith("a03_floor_paint"):
            continue
        if any(c.name in skip for c in src.users_collection):
            continue
        M = inst.matrix_world.copy()
        bb = [M @ Vector(c) for c in ob.bound_box]
        if (max(p.x for p in bb) < lo.x or min(p.x for p in bb) > hi.x or max(p.y for p in bb) < lo.y or
                min(p.y for p in bb) > hi.y or max(p.z for p in bb) < lo.z or min(p.z for p in bb) > hi.z):
            continue
        me = ob.data
        if not me or not me.polygons:
            continue
        me.calc_loop_triangles()
        base = len(verts)
        verts.extend(M @ v.co for v in me.vertices)
        tris.extend(tuple(base + i for i in t.vertices) for t in me.loop_triangles)
        names.extend([src.name] * len(me.loop_triangles))
        nobj += 1
    OBST = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    OBST_NAMES = names
    log(f"obstacle BVH: {nobj} meshes, {len(tris)} triangles above +{z0}")


def near(co, dist, ignore=None):
    """(distance, name) of the nearest obstacle within dist of co, skipping names matching ignore; None if clear"""
    best = None
    for loc, nrm, idx, d in OBST.find_nearest_range(co, dist):
        nm = OBST_NAMES[idx]
        if ignore and ignore(nm):
            continue
        if best is None or d < best[0]:
            best = (d, nm)
    return best

# ------------------------------------------------------------------ hanging signs


def sign_frame(x, y, toward, z_mid, shift=(0.0, 0.0)):
    """X along the sign, Y = glyph-face normal (toward the viewer point), Z up; shift = (along, across) in m"""
    c = P(x, y, z_mid)
    n = P(*toward, z_mid) - c
    n.z = 0
    n.normalize()
    xa = n.cross(Vector((0, 0, 1))).normalized()       # viewer's left when facing the sign... any horizontal axis
    c = c + xa * shift[0] + n * shift[1]
    M = Matrix((xa, n, Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = c
    return M


def check_sign(M):
    """None if the sign fits at M, else the reason; on success also returns the two rod tops (host hits)"""
    R = M.to_3x3()
    # housing + caps volume, sampled
    for i in range(-7, 8):
        for k in (-0.4, 0.0, 0.45):
            p = M @ Vector((i * (SIGN_L / 2 + 0.3) / 7, 0, k))
            h = near(p, SIGN_CLEAR)
            if h:
                return f"housing {h[0]:.2f} m from {h[1]}", None
    pool = M @ Vector((0, SIGN_D / 2 + 0.6, 0))
    h = near(pool, POOL_CLEAR)
    if h:
        return f"pool point {h[0]:.2f} m from {h[1]}", None
    tops = []
    for sx in (-ROD_X, ROD_X):
        a = M @ Vector((sx, 0, SIGN_H / 2 + 0.07))
        loc, nrm, idx, d = OBST.ray_cast(a, Vector((0, 0, 1)), ROD_MAX)
        if loc is None:
            return "rod finds no roof within 14 m", None
        nm = OBST_NAMES[idx]
        if not HOST.match(nm):
            return f"rod meets {nm} at +{loc.z:.2f}", None
        n = int((d - 0.25) / 0.25)
        for j in range(1, n):
            q = a + Vector((0, 0, j * 0.25))
            hh = near(q, ROD_CLEAR)
            if hh:
                return f"rod passes {hh[1]} {hh[0]:.2f} m at +{q.z:.2f}", None
        tops.append((a, loc, nm))
    return None, tops


def cap(mb, M, sx):
    """off-white end cap (moulded), vent and orange tag on its front, at local x = sx * (SIGN_L / 2 + 0.14)"""
    x = sx * (SIGN_L / 2 + 0.14)
    Mc = S.at(M, x, 0, -0.48)
    S.soft_box(mb, Mc, 0.14, 0.17, 0.0, 0.96, 0.03, "shell_white", rt=0.03, rb=0.03, bottom="shell_white")
    F = S.face_frame(M, (x, 0.17, 0.0), (-1, 0, 0), (0, 0, 1))
    S.vent(mb, F, 0.0, 0.06, 0.17, 0.38, 5)
    S.plate(mb, F, 0.0, -0.31, 0.05, 0.1, 0.0, 0.006, "orange")


def build_sign(mb, M, face, tops):
    mb.box(M, (SIGN_L, SIGN_D, SIGN_H), "composite_black")
    F = S.face_frame(M, (0, SIGN_D / 2, 0), (-1, 0, 0), (0, 0, 1))      # viewer's right = -X seen from +Y
    meta = zm.SETS["signs"]
    Wpx, Hpx = meta["size"]
    x0, y0, x1, y1 = meta["cells"][f"face{face}"]
    u0, u1, vb, vt = x0 / Wpx, x1 / Wpx, 1 - y1 / Hpx, 1 - y0 / Hpx
    q = lambda u, v: F @ Vector((u, v, 0.002))
    mb.face([q(-FACE_W / 2, -FACE_H / 2), q(FACE_W / 2, -FACE_H / 2), q(FACE_W / 2, FACE_H / 2), q(-FACE_W / 2, FACE_H / 2)],
            "signs", toward=F @ Vector((0, 0, 1)), uv=[(u0, vb), (u1, vb), (u1, vt), (u0, vt)])
    for sx in (-1, 1):
        cap(mb, M, sx)
    top = SIGN_H / 2
    mb.beam(M @ Vector((-ROD_X - 0.25, 0, top + 0.03)), M @ Vector((ROD_X + 0.25, 0, top + 0.03)), 0.08, 0.06, "steel_dark")
    for a, loc, nm in tops:
        base = a.copy()
        mb.box(Matrix.Translation(base - Vector((0, 0, 0.01))) @ M.to_3x3().to_4x4(), (0.12, 0.12, 0.06), "steel_dark")
        mb.cyl(base, loc - Vector((0, 0, 0.02)), 0.022, "steel_dark", segs=6)
        mb.cyl(base + Vector((0, 0, 0.22)), base + Vector((0, 0, 0.3)), 0.034, "orange", segs=8)
        mb.box(Matrix.Translation(loc - Vector((0, 0, 0.012))) @ M.to_3x3().to_4x4(), (0.16, 0.16, 0.02), "steel_dark")


def build_hanging():
    mb = MB()
    placed, rods = [], []
    for sid, (x, y), toward, face, zb in HANGING:
        z_mid = zb + SIGN_H / 2
        why = None
        for sh in SHIFTS:
            M = sign_frame(x, y, toward, z_mid, sh)
            why, tops = check_sign(M)
            if not why:
                build_sign(mb, M, face, tops)
                c = M.translation
                rl = [round(t[1].z - t[0].z, 2) for t in tops]
                placed.append(sid)
                rods.append(f"{sid} @ {c.x:.2f},{800 - c.y:.2f} (shift {sh[0]:+.1f}/{sh[1]:+.1f}) face{face} z {zb:.2f}-"
                            f"{zb + SIGN_H:.2f} rods {rl} m to {sorted({t[2] for t in tops})}")
                break
            log(f"{sid} shift {sh}: {why}")
        else:
            log(f"{sid} NOT PLACED: {why}")
    for r in rods:
        log("hanging", r)
    ob = mb.obj("a03_signs_hanging", "Z03_roof")
    log(f"hanging signs placed {len(placed)}/{len(HANGING)}, tris {tri_count(ob.data)}")
    return len(placed), tri_count(ob.data)

# ------------------------------------------------------------------ column wraps


def col_frame(x, y, z0):
    """z03_model.build_columns' radial frame: X tangential, Y toward the drum centre"""
    rad = (Vector((600, 400, 0)) - P(x, y)).normalized()
    rad.z = 0
    rad.normalize()
    tan = rad.cross(Vector((0, 0, 1)))
    M = Matrix((tan, rad, Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = P(x, y, z0)
    return M


def clear_box(F, u, v, w, h, d, ignore):
    """sample a w x h x d slab on face frame F (centre u, v, from the face out to d); (dist, name) of a clash or None"""
    for i in range(-2, 3):
        for j in range(-3, 4):
            for k in (0.06, d / 2, d):          # from 6 cm out: a wall flush with the flange face is fine
                p = F @ Vector((u + i * w / 4, v + j * h / 6, k))
                hh = near(p, 0.04, ignore)
                if hh:
                    return hh
    return None


def id_box(mb, F, zb, label, w=BOX_W, h=BOX_H, d=BOX_D):
    """off-white ID box on face frame F (u across, v = height, +Z out), bottom at zb: label, vent, tag, hazard band, LED"""
    S.plate(mb, F, 0.0, zb + h / 2, w, h, 0.0, d, "shell_white", r=0.03)
    F2 = S.at(F, 0, 0, d)
    meta = zm.SETS["signs"]
    Wpx, Hpx = meta["size"]
    x0, y0, x1, y1 = meta["cells"]["id:" + label]
    u0, u1, vb, vt = x0 / Wpx, x1 / Wpx, 1 - y1 / Hpx, 1 - y0 / Hpx
    lw, lh = w * 0.8, w * 0.4
    lu, lv = -0.035, zb + h - 0.08 - lh / 2
    q = lambda u, v: F2 @ Vector((u, v, 0.003))
    mb.face([q(lu - lw / 2, lv - lh / 2), q(lu + lw / 2, lv - lh / 2), q(lu + lw / 2, lv + lh / 2), q(lu - lw / 2, lv + lh / 2)],
            "signs_print", toward=F2 @ Vector((0, 0, 1)), uv=[(u0, vb), (u1, vb), (u1, vt), (u0, vt)])
    S.vent(mb, F2, -0.035, zb + h * 0.42, w * 0.6, h * 0.2, 4)
    S.panel_outline(mb, F2, -0.035, zb + h * 0.42, w * 0.68, h * 0.3)
    S.plate(mb, F2, w / 2 - 0.05, zb + h * 0.55, 0.045, h * 0.55, 0.0, 0.012, "led_turq")
    q2 = lambda u, v: F2 @ Vector((u, v, 0.002))
    hb0, hb1 = zb + 0.04, zb + 0.24
    mb.face([q2(-w / 2 + 0.03, hb0), q2(w / 2 - 0.03, hb0), q2(w / 2 - 0.03, hb1), q2(-w / 2 + 0.03, hb1)], "hazard_stripes",
            toward=F2 @ Vector((0, 0, 1)))


def build_column_wraps():
    mb = MB()
    n_box, n_dash, notes = 0, 0, []
    own = lambda nm: nm == "a03_columns"
    for s in B.BUILD["structure"]:
        m = re.match(r"(C155|C195)-(\d+)$", s["id"])
        if s["kind"] != "column" or not m:
            continue
        x, y = s["pos"]
        M = col_frame(x, y, s["base_z"])
        sd = 1.0 if m.group(1) == "C195" else -1.0              # concourse side: toward the drum for r195, away for r155
        F = S.face_frame(M, (0, sd * 0.30, 0), (-sd, 0, 0), (0, 0, 1))
        label = f"{COL_LINES[m.group(1)]}-{m.group(2)}"
        zb = None
        for z in BOX_Z:
            hh = clear_box(F, 0.0, z + BOX_H / 2, BOX_W, BOX_H, BOX_D + 0.02, own)
            if not hh:
                zb = z
                break
            notes.append(f"{label} box at +{z}: {hh[1]} {hh[0]:.2f} m")
        if zb is None:
            notes.append(f"{label}: no clear box height")
            continue
        id_box(mb, F, zb, label)
        n_box += 1
        v = zb + BOX_H + 0.25
        top = max(LED_TOP, v + 3.0)
        while v + LED_DASH <= top:
            if not clear_box(F, 0.0, v + LED_DASH / 2, 0.06, LED_DASH, 0.03, own):
                S.plate(mb, F, 0.0, v + LED_DASH / 2, 0.045, LED_DASH, 0.0, 0.015, "led_turq")
                n_dash += 1
            v += LED_PITCH
        notes.append(f"{label} box +{zb:.1f}")
    # S-36 on the UR-R riser pillar (concept V2): its largest vertical face toward the v2 viewer
    ob = bpy.data.objects.get(URR[0])
    if ob:
        Mw = ob.matrix_world
        N3 = Mw.to_3x3().inverted_safe().transposed()
        view = P(*URR[2], 0)
        best = None
        for p in ob.data.polygons:
            nn = (N3 @ p.normal).normalized()
            if abs(nn.z) > 0.2:
                continue
            c = Mw @ p.center
            to = view - c
            to.z = 0
            score = p.area * nn.dot(to.normalized())
            if best is None or score > best[0]:
                best = (score, c, nn, p.area)
        _, c, nn, area = best
        right = (-nn).cross(Vector((0, 0, 1))).normalized()                     # viewer's right, facing the face
        Fm = Matrix((right, Vector((0, 0, 1)), nn)).transposed().to_4x4()
        Fm.translation = Vector((c.x, c.y, 0.0))
        ign = lambda nm: nm == URR[0]
        hh = clear_box(Fm, 0.0, URR[3] + 0.8, 0.7, 1.6, 0.28, ign)
        if hh:
            notes.append(f"S-36 box clash {hh[1]} {hh[0]:.2f} m")
        else:
            id_box(mb, Fm, URR[3], URR[1], w=0.72, h=1.6, d=0.28)
            n_box += 1
            notes.append(f"S-36 box on {URR[0]} face area {area:.2f} m2, +{URR[3]:.1f}")
    ob = mb.obj("a03_column_wraps", "Z03_structure")
    log(f"column wraps: {n_box} ID boxes, {n_dash} LED dashes, tris {tri_count(ob.data)}; " + "; ".join(notes))
    return n_box, tri_count(ob.data)

# ------------------------------------------------------------------ floor markings


def floor_hit(x, y, z_ref=None):
    """(z, material key, object name) of the first surface under plan (x, y) cast down from +2.2"""
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, idx, ob, _ = bpy.context.scene.ray_cast(dg, P(x, y, 2.2), Vector((0, 0, -1)), distance=3.0)
    if not hit:
        return None
    key = None
    if ob.type == "MESH" and ob.data.polygons and idx < len(ob.data.polygons):
        mi = ob.data.polygons[idx].material_index
        if mi < len(ob.data.materials) and ob.data.materials[mi]:
            key = ob.data.materials[mi].get("z03a_key")
    return loc.z, key, ob.name


def paint_ok(pts2):
    """all plan points on floor_rubber at one level with nothing standing above; (ok, z, reason)"""
    zs = []
    for x, y in pts2:
        h = floor_hit(x, y)
        if h is None:
            return False, 0.0, f"no floor at {x:.2f},{y:.2f}"
        z, key, nm = h
        if key != "floor_rubber" or abs(z) > 0.05:
            return False, 0.0, f"{nm} ({key}) at +{z:.3f} over {x:.2f},{y:.2f}"
        zs.append(z)
    if max(zs) - min(zs) > 0.02:
        return False, 0.0, f"floor not level ({min(zs):.3f}..{max(zs):.3f})"
    return True, max(zs), ""


def plan_frame(c, toward):
    """2D frame: origin c, f = unit vector toward `toward`, l = left of f (plan coordinates)"""
    f = Vector((toward[0] - c[0], toward[1] - c[1]))
    f.normalize()
    return Vector(c), f, Vector((-f.y, f.x))


def paint_quads(mb, quads, z):
    for q in quads:
        mb.face([P(p.x, p.y, z + PAINT_LIFT) for p in q], PAINT, toward=P(q[0].x, q[0].y, z + 1))


def chevron_quads(o, f, l, n, a=0.75, t=0.3, gap=0.62):
    """n chevrons pointing along f, each two arm quads sharing the tip edge (no overlap); a = arm reach, t = thickness"""
    out = []
    for k in range(n):
        tip = o + f * (k * gap - (n - 1) * gap / 2 + a / 2)
        L = lambda u, v: tip + f * u + l * v
        out.append([L(0, 0), L(-t, 0), L(-a - t, a), L(-a, a)])
        out.append([L(0, 0), L(-a, -a), L(-a - t, -a), L(-t, 0)])
    return out


def seg_quad(a, b, w):
    d = (b - a)
    if d.length < 1e-6:
        return None
    d.normalize()
    nn = Vector((-d.y, d.x)) * w / 2
    a2, b2 = a - d * w * 0.35, b + d * w * 0.35
    return [a2 - nn, b2 - nn, b2 + nn, a2 + nn]


def stencil_quads(o, f, l, glyphs, W=2.6, H=1.3, frame_t=0.1, stroke=0.13):
    """zone stencil: rectangular frame (4 butt-jointed bars) and hall glyphs (tex_gen.GLYPHS strokes, slanted) inside;
    reader stands on the -f side: glyph 'up' is +f, the reader's right is -l"""
    r = -l
    out = []
    P2 = lambda u, v: o + r * u + f * v
    hw, hh = W / 2, H / 2
    out.append([P2(-hw, -hh), P2(hw, -hh), P2(hw, -hh + frame_t), P2(-hw, -hh + frame_t)])
    out.append([P2(-hw, hh - frame_t), P2(hw, hh - frame_t), P2(hw, hh), P2(-hw, hh)])
    out.append([P2(-hw, -hh + frame_t), P2(-hw + frame_t, -hh + frame_t), P2(-hw + frame_t, hh - frame_t), P2(-hw, hh - frame_t)])
    out.append([P2(hw - frame_t, -hh + frame_t), P2(hw, -hh + frame_t), P2(hw, hh - frame_t), P2(hw - frame_t, hh - frame_t)])
    gh, gw = H * 0.56, H * 0.56 * 0.72
    total = len(glyphs) * gw + (len(glyphs) - 1) * gh * 0.3
    u = -total / 2
    for g in glyphs:
        for pl in GLYPHS[g]:
            pts = [P2(u + x * gw + 0.2 * y * gh, -gh / 2 + y * gh) for x, y in pl]
            for a, b in zip(pts[:-1], pts[1:]):
                q = seg_quad(a, b, stroke)
                if q:
                    out.append(q)
        u += gw + gh * 0.3
    return out


def build_floor_paint():
    mb = MB()
    done, notes = 0, []
    items = [("chev", c, t, n) for c, t, n in CHEVRONS] + [("sten", c, t, g) for c, t, g in STENCILS]
    for kind, c, t, arg in items:
        o, f, l = plan_frame(c, t)
        quads = chevron_quads(o, f, l, arg) if kind == "chev" else stencil_quads(o, f, l, arg)
        corners = [p for q in quads for p in q]
        ok, z, why = paint_ok([(p.x, p.y) for p in corners])
        if not ok:
            notes.append(f"{kind} {c}: SKIPPED {why}")
            continue
        paint_quads(mb, quads, z)
        done += 1
        notes.append(f"{kind} {c} quads {len(quads)} floor +{z:.3f}")
    ob = mb.obj("a03_floor_paint", "Z03_surface")
    zm.uv_project(ob, "world", rot_deg=FLOOR_UV_ROT)        # same 4.8 m world mapping as the floor_rubber plates
    log(f"floor paint: {done}/{len(items)} markings, tris {tri_count(ob.data)}, lift {PAINT_LIFT * 1000:.0f} mm; " + "; ".join(notes))
    return done, tri_count(ob.data)

# ------------------------------------------------------------------ run


def run(build_module):
    global B
    B = build_module
    build_obstacles()
    n_sign, t_sign = build_hanging()
    n_box, t_box = build_column_wraps()
    n_paint, t_paint = build_floor_paint()
    log(f"added triangles: hanging signs {t_sign}, column wraps {t_box}, floor paint {t_paint}, total {t_sign + t_box + t_paint}")
