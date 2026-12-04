"""ART-Z03 phase 2: modelling upgrades for zone 03 (called by ART-Z03_build.run, after the material phase).

Every new object is named a03_<what>, carries art_z03 = True and lives in the zone collection of its kind,
so the T-021 export picks it up as part of zone_03 (Z03_roof members stay under the roof cutaway toggle).
Greybox objects that a new piece replaces are parked in CHECKS/ART_Z03_replaced; replaced props are
deleted from the joined Z03_props mesh by their bc_src.
Frame: Blender world (X = plan x, Y = 800 - plan y, Z up). Build data: zones/03-ticket-hall/build.json.
"""
import math
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

import z03_materials as zm
import z03_shapes as S
import bc_lib

B = None          # the build module (log, park, BUILD, WALLS, objs_in, ...)


def P(x, y, z=0.0):
    return Vector((x, 800.0 - y, z))


def bearing_dir(b):
    return Vector((math.sin(math.radians(b)), math.cos(math.radians(b)), 0.0))

# ------------------------------------------------------------------ mesh builder


class MB:
    """collects geometry with a material key per face, then becomes one object"""

    def __init__(self):
        self.bm = bmesh.new()
        self.keys = []
        self.kidx = []

    def _k(self, key):
        if key not in self.keys:
            self.keys.append(key)
        return self.keys.index(key)

    def face(self, pts, key, inside=None, toward=None, uv=None):
        """one face; its normal is turned to point away from `inside` or toward `toward` (world points).
        Faces must be oriented here: every face has its own vertices, so recalc_face_normals cannot
        orient them, and the AO bake shoots its rays along the normal. uv: one (u, v) per point, for
        unique-texture materials (uv_project leaves faces of tile-less materials alone)."""
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = self._k(key)
        if uv is not None:
            lay = self.bm.loops.layers.uv.get("UVMap") or self.bm.loops.layers.uv.new("UVMap")
            for lp, (vv, t) in zip(f.loops, zip(vs, uv)):
                lp[lay].uv = t
        ref = inside if inside is not None else toward
        if ref is not None:
            f.normal_update()
            d = f.calc_center_median() - ref
            if (d.dot(f.normal) < 0) == (inside is not None):
                f.normal_flip()
        return f

    def box(self, M, size, key, base=False, keys=None):
        """box of size (sx, sy, sz) in frame M (centre, or base centre if base); keys: per-side override
        dict with '+z','-z','+x','-x','+y','-y'"""
        sx, sy, sz = (s / 2 for s in size)
        oz = sz if base else 0.0
        c = [M @ Vector((x * sx, y * sy, z * sz + oz)) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
        sides = {"-z": (0, 2, 3, 1), "+z": (4, 5, 7, 6), "-y": (0, 1, 5, 4), "+y": (2, 6, 7, 3),
                 "-x": (0, 4, 6, 2), "+x": (1, 3, 7, 5)}
        for s, ids in sides.items():
            k = (keys or {}).get(s, key)
            if k is None:
                continue
            self.face([c[i] for i in ids], k, inside=M @ Vector((0, 0, oz)))

    def beam(self, a, b, w, h, key, up=Vector((0, 0, 1)), keys=None):
        """box from point a to point b with cross-section w (sideways) x h (along up)"""
        d = b - a
        L = d.length
        if L < 1e-6:
            return
        x = d.normalized()
        upv = up if abs(x.dot(up)) < 0.99 else Vector((1, 0, 0))
        y = upv.cross(x).normalized()
        z = x.cross(y).normalized()
        M = Matrix((x, y, z)).transposed().to_4x4()
        M.translation = (a + b) / 2
        self.box(M, (L, w, h), key, keys=keys)

    def cyl(self, a, b, r, key, segs=8, caps=True, r2=None):
        d = b - a
        L = d.length
        if L < 1e-6:
            return
        z = d.normalized()
        x = (Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))).cross(z).normalized()
        y = z.cross(x)
        r2 = r if r2 is None else r2
        ring0 = [a + (x * math.cos(t) + y * math.sin(t)) * r for t in (2 * math.pi * i / segs for i in range(segs))]
        ring1 = [b + (x * math.cos(t) + y * math.sin(t)) * r2 for t in (2 * math.pi * i / segs for i in range(segs))]
        mid = (a + b) / 2
        for i in range(segs):
            j = (i + 1) % segs
            self.face([ring0[i], ring0[j], ring1[j], ring1[i]], key, inside=mid)
        if caps:
            self.face(list(reversed(ring0)), key, inside=mid)
            if r2 > 1e-4:
                self.face(ring1, key, inside=mid)

    def obj(self, name, coll, smooth_angle=None, weld=False):
        me = bpy.data.meshes.new(name)
        if weld:     # join coincident vertices so smooth shading spans the faces of each primitive
            bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-5)
        self.bm.to_mesh(me)
        self.bm.free()
        for k in self.keys:
            me.materials.append(zm.material(k))
        ob = bpy.data.objects.new(name, me)
        bpy.data.collections[coll].objects.link(ob)
        ob["art_z03"] = True
        if smooth_angle:
            me.shade_smooth()
            try:
                me.set_sharp_from_angle(angle=math.radians(smooth_angle))
            except Exception:
                pass
        zm.uv_project(ob, "world")
        return ob


def poly_points(line):
    return [P(x, y) for x, y in line]


def walk_line(pts, step):
    """yield (s, point, tangent) along a polyline every ~step (always includes the ends)"""
    segs = list(zip(pts[:-1], pts[1:]))
    total = sum((b - a).length for a, b in segs)
    n = max(1, int(math.ceil(total / step)))
    out = []
    for i in range(n + 1):
        s = total * i / n
        acc = 0
        for a, b in segs:
            L = (b - a).length
            if acc + L >= s - 1e-6 or (a, b) == segs[-1]:
                t = (s - acc) / L if L else 0
                out.append((s, a.lerp(b, min(max(t, 0), 1)), (b - a).normalized()))
                break
            acc += L
    return out, total


def sub_polyline(pts, s0, s1):
    """polyline between arc lengths s0..s1"""
    out = []
    acc = 0
    for a, b in zip(pts[:-1], pts[1:]):
        L = (b - a).length
        lo, hi = max(s0, acc), min(s1, acc + L)
        if hi > lo + 1e-6:
            pa = a.lerp(b, (lo - acc) / L)
            pb = a.lerp(b, (hi - acc) / L)
            if not out or (out[-1] - pa).length > 1e-6:
                out.append(pa)
            out.append(pb)
        acc += L
    return out

# ------------------------------------------------------------------ 1. railings


def railing(mb, pts, base, top, toe=False, post_step=1.5):
    """posts (black), hazard-yellow top rail and mid rail, optional toe board (black)"""
    if len(pts) < 2:
        return
    samples, total = walk_line(pts, post_step)
    for s, p, t in samples:
        mb.cyl(Vector((p.x, p.y, base)), Vector((p.x, p.y, top - 0.04)), 0.025, "composite_black", segs=8)
    for a, b in zip(pts[:-1], pts[1:]):
        A, Bv = Vector((a.x, a.y, 0)), Vector((b.x, b.y, 0))
        mb.cyl(A + Vector((0, 0, top - 0.03)), Bv + Vector((0, 0, top - 0.03)), 0.03, "paint_yellow", segs=8)
        mb.cyl(A + Vector((0, 0, base + 0.5)), Bv + Vector((0, 0, base + 0.5)), 0.016, "paint_yellow", segs=6)
        if toe:
            mb.beam(A + Vector((0, 0, base + 0.05)), Bv + Vector((0, 0, base + 0.05)), 0.02, 0.1, "composite_black")


def build_railings():
    mb = MB()
    n = 0
    for w in B.BUILD["walls"]:
        if w["kind"] != "fence" or w["id"] == "W-CW-GATE":
            continue
        ob = bpy.data.objects.get(f"z03_wall_{w['id']}")
        pts = poly_points(w["line"])
        _, total = walk_line(pts, 10)
        cuts = sorted((o["at_m"], o["at_m"] + o["width_m"]) for o in w.get("openings", []))
        spans, s = [], 0.0
        for a, b in cuts:
            spans.append((s, a))
            s = b
        spans.append((s, total))
        for a, b in spans:
            if b - a > 0.05:
                railing(mb, sub_polyline(pts, a, b), w["base_z"], w["top_z"], toe=w["base_z"] > 0.5)
        if ob:
            B.park(ob)
        n += 1
    # fence props (gate line gap, Ram Well, avenue edge)
    for p in B.BUILD["placements"]:
        if p["ref"] == "prop:handrail-fence":
            railing(mb, poly_points(p["line"]), p.get("z", 0.0) or 0.0, (p.get("z", 0.0) or 0.0) + 1.0)
            n += 1
    mb.obj("a03_railings", "Z03_wall")
    B.log(f"railings: {n} runs")

# ------------------------------------------------------------------ 2. frame columns


def build_columns():
    mb = MB()
    n = 0
    for s in B.BUILD["structure"]:
        if s["kind"] != "column" or not re.match(r"C(155|195|228)-", s["id"]):
            continue
        ob = bpy.data.objects.get(f"z03_structure_{s['id']}")
        x, y = s["pos"]
        z0, z1 = s["base_z"], s["top_z"]
        # radial frame: local X tangential, local Y radial (toward the drum centre)
        rad = (Vector((600, 400, 0)) - P(x, y)).normalized()
        rad.z = 0
        rad.normalize()
        tan = rad.cross(Vector((0, 0, 1)))
        M = Matrix((tan, rad, Vector((0, 0, 1)))).transposed().to_4x4()
        M.translation = P(x, y, z0)

        def at(dz, M=M):
            m = M.copy()
            m.translation = M @ Vector((0, 0, dz))
            return m
        H = z1 - z0
        # H-section: two flanges + web, teal ribbed steel
        for sy in (-1, 1):
            m = at(0)
            m.translation = M @ Vector((0, sy * 0.27, 0))
            mb.box(m, (0.6, 0.06, H), "steel_teal", base=True)
        mb.box(at(0), (0.05, 0.48, H), "steel_teal", base=True)
        # base plate, column guard with hazard stripes, cap plate + knee braces to the ring beam
        mb.box(at(0), (0.8, 0.8, 0.04), "steel_dark", base=True)
        # T-012: guard raised 1.1 -> 1.6 m (concept V2: the hazard wrap reaches about head height)
        S.soft_box(mb, at(0.04), 0.36, 0.36, 0.0, 1.55, 0.1, "hazard_stripes", top=None)
        S.soft_box(mb, at(1.59), 0.365, 0.365, 0.0, 0.05, 0.105, "composite_black", rt=0.02)
        mb.box(at(H - 0.05), (0.8, 0.8, 0.05), "steel_dark", base=True)
        for sy in (-1, 1):
            a = M @ Vector((0, sy * 0.3, H - 1.6))
            b = M @ Vector((0, sy * 1.3, H))
            mb.beam(a, b, 0.14, 0.14, "steel_teal")
        if ob:
            B.park(ob)
        n += 1
    mb.obj("a03_columns", "Z03_structure")
    B.log(f"columns: {n}")

# ------------------------------------------------------------------ 3. roof trusses


def build_trusses():
    mb = MB()
    n = 0
    for s in B.BUILD["structure"]:
        if s["kind"] != "truss" or not s["id"].startswith("RF-T"):
            continue
        ob = bpy.data.objects.get(f"z03_structure_{s['id']}")
        a, b = P(*s["line"][0]), P(*s["line"][1])
        z0, z1 = s["base_z"], s["top_z"]
        ch = 0.22
        bot0, bot1 = Vector((a.x, a.y, z0 + ch / 2)), Vector((b.x, b.y, z0 + ch / 2))
        top0, top1 = Vector((a.x, a.y, z1 - ch / 2)), Vector((b.x, b.y, z1 - ch / 2))
        mb.beam(bot0, bot1, 0.36, ch, "steel_teal")
        mb.beam(top0, top1, 0.4, ch, "steel_teal")
        L = (b - a).length
        k = max(2, int(round(L / 2.4)))
        for i in range(k + 1):
            t = i / k
            pb = bot0.lerp(bot1, t)
            pt = top0.lerp(top1, t)
            mb.beam(pb, pt, 0.14, 0.14, "steel_teal", up=(b - a).normalized())
            if i < k:
                t2 = (i + 1) / k
                q = top0.lerp(top1, t2) if i % 2 == 0 else bot0.lerp(bot1, t2)
                p0 = pb if i % 2 == 0 else pt
                mb.beam(p0, q, 0.1, 0.1, "steel_teal", up=(b - a).normalized().cross(Vector((0, 0, 1))))
        if ob:
            B.park(ob)
        n += 1
    mb.obj("a03_trusses", "Z03_roof")
    B.log(f"trusses: {n}")

# ------------------------------------------------------------------ 4. escalators


def build_escalators():
    mb = MB()
    V = {v["id"]: v for v in B.BUILD["vertical"]}
    for vid, half in (("V-ESC1", 0.62), ("V-ESC2", 0.62), ("V-ESC3", 0.62), ("V-ESCST", 0.82)):
        v = V[vid]
        a = P(*v["from"]["pos"], v["from"]["z"])
        b = P(*v["to"]["pos"], v["to"]["z"])
        d = Vector((b.x - a.x, b.y - a.y, 0))
        L = d.length
        d.normalize()
        lat = Vector((0, 0, 1)).cross(d)
        rise = b.z - a.z

        def pt(s, l, dz):
            zz = a.z + rise * min(max(s / L, 0), 1)
            q = a + d * s + lat * l
            return Vector((q.x, q.y, zz + dz))
        stations = [-1.2, 0.0, L, L + 1.2]
        for side in (-1, 1):
            l = side * half
            for s0, s1 in zip(stations[:-1], stations[1:]):
                # glass balustrade 0.15..1.0 over the step line, deck cover below it, skirt panel 0.9 under it
                mb.face([pt(s0, l, 0.15), pt(s1, l, 0.15), pt(s1, l, 0.98), pt(s0, l, 0.98)], "glass_clear")
                mb.beam(pt(s0, l, 1.0), pt(s1, l, 1.0), 0.09, 0.07, "paint_yellow")
                mb.beam(pt(s0, l, 0.07), pt(s1, l, 0.07), 0.16, 0.14, "shell_white")
                if 0 <= s0 < L:
                    mb.face([pt(s0, l, -0.85), pt(s1, l, -0.85), pt(s1, l, 0.0), pt(s0, l, 0.0)], "shell_white",
                            toward=pt((s0 + s1) / 2, 0, -0.4))
            # newel: end caps of the handrail loop
            for s in (stations[0], stations[-1]):
                mb.cyl(pt(s, l, 0.0), pt(s, l, 1.04), 0.06, "composite_black", segs=10)
        if vid != "V-ESCST":
            # comb plates at the foot and the head, ES-1 style turquoise comb line
            for s, sign in ((-0.6, 1), (L + 0.6, -1)):
                c = pt(s, 0, 0.012)
                M = Matrix((d, lat, Vector((0, 0, 1)))).transposed().to_4x4()
                M.translation = c
                mb.box(M, (1.2, 1.1, 0.024), "aluminium_ribbed")
                M2 = M.copy()
                M2.translation = pt(s + sign * 0.6, 0, 0.026)
                mb.box(M2, (0.05, 1.0, 0.012), "led_turq")
    # floor housing with gull-wing lid at the foot of the band (centre of the three escalators)
    ob = mb.obj("a03_escalators", "Z03_vertical")
    B.log("escalators dressed")

# ------------------------------------------------------------------ 5. tactile strips


def offset_polyline(pts, off):
    out = []
    for i, p in enumerate(pts):
        ds = []
        if i > 0:
            ds.append((p - pts[i - 1]).normalized())
        if i < len(pts) - 1:
            ds.append((pts[i + 1] - p).normalized())
        t = sum(ds, Vector()).normalized()
        nrm = Vector((-t.y, t.x, 0))
        out.append(p + nrm * off)
    return out


def strip(mb, pts, z, width, key, h=0.004):
    for a, b in zip(pts[:-1], pts[1:]):
        d = (b - a)
        d.z = 0
        if d.length < 1e-3:
            continue
        dn = d.normalized()
        a2, b2 = a - dn * width / 2, b + dn * width / 2      # overlap the joints
        mb.beam(Vector((a2.x, a2.y, z + h / 2)), Vector((b2.x, b2.y, z + h / 2)), width, h, key)


def build_floor_marks():
    mb = MB()
    pl = {p["id"]: p for p in B.BUILD["placements"]}
    for pid in ("WF6-MAIN", "WF6-L"):
        pts = poly_points(pl[pid]["line"])
        strip(mb, offset_polyline(pts, 0.55), 0.0, 0.3, "tactile_yellow")
    # warning bands: step head of the Long Steps, escalator foot, both faces of the gate line
    strip(mb, offset_polyline(poly_points([[488.4, 308.7], [495.1, 301.3]]), -0.5), 0.0, 0.6, "tactile_yellow")
    V = {v["id"]: v for v in B.BUILD["vertical"]}
    a1, a3 = P(*V["V-ESC1"]["from"]["pos"]), P(*V["V-ESCST"]["from"]["pos"])
    d = (P(*V["V-ESC1"]["to"]["pos"]) - a1)
    d.z = 0
    d.normalize()
    lat = Vector((0, 0, 1)).cross(d)
    strip(mb, [a1 - d * 2.0 + lat * 0.9, a3 - d * 2.0 - lat * 0.9], 0.0, 0.6, "tactile_yellow")
    # painted hazard line along the paid side of the gate line (bearing 299.8 hinge line), 1.6 m in
    g0, g1 = P(447.98, 308.66), P(438.68, 307.61)
    strip(mb, [P(450.2, 307.2), P(440.0, 301.3)], 0.0, 0.1, "paint_yellow", h=0.003)
    mb.obj("a03_floor_marks", "Z03_surface")
    B.log("floor marks")

# ------------------------------------------------------------------ 6. glazing, hull


def polyline_at(pts, s):
    acc = 0
    for a, b in zip(pts[:-1], pts[1:]):
        L = (b - a).length
        if acc + L >= s:
            return a.lerp(b, (s - acc) / L), (b - a).normalized()
        acc += L
    return pts[-1], (pts[-1] - pts[-2]).normalized()


def build_glazing():
    mb = MB()
    for wid in ("W-PITW", "W-PITE", "W-PORTAL-UP"):
        w = B.WALLS[wid]
        pts = poly_points(w["line"])
        z0 = 0.0 if wid != "W-PORTAL-UP" else -1.0
        samples, total = walk_line(pts, 2.4)
        for s, p, t in samples:
            nrm = Vector((-t.y, t.x, 0))
            mb.beam(Vector((p.x, p.y, z0)), Vector((p.x, p.y, 17.6)), 0.6, 0.14, "composite_black",
                    up=nrm)
        for zz in (4.0, 8.0, 12.0):
            for a, b in zip(pts[:-1], pts[1:]):
                mb.beam(Vector((a.x, a.y, zz)), Vector((b.x, b.y, zz)), 0.5, 0.1, "composite_black")
        if wid != "W-PORTAL-UP":       # sill / residents' pot shelf
            for a, b in zip(pts[:-1], pts[1:]):
                mb.beam(Vector((a.x, a.y, 0.25)), Vector((b.x, b.y, 0.25)), 0.9, 0.5, "shell_white",
                        keys={"+z": "shell_white"})
    # hull: window glass in the rim band openings, ribs every 6 m on the inner face
    w = B.WALLS["W-HULL"]
    pts = poly_points(w["line"])
    for o in w.get("openings", []):
        p0, t0 = polyline_at(pts, o["at_m"])
        p1, _ = polyline_at(pts, o["at_m"] + o["width_m"])
        zs, zh = w["base_z"] + o["sill_m"], w["base_z"] + o["head_m"]
        mb.face([Vector((p0.x, p0.y, zs)), Vector((p1.x, p1.y, zs)), Vector((p1.x, p1.y, zh)), Vector((p0.x, p0.y, zh))], "glass_clear")
        for p in (p0, p1):
            mb.beam(Vector((p.x, p.y, zs)), Vector((p.x, p.y, zh)), 0.7, 0.18, "composite_black",
                    up=Vector((-t0.y, t0.x, 0)))
        mb.beam(Vector((p0.x, p0.y, zs)), Vector((p1.x, p1.y, zs)), 0.75, 0.2, "composite_black")
    centre = P(600, 400)
    samples, total = walk_line(pts, 6.0)
    for s, p, t in samples[1:-1]:
        inward = (centre - p)
        inward.z = 0
        inward.normalize()
        q = p + inward * 0.38
        mb.beam(Vector((q.x, q.y, 0.15)), Vector((q.x, q.y, 16.4)), 0.36, 0.22, "shell_white", up=inward)
        mb.beam(Vector((q.x, q.y, 0.0)), Vector((q.x, q.y, 1.0)), 0.42, 0.28, "composite_black", up=inward)
    mb.obj("a03_glazing", "Z03_wall")
    B.log("glazing + hull")

# ------------------------------------------------------------------ 7. props


def prop_rows():
    rows = {}
    for r in bc_lib.read_placements(zone="03"):
        rows[r["id"]] = r
    return rows


def frame(row):
    M, size = bc_lib.placement_box(row)
    return M, size


def remove_prop_faces(prefixes):
    ob = bpy.data.objects["Z03_props"]
    srcs = [s for s in str(ob.get("bc_sources", "")).split("\n") if s]
    me = ob.data
    vals = [0] * len(me.polygons)
    me.attributes["bc_src"].data.foreach_get("value", vals)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    kill = [bm.faces[i] for i, v in enumerate(vals) if 0 < v <= len(srcs) and re.search(prefixes, srcs[v - 1])]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(kill)


def L(M, x, y, z):
    """local spec-frame point (x right, y front, z up) -> world, using the element frame (front = -Y)"""
    return M @ Vector((x, -y, z))


def sub(M, x, y, z):
    m = M.copy()
    m.translation = L(M, x, y, z)
    return m


def tm7(mb, M):
    """TM-7 ticket machine: toe-kick plinth with floor glow, moulded shell, bezelled fascia with the touch
    screen, keypad, card reader, ticket slot and retrieval bin; side stripes, vents and grab handle"""
    S.soft_box(mb, M, 0.36, 0.26, 0.0, 0.1, 0.05, "composite_black", top=None)
    S.plate(mb, S.face_frame(M, (0, -0.26, 0), (1, 0, 0), (0, 0, 1)), 0, 0.05, 0.56, 0.014, -0.002, 0.004,
            "led_turq", r=0.006)
    S.soft_box(mb, M, 0.4, 0.3, 0.1, 1.8, 0.08, "shell_white", rt=0.07, rb=0.012)
    F = S.face_frame(M, (0, -0.3, 0), (1, 0, 0), (0, 0, 1))
    S.frame_ring(mb, F, 0, 1.065, 0.58, 1.23, 0.018, 0.02, "shell_white", r=0.04, inner_d=-0.002)
    S.plate(mb, F, 0, 1.065, 0.58, 1.23, -0.004, 0.001, "composite_black", r=0.04)
    S.frame_ring(mb, F, 0, 1.36, 0.42, 0.56, 0.012, 0.008, "composite_black", r=0.012, inner_d=0.001)
    S.screen(mb, F, 0, 1.36, 0.42, 0.56, "tvm", 0.0015)
    S.button_grid(mb, F, -0.13, 0.93, 3, 4, 0.05, 0.038, "shell_white", 0.001, 0.009, accent=(11, "orange"))
    S.plate(mb, F, 0.15, 0.95, 0.13, 0.17, 0.001, 0.012, "steel_dark", r=0.015)
    S.plate(mb, F, 0.15, 0.98, 0.08, 0.01, 0.012, 0.014, "led_turq", r=0.003)
    S.plate(mb, F, 0, 0.72, 0.28, 0.06, 0.001, 0.009, "orange", r=0.01)
    S.plate(mb, F, 0, 0.72, 0.22, 0.016, 0.009, 0.0095, "composite_black")
    S.frame_ring(mb, F, 0, 0.55, 0.32, 0.12, 0.016, 0.02, "shell_white", r=0.02, inner_d=-0.004)
    S.plate(mb, F, 0, 0.565, 0.3, 0.06, 0.004, 0.012, "glass_smoked", r=0.01)
    S.plate(mb, F, 0, 1.745, 0.5, 0.02, -0.004, 0.006, "orange", r=0.008)
    for side, sg in (((0.4, 0, 0), (0, 1, 0)), ((-0.4, 0, 0), (0, -1, 0))):
        Fs = S.face_frame(M, side, sg, (0, 0, 1))
        k = sg[1]
        S.stripes(mb, Fs, -0.1 * k, 0.6, 0.34, 0.42, 3, ["paint_yellow", "composite_black", "paint_yellow"], slant=0.3)
        S.vent(mb, Fs, 0.12 * k, 1.35, 0.2, 0.34, 7)
        S.panel_outline(mb, Fs, 0.0, 1.0, 0.44, 1.6)
        S.plate(mb, Fs, -0.12 * k, 1.2, 0.03, 0.22, -0.002, 0.03, "composite_black", r=0.012)


def at_(M, x, y, z):
    """element frame moved to the local spec-frame point (x right, y front, z up)"""
    return sub(M, x, y, z)


def stanchion(mb, M):
    c = L(M, 0, 0, 0)
    mb.cyl(c, c + Vector((0, 0, 0.03)), 0.17, "composite_black", segs=16)
    mb.cyl(c + Vector((0, 0, 0.03)), c + Vector((0, 0, 0.95)), 0.032, "composite_black", segs=10)
    mb.cyl(c + Vector((0, 0, 0.95)), c + Vector((0, 0, 1.0)), 0.045, "paint_yellow", segs=10)


def cart(mb, M):
    for x in (-0.24, 0.24):
        for y in (-0.38, 0.38):
            c = L(M, x, y, 0.06)
            mb.cyl(c + (M.to_3x3() @ Vector((-0.02, 0, 0))), c + (M.to_3x3() @ Vector((0.02, 0, 0))), 0.06, "composite_black", segs=10)
    mb.box(sub(M, 0, 0, 0.14), (0.56, 0.9, 0.03), "steel_dark", base=True)
    mb.box(sub(M, 0, 0, 0.18), (0.56, 0.86, 0.55), "grating", base=True, keys={"+z": None})
    for x in (-0.28, 0.28):
        for y in (-0.44, 0.44):
            mb.cyl(L(M, x, y, 0.14), L(M, x, y, 0.75), 0.012, "steel_dark", segs=6, caps=False)
    for x in (-0.25, 0.25):
        mb.cyl(L(M, x, -0.45, 0.7), L(M, x, -0.52, 1.0), 0.015, "steel_dark", segs=6)
    mb.cyl(L(M, -0.27, -0.52, 1.0), L(M, 0.27, -0.52, 1.0), 0.025, "orange", segs=8)


def bin_(mb, M):
    c = L(M, 0, 0, 0)
    mb.cyl(c, c + Vector((0, 0, 0.06)), 0.28, "composite_black", segs=24)
    mb.cyl(c + Vector((0, 0, 0.06)), c + Vector((0, 0, 0.82)), 0.3, "shell_white", segs=24)
    mb.cyl(c + Vector((0, 0, 0.82)), c + Vector((0, 0, 0.9)), 0.31, "paint_yellow", segs=20)
    mb.cyl(c + Vector((0, 0, 0.9)), c + Vector((0, 0, 0.98)), 0.29, "composite_black", segs=20, r2=0.2)
    mb.box(sub(M, 0, 0.29, 0.86), (0.16, 0.03, 0.06), "composite_black", base=True)


def hose(mb, M):
    S.soft_box(mb, M, 0.35, 0.15, 0.0, 0.9, 0.04, "composite_black", rt=0.03)
    F = S.face_frame(M, (0, -0.15, 0), (1, 0, 0), (0, 0, 1))
    S.frame_ring(mb, F, 0, 0.45, 0.58, 0.72, 0.015, 0.012, "alarm_red", r=0.02, inner_d=0.002)
    S.plate(mb, F, 0, 0.45, 0.58, 0.72, 0.0, 0.004, "alarm_red", r=0.02)
    S.plate(mb, F, 0, 0.55, 0.36, 0.36, 0.004, 0.006, "glass_smoked", r=0.03)
    S.plate(mb, F, 0, 0.78, 0.3, 0.05, 0.004, 0.008, "shell_white", r=0.01)
    S.plate(mb, F, 0.24, 0.45, 0.025, 0.12, 0.004, 0.025, "steel_dark", r=0.01)


def plant(mb, M):
    c = L(M, 0, 0, 0)
    mb.cyl(c, c + Vector((0, 0, 0.32)), 0.15, "ceramic", segs=14, r2=0.18)
    mb.cyl(c + Vector((0, 0, 0.3)), c + Vector((0, 0, 0.78)), 0.2, "foliage", segs=10, r2=0.0)
    mb.cyl(c + Vector((0, 0, 0.5)), c + Vector((0, 0, 0.82)), 0.15, "foliage", segs=10, r2=0.0)


def brush(mb, M):
    S.soft_box(mb, M, 0.45, 0.35, 0.0, 0.12, 0.05, "composite_black", rt=0.02)
    S.soft_box(mb, at_(M, 0, -0.15, 0.12), 0.45, 0.2, 0.0, 1.08, 0.08, "shell_white", rt=0.08)
    for y, z in ((0.2, 0.25), (0.0, 0.3)):
        a, b = L(M, -0.35, y, z), L(M, 0.35, y, z)
        mb.cyl(a, b, 0.11, "composite_black", segs=16)
        mb.cyl(a + (b - a).normalized() * -0.04, a, 0.06, "steel_dark", segs=12)
    F = S.face_frame(M, (0, -0.05, 0), (1, 0, 0), (0, 0, 1))
    S.plate(mb, F, 0, 1.0, 0.6, 0.1, -0.004, 0.006, "composite_black", r=0.02)
    S.plate(mb, F, 0, 1.0, 0.5, 0.02, 0.006, 0.008, "led_turq", r=0.006)
    for x in (-0.42, 0.42):
        mb.cyl(L(M, x, 0.1, 0.12), L(M, x, 0.1, 0.85), 0.018, "steel_dark", segs=8)
    mb.cyl(L(M, -0.42, 0.1, 0.85), L(M, 0.42, 0.1, 0.85), 0.022, "orange", segs=10)


def level_bob(mb, row):
    c = P(row["x"], row["y"], 0.0)
    mb.cyl(c, c + Vector((0, 0, 0.012)), 2.5, "floor_target", segs=48)
    mb.cyl(c + Vector((0, 0, 0.0)), c + Vector((0, 0, 0.02)), 2.62, "steel_dark", segs=48, caps=False)
    bob0 = c + Vector((0, 0, 0.3))
    mb.cyl(bob0, bob0 + Vector((0, 0, 0.12)), 0.0, "composite_black", segs=16, r2=0.09)
    mb.cyl(bob0 + Vector((0, 0, 0.12)), bob0 + Vector((0, 0, 0.42)), 0.09, "shell_white", segs=16, r2=0.15)
    mb.cyl(bob0 + Vector((0, 0, 0.42)), bob0 + Vector((0, 0, 0.55)), 0.15, "shell_white", segs=16, r2=0.04)
    mb.cyl(bob0 + Vector((0, 0, 0.55)), c + Vector((0, 0, 16.4)), 0.006, "steel_dark", segs=4, caps=False)
    # chart recorder on the target's rim
    M = Matrix.Translation(c + Vector((0, -2.9, 0)))
    S.soft_box(mb, M, 0.45, 0.225, 0.0, 1.2, 0.06, "shell_white", rt=0.05)
    mb.box(Matrix.Translation(c + Vector((0, -2.66, 0.65))), (0.6, 0.03, 0.4), "glass_smoked", base=True)
    mb.box(Matrix.Translation(c + Vector((0, -2.64, 0.72))), (0.5, 0.02, 0.26), "paper", base=True)


def build_props():
    rows = prop_rows()
    mb = MB()
    counts = {}
    # PR-STAN (queue stanchions + their lane belts) and PR-CART (kago carts -> luggage trolleys) are built by the
    # alive pass, z03_alive_props.py (T-011); stanchion() / cart() stay for reference
    makers = [(r"^PR-TM7", tm7), (r"^PR-BIN", bin_),
              (r"^PR-HOSE", hose), (r"^PR-PLANT", plant), (r"^PR-BRUSH", brush)]
    for pid, row in sorted(rows.items()):
        for rx, fn in makers:
            if re.search(rx, pid):
                M, size = frame(row)
                fn(mb, M)
                counts[rx] = counts.get(rx, 0) + 1
        if pid == "PR-BOB":
            level_bob(mb, row)
    killed = remove_prop_faces(r"PR-(TM7|STAN|CART|BIN|HOSE|PLANT|BRUSH|BOB|FENCE)")
    ob = mb.obj("a03_props", "Z03_prop")
    B.log(f"props modelled {counts}; removed {killed} greybox prop faces")
    permit_wall_face()


def permit_wall_face():
    """Paper Permit Wall: unique texture on the face toward the avenue (away from the Station Office)"""
    ob = bpy.data.objects["Z03_props"]
    srcs = [s for s in str(ob.get("bc_sources", "")).split("\n") if s]
    k = srcs.index("z03_prop_PR-PERMITWALL") + 1
    me = ob.data
    vals = [0] * len(me.polygons)
    me.attributes["bc_src"].data.foreach_get("value", vals)
    mat = zm.material("permit_wall")
    if mat.name not in [m.name for m in me.materials]:
        me.materials.append(mat)
    mi = [m.name for m in me.materials].index(mat.name)
    a, b = P(480.1, 301.8), P(488.6, 308.7)
    so = P(476.4, 334.3)
    u = (b - a).normalized()
    nrm = Vector((-u.y, u.x, 0))
    mid = (a + b) / 2
    if (so - mid).dot(nrm) > 0:
        nrm = -nrm
    uv = me.uv_layers.active.data
    n = 0
    for p in me.polygons:
        if vals[p.index] == k and p.normal.dot(nrm) > 0.9:
            p.material_index = mi
            # u along the face as seen from the avenue (left -> right), v up 0..3 m
            right = Vector((0, 0, 1)).cross(nrm) * -1
            right = -right if right.dot(u) < 0 else right
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                uu = (co - a).dot(u) / (b - a).length
                if right.dot(u) < 0:
                    uu = 1 - uu
                uv[li].uv = (uu, co.z / 3.0)
            n += 1
    me.update()
    B.log(f"permit wall faces: {n}")

# ------------------------------------------------------------------ 8. signs


SIGN_GRID = ["B", "C", "L", "NW-3", "W-3", "S-36", "spare", "ticker"]     # the original 4 x 2 cells, by index


def cell_uv(cell):
    """sign atlas cell (index into SIGN_GRID or a cell name of tex/sets.json signs.cells) -> (u0, v0, du, dv)"""
    meta = zm.SETS["signs"]
    W, H = meta["size"]
    x0, y0, x1, y1 = meta["cells"][SIGN_GRID[cell] if isinstance(cell, int) else cell]
    return x0 / W, 1 - y1 / H, (x1 - x0) / W, (y1 - y0) / H


def map_sign_mesh(me, cell, sub_v=None):
    """front (-Y) and back (+Y) faces of a plate mesh -> atlas cell; other faces keep their UVs"""
    xs = [v.co.x for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    u0, v0, du, dv = cell_uv(cell)
    if sub_v:
        v0, dv = v0 + dv * sub_v[0], dv * (sub_v[1] - sub_v[0])
    uv = me.uv_layers.active.data
    for p in me.polygons:
        if abs(p.normal.y) < 0.7:
            continue
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uu = (co.x - x0) / max(x1 - x0, 1e-6)
            if p.normal.y > 0:
                uu = 1 - uu
            uv[li].uv = (u0 + du * uu, v0 + dv * (co.z - z0) / max(z1 - z0, 1e-6))


def sign_material_on(me, key="signs"):
    mat = zm.material(key)
    me.materials.clear()
    me.materials.append(mat)


def build_signs():
    lib = bpy.data.collections
    # WF-1 zone blade and WF-8 wall plates read NW-3 (cell 3). T-012: the blade is a backlit lightbox (emissive
    # "signs", its plate cell has emission); the wall plates use the unlit twin signs_print (pool-light rule D T-010.3)
    for kc, part, key in (("KIT_wayfinding_WF-1", "wf1-blade-box_02", "signs"), ("KIT_wayfinding_WF-8", "wf8-plate", "signs_print")):
        for o in lib[kc].all_objects:
            if part in o.name and o.type == "MESH":
                me = o.data
                # keep black edges: sign material only on the two big faces
                sm = zm.material(key)
                if sm.name not in [m.name for m in me.materials]:
                    me.materials.append(sm)
                si = [m.name for m in me.materials].index(sm.name)
                for p in me.polygons:
                    if abs(p.normal.y) > 0.7:
                        p.material_index = si
                map_sign_mesh(me, 3)
    # WF-4 ticker displays: turquoise dot-matrix text line (cell 7, first line)
    for kc in ("KIT_wayfinding_WF-4__3mod", "KIT_wayfinding_WF-4__4mod"):
        for o in lib[kc].all_objects:
            if o.type == "MESH" and re.search(r"ticker-module_0[45]", o.name):
                sign_material_on(o.data)
                map_sign_mesh(o.data, 7, sub_v=(0.78, 0.94))
    # WF-2 hex link plates: one kit collection copy per letter, instances retargeted by placement id
    src = lib["KIT_wayfinding_WF-2"]
    parent = next(c for c in bpy.data.collections if src.name in [ch.name for ch in c.children])
    copies = {}
    for letter, cell in (("B", 0), ("C", 1), ("L", 2)):
        nc = bpy.data.collections.new(f"KIT_wayfinding_WF-2__{letter}")
        parent.children.link(nc)
        for o in src.objects:
            no = o.copy()
            if o.type == "MESH" and "hex-plate" in o.name:
                no.data = o.data.copy()
                sign_material_on(no.data, "signs_print")              # unlit link plates (T-012)
                zm.uv_project(no, "local")
                map_sign_mesh(no.data, cell)
            no.name = o.name.replace("WF-2_", f"WF-2__{letter}_")
            nc.objects.link(no)
        nc.instance_offset = src.instance_offset
        copies[letter] = nc
    n = 0
    for o in B.objs_in(lib["KI_Z03"]):
        if o.instance_collection == src:
            m = re.search(r"WF2-([BCL])", o.name)
            if m:
                o.instance_collection = copies[m.group(1)]
                n += 1
    B.log(f"signs: WF-2 instances retargeted {n}")

# ------------------------------------------------------------------ 9. kit details: black top decks, bevels


def gate_top_decks():
    for kc in ("KIT_ticket-gate_G-7", "KIT_ticket-gate_G-7W", "KIT_ticket-gate_G-7L"):
        for o in bpy.data.collections[kc].all_objects:
            if o.type == "MESH" and "cabinet" in o.name:
                zm.set_face_materials(o, lambda c, n, p: "composite_black" if n.z > 0.5 else "shell_white")
                zm.uv_project(o, "local")


def bevel_mesh_object(o, width, segments=2):
    """bake a bevel (harden normals) into o's mesh via a temporary scene object"""
    tmp = bpy.data.objects.new("_tmp_artz03_bevel", o.data)
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new("bev", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)
    mod.harden_normals = True
    mod.miter_outer = "MITER_ARC"
    dg = bpy.context.evaluated_depsgraph_get()
    ev = tmp.evaluated_get(dg)
    nm = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(tmp)
    old = o.data
    nm.name = old.name
    o.data = nm
    nm.shade_smooth()
    return nm


def bevel_pass():
    used = {o.instance_collection for o in B.objs_in(bpy.data.collections["KI_Z03"]) if o.instance_collection}
    done = set()
    n = 0
    targets = [o for kc in used for o in list(kc.all_objects)]
    for o in targets:
        if True:
            if o.type != "MESH" or o.data in done or len(o.data.polygons) > 60:
                continue
            keys = {m.get("z03a_key") for m in o.data.materials if m}
            if not keys & {"shell_white", "paint_yellow", "composite_black"}:
                continue
            dims = sorted(o.dimensions)
            if dims[0] < 0.05 or dims[1] < 0.1:
                continue
            w = min(0.03, dims[0] * 0.18)
            nm = bevel_mesh_object(o, w)
            zm.uv_project(o, "local")
            done.add(nm)
            n += 1
    # one-off shells, Board legs, permit-press cabinets, the new props
    for name in [o.name for o in bpy.data.objects if re.match(r"OO-PP-4-\d_pp4-(cabinet-shell|hood|readout|plinth)", o.name)
                 or re.match(r"z03_structure_GB-C", o.name) or o.name == "a03_props"]:
        o = bpy.data.objects[name]
        if o.data.users > 1:
            o.data = o.data.copy()
        bevel_mesh_object(o, 0.04 if "GB-C" in name else 0.02)
        zm.uv_project(o, "world")
        n += 1
    B.log(f"bevelled meshes: {n}")

# ------------------------------------------------------------------ run


def run(build_module):
    global B
    B = build_module
    gate_top_decks()
    build_railings()
    build_columns()
    build_trusses()
    build_escalators()
    build_floor_marks()
    build_glazing()
    build_props()
    build_signs()
    bevel_pass()
