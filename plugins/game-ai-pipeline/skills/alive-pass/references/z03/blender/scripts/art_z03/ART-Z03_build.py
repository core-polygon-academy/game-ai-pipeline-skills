"""ART-Z03: art pass of zone 03 (Ticket Hall & Gate Line) on the accepted blockout, for three.js.

    B=<Blender 4.5 executable>   (macOS /Applications/Blender 4.5.app/Contents/MacOS/Blender, Windows .../blender.exe)
    "$B" -b blender/central-city_T-020.blend --python blender/scripts/art_z03/ART-Z03_build.py -- run
        -> blender/central-city_ART-Z03.blend  (T-020 is never written)

Phases (each idempotent because the script always starts from the T-020 file):
  1. materials   Z03A_* textured PBR materials on every zone 03 object, the kit parts zone 03 instances,
                 the Great Board and Permit Press one-offs; per-face rules (floor tops / slab edges / soffits,
                 skirting, glass above 0 on the pit wall ...); UVs by tangent projection at each material's
                 texture tile size; unique UVs for the Board face, the Permit Wall and the sign atlas.
  2. modelling   (z03_model.py) railings, frame columns, roof trusses, escalator balustrades, tactile strips,
                 pit-wall mullions, hull window glass and ribs, public props (TM-7, stanchions, carts, bins,
                 plants, Level Bob ...), bevels on moulded shells; (z03_model2.py) Great Board legs, jack-leg
                 casings, the Bucket top station, Board soffit downlights.
                 (z03_model3.py) prop polish; (z03_alive_ceiling.py, alive pass T-009) the hall ceiling kit:
                 secondary trusses, purlins, ducts, cable trays, AC units, linear LEDs and downlights;
                 (z03_alive_counter.py, alive pass T-010) the Permit Counter hero and its notice board;
                 (z03_alive_props.py, alive pass T-011) queue belts, luggage trolleys, hard-case stacks and suitcases;
                 (z03_alive_signs.py, alive pass T-012) hanging wayfinding signs, column ID boxes + LED strips, floor paint;
                 (z03_alive_island.py, alive pass T-013) Board Island noodle stall + waiting pod, steam / seat anchors;
                 (z03_alive_walls.py, alive pass T-014) wall services, lamps, AC units, glass tube column, raised rim
                 window bays with the night backdrop card, chevron banners, steam vent anchors.
  3. AO bake     separate step, ART-Z03_bake.py (run_all.sh runs it after the build).
Replaced greybox objects move to CHECKS/ART_Z03_replaced (excluded, never exported).
"""
import json
import math
import os
import re
import sys
import time

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import bc_lib  # noqa: E402
import z03_materials as zm  # noqa: E402
import z03_shapes  # noqa: E402
import importlib  # noqa: E402
importlib.reload(zm)
importlib.reload(z03_shapes)

ROOT = bc_lib.ROOT
SRC = os.path.join(ROOT, "blender", "central-city_T-020.blend")
DST = os.path.join(ROOT, "blender", "central-city_ART-Z03.blend")
BUILD = json.load(open(os.path.join(ROOT, "zones", "03-ticket-hall", "build.json")))
WALLS = {w["id"]: w for w in BUILD["walls"]}
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print("ART-Z03", s, flush=True)


def objs_in(coll):
    out = list(coll.objects)
    for ch in coll.children:
        out += objs_in(ch)
    return out


def gid(ob):
    """z03_<kind>_<id> -> (kind, id)"""
    m = bc_lib.parse_group(ob.name)
    return (m[1], m[2]) if m else (None, None)


def replaced_coll():
    c = bc_lib.get_coll("CHECKS/ART_Z03_replaced")
    return c


def park(ob):
    """move a replaced greybox object out of the export (CHECKS is skipped by the exporter)"""
    rc = replaced_coll()
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    rc.objects.link(ob)
    ob["art_z03_replaced"] = True

# ------------------------------------------------------------------ face rules


def up(n):
    return n.z > 0.5


def down(n):
    return n.z < -0.5


def floor_rule(top_key, z_level):
    def f(c, n, p):
        if up(n):
            return top_key
        if down(n):
            return "ceiling_panels" if z_level >= 2 else "composite_black"
        return "composite_black"
    return f


SURF_TOP = {
    "S-VEST": "floor_vest", "S-CONC": "floor_rubber", "S-AVE": "floor_rubber", "S-PWH": "floor_rubber",
    "S-GAL": "floor_rubber", "S-LAND": "floor_rubber", "S-L6": "floor_rubber", "S-RAMV": "floor_rubber",
    "S-SO0": "vinyl_grey", "S-ST0": "vinyl_grey", "S-SO4": "vinyl_grey", "S-ST4": "vinyl_grey",
    "S-RAM10": "shell_white", "S-SO-RF": "shell_white", "S-ST-RF": "shell_white",
    "S-RF-IN": "roof_deck", "S-RF-OUT": "roof_deck", "S-CAT": "grating",
}


def surface_key(sid):
    if sid.startswith("GB-CAP"):
        return "shell_white"
    if sid.startswith("GB-S"):
        return "grating"
    return SURF_TOP.get(sid, "floor_rubber")


def wall_datum(base):
    for d in (8.0, 4.0, 0.0, -6.0, -10.0):
        if base >= d - 0.01:
            return d
    return base


def do_surfaces(objs):
    for ob in objs:
        kind, sid = gid(ob)
        if kind != "surface" or ob.type != "MESH":
            continue
        key = surface_key(sid)
        zmin = min((ob.matrix_world @ v.co).z for v in ob.data.vertices)
        if key == "grating":
            zm.set_face_materials(ob, lambda c, n, p: "grating" if abs(n.z) > 0.5 else "steel_dark")
        elif key == "roof_deck":
            zm.set_face_materials(ob, lambda c, n, p: "roof_deck" if abs(n.z) > 0.5 else "steel_teal")
        elif sid.startswith("GB-CAP") or sid in ("S-RAM10", "S-SO-RF", "S-ST-RF"):
            zm.set_material(ob, key)
        else:
            zm.set_face_materials(ob, floor_rule(key, zmin))
        rot = 312 - 90 if key.startswith("floor") else 0          # tile grid square to the hall axis (b312)
        zm.uv_project(ob, "world", rot_deg=-(rot))


def wall_rule(w):
    wid, kind = w["id"], w["kind"]
    base, top = w["base_z"], w["top_z"]
    mat = w.get("material", "").lower()
    up_part = wid.endswith("-UP")
    datum = wall_datum(base)
    if wid in ("W-PITW", "W-PITE", "W-PORTAL-UP", "W-PORTAL"):
        return [0.0, -1.0], lambda c, n, p: ("glass_hex" if c.z > (0.0 if wid != "W-PORTAL-UP" else -1.0) else "concrete")
    if wid == "W-AVE-E":
        return [], lambda c, n, p: "concrete"
    if wid == "W-RAM":
        return [-0.4], lambda c, n, p: "hazard_stripes" if (c.z > -0.4 and abs(n.z) < 0.5) else "steel_teal"
    if wid == "GB-W6C":
        return [], lambda c, n, p: "composite_black"
    if wid == "W-BOOTH":
        return [1.0, 2.8], lambda c, n, p: ("shell_white" if c.z < 1.0 else "glass_clear" if c.z < 2.8 else "paint_yellow")
    if kind == "parapet":
        return [base + 0.1, top - 0.08], lambda c, n, p: ("composite_black" if c.z < base + 0.1 else
                                                         "paint_yellow" if c.z > top - 0.08 else "glass_clear")
    if kind == "fence":
        return [], lambda c, n, p: "paint_yellow"
    # exterior / interior shells: fibreglass panels, black composite skirting 0.15 m at the room datum, and (alive pass
    # T-014) the grime band texture frp_grime on the bottom 2.4 m panel row above it (UVs from the datum: grime_uv)
    zs = [] if up_part else [datum + 0.15, datum + GRIME_H]
    if wid == "W-HULL":
        zs = [0.15, GRIME_H, 8.15]
    gd = 0.0 if wid == "W-HULL" else None if up_part else datum

    def f(c, n, p):
        if abs(n.z) > 0.5:
            return "composite_black"
        zz = c.z
        if (not up_part and zz < datum + 0.15) or (wid == "W-HULL" and (0 < zz < 0.15 or 8.0 < zz < 8.15)):
            return "composite_black"
        if wid == "W-HULL" and zz < 0:
            return "concrete"
        if gd is not None and zz < gd + GRIME_H:
            return "frp_grime"
        return "frp_wall"
    f.grime_datum = gd
    return zs, f


GRIME_H = 2.4      # one fibreglass panel row (tex_ai.frp_grime tile height)


def grime_uv(ob, datum):
    """frp_grime faces: v = (z - datum) / GRIME_H, so the grime band sits on the room floor whatever the datum
    (uv_project maps v = z / tile on vertical faces)"""
    me = ob.data
    ks = [m.get("z03a_key") if m else None for m in me.materials]
    if "frp_grime" not in ks or not me.uv_layers:
        return
    gi = ks.index("frp_grime")
    uv = me.uv_layers.active.data
    dv = datum / GRIME_H
    for p in me.polygons:
        if p.material_index == gi:
            for li in p.loop_indices:
                uv[li].uv.y -= dv


def do_walls(objs):
    for ob in objs:
        kind, wid = gid(ob)
        if kind != "wall" or ob.type != "MESH":
            continue
        w = WALLS.get(wid)
        if not w:
            zm.set_material(ob, "frp_wall")
        else:
            zs, rule = wall_rule(w)
            if zs:
                zm.bisect(ob, zs)
            zm.set_face_materials(ob, rule)
        zm.uv_project(ob, "world")
        if w and getattr(rule, "grime_datum", None) is not None:
            grime_uv(ob, rule.grime_datum)


def do_structure(objs):
    for ob in objs:
        kind, sid = gid(ob)
        if kind not in ("structure", "volume", "vertical") or ob.type != "MESH":
            continue
        if kind == "structure":
            if sid.startswith("GB-C"):                     # Board legs: moulded off-white, hazard band at the foot
                zm.bisect(ob, [1.2])
                zm.set_face_materials(ob, lambda c, n, p: "hazard_stripes" if (c.z < 1.2 and abs(n.z) < 0.5) else "shell_white")
            elif sid in ("C-JL304", "C-JL326"):
                zm.bisect(ob, [0.0, 1.2])
                zm.set_face_materials(ob, lambda c, n, p: "hazard_stripes" if (0 < c.z < 1.2 and abs(n.z) < 0.5) else "steel_teal")
            elif sid == "C-URR":
                zm.set_material(ob, "shell_white")
            elif sid in ("BOOTH-RF", "GB-RF6"):
                zm.set_material(ob, "shell_white")
            elif sid == "RF-CLR":
                zm.set_face_materials(ob, lambda c, n, p: "roof_deck" if abs(n.z) > 0.5 else "glass_clear")
            else:                                          # trusses, ring beams, frame columns, deck brackets
                zm.set_material(ob, "steel_teal")
        elif kind == "volume":
            if sid == "V-ESCPIT":
                zm.set_material(ob, "composite_black")
            elif sid == "GB-V1":
                zm.set_face_materials(ob, lambda c, n, p: "composite_black" if down(n) else "shell_white")
            else:
                zm.set_material(ob, "shell_white")
        else:
            if sid.startswith("V-ESC") and sid != "V-ESCST":
                zm.set_face_materials(ob, lambda c, n, p: "aluminium_ribbed" if up(n) else "shell_white")
            elif sid in ("V-ESCST", "V-SOST", "V-STST"):
                tread = "aluminium_ribbed" if sid == "V-ESCST" else "vinyl_grey"
                zm.set_face_materials(ob, lambda c, n, p, t=tread: t if up(n) else "composite_black")
            elif sid == "V-LSTEPS":
                zm.set_face_materials(ob, lambda c, n, p: "floor_rubber" if up(n) else "composite_black")
            elif sid == "V-CWST":
                zm.set_face_materials(ob, lambda c, n, p: "grating" if up(n) else "steel_dark")
            elif sid.startswith("GB-V-L"):
                zm.set_material(ob, "paint_yellow")
            elif sid == "V-BUCKET":
                zm.set_material(ob, "glass_clear")
            else:
                zm.set_material(ob, "steel_dark")
        zm.uv_project(ob, "world")


def do_ceilings_roofs(objs):
    """room ceilings get acoustic panels; the big-hall ceilings at +16.4 are removed so the bare ribbed
    roof frames and the deck underside show (zone.md: 'roofed by bare ribbed steel frames')"""
    import bmesh
    for ob in objs:
        if ob.name == "Z03_ceilings":
            me = ob.data
            bm = bmesh.new()
            bm.from_mesh(me)
            M = ob.matrix_world
            kill = [f for f in bm.faces if (M @ f.calc_center_median()).z > 15.0]
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bm.to_mesh(me)
            bm.free()
            zm.set_material(ob, "ceiling_panels")
            zm.uv_project(ob, "world")
            log(f"ceilings: removed {len(kill)} hall ceiling faces above +15")

# ------------------------------------------------------------------ kit parts (shared library meshes)


KIT_RULES = [
    (r"es1-module|wf6-floor|wf4-ticker-module_0[45]|wf5-counter-\d_02|wf5-counter-4_02|wf1-blade-box_03|deck-led", "led_turq"),
    (r"rb12s-lens", "beacon_amber"),
    (r"cb3-panel|ct2-batten_03|hs1-shade_02|lamp-tube", "lamp_white"),
    (r"ticket_hood|retrieval-flap|order-guard|order-tube|eject-flap|receipt-flap|toggle-guard|lc1-lid_02", "glass_smoked"),
    (r"post-tube|cv-fairing_03|cv_flap|housing-small_02|plan-face|front-module-pt3_02", "glass_clear"),
    (r"telltale|_flag|override_flap|override_switch|send-flap|coin-return|stamp-flap|brake", "orange"),
    (r"hazard_band|leaf_", "hazard_stripes"),
    (r"call_bollard|status_drum|beacon_drum|rb12s-drum", "paint_yellow"),
    (r"wf2-hex-plate|wf8-plate", "signs_print"),            # unlit plates (T-012: the sign atlas now has lit cells)
    (r"paddle|control_tower|spd_s_bay|cubby-door|cabinet|chassis|housing|service_lid|service-lid|gull-wing|duct-|"
     r"lk4-bay|totem-body|hood|shade_01|batten_01|lc1-cabinet|lc1-lid_01|uro-meter|zigzag|urn-lid|bench-frame|"
     r"seat-bucket|spine-shell|wf7-service|cv-fairing|ps-column|bay_0|jamb|lintel|pocket", "shell_white"),
    (r"treadle|skid|plinth|seat|armrest|front-module|cartridge|end-cap|wf5-counter|tube-station-face|roller-counter|"
     r"split-flap|header-box|head-box|route-blade|blade-box_01|cb3-body|rb12s-base|rb12-base|lk4-claim|counter|"
     r"ticker-module|gasket|cable|conduit|push-button|selector|timer-roller|flip-drum|time-card|ribbon|coin_|claim", "composite_black"),
    (r"upright|lane-bracket|backboard|uro-span|ceiling-c|mast|rear-post|wall-rail|hang-rod|wall-bracket|blade-box_02", "steel_teal"),
    (r"capsule", "orange"),
]
KIT_FALLBACK = {"GB_kit": "shell_white", "GB_structure": "steel_dark", "GB_glass": "glass_clear",
                "GB_cable": "cable_black", "GB_ceiling": "shell_white"}


def kit_key(name, orig):
    nm = name.lower()
    for rx, k in KIT_RULES:
        if re.search(rx, nm):
            return k
    return KIT_FALLBACK.get(orig, "steel_dark")


def do_kits():
    used = {o.instance_collection for o in objs_in(bpy.data.collections["KI_Z03"]) if o.instance_collection}
    n = 0
    seen = set()
    stats = {}
    for kc in used:
        for o in kc.all_objects:
            if o.type != "MESH" or o.data in seen:
                continue
            seen.add(o.data)
            orig = o.data.materials[0].name if o.data.materials else ""
            k = kit_key(o.name.split("_", 1)[-1], orig)
            if k == "hazard_stripes" and "leaf" in o.name:
                pass
            zm.set_material(o, k)
            zm.uv_project(o, "local")
            stats[k] = stats.get(k, 0) + 1
            n += 1
    log(f"kit meshes textured: {n} in {len(used)} kit collections; {sorted(stats.items())}")
    return used

# ------------------------------------------------------------------ one-offs


GB_RULES = [
    (r"face-panel", None), (r"face-mullion|header-band", "composite_black"), (r"light-rail", "lamp_white"),
    (r"deck-bracket", "steel_teal"), (r"gull-wing", "shell_white"), (r"deck-led", "led_turq"),
    (r"chime-louvre", "shell_white"), (r"brake", "orange"), (r"floor-hatch|footing", "steel_dark"),
    (r"flapman-gate", "paint_yellow"), (r"drive-bay-door", "shell_white"),
]
PP_RULES = [
    (r"tube-collar|die-bed|delivery-tray|chime-louvre", "steel_dark"), (r"tube-riser|return-tube", "glass_clear"),
    (r"tube-run|cabinet-shell|breech-lid|night-shutter|service-hatch|desk-press", "shell_white"),
    (r"queue-pad", "tactile_yellow"), (r"plinth|readout|card-bezel|thumbwheel|send-roller", "composite_black"),
    (r"hood-handle|capsule", "orange"), (r"pp4-hood$", "HOOD"), (r"crew-card", "paper"),
    (r"permit-plate", "aluminium_ribbed"), (r"eject-flap", "glass_smoked"), (r"tarp-bag", "vinyl_grey"),
]


def rule_key(rules, name, default="shell_white"):
    for rx, k in rules:
        if re.search(rx, name):
            return k, True
    return default, False


def do_great_board():
    root = bpy.data.objects["OO-GB"]
    Mr = root.matrix_world
    xax = (Mr.to_3x3() @ Vector((1, 0, 0))).normalized()
    front = (Mr.to_3x3() @ Vector((0, -1, 0))).normalized()
    origin = Mr.translation.copy()
    n = 0
    for o in root.children_recursive:
        if o.type != "MESH":
            continue
        k, _ = rule_key(GB_RULES, o.name.split(".")[0])
        if k is None:    # face panel: board_face on the front-facing faces, black composite elsewhere
            zm.set_face_materials(o, lambda c, nn, p: "board_face" if nn.dot(front) > 0.5 else "composite_black")
            zm.uv_project(o, "world")
            zm.planar_uv(o, origin, xax, Vector((0, 0, 1)), 24.0, 9.97, {"board_face"},
                         u0=0.5, v0=-5.21 / 9.97, facing=front)
        else:
            zm.set_material(o, k)
            zm.uv_project(o, "world")
        n += 1
    log(f"great board meshes: {n}")


def do_permit_press():
    n = 0
    for o in bpy.data.collections["ONEOFF_permit-press"].all_objects:
        if o.type != "MESH":
            continue
        nm = re.sub(r"\.\d+$", "", o.name)
        k, hit = rule_key(PP_RULES, nm)
        if k == "HOOD":
            zm.set_face_materials(o, lambda c, nn, p: "shell_white" if abs(nn.z) > 0.5 else "hazard_stripes")
        else:
            zm.set_material(o, k)
        zm.uv_project(o, "world")
        n += 1
    log(f"permit press meshes: {n}")

# ------------------------------------------------------------------ props (joined Z03_props, bc_src per face)


PROP_KEYS = [
    (r"PR-STICK", "orange"), (r"PR-MAT|PR-TIME|PR-CAPS|PR-HOSE", "composite_black"), (r"PR-GLOVES", "cable_black"),
    (r"PR-TM7|PR-BIN|PR-BRUSH|PR-PLANT", "shell_white"), (r"PR-STAN|PR-CART|PR-FENCE", "paint_yellow"),
    (r"PR-BOB", "composite_black"), (r"PR-PERMITWALL", "composite_black"),
    (r"DESK|TABLE|KITCH|CUB|SINK|URINAL|ACC|DRYER", "shell_white"), (r"MIRROR", "glass_clear"),
    (r"CHAIR|BENCH|CONSOLE|FLIPWALL", "composite_black"), (r"LCK-LOCK|LOB-LOCK", "steel_teal"),
    (r"SHELF|RACK|DRAWER|FILE|EQP", "steel_dark"),
]


def prop_sources(ob):
    return [s for s in str(ob.get("bc_sources", "")).split("\n") if s]


def do_props():
    ob = bpy.data.objects["Z03_props"]
    srcs = prop_sources(ob)
    attr = ob.data.attributes.get("bc_src")
    vals = [0] * len(ob.data.polygons)
    attr.data.foreach_get("value", vals)

    def rule(c, n, p):
        s = srcs[vals[p.index] - 1] if 0 < vals[p.index] <= len(srcs) else ""
        k, _ = rule_key(PROP_KEYS, s, "steel_dark")
        return k
    zm.set_face_materials(ob, rule)
    zm.uv_project(ob, "world")
    log(f"props: {len(srcs)} sources")

# ------------------------------------------------------------------ main


def phase_materials():
    t0 = time.time()
    z = bpy.data.collections["Z03"]
    objs = [o for o in objs_in(z) if o.type == "MESH"]
    do_surfaces(objs)
    do_walls(objs)
    do_structure(objs)
    do_ceilings_roofs(objs)
    do_kits()
    do_great_board()
    do_permit_press()
    do_props()
    log(f"phase materials {time.time() - t0:.1f}s")


def run(save=True, model=True):
    if os.path.basename(bpy.data.filepath) != os.path.basename(SRC):
        bpy.ops.wm.open_mainfile(filepath=SRC)
    phase_materials()
    if model:
        import z03_model
        importlib.reload(z03_model)
        z03_model.run(sys.modules[__name__])
        import z03_model2
        importlib.reload(z03_model2)
        z03_model2.run(sys.modules[__name__])
        import z03_model3
        importlib.reload(z03_model3)
        z03_model3.run(sys.modules[__name__])
        import z03_alive_ceiling                     # T-009 alive pass: ceiling kit (trusses, ducts, AC units, lights)
        importlib.reload(z03_alive_ceiling)
        z03_alive_ceiling.run(sys.modules[__name__])
        import z03_alive_counter                     # T-010 alive pass: Permit Counter hero (fascia, shutters, booths, ...)
        importlib.reload(z03_alive_counter)
        z03_alive_counter.run(sys.modules[__name__])
        import z03_alive_props                       # T-011 alive pass: queue belts, luggage trolleys, hard-case stacks
        importlib.reload(z03_alive_props)
        z03_alive_props.run(sys.modules[__name__])
        import z03_alive_signs                       # T-012 alive pass: hanging signs, column wraps, floor markings
        importlib.reload(z03_alive_signs)
        z03_alive_signs.run(sys.modules[__name__])
        import z03_alive_island                      # T-013 alive pass: Board Island noodle stall + waiting pod, anchors
        importlib.reload(z03_alive_island)
        z03_alive_island.run(sys.modules[__name__])
        import z03_alive_walls                       # T-014 alive pass: wall services, glass tube column, rim glazing, banners
        importlib.reload(z03_alive_walls)
        z03_alive_walls.run(sys.modules[__name__])
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=DST, compress=True, relative_remap=True)
        b1 = DST + "1"
        if os.path.exists(b1):
            os.remove(b1)
        log("saved", DST)
    with open(os.path.join(ROOT, "blender", "art", "z03", "build_log.txt"), "w") as f:
        f.write("\n".join(LOG) + "\n")


if __name__ == "__main__" or __name__ == "<run_path>":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if a and a[0] == "run":
        run(save="--no-save" not in a, model="--no-model" not in a)
