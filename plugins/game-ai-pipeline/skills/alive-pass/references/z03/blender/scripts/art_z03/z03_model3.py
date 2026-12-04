"""ART-Z03 phase 2c: prop polish pass (called by ART-Z03_build.run after z03_model2.run).

The kit parts zone 03 instances were boxes with a 2-3 cm bevel; this pass rebuilds them as moulded
shells in the look of the redesign sheets (kit-ticket-gate, kit-vending, z03-street-1/2): 6-10 cm plan
radii, rounded tops, dark recessed plinths, bezelled lit screens, vent grilles, panel joints, latches and
turquoise LED strips.

    G-7 / G-7W / G-7L gates   moulded cabinet, dark top deck with reader pad, smoked hood, end screens
                              (arrow + fare on entry, red cross on exit), paddle slots, aisle LED line, vents
    HD-1 / ND-2 / PT-3        vending: skid + toe-kick plinth with LED, rounded shell, bezelled fascia,
                              lit header strip, side stripes and vents
    LK-4                      locker bays and claim column as rounded shells, LED header
    WF-7                      totem: rounded shell on a plinth, lit plan map behind the glass
    everything else           box-like shell parts (white / black / yellow / orange) of the used kits are
                              rebuilt as soft boxes with radii scaled to their size (soften_kits)

Kit parts keep their object names (openable rules, kit material rules, the T-021 export); only their
mesh data is replaced. Coordinates are kit-local (Blender: X right, Y back, Z up; the kit's front is -Y).
"""
import importlib
import math
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

import z03_materials as zm
import z03_shapes as S
from z03_model import MB, P

importlib.reload(S)

B = None
DONE = set()          # names of kit objects rebuilt explicitly (soften_kits leaves them alone)


def kit_mesh(mb, ob, smooth=32):
    """replace ob's mesh with the MB geometry (built in kit space), smooth by angle, local tile UVs"""
    bmesh.ops.remove_doubles(mb.bm, verts=mb.bm.verts[:], dist=1e-5)
    bmesh.ops.transform(mb.bm, matrix=ob.matrix_world.inverted(), verts=mb.bm.verts[:])
    me = bpy.data.meshes.new(ob.data.name + "_a3")
    mb.bm.to_mesh(me)
    mb.bm.free()
    for k in mb.keys:
        me.materials.append(zm.material(k))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(smooth))
    ob.data = me
    zm.uv_project(ob, "local")
    DONE.add(ob.name)
    return me


def kobj(kc, part):
    """the kit part object whose name contains `part`"""
    for o in bpy.data.collections[kc].objects:
        if o.type == "MESH" and part in o.name:
            return o
    raise KeyError(f"{kc}: {part}")


def bbox(o):
    """bounds in kit space (kit parts may carry their own transform; the kit collections have no offset)"""
    pts = [o.matrix_world @ Vector(v) for v in o.bound_box]
    xs = [v.x for v in pts]
    ys = [v.y for v in pts]
    zs = [v.z for v in pts]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def side_frames(M, hx, hy):
    """face frames of a box centred on M: front (-Y), back (+Y), left (-X), right (+X)"""
    return {"-y": S.face_frame(M, (0, -hy, 0), (1, 0, 0), (0, 0, 1)),
            "+y": S.face_frame(M, (0, hy, 0), (-1, 0, 0), (0, 0, 1)),
            "-x": S.face_frame(M, (-hx, 0, 0), (0, -1, 0), (0, 0, 1)),
            "+x": S.face_frame(M, (hx, 0, 0), (0, 1, 0), (0, 0, 1))}

# ------------------------------------------------------------------ ticket gates


def gate_cabinet(kc, cab_part, ends_wide=False):
    cab = kobj(kc, cab_part)
    x0, x1, y0, y1, _, H = bbox(cab)
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    M = Matrix.Translation((cx, cy, 0))
    r = min(0.1, hx * 0.62)
    mb = MB()
    # dark plinth with a toe recess, moulded body, rounded top, dark deck
    S.soft_box(mb, M, hx - 0.014, hy - 0.014, 0.0, 0.1, r - 0.01, "composite_black", top=None)
    S.soft_box(mb, M, hx, hy, 0.1, H - 0.02, r, "shell_white", rt=0.045, rb=0.012)
    F = side_frames(M, hx, hy)
    flat = hx - r
    ew = 2 * flat + 0.6 * r                   # end-face panels: the flat face plus a little of the corners
    # entry end (-Y): bezelled dark screen with the fare / arrow display, orange status lamp
    Fe = F["-y"]
    S.plate(mb, Fe, 0, 0.72, ew, 0.4, -0.006, 0.008, "composite_black", r=0.025)
    S.screen(mb, Fe, 0, 0.75, ew - 0.04, ew - 0.04, "gate", 0.0085)
    S.plate(mb, Fe, 0, 0.47, ew * 0.5, 0.03, -0.004, 0.01, "orange", r=0.008)
    S.vent(mb, Fe, 0, 0.26, ew - 0.03, 0.14, 4)
    # exit end (+Y): dark panel with a red no-entry cross, vent
    Fx = F["+y"]
    S.plate(mb, Fx, 0, 0.72, ew, 0.4, -0.006, 0.008, "composite_black", r=0.025)
    S.cross(mb, Fx, 0, 0.78, min(0.1, ew * 0.55), "alarm_red", 0.009)
    S.vent(mb, Fx, 0, 0.26, ew - 0.03, 0.14, 4)
    # both aisle faces: paddle slot at y = 0, turquoise LED line, service door joint + latch, vent
    for s in ("-x", "+x"):
        Fs = F[s]
        u = (lambda y: y - cy) if s == "+x" else (lambda y: cy - y)
        S.plate(mb, Fs, u(0.0), 0.68, 0.075, 0.6, -0.004, 0.006, "composite_black", r=0.02)
        S.plate(mb, Fs, u((y0 + 0.0) / 2 - 0.05), 0.9, abs(y0) - 0.32, 0.014, -0.002, 0.004, "led_turq", r=0.006)
        S.plate(mb, Fs, u((y1 + 0.0) / 2 + 0.05), 0.9, abs(y1) - 0.32, 0.014, -0.002, 0.004, "led_turq", r=0.006)
        dc = (0.12 + y1 - r) / 2
        dw = y1 - r - 0.12 - 0.04
        S.panel_outline(mb, Fs, u(dc), 0.5, dw, 0.62)
        S.plate(mb, Fs, u(dc + dw / 2 - 0.05), 0.62, 0.02, 0.08, -0.002, 0.012, "orange", r=0.006)
        S.vent(mb, Fs, u((y0 + r + (-0.12)) / 2), 0.32, min(0.36, (-0.12 - y0 - r) - 0.06), 0.18, 5)
    # reader pad on the deck at the entry end: dark disc with a turquoise ring
    Ft = S.face_frame(M, (0, 0, H), (1, 0, 0), (0, 1, 0))
    pad_v = y0 - cy + 0.14
    S.frame_ring(mb, Ft, 0, pad_v, min(0.12, 2 * hx - 0.1), 0.1, 0.012, 0.006, "led_turq", r=0.02)
    S.plate(mb, Ft, 0, pad_v, min(0.12, 2 * hx - 0.1), 0.1, 0.0, 0.003, "composite_black", r=0.02)
    kit_mesh(mb, cab)

    # smoked ticket hood: rounded canopy over the deck
    hood = kobj(kc, "ticket_hood")
    hx0, hx1, hy0, hy1, hz0, hz1 = bbox(hood)
    mb = MB()
    Mh = Matrix.Translation(((hx0 + hx1) / 2, (hy0 + hy1) / 2, 0))
    hhx, hhy = (hx1 - hx0) / 2, (hy1 - hy0) / 2
    S.soft_box(mb, Mh, hhx + 0.012, hhy + 0.012, H, H + 0.025, min(0.05, hhx), "composite_black", top=None)
    S.soft_box(mb, Mh, hhx, hhy, H + 0.025, hz1, min(0.05, hhx * 0.8), "glass_smoked", rt=0.05)
    kit_mesh(mb, hood)
    # service lid -> the dark top deck; slot lid -> orange ticket slot lip
    for part in ("service_lid", "slot_lid"):
        try:
            o = kobj(kc, part)
        except KeyError:
            continue
        sx0, sx1, sy0, sy1, _, _ = bbox(o)
        mb = MB()
        if part == "slot_lid":       # orange ticket slot lip in front of the hood
            S.soft_box(mb, Matrix.Translation(((sx0 + sx1) / 2, (sy0 + sy1) / 2, 0)), (sx1 - sx0) / 2, (sy1 - sy0) / 2,
                       H, H + 0.012, 0.01, "orange")
        else:                        # deck sunk into the rounded top of the body
            S.soft_box(mb, M, hx - 0.03, hy - 0.03, H - 0.035, H, r - 0.03, "composite_black", rt=0.012)
        kit_mesh(mb, o)


def build_gates():
    gate_cabinet("KIT_ticket-gate_G-7", "cabinet_mid")
    gate_cabinet("KIT_ticket-gate_G-7W", "cabinet_end")
    gate_cabinet("KIT_ticket-gate_G-7L", "cabinet_end")
    # treadle mats: rounded ribbed plates
    for kc in ("KIT_ticket-gate_G-7", "KIT_ticket-gate_G-7W"):
        for o in bpy.data.collections[kc].objects:
            if o.type == "MESH" and "treadle" in o.name:
                x0, x1, y0, y1, z0, z1 = bbox(o)
                mb = MB()
                Mt = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0))
                S.soft_box(mb, Mt, (x1 - x0) / 2, (y1 - y0) / 2, 0.0, max(z1, 0.012), 0.04, "composite_black",
                           rt=min(0.008, max(z1, 0.012) * 0.6))
                Fq = S.face_frame(Mt, (0, 0, max(z1, 0.012)), (1, 0, 0), (0, 1, 0))
                for k in range(5):
                    S.plate(mb, Fq, 0, -(y1 - y0) / 2 + (y1 - y0) * (k + 1) / 6, x1 - x0 - 0.1, 0.02, -0.001, 0.003,
                            "paint_yellow", r=0.008)
                kit_mesh(mb, o)
    B.log("gates: G-7 / G-7W / G-7L cabinets, hoods, decks, treadles rebuilt")

# ------------------------------------------------------------------ vending machines


def vending(kc, header=True):
    skid, chassis, front = kobj(kc, "skid"), kobj(kc, "shell-chassis"), kobj(kc, "front-module")
    if front.name.endswith("_02"):
        front = next(o for o in bpy.data.collections[kc].objects if "front-module" in o.name and o.name.endswith("_01"))
    x0, x1, _, y1, _, H = bbox(chassis)
    _, _, fy0, _, _, _ = bbox(front)
    hx, hy = (x1 - x0) / 2, (y1 - fy0) / 2
    M = Matrix.Translation(((x0 + x1) / 2, (fy0 + y1) / 2, 0))
    F = side_frames(M, hx, hy)
    # skid frame + plinth with toe recess and a turquoise floor glow strip
    mb = MB()
    S.soft_box(mb, M, hx + 0.03, hy + 0.05, 0.0, 0.05, 0.05, "steel_dark", rt=0.01)
    S.soft_box(mb, M, hx - 0.03, hy - 0.035, 0.05, 0.15, 0.05, "composite_black", top=None)
    Fp = S.face_frame(M, (0, -(hy - 0.035), 0), (1, 0, 0), (0, 0, 1))
    S.plate(mb, Fp, 0, 0.1, 2 * hx - 0.2, 0.014, -0.002, 0.004, "led_turq", r=0.006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = M @ Vector((sx * (hx + 0.005), sy * (hy + 0.025), 0.0))
            mb.box(Matrix.Translation(c), (0.08, 0.1, 0.07), "orange", base=True)
    kit_mesh(mb, skid)
    # body: rounded shell, the whole depth (the black front module becomes the bezelled fascia)
    mb = MB()
    r = 0.07
    S.soft_box(mb, M, hx, hy, 0.15, H, r, "shell_white", rt=0.08, rb=0.015)
    for s in ("-x", "+x"):
        Fs = F[s]
        sg = 1 if s == "+x" else -1            # +u toward the back on both sides
        S.stripes(mb, Fs, sg * -0.12, 0.62, 0.4, 0.5, 3, ["paint_yellow", "composite_black", "paint_yellow"], slant=0.35)
        S.vent(mb, Fs, sg * (hy - 0.2), 0.42, 0.18, 0.4, 8)
        S.panel_outline(mb, Fs, 0.0, 1.3, 2 * hy - 0.24, 0.8)
        S.plate(mb, Fs, -sg * (hy - 0.17), 1.3, 0.025, 0.12, -0.002, 0.014, "orange", r=0.008)
    # lid seam and top cap vent
    Ft = S.face_frame(M, (0, 0, H), (1, 0, 0), (0, 1, 0))
    S.vent(mb, Ft, 0, 0.12, 2 * hx - 0.3, 0.3, 6)
    kit_mesh(mb, chassis)
    # fascia: dark rounded panel in a white bezel, lit header strip, coin box surround
    mb = MB()
    Ff = F["-y"]
    fw = 2 * hx - 0.16                         # stays on the flat front, clear of the rounded corners
    S.frame_ring(mb, Ff, 0, (0.22 + H - 0.08) / 2, fw, H - 0.08 - 0.22, 0.018, 0.02, "shell_white", r=0.04,
                 inner_d=-0.002)
    S.plate(mb, Ff, 0, (0.22 + H - 0.08) / 2, fw, H - 0.08 - 0.22, -0.004, 0.001, "composite_black", r=0.04)
    if header:
        S.screen(mb, Ff, 0, H - 0.2, 2 * hx - 0.2, (2 * hx - 0.2) / 4, "vend", 0.0015)
    S.plate(mb, Ff, 0.41 - (0.5 - hx), 0.86, 0.14, 0.62, 0.001, 0.008, "steel_dark", r=0.02)
    S.plate(mb, Ff, 0, 0.3, 2 * hx - 0.3, 0.012, 0.001, 0.005, "orange", r=0.004)
    kit_mesh(mb, front)


def build_vending():
    for kc in ("KIT_vending_HD-1", "KIT_vending_ND-2", "KIT_vending_PT-3"):
        vending(kc)
    # LK-4 locker bank: rounded bays on toe-kick plinths, black claim column, LED header strips
    kc = "KIT_vending_LK-4"
    for o in list(bpy.data.collections[kc].objects):
        if o.type != "MESH":
            continue
        x0, x1, y0, y1, z0, z1 = bbox(o)
        hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
        M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0))
        mb = MB()
        if "lk4-bay" in o.name or "claim-column" in o.name:
            key = "shell_white" if "lk4-bay" in o.name else "composite_black"
            S.soft_box(mb, M, hx - 0.004, hy, z0, z1, 0.05, key, rt=0.05)
            Ff = S.face_frame(M, (0, -hy, 0), (1, 0, 0), (0, 0, 1))
            if "lk4-bay" in o.name:
                S.plate(mb, Ff, 0, z1 - 0.025, 2 * hx - 0.16, 0.014, -0.003, 0.004, "led_turq", r=0.006)
                # cubby grid (3 x 4 doors on the cubby-door part): pull recess and status dot per door,
                # standing clear of the 20 mm door plates
                dw, dh = (2 * hx - 0.12) / 3, (z1 - 0.03 - (z0 + 0.04)) / 4
                for i in range(3):
                    for j in range(4):
                        uu = -hx + 0.06 + dw * (i + 0.5)
                        vv = z0 + 0.04 + dh * (j + 0.5)
                        S.plate(mb, Ff, uu + dw * 0.3, vv, 0.025, 0.12, 0.018, 0.03, "composite_black", r=0.01)
                        S.plate(mb, Ff, uu - dw * 0.3, vv + dh * 0.32, 0.03, 0.03, 0.018, 0.024,
                                "orange" if (i + j) % 5 == 0 else "led_turq", r=0.012)
                Fs = S.face_frame(M, (hx - 0.004, 0, 0), (0, 1, 0), (0, 0, 1))
                S.vent(mb, Fs, 0, 0.5, 2 * hy - 0.2, 0.3, 6)
            else:
                S.screen(mb, Ff, 0, 1.62, 2 * hx - 0.08, (2 * hx - 0.08) / 4, "vend", 0.002)
        elif "plinth" in o.name:
            S.soft_box(mb, M, hx - 0.02, hy - 0.03, z0, z1, 0.04, "composite_black", top=None)
        else:
            continue
        kit_mesh(mb, o)
    B.log("vending: HD-1 / ND-2 / PT-3 shells and fascias, LK-4 bays rebuilt")

# ------------------------------------------------------------------ wayfinding totem


def build_tube_station():
    """UR-PS pneumatic permit station: white bezel round the black tube face, glass riser, LED"""
    kc = "KIT_utility-rack_UR-PS"
    face = kobj(kc, "tube-station-face")
    x0, x1, y0, y1, z0, z1 = bbox(face)
    M = Matrix.Translation(((x0 + x1) / 2, y1, 0))                # back of the face plate, on the housing
    F = S.face_frame(M, (0, 0, 0), (1, 0, 0), (0, 0, 1))           # Z out toward the front (-Y)
    mb = MB()
    w, h = x1 - x0, z1 - z0
    S.frame_ring(mb, F, 0, (z0 + z1) / 2, w - 0.02, h - 0.02, 0.02, 0.04, "shell_white", r=0.03, inner_d=0.0)
    S.plate(mb, F, 0, (z0 + z1) / 2, w - 0.02, h - 0.02, 0.0, 0.01, "composite_black", r=0.03)
    S.plate(mb, F, 0, z1 - 0.06, w - 0.12, 0.014, 0.01, 0.014, "led_turq", r=0.006)
    S.vent(mb, F, 0, z0 + 0.16, w - 0.14, 0.18, 5)
    kit_mesh(mb, face)
    B.log("tube station UR-PS face rebuilt")


def build_call_bollards():
    """pressure-door call bollards: yellow moulded post on a black foot, black head with a lit call button,
    speaker grille and a turquoise status line"""
    n = 0
    for kc in {o.instance_collection for o in B.objs_in(bpy.data.collections["KI_Z03"]) if o.instance_collection}:
        for o in kc.objects:
            if o.type != "MESH" or "call_bollard" not in o.name:
                continue
            x0, x1, y0, y1, z0, z1 = bbox(o)
            hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
            M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0))
            mb = MB()
            S.soft_box(mb, M, hx + 0.02, hy + 0.02, z0, z0 + 0.06, 0.08, "composite_black", rt=0.015)
            S.soft_box(mb, M, hx, hy, z0 + 0.06, z1 - 0.12, min(0.09, hx * 0.6), "paint_yellow", top=None)
            S.soft_box(mb, M, hx + 0.005, hy + 0.005, z1 - 0.12, z1, min(0.09, hx * 0.6), "composite_black", rt=0.04)
            for face in ("-y", "+y", "-x", "+x"):
                F = side_frames(M, hx, hy)[face]
                S.plate(mb, F, 0, z1 - 0.3, hx * 1.1, 0.24, -0.004, 0.006, "composite_black", r=0.02)
                S.vent(mb, F, 0, z1 - 0.34, hx * 0.9, 0.1, 4)
                S.plate(mb, F, 0, z1 - 0.215, hx * 0.5, 0.05, 0.006, 0.016, "orange", r=0.02)
                S.plate(mb, F, 0, z0 + 0.25, hx * 1.2, 0.012, -0.002, 0.004, "led_turq", r=0.005)
            kit_mesh(mb, o)
            n += 1
    B.log(f"call bollards: {n}")


def build_booth():
    """Gate Booth (W-BOOTH glazing + BOOTH-RF roof): black plinth, off-white dado with a black counter nosing,
    clear panes between rounded black mullions, solid panels and the pass drawer where the line has no glazing,
    hazard-yellow head band, white roof slab with a turquoise fascia line, override T-handle under the G-7W pane"""
    w = B.WALLS["W-BOOTH"]
    pts = [P(x, y) for x, y in w["line"]]
    room = next(r for r in B.BUILD["rooms"] if r["id"] == "R-BOOTH")
    rc = sum((P(x, y) for x, y in room["polygon"]), Vector()) / len(room["polygon"])
    mb = MB()
    segs, acc = [], 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = (b - a).length
        segs.append((acc, a, b, L))
        acc += L
    total = acc

    def at_s(s):
        for s0, a, b, L in segs:
            if s <= s0 + L + 1e-6:
                return a.lerp(b, (s - s0) / L), (b - a).normalized()
        return pts[-1], (pts[-1] - pts[-2]).normalized()

    def out_of(t, p):
        n = Vector((t.y, -t.x, 0))
        return n if (p - rc).dot(n) > 0 else -n

    def span(s0, s1, z0, z1, key, thick, off=0.0):
        """box-section run between arc lengths s0..s1, following the polyline corners"""
        cuts = [s0] + [sv for sv, _, _, _ in segs if s0 < sv < s1] + [s1]
        for u0, u1 in zip(cuts[:-1], cuts[1:]):
            t = at_s(u0 + 1e-4)[1]
            pa, pb = at_s(u0)[0], at_s(u1)[0]
            n = out_of(t, (pa + pb) / 2)
            a3, b3 = pa + n * off, pb + n * off
            mb.beam(Vector((a3.x, a3.y, (z0 + z1) / 2)), Vector((b3.x, b3.y, (z0 + z1) / 2)), thick, z1 - z0, key)

    def minus(s0, s1, holes):
        """parts of s0..s1 outside the hole intervals"""
        out, cur = [], s0
        for h0, h1 in sorted(holes):
            if h1 <= cur or h0 >= s1:
                continue
            if h0 > cur:
                out.append((cur, h0))
            cur = max(cur, h1)
        if s1 > cur:
            out.append((cur, s1))
        return out

    wins = sorted((o["at_m"], o["at_m"] + o["width_m"], o["sill_m"], o["head_m"]) for o in w["openings"])
    span(0, total, 0.0, 0.1, "composite_black", 0.09)
    # dado to 1.0 (0.9 under the pass drawer), counter nosing on top of it
    pass_ = [o for o in wins if o[3] < 2.0]
    cur = 0.0
    for s0, s1, sill, head in pass_ + [(total, total, 1.0, 1.0)]:
        if s0 > cur:
            span(cur, s0, 0.1, 1.0, "shell_white", 0.1)
        if s1 > s0:
            span(s0, s1, 0.1, sill, "shell_white", 0.1)
            span(s0, s1, head, 2.8, "shell_white", 0.1)                 # panel above the pass drawer
            span(s0, s1, sill - 0.02, sill, "steel_dark", 0.36)         # drawer tray through the wall
            span(s0, s1, head, head + 0.02, "composite_black", 0.14)
        cur = s1
    holes = [(o[0], o[1]) for o in pass_]
    for u0, u1 in minus(0, total, holes):
        span(u0, u1, 0.98, 1.03, "composite_black", 0.16)
    # glazing and solid panels between the panes
    glazed = [o for o in wins if o[3] >= 2.0]
    cur = 0.0
    for s0, s1, sill, head in glazed + [(total, total, 1.0, 2.8)]:
        for u0, u1 in minus(cur, s0, holes):
            if u1 - u0 > 0.01:
                span(u0, u1, 1.03, 2.8, "shell_white", 0.1)
        if s1 > s0:
            cuts = [s0] + [sv for sv, _, _, _ in segs if s0 < sv < s1] + [s1]
            for u0, u1 in zip(cuts[:-1], cuts[1:]):
                pa, pb = at_s(u0)[0], at_s(u1)[0]
                mb.face([Vector((pa.x, pa.y, 1.03)), Vector((pb.x, pb.y, 1.03)), Vector((pb.x, pb.y, 2.8)),
                         Vector((pa.x, pa.y, 2.8))], "glass_clear")
            # mullions at the pane edges, the corners inside the pane and mid-pane on long runs
            ms = {s0, s1} | {sv for sv, _, _, _ in segs if s0 < sv < s1}
            if s1 - s0 > 1.6:
                ms.add((s0 + s1) / 2)
            for sm in ms:
                p, _ = at_s(sm)
                mb.cyl(Vector((p.x, p.y, 1.03)), Vector((p.x, p.y, 2.8)), 0.04, "composite_black", segs=12)
        cur = max(cur, s1)
    span(0, total, 2.8, 3.0, "paint_yellow", 0.16)
    span(0, total, 2.78, 2.8, "composite_black", 0.12)
    # override T-handle in the dado under the G-7W pane (third glazed opening)
    g = glazed[2]
    p, t = at_s((g[0] + g[1]) / 2)
    n = out_of(t, p)
    c = p + n * 0.05
    mb.cyl(Vector((c.x, c.y, 0.7)), Vector((c.x, c.y, 0.7)) + n * 0.08, 0.018, "orange", segs=10)
    h0 = Vector((c.x, c.y, 0.7)) + n * 0.08
    mb.cyl(h0 - t * 0.09, h0 + t * 0.09, 0.022, "orange", segs=10)
    wall = bpy.data.objects.get("z03_wall_W-BOOTH")
    coll = wall.users_collection[0].name if wall else "Z03_wall"
    if wall:
        B.park(wall)
    mb.obj("a03_booth", coll, smooth_angle=35, weld=True)
    # roof: slab with rounded nosing over the glazing, turquoise line under the fascia
    rf = rec_by_id("BOOTH-RF")
    poly = [P(x, y) for x, y in rf["polygon"]]
    cen = sum(poly, Vector()) / len(poly)
    out = [cen + (p - cen) * 1.0 + ((p - cen).normalized() * 0.1) for p in poly]
    mb = MB()
    S.loft(mb, Matrix.Identity(4), [(3.0, [(p.x, p.y) for p in out]), (3.16, [(p.x, p.y) for p in out])],
           "shell_white", top="shell_white", bottom="shell_white")
    for a, b in zip(pts[:-1], pts[1:]):
        t = (b - a).normalized()
        n = out_of(t, (a + b) / 2)
        a3, b3 = a + n * 0.07, b + n * 0.07
        mb.beam(Vector((a3.x, a3.y, 2.985)), Vector((b3.x, b3.y, 2.985)), 0.03, 0.012, "led_turq")
    roof = bpy.data.objects.get("z03_structure_BOOTH-RF")
    coll = roof.users_collection[0].name if roof else "Z03_structure"
    if roof:
        B.park(roof)
    mb.obj("a03_booth_roof", coll)
    B.log("gate booth rebuilt")


def rec_by_id(i):
    for v in B.BUILD.values():
        if isinstance(v, list):
            for r in v:
                if isinstance(r, dict) and r.get("id") == i:
                    return r
    raise KeyError(i)


def build_totem():
    kc = "KIT_wayfinding_WF-7"
    body = kobj(kc, "totem-body")
    x0, x1, y0, y1, _, H = bbox(body)
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    mb = MB()
    S.soft_box(mb, M, hx - 0.03, hy - 0.025, 0.0, 0.08, 0.06, "composite_black", top=None)
    S.soft_box(mb, M, hx, hy, 0.08, H, 0.06, "shell_white", rt=0.1, rb=0.012)
    F = side_frames(M, hx, hy)
    Ff = F["-y"]
    face = kobj(kc, "plan-face")
    px0, px1, _, _, pz0, pz1 = bbox(face)
    S.plate(mb, Ff, 0, (pz0 + pz1) / 2, px1 - px0 + 0.04, pz1 - pz0 + 0.04, -0.004, 0.004, "composite_black", r=0.02)
    S.screen(mb, Ff, 0, (pz0 + pz1) / 2, px1 - px0 - 0.01, pz1 - pz0 - 0.01, "map", 0.0045)
    S.plate(mb, Ff, 0, H - 0.16, 2 * hx - 0.2, 0.016, -0.003, 0.004, "led_turq", r=0.006)
    Fb = F["+y"]
    S.vent(mb, Fb, 0, 0.35, 2 * hx - 0.3, 0.3, 6)
    S.panel_outline(mb, Fb, 0, 1.3, 2 * hx - 0.2, 1.3)
    for s in ("-x", "+x"):
        S.stripes(mb, F[s], 0, 1.95, 2 * hy - 0.12, 0.25, 2, "paint_yellow", slant=0.25)
    kit_mesh(mb, body)
    B.log("totem WF-7 rebuilt")

# ------------------------------------------------------------------ generic softening


SOFT_KEYS = {"shell_white", "composite_black", "paint_yellow", "orange", "steel_dark"}
# eye-level kit families; the overhead utility racks and lamps (90+ instances) stay as they are
SOFT_KITS = r"ticket-gate|vending|warming-bench|wayfinding_WF-[357]|beacon-lamp_(LC-1|RB-12S)|utility-rack_UR-PS|pressure-door"


def box_like(o):
    """True if the mesh fills its bounding box (a box, or a bevelled box)"""
    me = o.data
    if len(me.polygons) not in (6, 26, 54, 102):
        return False
    bm = bmesh.new()
    bm.from_mesh(me)
    vol = abs(bm.calc_volume(signed=False))
    bm.free()
    x0, x1, y0, y1, z0, z1 = bbox(o)
    bv = (x1 - x0) * (y1 - y0) * (z1 - z0)
    return bv > 1e-9 and vol / bv > 0.8


def soften(o):
    x0, x1, y0, y1, z0, z1 = bbox(o)
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    key = o.data.materials[0].get("z03a_key") if o.data.materials else "shell_white"
    mb = MB()
    M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    r = min(0.08, 0.22 * min(dx, dy))
    rt = min(r * 0.7, 0.22 * dz)
    S.soft_box(mb, M, dx / 2, dy / 2, z0, z1, r, key, rt=rt, rb=min(0.01, rt * 0.5))
    kit_mesh(mb, o, smooth=40)


def soften_kits():
    used = {o.instance_collection for o in B.objs_in(bpy.data.collections["KI_Z03"]) if o.instance_collection}
    n = 0
    for kc in used:
        if not re.search(SOFT_KITS, kc.name):
            continue
        for o in kc.all_objects:
            if o.type != "MESH" or o.name in DONE or len(o.data.materials) != 1:
                continue
            if o.data.users > 1 or o.data.materials[0].get("z03a_key") not in SOFT_KEYS:
                continue
            x0, x1, y0, y1, z0, z1 = bbox(o)
            dims = sorted((x1 - x0, y1 - y0, z1 - z0))
            if dims[0] < 0.035 or dims[2] > 6.0 or not box_like(o):
                continue
            soften(o)
            n += 1
    B.log(f"softened kit box parts: {n}")

# ------------------------------------------------------------------ run


def run(build_module):
    global B
    B = build_module
    DONE.clear()
    build_gates()
    build_vending()
    build_totem()
    build_tube_station()
    build_call_bollards()
    build_booth()
    soften_kits()
