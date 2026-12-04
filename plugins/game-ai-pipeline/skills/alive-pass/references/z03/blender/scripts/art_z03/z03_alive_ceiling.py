"""ART-Z03 alive pass (T-009): the hall ceiling kit, after alive/concept/ceiling_kit.png and the zone 03 concept views.

Called by ART-Z03_build.run() after z03_model3.run(). Everything lands in Z03_roof (the demo's roof layer: hidden by
the roof / ceiling cutaway toggle, not AO-baked) as a03_ceil_* objects:

    a03_ceil_frame      secondary Warren trusses on the mid-bay lines (b298.5 ... b328.5), purlins every PURLIN_M
                        between all truss lines, X bracing in alternate bays (steel_teal)
    a03_ceil_ducts      long tangential ducts (shell_white) with seam bands, trapeze hangers and louvred grilles;
                        cable trays (steel_dark) with cable bundles and hangers
    a03_ceil_ac         AC units hung under the primary trusses about every 12 m: louvred vent faces, fan grille
                        underneath, hanger rods, pipe stubs (one shared mesh, linked instances)
    a03_ceil_led        linear LED fixtures in radial rows on every truss line, LED_Z up over the open floor (LED_Z_HI
                        over the +8 block roofs and decks), on rods to the trusses:
    a03_ceil_down       spot downlights under the primary truss bottom chords: housing + emissive disc (shared mesh)

Placement avoids everything already built: a BVH of the zone's geometry between OBST_Z (Great Board, decks, catwalk,
columns and knee braces, jack legs, walls, UR-O bridges ...) without the roof frames themselves; a piece is dropped
(or a duct / tray run is cut) where it would come within its clearance of that geometry, and a hanging fixture also
needs HEADROOM_M of free air under it, so nothing hangs into a walkable deck or the crowd (all of it is >= 9 m up).
A linear LED that would hang in front of the Great Board's face (BOARD_* keep-out, T-016) goes up under its chord.
Frame: radial about the drum centre, plan P(r, b) = (600 + r sin b, 400 - r cos b); Blender Y = 800 - plan y.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import z03_materials as zm
from z03_model import MB

B = None
COLL = "Z03_roof"

R_IN, R_OUT = 121.0, 239.0          # hall roof between the r120 and r240 ring beams
B_LO, B_HI = 295.0, 330.0           # zone 03 sector (walls W-S295 / W-S330)
PRIMARY = [297.0 + 3 * i for i in range(11)]            # RF-T297 ... RF-T327 (z03_model.build_trusses)
SECONDARY = [298.5 + 3 * i for i in range(11)]          # mid-bay lines, the last one in the b327-330 end bay
CHORD_Z = 16.4                       # primary truss bottom chord underside
SEC_Z0, SEC_Z1 = 16.7, 17.6          # secondary truss: bottom chord underside .. top under the deck (17.6)
PURLIN_Z0, PURLIN_Z1 = 17.36, 17.6
PURLIN_M = 4.0
DUCTS = [140.0, 168.0, 214.0, 226.0]  # tangential duct runs (radius), clear of the r155 / r195 column knee braces
DUCT_W, DUCT_H, DUCT_TOP = 1.2, 0.7, 16.0
TRAYS = [150.0, 162.0, 220.0]
TRAY_W, TRAY_H, TRAY_Z = 0.6, 0.12, 16.0
AC_R = ([132.0, 156.0, 180.0, 204.0, 230.0], [144.0, 170.0, 192.0, 216.0, 236.0])   # even / odd primary trusses: ~12 m stagger
AC_SIZE = (1.4, 1.6, 1.1)            # tangential, radial, height
AC_TOP = 15.95
LED_Z = 9.6                          # linear LED housing centre over the open floor
LED_Z_HI = 12.6                      # ... over the +8 block roofs, the Board decks and the +8 gallery
LED_R = [125.0 + 6.0 * i for i in range(20)]
LED_LEN = 2.4
DOWN_R = [128.0 + 6.0 * i for i in range(19)]
HEADROOM_M = 2.6
OBST_Z = (6.5, 16.38)
# T-016: Great Board keep-out for the linear LEDs. A bar hanging within BOARD_FRONT_M in front of the Board's face (and
# within its width + BOARD_SIDE_M, between BOARD_BELOW_M under the face and its top) reads from the floor as a bar on
# the face; such a bar is hung just under its truss chord instead (LED_TOP_DROP below it), above the Board's silhouette.
BOARD_ROOT = "OO-GB"
BOARD_FRONT_M, BOARD_SIDE_M, BOARD_BELOW_M = 6.0, 1.0, 1.5
LED_TOP_DROP = 0.45

OBST = None
BOARD = None                         # (world -> Board local matrix, face extents (x0, x1, y_front, z0, z1)) or None


def log(*a):
    B.log("ceiling:", *a)

# ------------------------------------------------------------------ radial frame


def W(r, b, z):
    a = math.radians(b)
    return Vector((600.0 + r * math.sin(a), 400.0 + r * math.cos(a), z))


def rad_dir(b):
    a = math.radians(b)
    return Vector((math.sin(a), math.cos(a), 0.0))


def tan_dir(b):
    a = math.radians(b)
    return Vector((math.cos(a), -math.sin(a), 0.0))


def frame(r, b, z, spin=0.0):
    """X tangential (increasing b), Y radial outward, Z up, at (r, b, z); spin turns it about Z (deg)"""
    M = Matrix((tan_dir(b), rad_dir(b), Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = W(r, b, z)
    if spin:
        M = M @ Matrix.Rotation(math.radians(spin), 4, "Z")
    return M

# ------------------------------------------------------------------ obstacles


def _excluded(ob, skip_colls):
    n = ob.name
    if n.startswith(("a03_trusses", "a03_ceil", "z03_structure_RF-", "z03_surface_S-RF-")):
        return True
    return any(c.name in skip_colls for c in ob.users_collection)


def build_obstacles():
    """BVH of every evaluated mesh (kit instances included) that reaches into the hall between OBST_Z, minus the
    roof frames / deck the ceiling kit hangs from and anything parked in CHECKS"""
    global OBST
    skip = set()
    chk = bpy.data.collections.get("CHECKS")
    if chk:
        skip.add(chk.name)
        skip |= {c.name for c in chk.children_recursive}
    pts = [W(r, b, 0) for r in (R_IN - 3, (R_IN + R_OUT) / 2, R_OUT + 3) for b in (B_LO - 1, (B_LO + B_HI) / 2, B_HI + 1)]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), OBST_Z[0]))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), OBST_Z[1]))
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, nobj = [], [], 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        src = inst.parent.original if (inst.is_instance and inst.parent) else ob.original
        if _excluded(src, skip) or (inst.is_instance and _excluded(ob.original, skip)):
            continue
        M = inst.matrix_world.copy()
        bb = [M @ Vector(c) for c in ob.bound_box]
        if (max(p.x for p in bb) < lo.x or min(p.x for p in bb) > hi.x or max(p.y for p in bb) < lo.y or
                min(p.y for p in bb) > hi.y or max(p.z for p in bb) < lo.z or min(p.z for p in bb) > hi.z):
            continue
        me = ob.data
        if not me.polygons:
            continue
        try:
            me.calc_loop_triangles()
        except Exception:
            pass
        base = len(verts)
        verts.extend(M @ v.co for v in me.vertices)
        tris.extend(tuple(base + i for i in t.vertices) for t in me.loop_triangles)
        nobj += 1
    OBST = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    log(f"obstacle BVH: {nobj} meshes, {len(tris)} triangles in z {OBST_Z[0]}..{OBST_Z[1]}")


def free(p, rad):
    return OBST.find_nearest(p, rad)[0] is None


def board_frame():
    """the Great Board face in its root's local frame (front = local -Y): x / z extents of the board_face panels and
    the face plane's local y; None when the Board is missing"""
    root = bpy.data.objects.get(BOARD_ROOT)
    if root is None:
        return None
    Mi = root.matrix_world.inverted()
    pts = []
    for o in root.children_recursive:
        if o.type == "MESH" and any(s.material and s.material.name.endswith("board_face") for s in o.material_slots):
            pts += [Mi @ (o.matrix_world @ Vector(c)) for c in o.bound_box]
    if not pts:
        return None
    return Mi, (min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts),
                max(p.z for p in pts))


def before_board(p):
    """True if world point p hangs in front of the Great Board's face (BOARD_* keep-out)"""
    if BOARD is None:
        return False
    Mi, (x0, x1, yf, z0, z1) = BOARD
    q = Mi @ p
    return (x0 - BOARD_SIDE_M <= q.x <= x1 + BOARD_SIDE_M and yf - BOARD_FRONT_M <= q.y <= yf
            and z0 - BOARD_BELOW_M <= q.z <= z1)


def clear_ray(p, d, dist):
    return OBST.ray_cast(p, d, dist)[0] is None

# ------------------------------------------------------------------ helpers


class Reserve:
    """radial intervals taken on each line (b) so hanging pieces do not clash with one another"""

    def __init__(self):
        self.taken = {}

    def add(self, b, r0, r1):
        self.taken.setdefault(round(b, 2), []).append((r0, r1))

    def ok(self, b, r0, r1):
        return all(r1 < a or r0 > c for a, c in self.taken.get(round(b, 2), []))


RES = Reserve()


def proto(mb, name):
    """MB geometry built in a local frame -> shared mesh with local tile UVs"""
    me = bpy.data.meshes.new(name)
    mb.bm.to_mesh(me)
    mb.bm.free()
    for k in mb.keys:
        me.materials.append(zm.material(k))
    tmp = bpy.data.objects.new("_tmp_T-009_uv", me)
    zm.uv_project(tmp, "local")
    bpy.data.objects.remove(tmp)
    return me


def root(name):
    e = bpy.data.objects.new(name, None)
    bpy.data.collections[COLL].objects.link(e)
    e["art_z03"] = True
    return e


def place(me, name, M, parent):
    ob = bpy.data.objects.new(name, me)
    bpy.data.collections[COLL].objects.link(ob)
    ob.parent = parent
    ob.matrix_basis = M
    ob["art_z03"] = True
    return ob


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def arc(r, b0, b1, step_m):
    n = max(1, int(math.ceil(math.radians(b1 - b0) * r / step_m)))
    return [b0 + (b1 - b0) * i / n for i in range(n + 1)]


def free_runs(r, z, rad, b0, b1, min_m=3.0):
    """sub-arcs of (b0, b1) at radius r, height z whose centre line keeps rad clear of the obstacles"""
    bs = arc(r, b0, b1, 0.4)
    ok = [free(W(r, b, z), rad) for b in bs]
    runs, start = [], None
    for b, f in zip(bs, ok):
        if f and start is None:
            start = b
        if not f and start is not None:
            runs.append((start, prev))
            start = None
        prev = b
    if start is not None:
        runs.append((start, bs[-1]))
    return [(a, c) for a, c in runs if math.radians(c - a) * r >= min_m]


def run_points(r, a, c, z):
    """polyline along the arc: the run ends plus every 1.5 deg line in between"""
    bs = [a] + [x for x in sorted(set(PRIMARY + SECONDARY)) if a + 0.05 < x < c - 0.05] + [c]
    return [(b, W(r, b, z)) for b in bs]

# ------------------------------------------------------------------ 1. frame: secondary trusses, purlins, bracing


def build_frame():
    mb = MB()
    up = Vector((0, 0, 1))
    n_sec = 0
    for b in SECONDARY:
        ch = 0.16
        z0, z1 = SEC_Z0 + ch / 2, SEC_Z1 - ch / 2
        r0, r1 = R_IN + 0.6, R_OUT - 0.6
        a0, a1 = W(r0, b, z0), W(r1, b, z0)
        t0, t1 = W(r0, b, z1), W(r1, b, z1)
        side = tan_dir(b)
        mb.beam(a0, a1, 0.18, ch, "steel_teal", up=up)
        mb.beam(t0, t1, 0.2, ch, "steel_teal", up=up)
        k = int(round((r1 - r0) / 2.0))
        for i in range(k):
            p = (a0.lerp(a1, i / k), t0.lerp(t1, (i + 1) / k)) if i % 2 == 0 else (t0.lerp(t1, i / k), a0.lerp(a1, (i + 1) / k))
            mb.beam(p[0], p[1], 0.08, 0.08, "steel_teal", up=side)
        for i in (0, k):                              # end posts
            mb.beam(a0.lerp(a1, i / k), t0.lerp(t1, i / k), 0.1, 0.1, "steel_teal", up=side)
        n_sec += 1
    # purlins between every pair of neighbouring lines, wall to wall
    lines = [B_LO + 0.25] + sorted(PRIMARY + SECONDARY) + [B_HI - 0.25]
    n_pur = 0
    zc = (PURLIN_Z0 + PURLIN_Z1) / 2
    r = R_IN + 1.0
    while r < R_OUT - 0.5:
        for ba, bb in zip(lines[:-1], lines[1:]):
            a, c = W(r, ba, zc), W(r, bb, zc)
            mb.beam(a, c, 0.12, PURLIN_Z1 - PURLIN_Z0, "steel_teal", up=up,
                    keys={"+z": None, "-x": None, "+x": None})
            n_pur += 1
        r += PURLIN_M
    # X bracing in the roof plane, alternate primary bays, three bands
    n_br = 0
    zb = PURLIN_Z0 - 0.06
    for i, (ba, bb) in enumerate(zip(PRIMARY[:-1], PRIMARY[1:])):
        if i % 2:
            continue
        for ra, rb in ((R_IN + 3, R_IN + 11), (176.0, 184.0), (R_OUT - 11, R_OUT - 3)):
            mb.beam(W(ra, ba, zb), W(rb, bb, zb), 0.07, 0.07, "steel_teal", up=up)
            mb.beam(W(ra, bb, zb), W(rb, ba, zb), 0.07, 0.07, "steel_teal", up=up)
            n_br += 2
    ob = mb.obj("a03_ceil_frame", COLL)
    log(f"frame: {n_sec} secondary trusses, {n_pur} purlins, {n_br} braces, {tri_count(ob.data)} tris")
    return tri_count(ob.data)

# ------------------------------------------------------------------ 2. ducts and cable trays


def louvre(mb, F, w, h, n, d=0.02):
    """louvred grille on a face frame F (X right, Y up, Z out): dark back plate and n slats"""
    mb.box(F @ Matrix.Translation((0, 0, d / 2)), (w, h, d), "steel_dark", keys={"-z": None})
    for i in range(n):
        y = -h / 2 + h * (i + 0.5) / n
        mb.box(F @ Matrix.Translation((0, y, d + 0.012)), (w - 0.06, 0.025, 0.024), "steel_dark", keys={"-z": None})


def duct_run(mb, r, a, c):
    zc = DUCT_TOP - DUCT_H / 2
    pts = run_points(r, a, c, zc)
    up = Vector((0, 0, 1))
    n_seam = n_hang = n_vent = 0
    for ci, ((ba, pa), (bb, pb)) in enumerate(zip(pts[:-1], pts[1:])):
        mb.beam(pa, pb, DUCT_W, DUCT_H, "shell_white", up=up)
        L = (pb - pa).length
        t = (pb - pa).normalized()
        out = t.cross(up).normalized()            # sideways (radial) for this chord
        k = max(1, int(round(L / 1.5)))
        for i in range(k + 1):                    # seam bands (flanged joints)
            p = pa.lerp(pb, i / k)
            mb.beam(p - t * 0.03, p + t * 0.03, DUCT_W + 0.05, DUCT_H + 0.05, "steel_dark", up=up)
            n_seam += 1
        # louvred grille on the inner / outer face of every other chord, alternating
        if L > 2.0 and ci % 2 == 0:
            s = 1 if (ci // 2) % 2 else -1
            mid = (pa + pb) / 2 + out * s * (DUCT_W / 2)
            F = Matrix((t * s, up, out * s)).transposed().to_4x4()      # face frame: X along, Y up, Z out
            F.translation = mid
            louvre(mb, F, 0.9, 0.42, 5)
            n_vent += 1
    for b, p in pts[1:-1]:                         # trapeze hangers at the truss lines
        if b not in PRIMARY and b not in SECONDARY:
            continue
        top = CHORD_Z if b in PRIMARY else SEC_Z0
        rd = rad_dir(b)
        for s in (-1, 1):
            q = p + rd * s * (DUCT_W / 2 + 0.08)
            mb.cyl(Vector((q.x, q.y, zc - DUCT_H / 2 - 0.08)), Vector((q.x, q.y, top)), 0.012, "steel_dark", segs=4, caps=False)
        mb.beam(p - rd * (DUCT_W / 2 + 0.14) + Vector((0, 0, -DUCT_H / 2 - 0.06)),
                p + rd * (DUCT_W / 2 + 0.14) + Vector((0, 0, -DUCT_H / 2 - 0.06)), 0.06, 0.05, "steel_dark", up=up)
        n_hang += 1
    return n_seam, n_hang, n_vent


def tray_run(mb, r, a, c):
    zc = TRAY_Z - TRAY_H / 2
    pts = run_points(r, a, c, zc)
    up = Vector((0, 0, 1))
    for (ba, pa), (bb, pb) in zip(pts[:-1], pts[1:]):
        rd = rad_dir((ba + bb) / 2)
        mb.beam(pa + Vector((0, 0, -TRAY_H / 2 + 0.01)), pb + Vector((0, 0, -TRAY_H / 2 + 0.01)), TRAY_W, 0.02, "steel_dark", up=up)
        for s in (-1, 1):
            off = rd * s * (TRAY_W / 2 - 0.01)
            mb.beam(pa + off, pb + off, 0.02, TRAY_H, "steel_dark", up=up, keys={"-x": None, "+x": None})
        for i, dz in enumerate((0.0, 0.02)):           # two cable bundles in the tray
            off = rd * (-0.12 + 0.24 * i) + Vector((0, 0, -TRAY_H / 2 + 0.06 + dz))
            mb.beam(pa + off, pb + off, 0.18, 0.08, "steel_dark", up=up, keys={"-z": None, "-x": None, "+x": None})
    for b, p in pts[1:-1]:
        if b not in PRIMARY:
            continue
        rd = rad_dir(b)
        for s in (-1, 1):
            q = p + rd * s * (TRAY_W / 2 + 0.05)
            mb.cyl(Vector((q.x, q.y, zc - TRAY_H / 2 - 0.05)), Vector((q.x, q.y, CHORD_Z)), 0.01, "steel_dark", segs=4, caps=False)
        mb.beam(p - rd * (TRAY_W / 2 + 0.1) + Vector((0, 0, -TRAY_H / 2 - 0.03)),
                p + rd * (TRAY_W / 2 + 0.1) + Vector((0, 0, -TRAY_H / 2 - 0.03)), 0.05, 0.04, "steel_dark", up=up)


def build_ducts():
    mb = MB()
    stats = []
    for r in DUCTS:
        runs = free_runs(r, DUCT_TOP - DUCT_H / 2, 0.8, B_LO + 0.4, B_HI - 0.4)
        for a, c in runs:
            stats.append((r, round(a, 1), round(c, 1)) + duct_run(mb, r, a, c))
            for b in PRIMARY + SECONDARY:
                if a <= b <= c:
                    RES.add(b, r - DUCT_W / 2 - 0.3, r + DUCT_W / 2 + 0.3)
    nt = 0
    for r in TRAYS:
        for a, c in free_runs(r, TRAY_Z - TRAY_H / 2, 0.45, B_LO + 0.4, B_HI - 0.4):
            tray_run(mb, r, a, c)
            nt += 1
            for b in PRIMARY + SECONDARY:
                if a <= b <= c:
                    RES.add(b, r - TRAY_W / 2 - 0.3, r + TRAY_W / 2 + 0.3)
    ob = mb.obj("a03_ceil_ducts", COLL)
    log(f"ducts: {len(stats)} runs (r, b0, b1, seams, hangers, grilles) {stats}; trays: {nt} runs; {tri_count(ob.data)} tris")
    return tri_count(ob.data)

# ------------------------------------------------------------------ 3. AC units


def ac_proto():
    """local frame: origin at the hanging point (truss bottom chord), X tangential, Y radial, Z up"""
    sx, sy, sz = AC_SIZE
    mb = MB()
    z0 = AC_TOP - CHORD_Z                       # body top (negative)
    zc = z0 - sz / 2
    body = Matrix.Translation((0, 0, zc))
    mb.box(body, (sx, sy, sz), "shell_white")
    # corner frame strips (darker trims, like the concept's panel edges)
    for x in (-1, 1):
        for y in (-1, 1):
            mb.box(Matrix.Translation((x * (sx / 2 - 0.02), y * (sy / 2 - 0.02), zc)), (0.06, 0.06, sz + 0.02), "steel_dark",
                   keys={"+z": None, "-z": None})
    # louvred vent faces on both tangential sides
    for s in (-1, 1):
        F = Matrix(((0, s, 0), (0, 0, 1), (s, 0, 0))).transposed().to_4x4()   # face frame: X along, Y up, Z out
        F.translation = Vector((s * sx / 2, 0, zc + 0.05))
        louvre(mb, F, sy * 0.7, sz * 0.62, 6)
    # fan grille underneath: dark recess disc, rim, guard rings, spokes, hub
    zb = zc - sz / 2
    R = 0.52
    seg = 12
    ring = [Vector((R * math.cos(2 * math.pi * i / seg), R * math.sin(2 * math.pi * i / seg), zb - 0.004)) for i in range(seg)]
    mb.face(list(reversed(ring)), "steel_dark", toward=Vector((0, 0, zb - 1)))
    for rr, w in ((R, 0.04), (R * 0.55, 0.02)):
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            p0 = Vector((rr * math.cos(a0), rr * math.sin(a0), zb - 0.02))
            p1 = Vector((rr * math.cos(a1), rr * math.sin(a1), zb - 0.02))
            mb.beam(p0, p1, w, 0.02, "steel_dark", keys={"+z": None, "-x": None, "+x": None})
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        mb.beam(Vector((0, 0, zb - 0.025)), Vector((R * math.cos(a), R * math.sin(a), zb - 0.025)), 0.025, 0.02, "steel_dark",
                keys={"+z": None})
    mb.cyl(Vector((0, 0, zb - 0.06)), Vector((0, 0, zb - 0.004)), 0.09, "steel_dark", segs=8)
    # hanger rods and two pipe stubs to the truss
    for x in (-1, 1):
        for y in (-1, 1):
            mb.cyl(Vector((x * (sx / 2 - 0.1), y * (sy / 2 + 0.06), zc)), Vector((x * (sx / 2 - 0.1), y * (sy / 2 + 0.06), 0.0)),
                   0.014, "steel_dark", segs=4, caps=False)
    for x in (-0.25, 0.25):
        mb.cyl(Vector((x, 0.35, z0)), Vector((x, 0.35, 0.0)), 0.055, "steel_dark", segs=6, caps=False)
    return proto(mb, "a03_ceil_ac_unit")


def build_ac():
    me = ac_proto()
    par = root("a03_ceil_ac")
    sx, sy, sz = AC_SIZE
    n = skipped = 0
    zc = AC_TOP - sz / 2
    for i, b in enumerate(PRIMARY):
        for r in AC_R[i % 2]:
            if not RES.ok(b, r - sy / 2 - 0.2, r + sy / 2 + 0.2):
                skipped += 1
                continue
            M = frame(r, b, zc)
            probes = [M @ Vector((x * sx / 2, y * sy / 2, 0)) for x in (-1, 0, 1) for y in (-1, 1)]
            if not all(free(p, 0.6) for p in probes) or not clear_ray(W(r, b, zc - sz / 2), Vector((0, 0, -1)), HEADROOM_M):
                skipped += 1
                continue
            place(me, f"a03_ceil_ac_{n:02d}", frame(r, b, CHORD_Z, spin=180.0 * (n % 2)), par)
            RES.add(b, r - sy / 2 - 0.2, r + sy / 2 + 0.2)
            n += 1
    log(f"AC units: {n} placed, {skipped} skipped (clash / headroom), {tri_count(me)} tris each")
    return n * tri_count(me)

# ------------------------------------------------------------------ 4. linear LED fixtures


def led_proto(rod_len, name):
    """local frame: origin at the housing centre, long axis Y (radial); rods rise rod_len to the truss"""
    mb = MB()
    L, w, h = LED_LEN, 0.2, 0.1
    mb.box(Matrix.Identity(4), (w, L, h), "shell_white", keys={"-z": "steel_dark"})
    mb.box(Matrix.Translation((0, 0, -h / 2 - 0.012)), (w - 0.04, L - 0.12, 0.024), "lamp_white", keys={"+z": None})
    for s in (-1, 1):
        mb.box(Matrix.Translation((0, s * (L / 2 + 0.02), 0)), (w + 0.03, 0.06, h + 0.03), "steel_teal")
        mb.cyl(Vector((0, s * L * 0.38, h / 2)), Vector((0, s * L * 0.38, h / 2 + rod_len)), 0.008, "steel_dark", segs=4, caps=False)
    return proto(mb, name)


def build_leds():
    """rows on every truss line; LED_Z over the open floor, LED_Z_HI over the +8 block roofs / decks (where LED_Z
    would not leave HEADROOM_M under it)"""
    protos = {}
    par = root("a03_ceil_led")
    n = skipped = 0
    tris = 0
    tiers = {}
    board_moved = 0
    for b in sorted(PRIMARY + SECONDARY):
        top = CHORD_Z if b in PRIMARY else SEC_Z0
        for r in LED_R:
            if not RES.ok(b, r - LED_LEN * 0.38 - 0.1, r + LED_LEN * 0.38 + 0.1):
                skipped += 1
                continue
            for z in (LED_Z, LED_Z_HI, round(top - LED_TOP_DROP, 2)):
                ends = [W(r + s * LED_LEN / 2, b, z) for s in (-1, 0, 1)]
                rods = [W(r + s * LED_LEN * 0.38, b, z + 0.06) for s in (-1, 1)]
                if z not in (LED_Z, LED_Z_HI) and not any(before_board(W(r, b, zz)) for zz in (LED_Z, LED_Z_HI)):
                    continue                                       # the chord height is only the Board fallback
                if any(before_board(p) for p in ends):
                    continue
                if (all(free(p, 0.45) for p in ends)
                        and all(clear_ray(p, Vector((0, 0, -1)), HEADROOM_M) for p in ends)
                        and all(clear_ray(p, Vector((0, 0, 1)), top - p.z - 0.02) for p in rods)):
                    break
            else:
                skipped += 1
                continue
            board_moved += z not in (LED_Z, LED_Z_HI)
            key = (top, z)
            me = protos.get(key) or protos.setdefault(key, led_proto(top - (z + 0.05), f"a03_ceil_led_{'p' if b in PRIMARY else 's'}{int(z)}"))
            place(me, f"a03_ceil_led_{n:03d}", frame(r, b, z), par)
            tiers[z] = tiers.get(z, 0) + 1
            n += 1
            tris += tri_count(me)
    log(f"linear LEDs: {n} placed in {len(PRIMARY) + len(SECONDARY)} rows (per height {tiers}), {skipped} skipped, "
        f"{board_moved} hung under the chord clear of the Great Board face, {tris} tris")
    return tris

# ------------------------------------------------------------------ 5. spot downlights


def down_proto():
    """local frame: origin at the truss bottom chord, hanging down"""
    mb = MB()
    seg = 8
    r = 0.15
    z0, z1 = -0.4, -0.12
    mb.cyl(Vector((0, 0, -0.12)), Vector((0, 0, 0.0)), 0.02, "steel_dark", segs=4, caps=False)
    ring_t = [Vector((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z1)) for i in range(seg)]
    ring_b = [Vector((p.x, p.y, z0)) for p in ring_t]
    for i in range(seg):
        j = (i + 1) % seg
        mb.face([ring_b[i], ring_b[j], ring_t[j], ring_t[i]], "shell_white", inside=Vector((0, 0, (z0 + z1) / 2)))
    mb.face(ring_t, "steel_dark", toward=Vector((0, 0, 1)))
    mb.face(list(reversed(ring_b)), "lamp_white", toward=Vector((0, 0, z0 - 1)))
    return proto(mb, "a03_ceil_downlight")


def build_downlights():
    me = down_proto()
    par = root("a03_ceil_down")
    n = skipped = 0
    for b in PRIMARY:
        for r in DOWN_R:
            if not RES.ok(b, r - 0.4, r + 0.4):
                skipped += 1
                continue
            p = W(r, b, CHORD_Z - 0.26)
            if not free(p, 0.35) or not clear_ray(p, Vector((0, 0, -1)), HEADROOM_M):
                skipped += 1
                continue
            place(me, f"a03_ceil_down_{n:03d}", frame(r, b, CHORD_Z), par)
            n += 1
    log(f"downlights: {n} placed, {skipped} skipped, {tri_count(me)} tris each")
    return n * tri_count(me)

# ------------------------------------------------------------------ run


def run(build_module):
    global B, BOARD
    B = build_module
    RES.taken.clear()
    build_obstacles()
    BOARD = board_frame()
    log(f"Great Board keep-out: {'face ' + str([round(v, 2) for v in BOARD[1]]) if BOARD else 'no Board found'}")
    tot = build_frame()
    tot += build_ducts()
    tot += build_ac()
    tot += build_leds()
    tot += build_downlights()
    log(f"added triangles (instanced count): {tot}")
