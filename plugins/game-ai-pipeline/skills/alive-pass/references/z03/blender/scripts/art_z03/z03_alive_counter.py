"""ART-Z03 alive pass (T-010): the Permit Counter hero, after alive/concept/counter_bay.png and concept view V1_2.

Called by ART-Z03_build.run() after z03_alive_ceiling.run(). Builds on the Station Office concourse face W-SO-FACE
(its three shutter openings, sill +1.0, head +2.3, are already cut in the greybox wall) and lands in Z03_prop:

    a03_counter          UR-CV fascia rebuilt as a lit sign box (teal band with the cyan glyph sign, warm strip lights
                         underneath), red LED queue-number boxes 01 / 02 / 03 over the windows, roll-up shutters (window 1
                         closed, 2 and 3 raised), stainless counter tops through the openings with acrylic dividers,
                         warm-lit clerk booths behind each window (office back wall from the counter atlas, side walls,
                         lit lid), teal pilasters with cyan LED strips and hazard guards, HS-1 pendant lamps on arms and
                         rods over the fascia (PC-01 .. PC-05), the red fire-equipment cabinet beside the press bank
    a03_counter_notices  the notice / permit board with pinned papers on W-SO-B301, the concourse wall that meets the
                         counter face at its window-1 end (the concept's right-hand wall in V1_2)

Replaced: the UR-CV-PC fascia rack, the BL-HS1-PC pendants, the WF4-PC ticker run and WF5-PC number box on the fascia,
the BL-CB3E-07 caged lamp in the window-1 reveal (kit instances, parked), and the FN-PCB desks / chairs of the joined
props mesh that stood where the clerk booths are now. Staff sprites stand in the booths (walkable-demo/public/crowd.json
group pc_staff). Textures: tex/counter_atlas_* (tex_ai.py counter, cells COUNTER_CELLS).
Frame: s = metres along the W-SO-FACE centre line from its window-1 end, d = metres out of the centre line toward the
concourse (the face is at d = 0.1), z up.
"""
import math
import re

import bpy
from mathutils import Matrix, Vector

import z03_materials as zm
from z03_model import MB, P, remove_prop_faces

B = None
COLL = "Z03_prop"
ATLAS = (2048, 1024)
CELLS = zm.SETS["counter_atlas"]["cells"]

FASCIA_S = (-0.15, 9.85)          # UR-CV-PC line [467.23, 319.54] -> [473.08, 311.93] on the face, plus end caps
FASCIA_Z = (2.6, 3.75)
FASCIA_D = 0.65                   # front of the sign box, 0.55 proud of the face
CLOSED = {1}                      # window 1 (s 1.0-2.8, the one next to W-SO-B301) has its shutter down
RAISED_Z = 2.0                    # shutter bottom of the open windows (concept: slats over the top quarter)
BOOTH_D = -1.8                    # clerk booth back wall
BOOTH_Z = 2.65
PENDANT = dict(arm_z=4.75, d=0.95, shade_z=3.9)
FIRE_S = (18.72, 19.47)           # between PP-4/4 (ends s 18.6) and the clerks' door (s 19.6)
FIRE_TOP = 1.45                   # under the WF8-SODOOR door plate (s 19.06, +1.5 .. +2.1)
NOTICE = dict(wall="W-SO-B301", s=(13.2, 16.5), z=(0.55, 2.75))


def log(*a):
    B.log("counter:", *a)


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


class WallFrame:
    """s / d / z frame on a wall centre line; `right` is the viewer's right seen from the concourse"""

    def __init__(self, a, b, concourse=P(455.0, 300.0)):
        self.a, self.b = P(*a), P(*b)
        self.U = (self.b - self.a).normalized()
        y = Vector((0, 0, 1)).cross(self.U)
        self.OUT = y if (concourse - self.a).dot(y) > 0 else -y
        self.right = (-self.OUT).cross(Vector((0, 0, 1))).normalized()
        self.sgn = 1.0 if self.right.dot(self.U) > 0 else -1.0      # +s is to the viewer's right when sgn > 0
        self.length = (self.b - self.a).length

    def W(self, s, d, z):
        return self.a + self.U * s + self.OUT * d + Vector((0, 0, z))

    def M(self, s, d, z):
        """box frame: X along +s, Y out, Z up (handedness does not matter to MB.box, which orients by the centre)"""
        m = Matrix((self.U, self.OUT, Vector((0, 0, 1)))).transposed().to_4x4()
        m.translation = self.W(s, d, z)
        return m

    def s_of(self, x, y):
        return (P(x, y) - self.a).dot(self.U)

    def d_of(self, x, y):
        return (P(x, y) - self.a).dot(self.OUT)

    def quad(self, mb, s0, s1, z0, z1, d, key, cell=None, mirror=False, facing=1):
        """vertical quad facing the concourse (facing=1) or the wall (facing=-1); cell = counter atlas cell mapped
        left-to-right as the viewer sees it"""
        sl, sr = (s0, s1) if self.sgn > 0 else (s1, s0)                 # viewer's left / right ends
        if facing < 0:
            sl, sr = sr, sl
        pts = [self.W(sl, d, z0), self.W(sr, d, z0), self.W(sr, d, z1), self.W(sl, d, z1)]
        uv = None
        if cell:
            x0, y0, x1, y1 = CELLS[cell]
            u0, u1 = x0 / ATLAS[0], x1 / ATLAS[0]
            vb, vt = 1 - y1 / ATLAS[1], 1 - y0 / ATLAS[1]
            if mirror:
                u0, u1 = u1, u0
            uv = [(u0, vb), (u1, vb), (u1, vt), (u0, vt)]
        mb.face(pts, key, toward=self.W((s0 + s1) / 2, d + facing, (z0 + z1) / 2), uv=uv)

    def box(self, mb, s0, s1, d0, d1, z0, z1, key, keys=None):
        """axis box in the frame; keys by side: '+s' '-s' '+d' (out) '-d' '+z' '-z'"""
        k = {}
        for side, kk in (keys or {}).items():
            k[{"+s": "+x", "-s": "-x", "+d": "+y", "-d": "-y", "+z": "+z", "-z": "-z"}[side]] = kk
        mb.box(self.M((s0 + s1) / 2, (d0 + d1) / 2, (z0 + z1) / 2), (s1 - s0, d1 - d0, z1 - z0), key, keys=k)

# ------------------------------------------------------------------ parts


def windows(w):
    return sorted((o["at_m"], o["at_m"] + o["width_m"], o["sill_m"], o["head_m"])
                  for o in w["openings"] if o["kind"] == "shutter")


def fascia(mb, F):
    s0, s1 = FASCIA_S
    z0, z1 = FASCIA_Z
    face = 0.1
    # sign box: teal ends / top, light underside, the glyph band on the front between thin trims
    F.box(mb, s0, s1, face, FASCIA_D - 0.005, z0, z1, "steel_teal", keys={"+d": None, "-d": None, "-z": "shell_white"})
    F.quad(mb, s0, s1, z0 + 0.025, z1 - 0.025, FASCIA_D, "counter_atlas", cell="fascia")
    for za, zb in ((z0, z0 + 0.025), (z1 - 0.025, z1)):
        F.box(mb, s0 - 0.01, s1 + 0.01, FASCIA_D - 0.01, FASCIA_D + 0.012, za, zb, "steel_dark")
    # cap flashing on top
    F.box(mb, s0 - 0.02, s1 + 0.02, face, FASCIA_D + 0.03, z1, z1 + 0.03, "composite_black")
    return 0


def underside_lights(mb, F, wins):
    for s0, s1, _, _ in wins:
        # diffusers, not emissive: an emissive strip under the box becomes a pool light hanging 0.6 m under it, right
        # in front of the LED number box (demo looks.js emissiveClusters); the pendants and the lit booths light it
        F.box(mb, s0 + 0.05, s1 - 0.05, 0.33, 0.39, FASCIA_Z[0] - 0.02, FASCIA_Z[0], "acrylic_dim", keys={"+z": None})
        F.box(mb, s0 + 0.0, s1 - 0.0, 0.27, 0.45, FASCIA_Z[0] - 0.005, FASCIA_Z[0], "steel_dark", keys={"+z": None, "-z": None})


def led_box(mb, F, sc, i):
    w, h = 0.56, 0.22
    z0 = 2.33
    F.box(mb, sc - w / 2, sc + w / 2, 0.1, 0.18, z0, z0 + h, "composite_black", keys={"-d": None})
    F.quad(mb, sc - w / 2 + 0.03, sc + w / 2 - 0.03, z0 + 0.02, z0 + h - 0.02, 0.182, "counter_atlas", cell=f"led0{i}")


def shutter(mb, F, s0, s1, sill, head, closed):
    bottom = sill + 0.05 if closed else RAISED_Z
    pitch = 0.075
    n = max(1, int(round((head - bottom) / pitch)))
    pitch = (head - bottom) / n
    for k in range(n):
        za = bottom + k * pitch
        F.box(mb, s0 + 0.01, s1 - 0.01, -0.03, 0.03, za + 0.006, za + pitch, "aluminium_ribbed",
              keys={"-d": None} if not closed else None)
    F.box(mb, s0 + 0.01, s1 - 0.01, -0.035, 0.04, bottom - 0.035, bottom + 0.01, "composite_black")       # bottom bar
    sc = (s0 + s1) / 2
    F.box(mb, sc - 0.12, sc + 0.12, 0.04, 0.07, bottom - 0.03, bottom - 0.005, "steel_dark")                # pull handle
    for s in (s0, s1 - 0.04):                                                                             # guide channels
        F.box(mb, s, s + 0.04, -0.05, 0.06, sill + 0.05, head, "steel_dark")
    return n


def counter_top(mb, F, s0, s1, sill, booth):
    F.box(mb, s0 - 0.06, s1 + 0.06, -0.6 if booth else -0.08, 0.42, sill, sill + 0.045, "stainless")
    F.box(mb, s0 - 0.06, s1 + 0.06, 0.42, 0.45, sill - 0.04, sill + 0.05, "composite_black")              # nosing
    # dividers: acrylic panes on steel posts at both window edges, out over the ledge
    for s in (s0 + 0.03, s1 - 0.03):
        F.box(mb, s - 0.006, s + 0.006, 0.11, 0.42, sill + 0.045, sill + 0.5, "glass_clear")
        F.box(mb, s - 0.015, s + 0.015, 0.40, 0.43, sill + 0.045, sill + 0.52, "steel_dark")
    # speaker grille and a pass slot on the face under the counter
    sc = (s0 + s1) / 2
    F.box(mb, sc - 0.09, sc + 0.09, 0.1, 0.115, sill - 0.3, sill - 0.12, "steel_dark")
    if booth:
        # clerk's side: monitor (back to the public) and a paper tray
        side = s1 - 0.45 if F.sgn > 0 else s0 + 0.45
        F.box(mb, side - 0.24, side + 0.24, -0.5, -0.46, sill + 0.15, sill + 0.47, "composite_black")
        F.box(mb, side - 0.03, side + 0.03, -0.52, -0.46, sill + 0.045, sill + 0.15, "steel_dark")
        tray = s0 + 0.35 if F.sgn > 0 else s1 - 0.35
        F.box(mb, tray - 0.17, tray + 0.17, -0.45, -0.2, sill + 0.045, sill + 0.08, "steel_dark")
        F.box(mb, tray - 0.15, tray + 0.15, -0.43, -0.22, sill + 0.05, sill + 0.075, "paper")


def booth(mb, F, s0, s1, mirror):
    """warm-lit clerk booth behind an opening: office back wall (counter atlas), side walls, lit lid"""
    b0, b1 = s0 - 0.35, s1 + 0.35
    zt = BOOTH_Z
    F.quad(mb, b0, b1, 0.5, zt, BOOTH_D, "counter_atlas", cell="interior", mirror=mirror)
    F.quad(mb, b0, b1, 0.0, 0.5, BOOTH_D, "shell_white")
    for s, sgn in ((b0, 1), (b1, -1)):
        pts = [F.W(s, -0.1, 0.0), F.W(s, BOOTH_D, 0.0), F.W(s, BOOTH_D, zt), F.W(s, -0.1, zt)]
        mb.face(pts, "shell_white", toward=F.W(s + sgn, (BOOTH_D - 0.1) / 2, zt / 2))
    lid = [F.W(b0, -0.1, zt), F.W(b1, -0.1, zt), F.W(b1, BOOTH_D, zt), F.W(b0, BOOTH_D, zt)]
    mb.face(lid, "shell_white", toward=F.W((b0 + b1) / 2, -1.0, 0.0))
    # no emissive lid lamp: the office back wall carries its own lit fittings, and a lamp here becomes a light pool
    # (demo looks.js emissiveClusters) that hangs in the window and blows it out


def pilasters(mb, F, wins):
    """teal pilasters between / beside the windows, cyan LED strips, hazard guards at the two outer feet"""
    s_lo, s_hi = FASCIA_S
    spans = [(s_lo, wins[0][0] - 0.45)]
    for (a0, a1, _, _), (b0, b1, _, _) in zip(wins[:-1], wins[1:]):
        g = b0 - a1
        c = (a1 + b0) / 2
        w = min(0.7, g - 0.3)
        spans.append((c - w / 2, c + w / 2))
    spans.append((wins[-1][1] + 0.1, s_hi))
    for i, (a, b) in enumerate(spans):
        F.box(mb, a, b, 0.1, 0.19, 0.15, FASCIA_Z[0], "steel_teal", keys={"-d": None, "-z": None})
        F.box(mb, a, b, 0.1, 0.2, 0.0, 0.15, "composite_black", keys={"-d": None, "-z": None})
        c = (a + b) / 2
        F.box(mb, c - 0.02, c + 0.02, 0.19, 0.205, 1.25, 2.3, "led_turq", keys={"-d": None})
        if i in (0, len(spans) - 1):
            F.box(mb, a - 0.01, b + 0.01, 0.19, 0.215, 0.15, 0.95, "hazard_stripes", keys={"-d": None})
    return spans


def pendants(mb, F, ss):
    up = Vector((0, 0, 1))
    pz, pd, sz = PENDANT["arm_z"], PENDANT["d"], PENDANT["shade_z"]
    for s in ss:
        F.box(mb, s - 0.06, s + 0.06, 0.1, 0.13, pz - 0.1, pz + 0.1, "steel_dark")                     # wall plate
        mb.beam(F.W(s, 0.12, pz), F.W(s, pd + 0.02, pz), 0.04, 0.04, "steel_dark", up=up)              # arm
        mb.cyl(F.W(s, pd, pz - 0.02), F.W(s, pd, sz + 0.2), 0.012, "steel_dark", segs=6, caps=False)   # rod
        mb.cyl(F.W(s, pd, sz + 0.2), F.W(s, pd, sz + 0.14), 0.05, "steel_teal", segs=12)               # cap
        top, bot = F.W(s, pd, sz + 0.14), F.W(s, pd, sz)
        seg = 14
        x = F.U
        y = F.OUT
        ring_t = [top + (x * math.cos(2 * math.pi * i / seg) + y * math.sin(2 * math.pi * i / seg)) * 0.07 for i in range(seg)]
        ring_b = [bot + (x * math.cos(2 * math.pi * i / seg) + y * math.sin(2 * math.pi * i / seg)) * 0.23 for i in range(seg)]
        mid = (top + bot) / 2
        for i in range(seg):
            j = (i + 1) % seg
            mb.face([ring_b[i], ring_b[j], ring_t[j], ring_t[i]], "steel_teal", inside=mid)
            mb.face([ring_b[i], ring_b[j], ring_t[j], ring_t[i]], "shell_white", toward=mid + Vector((0, 0, -0.02)))
        mb.face(list(ring_b), "lamp_warm", toward=bot + Vector((0, 0, -1)))                              # glowing mouth
        mb.cyl(bot + Vector((0, 0, 0.03)), bot + Vector((0, 0, -0.03)), 0.06, "lamp_warm", segs=10)    # bulb


def fire_cabinet(mb, F):
    s0, s1 = FIRE_S
    d0, d1 = 0.1, 0.38
    top = FIRE_TOP
    F.box(mb, s0, s1, d0, d1, 0.1, top, "alarm_red", keys={"+d": None, "-d": None})
    F.quad(mb, s0, s1, 0.1, top, d1, "counter_print", cell="fire")
    F.box(mb, s0 + 0.02, s1 - 0.02, d0, d1 - 0.02, 0.0, 0.1, "composite_black", keys={"-d": None})
    sc = (s0 + s1) / 2
    mb.cyl(F.W(sc, (d0 + d1) / 2, top), F.W(sc, (d0 + d1) / 2, top + 0.04), 0.05, "led_red", segs=12)  # alarm beacon
    F.box(mb, s1 - 0.06 if F.sgn > 0 else s0 + 0.02, s1 - 0.02 if F.sgn > 0 else s0 + 0.06,
          d1, d1 + 0.03, 0.6, 0.8, "steel_dark")                                                      # door handle


def notice_board():
    w = B.WALLS[NOTICE["wall"]]
    F = WallFrame(*w["line"])
    mb = MB()
    s0, s1 = NOTICE["s"]
    z0, z1 = NOTICE["z"]
    d0 = w.get("thickness_m", 0.2) / 2
    F.box(mb, s0, s1, d0, d0 + 0.04, z0, z1, "steel_dark", keys={"+d": None, "-d": None})
    F.quad(mb, s0, s1, z0, z1, d0 + 0.04, "counter_print", cell="notices")
    for za, zb in ((z0 - 0.04, z0), (z1, z1 + 0.04)):
        F.box(mb, s0 - 0.04, s1 + 0.04, d0, d0 + 0.06, za, zb, "paint_yellow", keys={"-d": None})
    for s in (s0 - 0.04, s1):
        F.box(mb, s, s + 0.04, d0, d0 + 0.06, z0, z1, "paint_yellow", keys={"-d": None})
    # rain hood over the board (unlit: an emissive strip here would become a light pool washing the papers out)
    F.box(mb, s0 + 0.3, s1 - 0.3, d0, d0 + 0.3, z1 + 0.12, z1 + 0.18, "steel_dark")
    ob = mb.obj("a03_counter_notices", COLL)
    return tri_count(ob.data)

# ------------------------------------------------------------------ replaced pieces


def park_replaced():
    names = [o.name for o in bpy.data.objects
             if re.match(r"^Z03_(UR-CV-PC__\d+|BL-HS1-PC-\d+|WF4-PC|WF5-PC|BL-CB3E-07)(__\d+)?$", o.name)]
    for n in names:
        B.park(bpy.data.objects[n])
    killed = remove_prop_faces(r"FN-PCB-(DESK|CHAIR)-[123]$")
    log(f"parked {len(names)} kit instances {sorted(names)}; removed {killed} desk / chair prop faces")


def run(build_module):
    global B
    B = build_module
    w = B.WALLS["W-SO-FACE"]
    F = WallFrame(*w["line"])
    wins = windows(w)
    park_replaced()
    mb = MB()
    fascia(mb, F)
    underside_lights(mb, F, wins)
    slats = 0
    for i, (s0, s1, sill, head) in enumerate(wins, start=1):
        led_box(mb, F, (s0 + s1) / 2, i)
        slats += shutter(mb, F, s0, s1, sill, head, i in CLOSED)
        counter_top(mb, F, s0, s1, sill, i not in CLOSED)
        booth(mb, F, s0, s1, mirror=(i == 3))
    spans = pilasters(mb, F, wins)
    pend = [F.s_of(*r["pos"]) for r in B.BUILD["placements"] if re.match(r"BL-HS1-PC-\d+$", r["id"])]
    pendants(mb, F, sorted(pend))
    fire_cabinet(mb, F)
    ob = mb.obj("a03_counter", COLL)
    t_main = tri_count(ob.data)
    t_nb = notice_board()
    log(f"windows {[(round(a, 2), round(b, 2)) for a, b, _, _ in wins]} (closed {sorted(CLOSED)}), {slats} shutter slats, "
        f"pilasters {[(round(a, 2), round(b, 2)) for a, b in spans]}, pendants at s {[round(s, 2) for s in sorted(pend)]}, "
        f"fire cabinet s {FIRE_S}, notice board {NOTICE['wall']} s {NOTICE['s']}; view right = {'+' if F.sgn > 0 else '-'}s")
    log(f"added triangles: counter {t_main}, notice board {t_nb}, total {t_main + t_nb}")
