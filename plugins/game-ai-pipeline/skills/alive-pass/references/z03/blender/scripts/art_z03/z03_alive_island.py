"""ART-Z03 alive pass (T-013): Board Island, after concept view V2 and alive/concept/noodle_stall.png / waiting_pod.png.

Called by ART-Z03_build.run() after z03_alive_signs.run(). Everything lands in Z03_prop (AO-baked, exported):

    a03_island_stall   the ND-2 noodle unit (VD-ND2, 452.54 / 286.43, back to the UR-R riser pillar) as an open noodle
                       stall in front of the pillar's wide face, in the ND-2 placement's own orientation (front = the
                       kit's -Y, toward the pod): kitchen box with a lit back wall (shelves, hood, utensils), worktop with
                       three steaming stock pots, an L-shaped bar counter with a wooden top (front + the left return that
                       faces the gate side / view v2), off-white corner posts with hazard bands, a dark-teal fascia box
                       carrying the lit sign on its front and left faces, warm strip lights under it, four backlit menu
                       boards over the front counter and two over the left one, four paper lanterns (warm emissive),
                       five bar stools with orange seats, bowls and condiment caddies, roof AC unit, yellow pipe rail
    a03_island_pod     the WS-3D bench (WB-WS3D, 456.95 / 289.81) as a curved white heated waiting pod, double-sided like
                       the WS-3D promenade double (seats on the Board side and on the gate side): arched moulded canopy
                       with warm LED strips on its underside, four rounded end legs with hazard plinths and cyan LED
                       strips, glazed ends, a spine with a glass screen, two benches with orange cushions on heated
                       plinths (vent grilles)
    anchors            empties exported as glTF nodes with extras (ART-Z03_export.tag_anchors reads the custom property
                       z03_extras): a03_island_fx_steam_<n> (extras.fx = "steam") just over each pot (T-015 emits steam
                       there); a03_island_seat_<stall|pod>_<n> (extras.seat = {group, yaw_deg, seat_h, kind}) at the
                       FEET position in front of each seat, the crowd.json `sit` convention (T-008): the seated sprites
                       only have a front view, so every sitter faces out of the stall / pod and sits between the camera
                       and the seat (stall stools: p03, bottom_m 0.15 = feet on the foot ring)

The kit instances Z03_VD-ND2 and Z03_WB-WS3D are parked (the kits are shared with other zones and stay as they are).
Local frames: X right as seen from the front, Y back (front = -Y), Z up, floor at the placement.
"""
import json
import math

import bpy
from mathutils import Matrix, Vector

import z03_materials as zm
import z03_shapes as S
from z03_model import MB, P

B = None
COLL = "Z03_prop"
ATLAS = (2048, 1024)
CELLS = zm.SETS["stall_atlas"]["cells"]

PILLAR = (451.9, 286.0)               # C-URR riser pillar centre (1.2 x 0.6 m, wide face toward the ND-2 front)
# stall (local frame on the pillar centre, ND-2 orientation): body x XL..XR, back wall at YB (pillar face -0.30),
# counter front face at YF, fascia box overhangs to YA (front) and XA (left), fascia z FZ
XL, XR, YB, YF, YA, XA = -2.25, 1.55, -0.33, -2.15, -2.55, -2.65
FZ = (2.25, 2.85)
COUNTER_Z = 1.0
STOOL_FRONT = [(-1.35, -2.62), (-0.45, -2.62), (0.45, -2.62)]
STOOL_LEFT = [(-2.72, -1.05), (-2.72, -1.68)]
STOOL_H = 0.76
FEET_OUT = 0.27                       # stool sitter's feet: in front of the stool centre (p03 feet on the foot ring)
POTS = [(-0.95, 0.23, 0.42), (-0.2, 0.23, 0.42), (0.6, 0.16, 0.28)]     # (x, radius, height) on the worktop
WORK_Z = 0.92
# pod (local frame of the WS-3D placement): half length HL (along the bench), half depth HD, legs LT x LD
HL, HD, LT, LD = 1.85, 1.15, 0.32, 0.38
CANOPY = (2.28, 0.27, 0.14)           # eave height, rise to the ridge, shell thickness
POD_SEATS_X = (-1.0, 0.0, 1.0)
POD_SEAT_H = 0.47
POD_FEET_Y = 0.84                     # feet of the sitters, |y| (cushion front edge at 0.64)


def log(*a):
    B.log("island:", *a)


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)

# ------------------------------------------------------------------ frames + helpers


def floor_z(x, y):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, *_ = bpy.context.scene.ray_cast(dg, P(x, y, 1.2), Vector((0, 0, -1)), distance=1.5)
    return loc.z if hit and -0.05 < loc.z < 0.12 else 0.0


def frame(inst, x, y):
    """local frame at plan (x, y) with the rotation of the kit instance (its -Y is the front)"""
    R = inst.matrix_world.to_3x3().normalized().to_4x4()
    w = P(x, y, 0.0)
    w.z = floor_z(x, y)
    return Matrix.Translation(w) @ R


def L(M, x, y, z):
    return M @ Vector((x, y, z))


def box(mb, M, x0, x1, y0, y1, z0, z1, key, keys=None):
    mb.box(M @ Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), (x1 - x0, y1 - y0, z1 - z0), key,
           keys=keys)


def cyl(mb, M, a, b, r, key, segs=8, caps=True, r2=None):
    mb.cyl(L(M, *a), L(M, *b), r, key, segs=segs, caps=caps, r2=r2)


def cell_uv(cell, fu0=0.0, fu1=1.0):
    x0, y0, x1, y1 = CELLS[cell]
    u0 = (x0 + (x1 - x0) * fu0) / ATLAS[0]
    u1 = (x0 + (x1 - x0) * fu1) / ATLAS[0]
    return u0, u1, 1 - y1 / ATLAS[1], 1 - y0 / ATLAS[1]


def quad(mb, M, bl, br, tr, tl, out, cell, fu=(0.0, 1.0)):
    """atlas quad: corners bottom-left / bottom-right / top-right / top-left as the viewer sees them (local points),
    facing the local direction `out`"""
    u0, u1, vb, vt = cell_uv(cell, *fu)
    pts = [L(M, *bl), L(M, *br), L(M, *tr), L(M, *tl)]
    c = sum(pts, Vector()) / 4
    mb.face(pts, "stall_atlas", toward=c + (M.to_3x3() @ Vector(out)), uv=[(u0, vb), (u1, vb), (u1, vt), (u0, vt)])


def ff(M, origin, right, up):
    return S.face_frame(M, origin, right, up)


def yaw_of(M, v):
    """demo yaw (deg) of a local facing direction: atan2(plan dx, plan dy)"""
    w = M.to_3x3() @ Vector(v)
    return round(math.degrees(math.atan2(w.x, -w.y)) % 360.0, 1)


ANCHORS = []


def anchor(name, M, p, extras):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "PLAIN_AXES"
    ob.empty_display_size = 0.15
    ob.location = L(M, *p)
    bpy.data.collections[COLL].objects.link(ob)
    ob["art_z03"] = True
    ob["z03_extras"] = json.dumps(extras)
    w = ob.location
    ANCHORS.append((name, round(w.x, 2), round(800.0 - w.y, 2), round(w.z, 2), extras))
    return ob

# ------------------------------------------------------------------ stall


def lantern(mb, M, x, y, zc, r, h, tall=False):
    """paper lantern: lofted paper body mapped to the lantern cell (emblem twice round), black caps, cord up to FZ[0]"""
    segs, rings = 12, 8
    prof = []
    for i in range(rings + 1):
        t = i / rings
        k = math.sin(math.pi * t) if not tall else (0.82 + 0.18 * math.sin(math.pi * t))
        prof.append((zc - h / 2 + h * t, r * max(0.42, k)))
    x0, y0, x1, y1 = CELLS["lantern"]
    for i in range(rings):
        (za, ra), (zb, rb) = prof[i], prof[i + 1]
        va, vb = 1 - (y1 - (y1 - y0) * i / rings) / ATLAS[1], 1 - (y1 - (y1 - y0) * (i + 1) / rings) / ATLAS[1]
        for j in range(segs):
            a0, a1 = 2 * math.pi * j / segs, 2 * math.pi * (j + 1) / segs
            h0, h1 = (j % (segs // 2)) / (segs // 2), (j % (segs // 2) + 1) / (segs // 2)
            u0, u1 = (x0 + (x1 - x0) * h0) / ATLAS[0], (x0 + (x1 - x0) * h1) / ATLAS[0]
            pts = [L(M, x + ra * math.cos(a0), y + ra * math.sin(a0), za), L(M, x + ra * math.cos(a1), y + ra * math.sin(a1), za),
                   L(M, x + rb * math.cos(a1), y + rb * math.sin(a1), zb), L(M, x + rb * math.cos(a0), y + rb * math.sin(a0), zb)]
            mb.face(pts, "stall_atlas", inside=L(M, x, y, (za + zb) / 2), uv=[(u1, va), (u0, va), (u0, vb), (u1, vb)])
    rc = prof[0][1] + 0.01
    cyl(mb, M, (x, y, zc - h / 2 - 0.04), (x, y, zc - h / 2 + 0.015), rc, "composite_black", segs=12)
    cyl(mb, M, (x, y, zc + h / 2 - 0.015), (x, y, zc + h / 2 + 0.05), rc, "composite_black", segs=12)
    cyl(mb, M, (x, y, zc - h / 2 - 0.04), (x, y, zc - h / 2 - 0.12), 0.012, "orange", segs=6)      # tassel stub
    cyl(mb, M, (x, y, zc + h / 2 + 0.05), (x, y, FZ[0]), 0.006, "cable_black", segs=4, caps=False)


def stool(mb, M, x, y):
    cyl(mb, M, (x, y, STOOL_H - 0.075), (x, y, STOOL_H - 0.05), 0.17, "composite_black", segs=14)
    cyl(mb, M, (x, y, STOOL_H - 0.05), (x, y, STOOL_H), 0.185, "cushion_orange", segs=14, r2=0.175)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        cyl(mb, M, (x + 0.1 * c, y + 0.1 * s, STOOL_H - 0.075), (x + 0.17 * c, y + 0.17 * s, 0.0), 0.013, "chrome", segs=6)
    ring = [(x + 0.145 * math.cos(2 * math.pi * k / 8), y + 0.145 * math.sin(2 * math.pi * k / 8), 0.26) for k in range(8)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        cyl(mb, M, a, b, 0.01, "chrome", segs=5, caps=False)


def bowl(mb, M, x, y, z):
    cyl(mb, M, (x, y, z), (x, y, z + 0.075), 0.045, "shell_white", segs=10, r2=0.085)
    cyl(mb, M, (x, y, z + 0.06), (x, y, z + 0.062), 0.078, "ceramic", segs=10)                    # broth
    mb.beam(L(M, x - 0.02, y - 0.1, z + 0.08), L(M, x + 0.03, y + 0.12, z + 0.09), 0.008, 0.008, "wood_top")


def caddy(mb, M, x, y, z):
    box(mb, M, x - 0.1, x + 0.1, y - 0.05, y + 0.05, z, z + 0.04, "steel_dark")
    for k, key in enumerate(("alarm_red", "composite_black", "orange", "composite_black")):
        xx = x - 0.07 + 0.047 * k
        cyl(mb, M, (xx, y, z + 0.04), (xx, y, z + 0.15 + 0.02 * (k % 2)), 0.018, key, segs=6)
    cyl(mb, M, (x + 0.15, y, z), (x + 0.15, y, z + 0.13), 0.03, "stainless", segs=8)               # chopstick pot
    for k in range(5):
        cyl(mb, M, (x + 0.14 + 0.006 * k, y - 0.01 + 0.005 * k, z + 0.1), (x + 0.14 + 0.01 * k, y - 0.01 + 0.006 * k, z + 0.26),
            0.004, "wood_top", segs=3, caps=False)


def hazard_post(mb, M, xc, yc, hx, hy, faces):
    """off-white moulded corner post with a hazard band at the foot on the listed outward faces ('-y', '-x', '+x')"""
    Mp = M @ Matrix.Translation((xc, yc, 0))
    S.soft_box(mb, Mp, hx, hy, 0.0, FZ[0], 0.05, "shell_white", rb=0.01)
    for f in faces:
        if f == "-y":
            F = ff(Mp, (0, -hy, 0), (1, 0, 0), (0, 0, 1))
            w = 2 * hx - 0.1
        elif f == "-x":
            F = ff(Mp, (-hx, 0, 0), (0, -1, 0), (0, 0, 1))
            w = 2 * hy - 0.1
        else:
            F = ff(Mp, (hx, 0, 0), (0, 1, 0), (0, 0, 1))
            w = 2 * hy - 0.1
        S.plate(mb, F, 0, 0.4, w, 0.5, 0.0, 0.004, "composite_black", r=0.01)
        S.stripes(mb, F, 0, 0.4, w - 0.02, 0.48, 3, "paint_yellow", slant=0.5, d=0.0055)
        S.panel_outline(mb, F, 0, 1.45, w - 0.04, 1.0)


def build_stall(inst):
    M = frame(inst, *PILLAR)
    mb = MB()
    # back wall (just off the pillar face), kitchen wall art above the worktop
    box(mb, M, XL, XR, YB, YB + 0.04, 0.0, FZ[0], "steel_dark")
    quad(mb, M, (XL + 0.42, YB - 0.003, WORK_Z + 0.02), (XR - 0.15, YB - 0.003, WORK_Z + 0.02),
         (XR - 0.15, YB - 0.003, FZ[0] - 0.02), (XL + 0.42, YB - 0.003, FZ[0] - 0.02), (0, -1, 0), "kitchen")
    # right side wall and the three corner posts
    box(mb, M, XR - 0.1, XR, YF, YB, 0.0, FZ[0], "shell_white")
    Fr = ff(M, (XR, (YF + YB) / 2, 0), (0, 1, 0), (0, 0, 1))
    S.vent(mb, Fr, 0.3, 1.6, 0.6, 0.4, 7)
    S.panel_outline(mb, Fr, 0.0, 1.1, abs(YB - YF) - 0.2, 1.9)
    hazard_post(mb, M, XR - 0.17, YF - 0.06, 0.2, 0.22, ("-y", "+x"))
    hazard_post(mb, M, XL + 0.17, YF - 0.06, 0.18, 0.22, ("-y", "-x"))
    hazard_post(mb, M, XL + 0.17, YB - 0.22, 0.18, 0.2, ("-x",))
    # cyan LED strip and a service box on the back-left post (concept: side LEDs, junction boxes)
    Fl = ff(M, (XL - 0.01, YB - 0.22, 0), (0, -1, 0), (0, 0, 1))
    S.plate(mb, Fl, 0.1, 1.55, 0.025, 0.6, 0.0, 0.006, "led_turq", r=0.008)
    S.plate(mb, Fl, -0.06, 1.0, 0.16, 0.26, 0.0, 0.06, "steel_dark", r=0.015)
    # fascia box over the counter and the left return, sign on its front and left faces, dark soffit
    box(mb, M, XA, XR + 0.2, YA, YB, FZ[0], FZ[1], "steel_teal", keys={"-z": "composite_black"})
    quad(mb, M, (XA + 0.04, YA - 0.004, FZ[0] + 0.03), (XR + 0.16, YA - 0.004, FZ[0] + 0.03),
         (XR + 0.16, YA - 0.004, FZ[1] - 0.03), (XA + 0.04, YA - 0.004, FZ[1] - 0.03), (0, -1, 0), "sign")
    # left face: the emblem end of the sign (viewer looks along +x: their right is -y)
    quad(mb, M, (XA - 0.004, YB - 0.03, FZ[0] + 0.03), (XA - 0.004, YA + 0.03, FZ[0] + 0.03),
         (XA - 0.004, YA + 0.03, FZ[1] - 0.03), (XA - 0.004, YB - 0.03, FZ[1] - 0.03), (-1, 0, 0), "sign", fu=(0.0, 0.62))
    for x0, x1 in ((XA - 0.02, XA + 0.1), (XR + 0.08, XR + 0.22)):        # end caps proud of the fascia
        box(mb, M, x0, x1, YA - 0.02, YA + 0.12, FZ[0] - 0.02, FZ[1] + 0.02, "composite_black")
    # warm strip lights under the fascia (front and left overhang)
    box(mb, M, XL + 0.4, XR - 0.4, YF - 0.2, YF - 0.14, FZ[0] - 0.025, FZ[0], "lamp_warm")
    box(mb, M, XA + 0.14, XA + 0.2, YF + 0.3, YB - 0.5, FZ[0] - 0.025, FZ[0], "lamp_warm")
    # front counter + left return: dark base with kick plate and orange trim, wooden top
    for (bx0, bx1, by0, by1), (tx0, tx1, ty0, ty1), face in (
            ((XL + 0.35, XR - 0.37, YF, YF + 0.3), (XL + 0.35, XR - 0.37, YF - 0.16, YF + 0.42), "-y"),
            ((XL, XL + 0.3, YF + 0.16, YB - 0.42), (XL - 0.16, XL + 0.42, YF + 0.16, YB - 0.42), "-x")):
        box(mb, M, bx0, bx1, by0, by1, 0.08, COUNTER_Z, "composite_black")
        box(mb, M, bx0 + (0.03 if face == "-x" else 0), bx1, by0 + (0.03 if face == "-y" else 0), by1, 0.0, 0.08, "steel_dark")
        box(mb, M, tx0, tx1, ty0, ty1, COUNTER_Z, COUNTER_Z + 0.06, "wood_top")
        if face == "-y":
            F = ff(M, ((bx0 + bx1) / 2, by0, 0), (1, 0, 0), (0, 0, 1))
            span = bx1 - bx0
        else:
            F = ff(M, (bx0, (by0 + by1) / 2, 0), (0, -1, 0), (0, 0, 1))
            span = by1 - by0
        S.plate(mb, F, 0, COUNTER_Z - 0.06, span - 0.04, 0.025, 0.0, 0.006, "orange", r=0.006)
        for k in range(1, int(span / 0.75) + 1):                                 # panel joints
            u = -span / 2 + span * k / (int(span / 0.75) + 1)
            S.seam(mb, F, u, 0.12, u, COUNTER_Z - 0.1, key="steel_dark", width=0.012)
        S.plate(mb, F, 0, 0.5, span - 0.12, 0.012, 0.0, 0.004, "steel_teal")
    # kitchen worktop, burners, stock pots (steam anchors over them), stacked bowls, noodle baskets
    box(mb, M, XL + 0.4, XR - 0.12, YB - 0.62, YB, 0.0, WORK_Z - 0.03, "stainless", keys={"-y": "steel_dark"})
    box(mb, M, XL + 0.38, XR - 0.1, YB - 0.66, YB, WORK_Z - 0.03, WORK_Z, "stainless")
    steam = []
    for k, (x, r, h) in enumerate(POTS):
        y = YB - 0.32
        cyl(mb, M, (x, y, WORK_Z), (x, y, WORK_Z + 0.05), r * 0.85, "composite_black", segs=12)
        cyl(mb, M, (x, y, WORK_Z + 0.05), (x, y, WORK_Z + 0.05 + h), r, "stainless", segs=16)
        cyl(mb, M, (x, y, WORK_Z + h), (x, y, WORK_Z + h + 0.012), r - 0.012, "ceramic", segs=16)
        for sx in (-1, 1):
            box(mb, M, x + sx * (r + 0.01) - 0.025, x + sx * (r + 0.01) + 0.025, y - 0.02, y + 0.02,
                WORK_Z + h - 0.04, WORK_Z + h - 0.01, "steel_dark")
        steam.append((x, y, WORK_Z + 0.05 + h + 0.06, r))
    for x in (1.05, 1.25):
        for k in range(5):
            z = WORK_Z + 0.06 * k
            cyl(mb, M, (x, YB - 0.3, z), (x, YB - 0.3, z + 0.06), 0.05, "shell_white", segs=10, r2=0.085)
    # menu boards: four over the front counter, two over the left return (frames + backlit art), tilted forward
    for k, xc in enumerate((-1.45, -0.85, -0.25, 0.35)):
        z0, z1, w = 1.6, 2.2, 0.48
        t = 0.06
        yb, yt = YF + 0.24, YF + 0.24 - t
        box(mb, M, xc - w / 2 - 0.03, xc + w / 2 + 0.03, YF + 0.25, YF + 0.29, z0 - 0.03, z1 + 0.03, "composite_black")
        quad(mb, M, (xc - w / 2, yb, z0), (xc + w / 2, yb, z0), (xc + w / 2, yt, z1), (xc - w / 2, yt, z1), (0, -1, 0.1),
             "menu", fu=(k / 4, (k + 1) / 4))
    for k, yc in enumerate((-1.05, -1.65)):
        z0, z1, w = 1.6, 2.2, 0.48
        xb = XL + 0.26
        box(mb, M, xb + 0.01, xb + 0.05, yc - w / 2 - 0.03, yc + w / 2 + 0.03, z0 - 0.03, z1 + 0.03, "composite_black")
        quad(mb, M, (xb, yc + w / 2, z0), (xb, yc - w / 2, z0), (xb - 0.06, yc - w / 2, z1), (xb - 0.06, yc + w / 2, z1),
             (-1, 0, 0.1), "menu", fu=(k / 4, (k + 1) / 4))
    # paper lanterns (warm emissive): two round ones at the front corners, a tall one on the left return, one tall front
    lantern(mb, M, XL - 0.05, YA + 0.2, 1.88, 0.24, 0.5)
    lantern(mb, M, XR + 0.02, YA + 0.2, 1.88, 0.24, 0.5)
    lantern(mb, M, XA + 0.2, -1.36, 1.8, 0.17, 0.62, tall=True)
    lantern(mb, M, 0.95, YA + 0.2, 1.8, 0.17, 0.62, tall=True)
    # stools, bowls and caddies on the counter
    for x, y in STOOL_FRONT:
        stool(mb, M, x, y)
        bowl(mb, M, x + 0.12, YF - 0.02, COUNTER_Z + 0.06)
    for x, y in STOOL_LEFT:
        stool(mb, M, x, y)
        bowl(mb, M, XL + 0.02, y + 0.1, COUNTER_Z + 0.06)
    caddy(mb, M, -0.9, YF + 0.2, COUNTER_Z + 0.06)
    caddy(mb, M, 0.75, YF + 0.2, COUNTER_Z + 0.06)
    # roof: AC unit with a vent, yellow pipe rail, riser pipe down the back-left corner with orange collars
    Mac = M @ Matrix.Translation((0.55, -1.05, 0))
    S.soft_box(mb, Mac, 0.5, 0.38, FZ[1], FZ[1] + 0.55, 0.05, "shell_white", rt=0.04)
    S.vent(mb, ff(Mac, (0, -0.38, 0), (1, 0, 0), (0, 0, 1)), 0, FZ[1] + 0.28, 0.6, 0.34, 7)
    rail = [(-2.1, -0.75, FZ[1]), (-2.1, -0.75, FZ[1] + 0.32), (-0.4, -0.75, FZ[1] + 0.32), (-0.4, -0.75, FZ[1])]
    for a, b in zip(rail, rail[1:]):
        cyl(mb, M, a, b, 0.035, "paint_yellow", segs=8)
    px, py = XL - 0.08, YB - 0.06
    cyl(mb, M, (px, py, 0.05), (px, py, FZ[1] + 0.3), 0.05, "steel_dark", segs=10)
    for z in (0.45, 1.3, 2.05, FZ[1] + 0.1):
        cyl(mb, M, (px, py, z - 0.04), (px, py, z + 0.04), 0.065, "orange", segs=10)
    cyl(mb, M, (px, py, FZ[1] + 0.3), (px + 0.3, py, FZ[1] + 0.3), 0.05, "steel_dark", segs=10)
    ob = mb.obj("a03_island_stall", COLL, smooth_angle=35, weld=True)
    # anchors
    for k, (x, y, z, r) in enumerate(steam, start=1):
        anchor(f"a03_island_fx_steam_{k}", M, (x, y, z), {"fx": "steam", "radius_m": round(r, 2), "src": "noodle stall pot"})
    n = 0
    for x, y in STOOL_FRONT:
        n += 1
        anchor(f"a03_island_seat_stall_{n}", M, (x, y - FEET_OUT, 0.0),
               {"seat": {"group": "stall_stools", "yaw_deg": yaw_of(M, (0, -1, 0)), "seat_h": STOOL_H, "kind": "stool"}})
    for x, y in STOOL_LEFT:
        n += 1
        anchor(f"a03_island_seat_stall_{n}", M, (x - FEET_OUT, y, 0.0),
               {"seat": {"group": "stall_stools", "yaw_deg": yaw_of(M, (-1, 0, 0)), "seat_h": STOOL_H, "kind": "stool"}})
    return tri_count(ob.data)

# ------------------------------------------------------------------ pod


def canopy_z(y, inner=False):
    eave, rise, t = CANOPY
    return eave + rise * (1 - (y / HD) ** 2) - (t if inner else 0.0)


def build_pod(inst):
    M = frame(inst, *[round(v, 2) for v in (inst.matrix_world.translation.x, 800.0 - inst.matrix_world.translation.y)])
    mb = MB()
    # arched canopy shell along X: outer arc, inner arc (soffit), eave edges, end caps
    N = 12
    ys = [-HD + 2 * HD * i / N for i in range(N + 1)]
    out_ = [(y, canopy_z(y)) for y in ys]
    inn = [(y, canopy_z(y, True)) for y in ys]
    c = L(M, 0, 0, CANOPY[0] + CANOPY[1] / 2 - 0.07)
    for i in range(N):
        (ya, za), (yb, zb) = out_[i], out_[i + 1]
        mb.face([L(M, -HL, ya, za), L(M, HL, ya, za), L(M, HL, yb, zb), L(M, -HL, yb, zb)], "shell_white", inside=c)
        (ya, za), (yb, zb) = inn[i], inn[i + 1]
        mb.face([L(M, -HL, ya, za), L(M, HL, ya, za), L(M, HL, yb, zb), L(M, -HL, yb, zb)], "shell_white",
                toward=L(M, 0, 0, 0))
    for i in (0, N):
        y = ys[i]
        mb.face([L(M, -HL, y, inn[i][1]), L(M, HL, y, inn[i][1]), L(M, HL, y, out_[i][1]), L(M, -HL, y, out_[i][1])],
                "composite_black", toward=L(M, 0, 2 * y, inn[i][1]))
    for sx in (-1, 1):
        x = sx * HL
        for i in range(N):
            mb.face([L(M, x, out_[i][0], inn[i][1]), L(M, x, out_[i + 1][0], inn[i + 1][1]),
                     L(M, x, out_[i + 1][0], out_[i + 1][1]), L(M, x, out_[i][0], out_[i][1])], "shell_white",
                    toward=L(M, x + sx, out_[i][0], out_[i][1]))
    for xs in (-0.62, 0.62):                                                    # panel joints over the top
        for i in range(N):
            (ya, za), (yb, zb) = out_[i], out_[i + 1]
            mb.beam(L(M, xs, ya, za + 0.004), L(M, xs, yb, zb + 0.004), 0.012, 0.004, "composite_black")
    # warm LED strips on the underside (the heated pod's light), 2 per side; lamp_pod = dimmed lamp_warm (T-016)
    for y in (-0.9, -0.42, 0.42, 0.9):
        z = canopy_z(y, True)
        box(mb, M, -HL + LT + 0.12, HL - LT - 0.12, y - 0.035, y + 0.035, z - 0.03, z + 0.01, "lamp_pod")
    # end legs: rounded moulded shells, hazard plinths outside, dark liner with a cyan LED strip inside
    for sx in (-1, 1):
        for sy in (-1, 1):
            xc, yc = sx * (HL - LT / 2), sy * (HD - LD / 2)
            Mp = M @ Matrix.Translation((xc, yc, 0))
            S.soft_box(mb, Mp, LT / 2, LD / 2, 0.0, canopy_z(yc, True) + 0.06, 0.07, "shell_white", rb=0.01)
            for F, w in ((ff(Mp, (sx * LT / 2, 0, 0), (0, sx, 0), (0, 0, 1)), LD - 0.08),
                         (ff(Mp, (0, sy * LD / 2, 0), (-sy, 0, 0), (0, 0, 1)), LT - 0.08)):
                S.plate(mb, F, 0, 0.2, w, 0.3, 0.0, 0.004, "composite_black", r=0.01)
                S.stripes(mb, F, 0, 0.2, w - 0.02, 0.28, 2, "paint_yellow", slant=0.5, d=0.0055)
            Fi = ff(Mp, (-sx * LT / 2, 0, 0), (0, -sx, 0), (0, 0, 1))
            S.plate(mb, Fi, 0, 1.2, LD - 0.1, 1.7, 0.0, 0.01, "composite_black", r=0.03)
            S.plate(mb, Fi, -sy * sx * 0.06, 1.35, 0.03, 0.75, 0.01, 0.016, "led_turq", r=0.01)
            Fo = ff(Mp, (0, sy * LD / 2, 0), (-sy, 0, 0), (0, 0, 1))
            S.vent(mb, Fo, 0, 2.0, LT - 0.12, 0.16, 4)
    # glazed ends with white sill and head rails
    for sx in (-1, 1):
        x = sx * (HL - 0.16)
        box(mb, M, x - 0.012, x + 0.012, -(HD - LD), HD - LD, 0.15, canopy_z(HD - LD, True), "glass_clear")
        box(mb, M, x - 0.05, x + 0.05, -(HD - LD), HD - LD, 0.0, 0.15, "shell_white")
    # spine: moulded backrest wall, glass screen above it up to the canopy
    S.soft_box(mb, M, HL - LT, 0.1, 0.0, 1.12, 0.05, "shell_white", rt=0.05)
    box(mb, M, -(HL - LT), HL - LT, -0.012, 0.012, 1.12, canopy_z(0.0, True), "glass_clear")
    box(mb, M, -(HL - LT), HL - LT, -0.03, 0.03, 1.12, 1.16, "composite_black")
    # benches both sides: dark heated plinth with vent grilles, orange seat and back cushions, armrests
    for sy in (-1, 1):
        Mb = M @ Matrix.Translation((0, sy * 0.38, 0))
        S.soft_box(mb, Mb, HL - LT - 0.02, 0.27, 0.0, 0.36, 0.04, "composite_black", rt=0.02)
        Fv = ff(M, (0, sy * 0.65, 0), (-sy, 0, 0), (0, 0, 1))
        for xc in POD_SEATS_X:
            S.vent(mb, Fv, -sy * xc, 0.2, 0.6, 0.16, 4, back="steel_dark")
            S.soft_box(mb, M @ Matrix.Translation((xc, sy * 0.39, 0)), 0.47, 0.25, 0.36, POD_SEAT_H, 0.04, "cushion_orange",
                       rt=0.03, segs=2, tsegs=2)
            S.soft_box(mb, M @ Matrix.Translation((xc, sy * 0.155, 0)), 0.47, 0.05, 0.55, 1.02, 0.03, "cushion_orange",
                       rt=0.03, segs=2, tsegs=2)
        for xa in (-1.5, -0.5, 0.5, 1.5):
            box(mb, M, xa - 0.03, xa + 0.03, sy * 0.12 if sy > 0 else -0.58, 0.58 if sy > 0 else -0.12, POD_SEAT_H,
                POD_SEAT_H + 0.2, "composite_black")
    # save-point plate (the logged WS-3D): small lit panel on the Board-side leg facing out
    Fs = ff(M @ Matrix.Translation((-(HL - LT / 2), -HD, 0)), (0, 0, 0), (1, 0, 0), (0, 0, 1))
    S.plate(mb, Fs, 0, 1.3, 0.2, 0.28, 0.0, 0.02, "composite_black", r=0.02)
    S.plate(mb, Fs, 0, 1.36, 0.14, 0.04, 0.02, 0.026, "led_turq", r=0.01)
    S.plate(mb, Fs, 0, 1.22, 0.05, 0.05, 0.02, 0.03, "orange", r=0.01)
    ob = mb.obj("a03_island_pod", COLL, smooth_angle=35, weld=True)
    n = 0
    for sy in (-1, 1):
        for xc in POD_SEATS_X:
            n += 1
            anchor(f"a03_island_seat_pod_{n}", M, (xc, sy * POD_FEET_Y, 0.0),
                   {"seat": {"group": "pod_bench", "yaw_deg": yaw_of(M, (0, sy, 0)), "seat_h": POD_SEAT_H, "kind": "bench"}})
    return tri_count(ob.data)


def run(build_module):
    global B
    B = build_module
    ANCHORS.clear()
    nd = bpy.data.objects["Z03_VD-ND2"]
    ws = bpy.data.objects["Z03_WB-WS3D"]
    t_s = build_stall(nd)
    t_p = build_pod(ws)
    B.park(nd)
    B.park(ws)
    log(f"parked kit instances Z03_VD-ND2, Z03_WB-WS3D; stall in the ND-2 frame on the C-URR pillar, pod in the WS-3D frame")
    for a in ANCHORS:
        log("anchor", a[0], "plan", a[1], a[2], "z", a[3], json.dumps(a[4]))
    log(f"anchors: steam {sum(1 for a in ANCHORS if 'fx' in a[4])}, seats {sum(1 for a in ANCHORS if 'seat' in a[4])}")
    log(f"added triangles: stall {t_s}, pod {t_p}, total {t_s + t_p}")
