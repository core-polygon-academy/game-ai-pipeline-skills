"""ART-Z03: bake ambient occlusion for zone 03 into two shared atlases on a second UV set (LM) and wire it as the
glTF occlusion texture (texCoord 1). Runs on the saved art blend and saves it again:

    "$B" -b blender/central-city_ART-Z03.blend --python blender/scripts/art_z03/ART-Z03_bake.py -- [samples]

Atlases (blender/art/z03/bake):
    Z03_AO_floor.png  4096^2  walking surfaces (floor_rubber, floor_vest, vinyl_grey, tactile_yellow)
    Z03_AO_main.png   4096^2  walls, structure, escalators, props; bottom 3/4 for faces a person sees up close,
                              top 1/4 for undersides and faces above +12 m
Every other face of every mesh using an AO material (kit instances, roof, glass, emissives) maps its LM UVs to a
reserved white texel in the top-right corner, so the demo can merge all meshes per material with one aoMap.
The demo merges TEXCOORD_1 as uv1 (gltfmerge.js) and applies the map to direct light as well (AO_DIRECT).
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "blender", "art", "z03", "bake")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAMPLES = int(ARGS[0]) if ARGS else 384
RES = 4096
AO_DIST = 1.6                       # m: contact and corner occlusion, not the hall-scale enclosure
BAKE_COLLS = ["Z03_surface", "Z03_wall", "Z03_vertical", "Z03_structure", "Z03_prop", "Z03_volume"]
FLOOR = {"floor_rubber", "floor_vest", "vinyl_grey", "tactile_yellow"}
NO_AO = {"glass_hex", "glass_clear", "glass_smoked", "led_turq", "lamp_white", "beacon_amber", "signs",
         "board_face", "floor_target", "counter_atlas", "led_red", "lamp_warm", "lamp_pod",
         "case_logo",                # T-011: 3 mm logo bars on the hard cases are sub-texel in the atlas and baked black
         "signs_print",              # T-012: printed plates / column ID labels (unlit twin of signs)
         "floor_paint",              # T-012: floor markings are many small islands; the paint is not AO-baked
         "stall_atlas",              # T-013: lit stall atlas (menu boards, lanterns, sign, kitchen wall)
         "tube_glow", "banner", "backdrop_night"}   # T-014: lit tube rings, cloth banners, unlit night backdrop card
WHITE_UV = (1.0 - 3.0 / RES, 1.0 - 3.0 / RES)
# atlas sub-rectangles (u0, v0, u1, v1), inside the white corner margin
RECT = {"F": ("floor", (0.0, 0.0, 0.996, 0.996)),
        "H": ("main", (0.0, 0.0, 0.996, 0.745)),
        "L": ("main", (0.0, 0.751, 0.996, 0.996))}
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print("ART-Z03 BAKE", s, flush=True)


def key_of(m):
    return m.get("z03a_key") if m else None


def ao_material(m):
    k = key_of(m)
    return k is not None and k not in NO_AO


def ensure_lm(me):
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    lm = me.uv_layers.get("LM") or me.uv_layers.new(name="LM")
    assert me.uv_layers[1].name == "LM", me.name
    return lm


def set_active_uv(me, name):
    me.uv_layers.active = me.uv_layers[name]
    for l in me.uv_layers:
        l.active_render = l.name == "UVMap"


def face_groups(ob):
    me = ob.data
    M = ob.matrix_world
    N3 = M.to_3x3().inverted_safe().transposed()
    keys = [key_of(m) for m in me.materials]
    g = []
    for p in me.polygons:
        k = keys[p.material_index] if p.material_index < len(keys) else None
        if k is None or k in NO_AO:
            g.append("X")
        elif k in FLOOR:
            g.append("F")
        else:
            n = (N3 @ p.normal).normalized()
            c = M @ p.center
            g.append("L" if (n.z < -0.5 or c.z > 12.0) else "H")
    return g


def pack_group(objs, groups, grp):
    """smart-project + pack the faces of group grp of all objs together into 0..1 of LM, then into RECT[grp]"""
    sel = {}
    any_face = False
    for ob in objs:
        s = [g == grp for g in groups[ob.name]]
        sel[ob.name] = s
        ob.data.polygons.foreach_set("select", s)
        ob.data.polygons.foreach_set("hide", [False] * len(s))
        any_face |= any(s)
    if not any_face:
        return 0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.context.tool_settings.use_uv_select_sync = False
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, rotate_method="CARDINAL", scale=True,
                            merge_overlap=False, margin_method="FRACTION", margin=0.0012, shape_method="CONVEX")
    bpy.ops.object.mode_set(mode="OBJECT")
    u0, v0, u1, v1 = RECT[grp][1]
    n = 0
    for ob in objs:
        me = ob.data
        lm = me.uv_layers["LM"].data
        s = sel[ob.name]
        for p in me.polygons:
            if not s[p.index]:
                continue
            for li in p.loop_indices:
                u, v = lm[li].uv
                lm[li].uv = (u0 + (u1 - u0) * u, v0 + (v1 - v0) * v)
            n += 1
    return n


def gltf_output_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g:
        return g
    g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    t = g.interface.new_socket("Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
    t.default_value = 0.0
    g.nodes.new("NodeGroupOutput")
    g.nodes.new("NodeGroupInput").location = (-200, 0)
    return g


def wire(m, img, bake_target):
    """add LM UV -> AO image -> R -> glTF Material Output.Occlusion (if img), make an image node active for baking"""
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.get("z03_ao")]:
        nt.nodes.remove(n)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex["z03_ao"] = 1
    tex.location = (-400, -900)
    tex.image = bake_target
    tex.interpolation = "Linear"
    if img is not None:
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn["z03_ao"] = 1
        uvn.uv_map = "LM"
        uvn.location = (-650, -900)
        nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep["z03_ao"] = 1
        sep.location = (-100, -900)
        nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
        go = nt.nodes.new("ShaderNodeGroup")
        go["z03_ao"] = 1
        go.node_tree = gltf_output_group()
        go.location = (300, -900)
        nt.links.new(sep.outputs["Red"], go.inputs["Occlusion"])
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex


def new_image(name, res, float_buf=True):
    im = bpy.data.images.get(name)
    if im:
        bpy.data.images.remove(im)
    im = bpy.data.images.new(name, res, res, alpha=False, float_buffer=float_buf)
    im.colorspace_settings.name = "Non-Color"
    im.generated_color = (1, 1, 1, 1)
    return im


def gpu_setup(scene):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for t in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = t
                break
            except TypeError:
                continue
        prefs.get_devices()
        gpu = [d for d in prefs.devices if d.type != "CPU"]
        for d in prefs.devices:
            d.use = d in gpu
        scene.cycles.device = "GPU" if gpu else "CPU"
        log("device", prefs.compute_device_type, [d.name for d in prefs.devices if d.use])
    except Exception as e:  # CPU fallback
        log("gpu setup failed, CPU:", e)
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.light_settings.distance = AO_DIST
    b = scene.render.bake
    b.margin = 12
    b.margin_type = "EXTEND"
    b.use_clear = True
    b.target = "IMAGE_TEXTURES"


def postprocess(im, path):
    a = np.empty(RES * RES * 4, np.float32)
    im.pixels.foreach_get(a)
    ao = a.reshape(RES, RES, 4)[..., 0]                  # rows bottom -> top
    # 3x3 tent filter: takes the edge off the sampling noise (islands keep a 12 px extended margin)
    k = np.array([0.25, 0.5, 0.25], np.float32)
    p = np.pad(ao, 1, mode="edge")
    ao = sum(k[i] * p[i:i + RES, 1:-1] for i in range(3))
    p = np.pad(ao, ((0, 0), (1, 1)), mode="edge")
    ao = sum(k[i] * p[:, i:i + RES] for i in range(3))
    ao = np.clip(ao, 0, 1)
    ao[-8:, :] = 1.0                                      # white strip (top rows, v ~ 1) and column (u ~ 1)
    ao[:, -8:] = 1.0
    stats = (float(ao.mean()), float(np.percentile(ao, 5)))
    out = np.empty((RES, RES, 4), np.float32)
    out[..., :3] = ao[..., None]
    out[..., 3] = 1.0
    byte = bpy.data.images.new(im.name + "_8bit", RES, RES, alpha=False, float_buffer=False)
    byte.colorspace_settings.name = "Non-Color"           # written as data, no view transform; 8-bit PNG
    byte.pixels.foreach_set(out.ravel())
    byte.filepath_raw = path
    byte.file_format = "PNG"
    byte.save()
    bpy.data.images.remove(byte)
    im.source = "FILE"
    im.filepath = path
    im.reload()
    im.colorspace_settings.name = "Non-Color"
    return stats


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    scene = bpy.context.scene
    vl = bpy.context.view_layer
    objs = []
    for cn in BAKE_COLLS:
        for o in bpy.data.collections[cn].all_objects:
            if o.type == "MESH" and o not in objs and o.data.polygons:
                objs.append(o)
    for o in objs:
        if o.data.users > 1:
            o.data = o.data.copy()
    log("bake objects", len(objs))

    # LM layers everywhere an AO material is used
    ao_mats = [m for m in bpy.data.materials if ao_material(m)]
    users = [me for me in bpy.data.meshes if any(m in ao_mats for m in me.materials)]
    bake_meshes = {o.data for o in objs}
    for me in users + list(bake_meshes):
        new = "LM" not in me.uv_layers
        lm = ensure_lm(me)
        if new or me not in bake_meshes:
            lm.data.foreach_set("uv", list(WHITE_UV) * len(lm.data))
    log("meshes with LM", len(set(users) | bake_meshes))

    # pack
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
        set_active_uv(o.data, "LM")
    vl.objects.active = objs[0]
    groups = {o.name: face_groups(o) for o in objs}
    for g in ("F", "H", "L"):
        n = pack_group(objs, groups, g)
        log("packed", g, n, "faces")
    for o in objs:
        lm = o.data.uv_layers["LM"].data
        for p in o.data.polygons:
            if groups[o.name][p.index] == "X":
                for li in p.loop_indices:
                    lm[li].uv = WHITE_UV
        o.data.polygons.foreach_set("select", [False] * len(o.data.polygons))

    # images + materials
    img = {"floor": new_image("Z03_AO_floor", RES), "main": new_image("Z03_AO_main", RES)}
    dummy = new_image("Z03_AO_dummy", 8)
    used = {m for o in objs for m in o.data.materials if m}
    for m in set(ao_mats) | used:
        k = key_of(m)
        if ao_material(m):
            target = img["floor"] if k in FLOOR else img["main"]
            wire(m, target, target)
        else:
            wire(m, None, dummy)

    # bake one joined copy of the bake objects (one Cycles sync instead of one per object); everything that
    # cannot occlude within AO_DIST of zone 03 (other zones, parked greybox parts) is left out of the render
    gpu_setup(scene)
    lo = np.array([1e9] * 3)
    hi = -lo
    for o in objs:
        for c in o.bound_box:
            w = np.array(o.matrix_world @ Vector(c))
            lo, hi = np.minimum(lo, w), np.maximum(hi, w)
    lo, hi = lo - (AO_DIST + 1), hi + (AO_DIST + 1)

    def near(o):
        if o.type not in ("MESH", "EMPTY"):
            return False
        if o.type == "EMPTY" and not o.instance_collection:
            return True
        bb = [o.matrix_world @ Vector(c) for c in (o.bound_box if o.type == "MESH" else
              [(x, y, z) for x in (-30, 30) for y in (-30, 30) for z in (-30, 30)])]
        a = np.array([tuple(v) for v in bb])
        return bool(np.all(a.max(0) >= lo) and np.all(a.min(0) <= hi))
    checks = set(bpy.data.collections["CHECKS"].all_objects)
    hidden = []
    for o in scene.objects:
        if o.hide_render:
            continue
        if o in checks or o in objs or not near(o):
            o.hide_render = True
            hidden.append(o)
    log("render-hidden for bake", len(hidden))
    tmpc = bpy.data.collections.new("Z03_AO_TMP")
    scene.collection.children.link(tmpc)
    copies = []
    for o in objs:
        c = bpy.data.objects.new(o.name + "__ao", o.data.copy())
        c.matrix_world = o.matrix_world.copy()
        tmpc.objects.link(c)
        copies.append(c)
    for o in vl.objects:
        o.select_set(False)
    for c in copies:
        c.select_set(True)
    vl.objects.active = copies[0]
    bpy.ops.object.join()
    joined = vl.objects.active
    set_active_uv(joined.data, "LM")
    log("joined", len(joined.data.polygons), "faces")
    t1 = time.time()
    bpy.ops.object.bake(type="AO")
    log("bake", round(time.time() - t1, 1), "s", SAMPLES, "samples")
    jm = joined.data
    bpy.data.objects.remove(joined)
    bpy.data.meshes.remove(jm)
    bpy.data.collections.remove(tmpc)
    for o in hidden:
        o.hide_render = False

    for name, im in img.items():
        st = postprocess(im, os.path.join(OUT, f"Z03_AO_{name}.png"))
        log(name, "mean %.3f p5 %.3f" % st)
    # dummy bake targets on non-AO materials are unlinked; drop them so nothing references the dummy
    for m in bpy.data.materials:
        if m.node_tree:
            for n in [n for n in m.node_tree.nodes if n.get("z03_ao") and n.type == "TEX_IMAGE" and n.image == dummy]:
                m.node_tree.nodes.remove(n)
    bpy.data.images.remove(dummy)
    for o in objs:
        set_active_uv(o.data, "UVMap")
    for me in users:
        if "UVMap" in me.uv_layers:
            set_active_uv(me, "UVMap")
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    bpy.ops.wm.save_mainfile()
    log("saved", bpy.data.filepath, "total", round(time.time() - t0, 1), "s")
    with open(os.path.join(OUT, "bake_log.txt"), "w") as f:
        f.write("\n".join(LOG) + "\n")


main()
