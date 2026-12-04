"""ART-Z03 alive pass (T-014): walls - services, glazing and banners, after alive/concept/wall_services.png,
alive/concept/glazing_view.png and the zone 03 concept views (V1_1 upper walls and the lit glass tube column at the right
edge, V2_2 window bays with the night view and chevron banners, V1 / V2 wall lamps, vents and units).

Called by ART-Z03_build.run() after z03_alive_island.run(). Objects:

    a03_walls_services  (Z03_prop, AO-baked) service runs and wall fittings on every hall-facing fibreglass wall face:
                        insulated grey pipe (+5.15), orange pipe (+4.45), conduit pair (+3.15 / +3.27) with clips, an upper
                        insulated pipe (+7.65) on the tall walls, all on steel brackets and ending in elbows into the wall;
                        warm bulkhead lamps (+2.75, lamp_warm lens: emissive, so each casts a small pool), louvre vents
                        (+2.2 low, +6.4 high), junction boxes (+1.55) with a conduit drop up to the conduit run, AC units on
                        the upper walls (+6.2 .. +7.05). Heights are metres above the floor in front of the face.
    a03_walls_tube      (Z03_prop) the lit glass tube column of V1_1 on the upper Permit Counter wall W-SO-FACE-UP (above
                        the fascia, between windows 1 and 2): base housing with hazard band and cyan status LED, glass tube
                        with five glowing orange rings (tube_glow, emissive), steel cage, top cap with an orange elbow into
                        the wall, insulated grey riser beside it
    a03_walls_rim       (Z03_wall, not AO-baked materials except steel) the 12 hull rim window bays raised from +8.9..+12.1 to
                        +8.9..+15.5 (hull vertices at +12.1 moved to HEAD, the SPD-S storm-shutter kit instances parked and
                        replaced by a shutter housing over each head): glass above the old head, jamb extensions, head beam,
                        teal centre mullion and transom; the night backdrop card 1.5 m outside the glazing (unlit material
                        backdrop_night: KHR_materials_unlit -> MeshBasicMaterial, which the demo's pool-light scan skips);
                        chevron banners on the piers between the rim bays and large ones on the hull's blank west segment
    anchors             a03_walls_fx_steam_<n>: empties on 2-4 low wall vents in view v1 / v2 with extras {fx: "steam",
                        kind: "vent", radius_m, dir (demo frame, out of the wall)}, exported by ART-Z03_export.tag_anchors

Wall faces, not hard-coded points: every vertical frp_wall / frp_grime face of the z03_wall_* objects whose front opens into
the hall (free air for 4 m ahead, nothing overhead below +9 m: the hall roof space, not a room) is clustered by wall and plane
(a wall and its -UP part share a plane). A cluster gives the tangent, the normal, the s / z extent and the floor datum in
front (downward ray). Runs are sampled every 0.2 m: a sample is kept only if the host wall is right behind it (openings,
doors and windows break the run) and nothing else (BVH of the zone's evaluated geometry: walls, kits, the Permit Counter
fascia / notice board / fire cabinet / pendants, the T-011 case stacks, the T-012 column boxes / LED strips and hanging
signs, the T-013 island, the ceiling kit in Z03_roof) comes within the part's radius + margin. Everything above +6.5 m
(upper pipe, AC units, banners, rim additions) is checked against the ceiling parts the same way. Fittings keep 1 m
from each other on a face. Frame: Blender world (X = plan x, Y = 800 - plan y, Z up).
"""
import json
import math

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import z03_materials as zm
import z03_shapes as S
from z03_model import MB, P, poly_points, polyline_at, sub_polyline

B = None
Z = Vector((0, 0, 1))

# ------------------------------------------------------------------ layout constants

HEAD = 15.5                 # raised head of the hull rim window bays (build.json: +12.1)
OLD_HEAD = 12.1
CARD_OUT = 1.5              # backdrop card distance outside the glazing centre line
CARD_Z = (6.5, 19.0)
DRUM_C = P(600.0, 400.0)    # drum centre: the hull's inside is toward it
HALL_C = P(455.0, 262.0)    # nave centre: of two back-to-back planes of one wall, the one facing it is the hall side

# runs: name, height above datum, radius, material, needs wall top >= datum + top_min, segments, min length, bracket pitch
RUNS = [
    ("conduit_a", 3.15, 0.022, "composite_black", 3.5, 5, 1.0, 2.4),
    ("conduit_b", 3.27, 0.022, "composite_black", 3.5, 5, 1.0, None),
    ("pipe_orange", 4.45, 0.085, "orange", 5.0, 8, 1.6, 3.2),
    ("pipe_grey", 5.15, 0.16, "pipe_grey", 5.8, 10, 1.6, 3.2),
    ("pipe_upper", 7.65, 0.14, "pipe_grey", 9.0, 10, 2.0, 3.6),
]
# fittings: kind, centre height above datum, width, height, depth, pitch, phase, needs wall top >= datum + top_min
FITS = [
    ("box", 1.55, 0.42, 0.55, 0.18, 9.6, 4.2, 3.5),
    ("vent_low", 2.2, 0.95, 0.55, 0.06, 9.6, 7.6, 3.0),
    ("lamp", 2.75, 0.22, 0.4, 0.15, 8.0, 2.0, 3.2),
    ("vent_high", 6.4, 1.4, 0.7, 0.06, 14.0, 3.0, 7.2),
    ("ac", 6.62, 1.3, 0.85, 0.72, 13.0, 9.0, 7.6),
]
SHIFTS = [0.0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8]
RISER_PITCH, RISER_TOP = 5.5, 8.4               # risers stop under the hull banners (BANNER_Z)
FIT_GAP = 1.0
MARGIN = 0.05

TUBE = dict(wall="W-SO-FACE", s=4.0, z0=3.95, z1=7.85, d=0.62, r=0.3, cage=0.37)   # s from the window-1 end of the face
BANNER_W, BANNER_H, BANNER_Z = 1.7, 5.0, 8.7      # hull west segment banners (between ribs)
PIER_W, PIER_H, PIER_Z = 0.62, 3.6, 11.2          # rim pier pennants
STEAM_MAX = 4
VIEWS = {"v1": ((455.0, 300.0), (478.0, 302.0)), "v2": ((448.0, 296.0), (452.0, 228.0))}

OBST = None
OBST_NAMES = []
KEEP = []                   # extra keep-out capsules (a, b, r): the glass tube column
TRIS = {}


def log(*a):
    B.log("walls:", *a)


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def plan(v):
    return (round(v.x, 2), round(800.0 - v.y, 2))

# ------------------------------------------------------------------ obstacles


def build_obstacles(z0=-6.5, z1=17.9):
    """BVH of every evaluated mesh of the zone area (kit instances included, CHECKS excluded), a name per triangle"""
    global OBST, OBST_NAMES
    skip = set()
    chk = bpy.data.collections.get("CHECKS")
    if chk:
        skip.add(chk.name)
        skip |= {c.name for c in chk.children_recursive}
    lo = Vector((375.0, 800.0 - 355.0, z0))
    hi = Vector((545.0, 800.0 - 185.0, z1))
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, names, nobj = [], [], [], 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        src = inst.parent.original if (inst.is_instance and inst.parent) else ob.original
        if src.name.startswith("a03_walls"):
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
    log(f"obstacle BVH: {nobj} meshes, {len(tris)} triangles")


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def near(co, dist, host=None):
    """(distance, name) of the nearest obstacle within dist of co, skipping the host wall (z03_wall_<id>*); None if clear"""
    best = None
    for loc, nrm, idx, d in OBST.find_nearest_range(co, dist):
        nm = OBST_NAMES[idx]
        if host and nm.startswith(host):
            continue
        if best is None or d < best[0]:
            best = (d, nm)
    for a, b, r in KEEP:
        d = seg_dist(co, a, b) - r
        if d < dist and (best is None or d < best[0]):
            best = (max(d, 0.0), "a03_walls_tube")
    return best


def wall_behind(q, n, off, host):
    """the host wall is within off + 0.25 behind q (looking through ribs, brackets or anything else in between: the
    part's own clearance is checked separately with near())"""
    left, p = off + 0.25, q
    for _ in range(6):
        loc, nrm, idx, d = OBST.ray_cast(p, -n, left)
        if loc is None:
            return False
        if OBST_NAMES[idx].startswith(host):
            return True
        left -= d + 0.002
        p = loc - n * 0.002
        if left <= 0:
            return False
    return False

# ------------------------------------------------------------------ hall-facing wall faces


class Panel:
    """one wall plane facing the hall: W(s, z, d) = o + t s + n d + Z z (o on the face plane at z = 0)"""

    def __init__(self, base, n, o):
        self.base = base
        self.host = "z03_wall_" + base
        self.n = n
        self.t = Z.cross(n).normalized()
        self.o = Vector((o.x, o.y, 0.0))
        self.s0, self.s1, self.zmin, self.zmax = 1e9, -1e9, 1e9, -1e9
        self.area = 0.0
        self.datum = 0.0
        self.used = []          # (s0, s1, z0, z1) of fittings / drops
        self.runs = {}          # run name -> list of (sa, sb)

    def W(self, s, z, d=0.0):
        return self.o + self.t * s + self.n * d + Z * z

    def F(self, s, z, d=0.0):
        """face frame at (s, z): x = t (viewer's right), y = up, z = n (out of the wall)"""
        M = Matrix((self.t, Z, self.n)).transposed().to_4x4()
        M.translation = self.W(s, z, d)
        return M

    def key(self):
        return f"{self.base}@{plan(self.W((self.s0 + self.s1) / 2, 0))}"


def collect_panels():
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene
    clusters = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.name.startswith("z03_wall_") or not ob.data.materials:
            continue
        if not any(c.name.startswith("Z03") for c in ob.users_collection):
            continue
        base = ob.name[len("z03_wall_"):]
        base = base[:-3] if base.endswith("-UP") else base
        M = ob.matrix_world
        N3 = M.to_3x3().inverted_safe().transposed()
        keys = [m.get("z03a_key") if m else None for m in ob.data.materials]
        for p in ob.data.polygons:
            if keys[p.material_index] not in ("frp_wall", "frp_grime") or p.area < 0.3:
                continue
            n = (N3 @ p.normal).normalized()
            if abs(n.z) > 0.2:
                continue
            n.z = 0
            n.normalize()
            c = M @ p.center
            if not (378 < c.x < 545 and 800 - 352 < c.y < 800 - 188):
                continue
            hit, *_ = sc.ray_cast(dg, c + n * 0.05, n, distance=4.0)
            if hit:
                continue
            q = c + n * 1.0
            hit, loc, *_ = sc.ray_cast(dg, q, Z, distance=30.0)
            if hit and loc.z < 9.0:
                continue
            d0 = c.dot(n)
            cl = None
            for k in clusters:
                if k.base == base and k.n.dot(n) > 0.9995 and abs(k.o.dot(k.n) - d0) < 0.06:
                    cl = k
                    break
            if cl is None:
                cl = Panel(base, n, c - Z * c.z)
                clusters.append(cl)
            cl.area += p.area
            for vi in p.vertices:
                w = M @ ob.data.vertices[vi].co
                s = (w - cl.o).dot(cl.t)
                cl.s0, cl.s1 = min(cl.s0, s), max(cl.s1, s)
                cl.zmin, cl.zmax = min(cl.zmin, w.z), max(cl.zmax, w.z)
    def toward_hall(k):
        c = k.W((k.s0 + k.s1) / 2, 0.0)
        return k.n.dot((HALL_C - c).normalized())
    drop = set()
    for i, a in enumerate(clusters):              # both faces of a wall passed (outer hull face, sector walls): keep one
        for b in clusters[i + 1:]:
            if a.base == b.base and a.n.dot(b.n) < -0.99 and abs(a.o.dot(a.n) + b.o.dot(b.n)) < 1.0:
                drop.add(id(a) if toward_hall(a) < toward_hall(b) else id(b))
    out = []
    for cl in clusters:
        if id(cl) in drop or cl.area < 3.0 or cl.s1 - cl.s0 < 1.5:
            continue
        zs = []
        for f in (0.25, 0.5, 0.75):
            q = cl.W(cl.s0 + (cl.s1 - cl.s0) * f, cl.zmin + 0.3, 0.8)
            hit, loc, *_ = sc.ray_cast(dg, q, -Z, distance=3.0)
            if hit:
                zs.append(loc.z)
        cl.datum = sorted(zs)[len(zs) // 2] if zs else round(cl.zmin - 0.15, 2)
        out.append(cl)
    out.sort(key=lambda k: (k.base, k.s0))
    log(f"hall-facing wall planes: {len(out)} ({', '.join(sorted({k.base for k in out}))})")
    return out

# ------------------------------------------------------------------ runs


def clear_at(pn, s, z, off, r):
    q = pn.W(s, z, off)
    if not wall_behind(q, pn.n, off, pn.host):
        return False
    return near(q, r + MARGIN, pn.host) is None


def intervals(pn, z, off, r, min_len, step=0.2):
    out, cur = [], None
    s = pn.s0 + 0.25
    while s <= pn.s1 - 0.25 + 1e-6:
        ok = clear_at(pn, s, z, off, r)
        if ok and cur is None:
            cur = [s, s]
        elif ok:
            cur[1] = s
        elif cur is not None:
            out.append(cur)
            cur = None
        s += step
    if cur is not None:
        out.append(cur)
    return [(a, b) for a, b in out if b - a >= min_len]


def plan_run(pn, name, h, r, key, segs, min_len, pitch, stats):
    """clear intervals of one run on one plane, at the stand-off (flat on its brackets, or standing off past ribs and
    plinths) that gives the most length; pieces are joined across planes of the same wall and built by build_runs"""
    z = pn.datum + h
    best = None
    for off in (r + 0.09, r + 0.33):
        iv = intervals(pn, z, off, r, min_len)
        L = sum(b - a for a, b in iv)
        score = L - 1.2 * len(iv)                # fewer breaks (ribs, pilasters) beat a slightly tighter fit
        if best is None or score > best[3]:
            best = (L, off, iv, score)
    L, off, iv, _ = best
    pn.runs[name] = [(a, b, off) for a, b in iv]
    stats[name] = (len(iv), round(L, 1), round(off, 2))
    return [dict(pn=pn, name=name, a=a, b=b, off=off, z=z, r=r, key=key, segs=segs, pitch=pitch, ends={}) for a, b in iv]


def end_point(pc, e):
    return pc["pn"].W(pc[e], pc["z"], pc["off"])


def join_runs(pieces, mb):
    """runs that stop at a plane edge of the same wall (hull chords, wall corners) continue onto the next plane: the two
    ends are joined by a straight connector when they are < 1.3 m apart and the connector is clear"""
    n = 0
    for i, p in enumerate(pieces):
        for q in pieces[i + 1:]:
            if q["name"] != p["name"] or q["pn"] is p["pn"] or q["pn"].base != p["pn"].base:
                continue
            for e in ("a", "b"):
                for f in ("a", "b"):
                    if e in p["ends"] or f in q["ends"]:
                        continue
                    A, Bq = end_point(p, e), end_point(q, f)
                    if (A - Bq).length > 1.3 or abs(A.z - Bq.z) > 0.01:
                        continue
                    if any(near(A.lerp(Bq, t), p["r"] + MARGIN, p["pn"].host) for t in (0.25, 0.5, 0.75)):
                        continue
                    mb.cyl(A, Bq, p["r"], p["key"], segs=p["segs"], caps=False)
                    if p["r"] > 0.05:
                        mb.cyl(A.lerp(Bq, 0.5) - (Bq - A).normalized() * 0.04, A.lerp(Bq, 0.5) + (Bq - A).normalized() * 0.04,
                               p["r"] * 1.13, "steel_dark", segs=8, caps=False)
                    p["ends"][e] = q["ends"][f] = True
                    n += 1
    return n


def build_runs(mb, pieces):
    for pc in pieces:
        pn, a, b, z, off, r, key, segs, pitch = (pc[k] for k in ("pn", "a", "b", "z", "off", "r", "key", "segs", "pitch"))
        pa, pb = pn.W(a, z, off), pn.W(b, z, off)
        mb.cyl(pa, pb, r, key, segs=segs, caps=False)
        for e, s_end, pe in (("a", a, pa), ("b", b, pb)):      # free ends: elbow back into the wall
            if e in pc["ends"]:
                continue
            pw = pn.W(s_end, z, 0.0)
            mb.cyl(pe, pw, r, key, segs=segs, caps=False)
            if r > 0.05:
                mb.cyl(pw + pn.n * 0.02, pw + pn.n * 0.07, r * 1.35, "steel_dark", segs=8)      # wall flange
        if pitch:
            s = a + 0.45
            while s < b - 0.3:
                pc_ = pn.W(s, z, off)
                if r > 0.05:
                    if near(pn.W(s, z, off * 0.4), 0.04, pn.host) is None:                    # bracket not through a rib
                        mb.beam(pn.W(s, z, 0.0), pc_ - pn.n * r * 0.5, 0.06, 0.07, "steel_dark")
                        mb.cyl(pc_ - pn.t * 0.035, pc_ + pn.t * 0.035, r * 1.13, "steel_dark", segs=8, caps=False)
                elif near(pn.W(s, pn.datum + 3.21, off * 0.5), 0.04, pn.host) is None:      # clip over both conduits
                    mb.box(pn.F(s, pn.datum + 3.21, off * 0.5), (0.04, 0.2, off + 0.03), "steel_dark")
                s += pitch

# ------------------------------------------------------------------ fittings


def free_slot(pn, s, w, z0, z1):
    for a, b, c, d in pn.used:
        if s + w / 2 + FIT_GAP > a and s - w / 2 - FIT_GAP < b and z1 + 0.15 > c and z0 - 0.15 < d:
            return False
    return True


def fit_clear(pn, s, zc, w, h, dpt):
    pts = []
    for fu in (-0.5, 0.0, 0.5):
        for fv in (-0.5, 0.5):
            pts.append((s + fu * w, zc + fv * h))
    for (ss, zz) in pts:
        if not wall_behind(pn.W(ss, zz, 0.05), pn.n, 0.05, pn.host):
            return False
    rad = max(0.08, min(w, h) * 0.5)
    for (ss, zz) in pts + [(s, zc)]:
        for dd in (dpt * 0.5, dpt):
            if near(pn.W(ss, zz, dd), rad if (ss, zz) == (s, zc) else 0.06, pn.host):
                return False
    # not in front of a run already on this face (conduits / pipes) unless the fitting sits below / above it
    for name, iv in pn.runs.items():
        hh = {"conduit_a": 3.15, "conduit_b": 3.27, "pipe_orange": 4.45, "pipe_grey": 5.15, "pipe_upper": 7.65}[name]
        zr = pn.datum + hh
        if zc - h / 2 - 0.08 < zr < zc + h / 2 + 0.08:
            for a, b, off in iv:
                if a - w / 2 - 0.2 < s < b + w / 2 + 0.2:
                    return False
    return True


def lamp(mb, pn, s, zc):
    F = pn.F(s, zc)
    S.plate(mb, F, 0, 0, 0.26, 0.46, 0.0, 0.015, "steel_dark", r=0.02)
    S.plate(mb, F, 0, 0, 0.2, 0.38, 0.015, 0.13, "composite_black", r=0.05)
    S.plate(mb, F, 0, 0, 0.13, 0.29, 0.13, 0.145, "lamp_warm", r=0.05)
    for v in (-0.1, 0.0, 0.1):
        mb.box(S.at(F, 0, v, 0.155), (0.15, 0.018, 0.018), "steel_dark")


def vent(mb, pn, s, zc, w, h):
    F = pn.F(s, zc)
    S.plate(mb, F, 0, 0, w + 0.1, h + 0.1, 0.0, 0.035, "shell_white", r=0.02)
    S.vent(mb, S.at(F, 0, 0, 0.035), 0, 0, w, h, max(4, round(h / 0.075)))


def junction_box(mb, pn, s, zc, w, h, dpt):
    F = pn.F(s, zc)
    S.plate(mb, F, 0, 0, w, h, 0.0, dpt, "steel_dark", r=0.02)
    S.plate(mb, F, 0, 0, w - 0.06, h - 0.06, dpt, dpt + 0.008, "composite_black", r=0.015)
    a, b, c = S.at(F, -0.06, 0.05, dpt + 0.01), S.at(F, 0.06, 0.05, dpt + 0.01), S.at(F, 0.0, 0.16, dpt + 0.01)
    mb.face([a.translation, b.translation, c.translation], "paint_yellow", toward=pn.W(s, zc, dpt + 1))
    top = zc + h / 2
    zc_run = pn.datum + 3.15
    off = 0.05
    if "conduit_a" in pn.runs:
        for a_, b_, o_ in pn.runs["conduit_a"]:
            if a_ - 0.1 <= s <= b_ + 0.1:
                off = o_
        mb.cyl(pn.W(s, top, off), pn.W(s, zc_run, off), 0.022, "composite_black", segs=6, caps=False)
        pn.used.append((s - 0.05, s + 0.05, top, zc_run))


def ac_unit(mb, pn, s, zc, w, h, dpt):
    F = pn.F(s, zc)
    S.plate(mb, F, 0, 0, w, h, 0.02, dpt, "shell_white", r=0.04)
    S.vent(mb, S.at(F, 0, 0, dpt), -w * 0.2, 0, w * 0.45, h * 0.7, 8)
    fan = S.at(F, w * 0.27, 0, dpt + 0.002)
    ring = [fan @ Vector((math.cos(a) * 0.26, math.sin(a) * 0.26, 0)) for a in (2 * math.pi * i / 14 for i in range(14))]
    mb.face(ring, "composite_black", toward=pn.W(s, zc, dpt + 1))
    mb.box(S.at(fan, 0, 0, 0.01), (0.46, 0.04, 0.02), "steel_dark")
    mb.box(S.at(fan, 0, 0, 0.01), (0.04, 0.46, 0.02), "steel_dark")
    for u in (-w * 0.38, w * 0.38):                  # support brackets under the unit
        mb.beam(pn.W(s + u, zc - h / 2 - 0.04, 0.0), pn.W(s + u, zc - h / 2 - 0.04, dpt), 0.06, 0.08, "steel_teal")
        mb.beam(pn.W(s + u, zc - h / 2 - 0.45, 0.0), pn.W(s + u, zc - h / 2 - 0.06, dpt * 0.85), 0.05, 0.05, "steel_teal")
    mb.cyl(pn.W(s - w / 2 - 0.02, zc - 0.2, dpt * 0.5), pn.W(s - w / 2 - 0.25, zc - 0.2, dpt * 0.5), 0.035, "cable_black", segs=6)
    mb.cyl(pn.W(s - w / 2 - 0.25, zc - 0.2, dpt * 0.5), pn.W(s - w / 2 - 0.25, zc - 0.2, 0.0), 0.035, "cable_black", segs=6)


def place_risers(mb, pn, stats):
    """vertical black risers from the conduit run up the wall (V1_1 upper walls), between the fittings"""
    if pn.zmax < pn.datum + 6.0:
        return
    z0 = pn.datum + 3.3
    z1 = min(pn.zmax - 0.2, pn.datum + RISER_TOP)
    s = pn.s0 + 1.3
    while s < pn.s1 - 0.4:
        for ds in (0.0, 0.4, -0.4, 0.8, -0.8):
            ss = s + ds
            if not (pn.s0 + 0.3 < ss < pn.s1 - 0.3) or not free_slot(pn, ss, 0.08, z0, z1):
                continue
            zs = [z0 + (z1 - z0) * k / 8 for k in range(9)]
            if not all(wall_behind(pn.W(ss, zz, 0.06), pn.n, 0.06, pn.host) and near(pn.W(ss, zz, 0.06), 0.07, pn.host) is None
                       for zz in zs):
                continue
            mb.cyl(pn.W(ss, z0, 0.06), pn.W(ss, z1, 0.06), 0.035, "composite_black", segs=6)
            for zz in zs[1:-1:2]:
                mb.box(pn.F(ss, zz, 0.03), (0.1, 0.04, 0.06), "steel_dark")
            pn.used.append((ss - 0.05, ss + 0.05, z0, z1))
            stats["riser"] = stats.get("riser", 0) + 1
            break
        s += RISER_PITCH


def place_fittings(mb, pn, stats, vents):
    span = pn.s1 - pn.s0
    for kind, h, w, hh, dpt, pitch, phase, top_min in FITS:
        if span < 30.0:                            # short walls (counter upper wall, block faces): denser fittings
            pitch *= 0.65
        if pn.zmax < pn.datum + top_min - 0.05 or pn.zmin > pn.datum + h - hh / 2:
            continue
        zc = pn.datum + h
        s = pn.s0 + min(phase, span / 2)
        while s <= pn.s1 - w / 2 - 0.2:
            done = False
            for ds in SHIFTS:
                ss = s + ds
                if ss - w / 2 < pn.s0 + 0.2 or ss + w / 2 > pn.s1 - 0.2:
                    continue
                zx = (zc - hh / 2 - (0.5 if kind == "ac" else 0.0), zc + hh / 2)
                if not free_slot(pn, ss, w, *zx) or not fit_clear(pn, ss, zc, w, hh, dpt):
                    continue
                if kind == "lamp":
                    lamp(mb, pn, ss, zc)
                elif kind.startswith("vent"):
                    vent(mb, pn, ss, zc, w, hh)
                    vents.append((pn, ss, zc, kind))
                elif kind == "box":
                    junction_box(mb, pn, ss, zc, w, hh, dpt)
                elif kind == "ac":
                    ac_unit(mb, pn, ss, zc, w, hh, dpt)
                pn.used.append((ss - w / 2, ss + w / 2, *zx))
                stats[kind] = stats.get(kind, 0) + 1
                done = True
                break
            if not done:
                stats[kind + "_skipped"] = stats.get(kind + "_skipped", 0) + 1
            s += pitch

# ------------------------------------------------------------------ glass tube column (V1_1 right edge)


def tube_frame(panels):
    """frame on the hall face of W-SO-FACE: x along the face away from window 1, y out of the face, z up"""
    w = B.WALLS[TUBE["wall"]]
    a, b = P(*w["line"][0]), P(*w["line"][1])
    pn = next((k for k in panels if k.base == TUBE["wall"]), None)
    if pn is None:
        raise RuntimeError("ART-Z03 walls: no hall-facing plane on " + TUBE["wall"])
    sa = (a - pn.o).dot(pn.t)
    sb = (b - pn.o).dot(pn.t)
    sgn = 1.0 if sb > sa else -1.0
    s = sa + sgn * TUBE["s"]
    x = pn.t * sgn
    M = Matrix((x, pn.n, Z)).transposed().to_4x4()
    M.translation = pn.W(s, 0.0, 0.0)
    return M, pn, s


def build_tube(panels):
    M, pn, s = tube_frame(panels)
    mb = MB()
    d, r, rc, z0, z1 = TUBE["d"], TUBE["r"], TUBE["cage"], TUBE["z0"], TUBE["z1"]

    def L(x, y, z):
        return M @ Vector((x, y, z))
    zb = z0 + 0.6                       # top of the base housing
    zt = z1 - 0.45                      # bottom of the top cap
    # base housing on wall brackets, hazard band, cyan status LED
    mb.box(M @ Matrix.Translation((0, d, z0 + 0.3)), (0.86, 0.8, 0.6), "steel_dark", keys={"+y": "steel_dark"})
    S.stripes(mb, S.face_frame(M, (0, d + 0.401, z0 + 0.3), (1, 0, 0), (0, 0, 1)), 0, -0.1, 0.84, 0.22, 4,
              ["hazard_stripes"] * 4)
    mb.box(M @ Matrix.Translation((0.33, d + 0.405, z0 + 0.38)), (0.05, 0.01, 0.3), "led_turq")
    for x in (-0.3, 0.3):
        mb.beam(L(x, 0.0, z0 + 0.1), L(x, d - 0.38, z0 + 0.1), 0.08, 0.1, "steel_teal")
        mb.beam(L(x, 0.0, z1 - 0.2), L(x, d - 0.3, z1 - 0.2), 0.08, 0.1, "steel_teal")
    # glass tube, core rod, glowing rings
    mb.cyl(L(0, d, zb), L(0, d, zt), r, "glass_clear", segs=16, caps=False)
    mb.cyl(L(0, d, zb), L(0, d, zt), 0.06, "steel_dark", segs=8, caps=False)
    n_ring = 5
    for i in range(n_ring):
        zr = zb + (zt - zb) * (i + 0.5) / n_ring
        mb.cyl(L(0, d, zr - 0.035), L(0, d, zr + 0.035), r * 0.86, "tube_glow", segs=16)
    for zr in (zb + 0.02, zt - 0.02):
        mb.cyl(L(0, d, zr - 0.05), L(0, d, zr + 0.05), r + 0.03, "steel_dark", segs=16)
    # cage: 6 bars and 4 hoops
    for i in range(6):
        a = 2 * math.pi * (i + 0.5) / 6
        x, y = math.cos(a) * rc, d + math.sin(a) * rc
        mb.cyl(L(x, y, zb), L(x, y, zt), 0.018, "steel_dark", segs=6, caps=False)
    for k in range(4):
        zh = zb + (zt - zb) * (k + 0.5) / 4
        mb.cyl(L(0, d, zh - 0.025), L(0, d, zh + 0.025), rc + 0.02, "steel_dark", segs=16, caps=False)
    # top cap + orange elbow into the wall
    mb.cyl(L(0, d, zt), L(0, d, z1 - 0.12), rc + 0.04, "steel_dark", segs=16)
    mb.cyl(L(0, d, z1 - 0.12), L(0, d, z1), rc - 0.08, "steel_dark", segs=16)
    mb.cyl(L(0, d, z1), L(0, d, z1 + 0.35), 0.1, "orange", segs=10)
    mb.cyl(L(0, d + 0.1, z1 + 0.35), L(0, 0.0, z1 + 0.35), 0.1, "orange", segs=10)
    mb.cyl(L(0, 0.02, z1 + 0.35), L(0, 0.08, z1 + 0.35), 0.15, "steel_dark", segs=10)
    # insulated grey riser beside it, elbows into the wall at both ends; small junction box with warning label
    xg = rc + 0.32
    mb.cyl(L(xg, d - 0.15, z0 + 0.2), L(xg, d - 0.15, z1 - 0.3), 0.14, "pipe_grey", segs=12, caps=False)
    for zz in (z0 + 0.2, z1 - 0.3):
        mb.cyl(L(xg, d - 0.15, zz), L(xg, 0.0, zz), 0.14, "pipe_grey", segs=12, caps=False)
        mb.cyl(L(xg, d - 0.15, zz - 0.15), L(xg, d - 0.15, zz + 0.15), 0.15, "pipe_grey", segs=12)
        mb.cyl(L(xg, 0.02, zz), L(xg, 0.07, zz), 0.19, "steel_dark", segs=12)
    for zz in (z0 + 1.3, z0 + 2.4, z0 + 3.3):
        mb.beam(L(xg, 0.0, zz), L(xg, d - 0.28, zz), 0.06, 0.07, "steel_dark")
        mb.cyl(L(xg, d - 0.15, zz - 0.035), L(xg, d - 0.15, zz + 0.035), 0.16, "steel_dark", segs=12)
    Fj = S.face_frame(M, (-rc - 0.32, 0.0, z0 + 1.6), (1, 0, 0), (0, 0, 1))
    S.plate(mb, Fj, 0, 0, 0.32, 0.42, 0.0, 0.16, "steel_dark", r=0.02)
    a, b, c = S.at(Fj, -0.05, -0.02, 0.165), S.at(Fj, 0.05, -0.02, 0.165), S.at(Fj, 0.0, 0.07, 0.165)
    mb.face([a.translation, b.translation, c.translation], "paint_yellow", toward=L(-rc - 0.32, 1.0, z0 + 1.6))
    ob = mb.obj("a03_walls_tube", "Z03_prop", smooth_angle=40)
    log(f"glass tube column on {TUBE['wall']} s {TUBE['s']} (plan {plan(L(0, d, 0))}) +{z0}..+{z1}, "
        f"{tri_count(ob.data)} tris; clearance probes: " + ", ".join(
            f"{zz:.1f}:{(lambda h: 'clear' if h is None else f'{h[0]:.2f} {h[1]}')(near(L(0, d, zz), rc + 0.05, pn.host))}"
            for zz in (z0 + 0.3, z0 + 1.5, z0 + 3.0, z1)))
    KEEP.append((L(0, d, z0), L(0, d, z1 + 0.4), rc + 0.06))
    KEEP.append((L(xg, d - 0.15, z0), L(xg, d - 0.15, z1), 0.2))
    TRIS["tube"] = tri_count(ob.data)
    return ob

# ------------------------------------------------------------------ hull rim windows, backdrop, banners


def raise_rim_windows():
    """hull window band +8.9..+12.1 -> +8.9..HEAD: move the hull's head vertices, re-project its UVs, park SPD-S kits"""
    hull = bpy.data.objects["z03_wall_W-HULL"]
    me = hull.data
    Mi = hull.matrix_world.inverted()
    M = hull.matrix_world
    n = 0
    for v in me.vertices:
        w = M @ v.co
        if abs(w.z - OLD_HEAD) < 0.01:
            w.z = HEAD
            v.co = Mi @ w
            n += 1
    me.update()
    zm.uv_project(hull, "world")
    B.grime_uv(hull, 0.0)
    parked = 0
    for o in list(bpy.data.objects):
        if o.instance_collection and o.instance_collection.name == "KIT_pressure-door_SPD-S" and o.name.startswith("Z03_"):
            B.park(o)
            parked += 1
    log(f"rim windows: {n} hull vertices +{OLD_HEAD} -> +{HEAD}; {parked} SPD-S storm-shutter kit instances parked")


def build_rim(mb, stats):
    w = B.WALLS["W-HULL"]
    pts = poly_points(w["line"])
    ops = w.get("openings", [])
    zs = w["base_z"] + ops[0]["sill_m"]
    for o in ops:
        p0, t0 = polyline_at(pts, o["at_m"])
        p1, _ = polyline_at(pts, o["at_m"] + o["width_m"])
        nrm = Vector((-t0.y, t0.x, 0))
        mb.face([Vector((p0.x, p0.y, OLD_HEAD)), Vector((p1.x, p1.y, OLD_HEAD)), Vector((p1.x, p1.y, HEAD)),
                 Vector((p0.x, p0.y, HEAD))], "glass_clear")
        for p in (p0, p1):
            mb.beam(Vector((p.x, p.y, OLD_HEAD)), Vector((p.x, p.y, HEAD)), 0.7, 0.18, "composite_black", up=nrm)
        mb.beam(Vector((p0.x, p0.y, HEAD)), Vector((p1.x, p1.y, HEAD)), 0.75, 0.2, "composite_black")
        pm = (p0 + p1) / 2
        mb.beam(Vector((pm.x, pm.y, zs)), Vector((pm.x, pm.y, HEAD)), 0.12, 0.16, "steel_teal", up=nrm)
        mb.beam(Vector((p0.x, p0.y, OLD_HEAD)), Vector((p1.x, p1.y, OLD_HEAD)), 0.16, 0.14, "steel_teal")
        # storm shutter housing over the head on the inner face (the SPD-S story), orange tag
        inward = DRUM_C - pm
        inward.z = 0
        inward.normalize()
        tg = (p1 - p0).normalized()
        Mh = Matrix((tg, inward, Z)).transposed().to_4x4()
        Mh.translation = Vector((pm.x, pm.y, HEAD + 0.3)) + inward * 0.55
        h = near(Mh.translation, 0.35)
        if h is None or h[1].startswith("z03_wall_W-HULL") or h[1].startswith("a03_glazing"):
            mb.box(Mh, (o["width_m"] + 0.3, 0.5, 0.5), "shell_white")
            mb.box(Mh @ Matrix.Translation((o["width_m"] * 0.35, 0.252, 0.0)), (0.3, 0.01, 0.12), "orange")
            stats["shutter_housing"] = stats.get("shutter_housing", 0) + 1
        else:
            stats["shutter_housing_skipped"] = stats.get("shutter_housing_skipped", 0) + 1
            log(f"rim: shutter housing at {plan(pm)} skipped ({h[0]:.2f} m from {h[1]})")
    # what the raised glass looks onto from inside: report ceiling parts within 0.6 m of the new glass
    hits = {}
    for o in ops:
        for f in (0.15, 0.5, 0.85):
            p, t = polyline_at(pts, o["at_m"] + o["width_m"] * f)
            inward = DRUM_C - p
            inward.z = 0
            inward.normalize()
            for zz in (12.6, 13.8, 15.0):
                h = near(Vector((p.x, p.y, zz)) + inward * 0.9, 0.6)
                if h and not h[1].startswith("z03_wall_W-HULL"):
                    hits[h[1]] = hits.get(h[1], 0) + 1
    log(f"rim: {len(ops)} bays raised to +{HEAD}; parts within 0.6 m in front of the new glass: {hits or 'none'}")
    return pts, ops


def build_backdrop(mb, pts, ops):
    s0 = ops[0]["at_m"] - 2.0
    s1 = ops[-1]["at_m"] + ops[-1]["width_m"] + 2.0
    s1 = min(s1, sum((b - a).length for a, b in zip(pts[:-1], pts[1:])) + 2.0)
    line = sub_polyline(pts, max(s0, 0.0), s1)
    # extend the ends along their segments when the polyline is shorter than the span
    if s1 > sum((b - a).length for a, b in zip(pts[:-1], pts[1:])):
        d = (line[-1] - line[-2]).normalized()
        line[-1] = line[-1] + d * 2.0
    # offset outward (away from the drum centre) by CARD_OUT, u = arc length fraction (left -> right seen from inside)
    out = []
    for p in line:
        o = p - DRUM_C
        o.z = 0
        out.append(p + o.normalized() * CARD_OUT)
    acc = [0.0]
    for a, b in zip(out[:-1], out[1:]):
        acc.append(acc[-1] + (b - a).length)
    total = acc[-1]
    for i in range(len(out) - 1):
        a, b = out[i], out[i + 1]
        u0, u1 = acc[i] / total, acc[i + 1] / total
        quad = [Vector((a.x, a.y, CARD_Z[0])), Vector((b.x, b.y, CARD_Z[0])), Vector((b.x, b.y, CARD_Z[1])),
                Vector((a.x, a.y, CARD_Z[1]))]
        mb.face(quad, "backdrop_night", toward=Vector((DRUM_C.x, DRUM_C.y, 12.0)),
                uv=[(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
    log(f"backdrop card: {total:.1f} m x {CARD_Z[1] - CARD_Z[0]:.1f} m, {CARD_OUT} m outside the rim glazing "
        f"(image 4:1 -> {total / (CARD_Z[1] - CARD_Z[0]):.1f}:1), unlit")


def banner(mb, F, w, h, crop=(0.0, 1.0)):
    """cloth banner on frame F (x right, y up, z out of the wall), top edge at y = 0, hanging 0.08 off the wall with a
    slight belly; a steel rod with two brackets along the top"""
    cols = 4
    u0, u1 = crop
    for i in range(cols):
        xa, xb = -w / 2 + w * i / cols, -w / 2 + w * (i + 1) / cols
        ba = 0.08 + 0.03 * math.sin(math.pi * i / cols)
        bb = 0.08 + 0.03 * math.sin(math.pi * (i + 1) / cols)
        q = [F @ Vector((xa, -h, ba)), F @ Vector((xb, -h, bb)), F @ Vector((xb, 0, bb)), F @ Vector((xa, 0, ba))]
        ua, ub = u0 + (u1 - u0) * i / cols, u0 + (u1 - u0) * (i + 1) / cols
        mb.face(q, "banner", toward=F @ Vector(((xa + xb) / 2, -h / 2, 2.0)), uv=[(ua, 0.0), (ub, 0.0), (ub, 1.0), (ua, 1.0)])
    mb.cyl(F @ Vector((-w / 2 - 0.08, 0.02, 0.09)), F @ Vector((w / 2 + 0.08, 0.02, 0.09)), 0.02, "steel_dark", segs=6)
    for x in (-w / 2 + 0.05, w / 2 - 0.05):
        mb.beam(F @ Vector((x, 0.02, 0.0)), F @ Vector((x, 0.02, 0.11)), 0.03, 0.05, "steel_dark")


def build_banners(mb, panels, pts, ops, stats):
    # rim piers between the bays
    for o0, o1 in zip(ops[:-1], ops[1:]):
        s_mid = (o0["at_m"] + o0["width_m"] + o1["at_m"]) / 2
        p, t = polyline_at(pts, s_mid)
        inward = DRUM_C - p
        inward.z = 0
        inward.normalize()
        tg = Vector((-inward.y, inward.x, 0))          # x right as seen from inside (facing the wall: -inward)
        F = Matrix((tg, Z, inward)).transposed().to_4x4()
        F.translation = Vector((p.x, p.y, PIER_Z + PIER_H / 2)) + inward * 0.3
        if near(F @ Vector((0, -PIER_H / 2, 0.1)), 0.25, "z03_wall_W-HULL") is None:
            banner(mb, F, PIER_W, PIER_H, crop=(0.12, 0.88))
            stats["banner_pier"] = stats.get("banner_pier", 0) + 1
        else:
            stats["banner_pier_skipped"] = stats.get("banner_pier_skipped", 0) + 1
    # hull west segment (no windows): large banners midway between the hull ribs (z03_model.build_glazing: ribs every
    # total / ceil(total / 6) m), on hall-facing hull planes, above the services and below the roof parts
    total = sum((b - a).length for a, b in zip(pts[:-1], pts[1:]))
    pitch = total / math.ceil(total / 6.0)
    first_bay = ops[0]["at_m"]
    s = pitch * 1.5
    while s < first_bay - 3.0:
        p, t = polyline_at(pts, s)
        pn = None
        for k in panels:
            if k.base != "W-HULL":
                continue
            sp = (Vector((p.x, p.y, 0)) - k.o).dot(k.t)
            if k.s0 + 1.0 < sp < k.s1 - 1.0 and abs((Vector((p.x, p.y, 0)) - k.o).dot(k.n) + 0.3) < 0.2:
                pn = (k, sp)
                break
        if pn:
            k, sp = pn
            F = k.F(sp, BANNER_Z + BANNER_H)
            ok = all(near(k.W(sp + du, BANNER_Z + dv, 0.12), 0.1, k.host) is None
                     for du in (-BANNER_W / 2, 0, BANNER_W / 2) for dv in (0.0, BANNER_H / 2, BANNER_H))
            if ok:
                banner(mb, F, BANNER_W, BANNER_H)
                stats["banner_hull"] = stats.get("banner_hull", 0) + 1
            else:
                stats["banner_hull_skipped"] = stats.get("banner_hull_skipped", 0) + 1
        s += pitch

# ------------------------------------------------------------------ steam anchors


def demo_dir(v):
    """Blender world direction -> demo frame (x = plan x, y up, z = plan y)"""
    return [round(v.x, 3), round(v.z, 3), round(-v.y, 3)]


def steam_anchors(vents):
    """2 vents per view (v1, v2): in front of the camera (within 45 deg of the view axis), 8..45 m away, nearest first"""
    chosen = []
    for vid, (cam, look) in VIEWS.items():
        c = P(*cam, 0.0)
        f = (P(*look, 0.0) - c).normalized()
        cand = []
        for pn, s, zc, kind in vents:
            w = pn.W(s, zc, 0.0)
            d = Vector((w.x - c.x, w.y - c.y, 0))
            L = d.length
            if 8.0 < L < 65.0 and d.normalized().dot(f) > math.cos(math.radians(44)) and pn.n.dot(-d.normalized()) > 0.2:
                cand.append((L + (6.0 if kind == "vent_high" else 0.0), pn, s, zc))
        cand.sort(key=lambda x: x[0])
        for L, pn, s, zc in cand[:2]:
            if any(abs(s - s2) < 0.1 and pn is p2 for _, p2, s2, _ in chosen):
                continue
            chosen.append((vid, pn, s, zc))
    out = []
    for i, (vid, pn, s, zc) in enumerate(chosen[:STEAM_MAX]):
        name = f"a03_walls_fx_steam_{i}"
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = "PLAIN_AXES"
        ob.empty_display_size = 0.15
        ob.location = pn.W(s, zc, 0.12)
        bpy.data.collections["Z03_prop"].objects.link(ob)
        ob["art_z03"] = True
        ex = {"fx": "steam", "kind": "vent", "radius_m": 0.35, "dir": demo_dir(pn.n), "src": f"wall vent {pn.base} ({vid})"}
        ob["z03_extras"] = json.dumps(ex)
        w = ob.location
        out.append(name)
        log("anchor", name, "plan", round(w.x, 2), round(800.0 - w.y, 2), "z", round(w.z, 2), json.dumps(ex))
    return out

# ------------------------------------------------------------------ main


def run(build_module):
    global B
    B = build_module
    KEEP.clear()
    TRIS.clear()
    raise_rim_windows()
    build_obstacles()
    panels = collect_panels()
    tube = build_tube(panels)

    mb = MB()
    stats, vents, pieces = {}, [], []
    for pn in panels:
        for name, h, r, key, top_min, segs, min_len, pitch in RUNS:
            if pn.zmax < pn.datum + top_min - 0.05 or pn.zmin > pn.datum + h - r:
                continue
            st = {}
            pieces += plan_run(pn, name, h, r, key, segs, min_len, pitch, st)
            for k, v in st.items():
                a = stats.setdefault(k, [0, 0.0])
                a[0] += v[0]
                a[1] += v[1]
    nj = join_runs(pieces, mb)
    build_runs(mb, pieces)
    log(f"run pieces {len(pieces)}, joined across plane edges {nj}")
    for pn in panels:
        place_fittings(mb, pn, stats, vents)
    for pn in panels:
        place_risers(mb, pn, stats)
    svc = mb.obj("a03_walls_services", "Z03_prop", smooth_angle=40)
    TRIS["services"] = tri_count(svc.data)

    mb = MB()
    rstats = {}
    pts, ops = build_rim(mb, rstats)
    build_backdrop(mb, pts, ops)
    build_banners(mb, panels, pts, ops, rstats)
    rim = mb.obj("a03_walls_rim", "Z03_wall")
    TRIS["rim"] = tri_count(rim.data)

    anchors = steam_anchors(vents)
    runs = {k: v for k, v in stats.items() if isinstance(v, list)}
    fits = {k: v for k, v in stats.items() if not isinstance(v, list)}
    log("runs (pieces, metres): " + ", ".join(f"{k} {v[0]} / {v[1]:.0f} m" for k, v in sorted(runs.items())))
    log("fittings: " + ", ".join(f"{k} {v}" for k, v in sorted(fits.items())))
    log("rim / banners: " + ", ".join(f"{k} {v}" for k, v in sorted(rstats.items())))
    for pn in panels:
        log(f"plane {pn.key()} s {pn.s1 - pn.s0:.1f} m, z {pn.zmin:.1f}..{pn.zmax:.1f}, datum {pn.datum:+.2f}, runs "
            + ", ".join(f"{k}:{len(v)}" for k, v in pn.runs.items()))
    log(f"steam anchors: {len(anchors)}")
    log(f"added triangles: services {TRIS['services']}, tube {TRIS['tube']}, rim + backdrop + banners {TRIS['rim']}, "
        f"total {sum(TRIS.values())}")
