"""ART-Z03 shared library: textured materials, per-face material rules and box/tangent UV projection.

Imported by ART-Z03_build.py inside Blender. Textures come from blender/art/z03/tex (tex_gen.py).
Material names are `Z03A_<key>`; every glazing material keeps "glass" in its name (the walkable demo
treats /glass/ materials as transparent).
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TEX = os.path.join(ROOT, "blender", "art", "z03", "tex")
SETS = json.load(open(os.path.join(TEX, "sets.json")))
PREFIX = "Z03A_"


def lin(c):
    """sRGB 0-255 tuple -> linear floats"""
    out = []
    for v in c[:3]:
        v = v / 255.0
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return out


# key -> spec. tex: texture set name in sets.json; col / rough / metal: constants; emi: (rgb, strength);
# alpha: constant alpha (BLEND); no_emi: skip the set's emission map; nrm_tex: use another set's normal map; tile: override tile (m); tint: linear RGB multiplier on a textured base colour
# (a MULTIPLY mix node, exported as the glTF baseColorFactor)
MATS = {
    "floor_rubber": {"tex": "floor_rubber"},
    "floor_vest": {"tex": "floor_vest"},
    "vinyl_grey": {"tex": "vinyl_grey"},
    "tactile_yellow": {"tex": "tactile_yellow"},
    "frp_wall": {"tex": "fibreglass_wall"},          # key avoids "glass": the demo treats /glass/ as glazing
    "shell_white": {"tex": "shell_white"},
    "steel_teal": {"tex": "steel_teal"},
    "composite_black": {"tex": "composite_black"},
    "hazard_stripes": {"tex": "hazard_stripes"},
    "paint_yellow": {"tex": "paint_yellow"},
    "grating": {"tex": "grating"},
    "aluminium_ribbed": {"tex": "aluminium_ribbed"},
    "steel_dark": {"tex": "steel_dark"},
    "roof_deck": {"tex": "roof_deck", "tint": (0.115, 0.13, 0.19)},   # T-009: dark grey-blue, low albedo (~sRGB 46 54 66)
    "ceiling_panels": {"tex": "ceiling_panels"},
    "concrete": {"tex": "concrete"},
    "glass_hex": {"tex": "glass_hex"},
    "board_face": {"tex": "board_face", "emi_strength": 1.5},
    "rivet_wall": {"tex": "rivet_wall"},
    "permit_wall": {"tex": "permit_wall"},
    "floor_target": {"tex": "floor_target", "emi_strength": 3.0},
    "signs": {"tex": "signs", "emi_strength": 2.0, "rough": 0.5},
    "screens": {"tex": "screens", "emi_strength": 1.6},
    "orange": {"col": (240, 112, 22), "rough": 0.5},
    "alarm_red": {"col": (190, 24, 18), "rough": 0.45},
    "led_turq": {"col": (40, 230, 210), "emi": ((40, 230, 210), 4.0), "rough": 0.3},
    "lamp_white": {"col": (250, 246, 236), "emi": ((255, 248, 232), 5.0), "rough": 0.3},
    "beacon_amber": {"col": (255, 170, 30), "emi": ((255, 160, 30), 3.0), "rough": 0.3},
    "glass_clear": {"col": (200, 222, 228), "alpha": 0.22, "rough": 0.05},
    "glass_smoked": {"col": (30, 32, 36), "alpha": 0.55, "rough": 0.08},
    "foliage": {"col": (46, 92, 40), "rough": 0.8},
    "ceramic": {"col": (150, 84, 58), "rough": 0.55},
    "paper": {"col": (238, 232, 212), "rough": 0.9},
    "cable_black": {"col": (16, 16, 18), "rough": 0.7},
    "acrylic_dim": {"col": (230, 230, 225), "rough": 0.2},
    # alive pass T-010 (Permit Counter): atlas of fascia glyph sign / office interior / notices / fire cabinet / LED numbers
    "counter_atlas": {"tex": "counter_atlas", "emi_strength": 2.0},
    # same atlas image without emission, for the unlit cells (notice board, fire cabinet): the demo turns emissive
    # materials into light-pool candidates by area x the emission map's mean, whatever cell a face maps to
    "counter_print": {"tex": "counter_atlas", "no_emi": True, "rough": 0.8},
    "led_red": {"col": (255, 40, 30), "emi": ((255, 40, 30), 4.0), "rough": 0.3},
    "lamp_warm": {"col": (255, 222, 176), "emi": ((255, 196, 130), 5.0), "rough": 0.3},
    # T-016: the waiting pod's canopy LED strips, a third of lamp_warm: at full lamp_warm they took the island pool light
    # onto the pod and blew out its glass ends close up; not 'lamp_warm' by name, so they cast no T-015 light cones
    "lamp_pod": {"col": (255, 222, 176), "emi": ((255, 196, 130), 1.6), "rough": 0.3},
    "stainless": {"col": (178, 182, 186), "rough": 0.3, "metal": 0.5},
    # alive pass T-011 (queue belts, trolleys, luggage): grey hard-case shell = the moulded shell texture darkened
    "case_grey": {"tex": "shell_white", "tint": (0.38, 0.39, 0.41), "rough": 0.45},
    "case_logo": {"col": (222, 224, 222), "rough": 0.5},
    "chrome": {"col": (212, 216, 222), "rough": 0.16, "metal": 0.85},
    "belt_orange": {"col": (240, 110, 18), "rough": 0.55},
    # alive pass T-012 (signage, columns, floor markings): the sign atlas without emission for unlit plates (hex link
    # plates, wall plates, column ID labels; D T-010.3), and worn white floor paint that carries the hall wetness in
    # ORM.R (tagged wet_tex at export) over floor_rubber's own normal map (nrm_tex: shared image, studs show through)
    "signs_print": {"tex": "signs", "no_emi": True, "rough": 0.6},
    "floor_paint": {"tex": "floor_paint", "nrm_tex": "floor_rubber"},
    # alive pass T-013 (Board Island noodle stall + waiting pod): stall atlas (menu boards, paper lantern, fascia sign,
    # kitchen wall; every mapped cell is lit, so no unlit twin is needed), wooden counter top, orange bench cushions
    "stall_atlas": {"tex": "stall_atlas", "emi_strength": 2.0},
    "wood_top": {"col": (172, 112, 60), "rough": 0.4},
    "cushion_orange": {"col": (216, 94, 30), "rough": 0.62},
    # alive pass T-014 (wall services, glazing, banners): grime band at wall feet (bottom panel row of fibreglass_wall with dirt,
    # v from the room datum), insulated grey pipe (moulded shell texture darkened), lit orange rings of the glass tube column,
    # chevron cloth banners, and the night panorama behind the hull rim windows: unlit (colour straight to the output ->
    # KHR_materials_unlit -> MeshBasicMaterial in the demo, which the pool-light scan skips: no emissive, no pool)
    "frp_grime": {"tex": "frp_grime"},
    "pipe_grey": {"tex": "shell_white", "tint": (0.6, 0.62, 0.64), "rough": 0.5},
    "tube_glow": {"col": (255, 150, 60), "emi": ((255, 120, 30), 4.0), "rough": 0.3},
    "banner": {"tex": "banner", "rough": 0.85},
    "backdrop_night": {"tex": "backdrop_night", "unlit": True},
}


def tile_of(key):
    s = MATS[key]
    if "tile" in s:
        t = s["tile"]
    elif "tex" in s:
        t = SETS[s["tex"]].get("tile_m")
    else:
        t = 1.0
    if t is None:
        return None
    return (t, t) if isinstance(t, (int, float)) else tuple(t)


def _img(path, noncolor):
    im = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    return im


def material(key):
    """create (or return) Z03A_<key>"""
    name = PREFIX + key
    m = bpy.data.materials.get(name)
    if m:
        return m
    s = MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    inp = bsdf.inputs
    inp["Roughness"].default_value = s.get("rough", 0.6)
    inp["Metallic"].default_value = s.get("metal", 0.0)
    alpha_mode = None
    if s.get("unlit"):                                   # image colour straight to the output: exported as KHR_materials_unlit
        nt.nodes.remove(bsdf)
        col = nt.nodes.new("ShaderNodeTexImage")
        col.location = (200, 0)
        col.image = _img(os.path.join(TEX, f"{s['tex']}_col.png"), False)
        nt.links.new(col.outputs["Color"], out.inputs["Surface"])
        m.diffuse_color = (0.1, 0.12, 0.2, 1.0)
        m["z03a_key"] = key
        return m
    if "tex" in s:
        meta = SETS[s["tex"]]
        files = set(meta["files"])
        base = s["tex"]
        col = nt.nodes.new("ShaderNodeTexImage")
        col.location = (-400, 300)
        col.image = _img(os.path.join(TEX, f"{base}_col.png"), False)
        if "tint" in s:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.location = (-100, 300)
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            mix.inputs[6].default_value = (*s["tint"], 1.0)           # A: constant factor
            nt.links.new(col.outputs["Color"], mix.inputs[7])           # B: texture
            nt.links.new(mix.outputs[2], inp["Base Color"])
        else:
            nt.links.new(col.outputs["Color"], inp["Base Color"])
        alpha_mode = meta.get("alpha")
        if alpha_mode == "MASK":
            rnd = nt.nodes.new("ShaderNodeMath")
            rnd.operation = "ROUND"
            rnd.location = (0, 200)
            nt.links.new(col.outputs["Alpha"], rnd.inputs[0])
            nt.links.new(rnd.outputs[0], inp["Alpha"])
        elif alpha_mode == "BLEND":
            nt.links.new(col.outputs["Alpha"], inp["Alpha"])
        if f"{base}_orm.png" in files:
            orm = nt.nodes.new("ShaderNodeTexImage")
            orm.location = (-400, 0)
            orm.image = _img(os.path.join(TEX, f"{base}_orm.png"), True)
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            sep.location = (-100, 0)
            nt.links.new(orm.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], inp["Roughness"])
            nt.links.new(sep.outputs["Blue"], inp["Metallic"])
        nbase = s.get("nrm_tex", base)
        if f"{nbase}_nrm.png" in set(SETS[nbase]["files"]):
            nrm = nt.nodes.new("ShaderNodeTexImage")
            nrm.location = (-400, -300)
            nrm.image = _img(os.path.join(TEX, f"{nbase}_nrm.png"), True)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.location = (-100, -300)
            nm.inputs["Strength"].default_value = s.get("normal_strength", 1.0)
            nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], inp["Normal"])
        if f"{base}_emi.png" in files and not s.get("no_emi"):
            emi = nt.nodes.new("ShaderNodeTexImage")
            emi.location = (-400, -600)
            emi.image = _img(os.path.join(TEX, f"{base}_emi.png"), False)
            nt.links.new(emi.outputs["Color"], inp["Emission Color"])
            inp["Emission Strength"].default_value = s.get("emi_strength", 1.0)
    else:
        inp["Base Color"].default_value = (*lin(s["col"]), 1.0)
        if "emi" in s:
            rgb, st = s["emi"]
            inp["Emission Color"].default_value = (*lin(rgb), 1.0)
            inp["Emission Strength"].default_value = st
        if "alpha" in s:
            inp["Alpha"].default_value = s["alpha"]
            alpha_mode = "BLEND"
    if alpha_mode == "BLEND":
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
    elif alpha_mode == "MASK":
        m.surface_render_method = "DITHERED"
    m.diffuse_color = (*(lin(s["col"]) if "col" in s else (0.6, 0.6, 0.6)), 1.0)
    m["z03a_key"] = key
    return m

# ------------------------------------------------------------------ assignment + UVs


def set_face_materials(ob, key_of_face):
    """key_of_face(center_world, normal_world, face) -> material key; rebuilds the object's material slots"""
    me = ob.data
    M = ob.matrix_world
    N3 = M.to_3x3().inverted_safe().transposed()
    keys = []
    idx = []
    for p in me.polygons:
        c = M @ p.center
        n = (N3 @ p.normal).normalized()
        k = key_of_face(c, n, p)
        if k not in keys:
            keys.append(k)
        idx.append(keys.index(k))
    me.materials.clear()
    for k in keys:
        me.materials.append(material(k))
    me.polygons.foreach_set("material_index", idx)
    me.update()
    return keys


def set_material(ob, key):
    me = ob.data
    me.materials.clear()
    me.materials.append(material(key))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))


def uv_project(ob, space="world", rot_deg=0.0, only_keys=None):
    """Per-face tangent projection with each face's material tile size (metres per texture repeat).
    Vertical faces: u along the face's horizontal tangent, v up. Flat faces: world X/Y rotated by rot_deg.
    Sloped faces: u horizontal, v up the slope. space='world' uses world positions (zone geometry,
    continuous tiling across objects); 'local' uses mesh coordinates (shared kit meshes)."""
    me = ob.data
    if not me.polygons:
        return
    M = ob.matrix_world if space == "world" else Matrix.Identity(4)
    N3 = M.to_3x3().inverted_safe().transposed()
    tiles = []
    for m in me.materials:
        k = m.get("z03a_key") if m else None
        tiles.append(tile_of(k) if k and (only_keys is None or k in only_keys) else None)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    a = math.radians(rot_deg)
    ft, fb = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    Z = Vector((0, 0, 1))
    verts = me.vertices
    for p in me.polygons:
        t = tiles[p.material_index] if p.material_index < len(tiles) else None
        if not t:
            continue
        n = (N3 @ p.normal)
        if n.length < 1e-9:
            continue
        n.normalize()
        if abs(n.z) > 0.999:
            tu, tv = ft, fb if n.z > 0 else -fb
        else:
            tu = n.cross(Z).normalized()
            tv = tu.cross(n).normalized()
        for li in p.loop_indices:
            co = M @ verts[me.loops[li].vertex_index].co
            uv[li].uv = (co.dot(tu) / t[0], co.dot(tv) / t[1])
    me.update()


def bisect(ob, zs):
    """cut the mesh with horizontal planes at world z values (object must have identity rotation/scale or be
    world-baked: zone greybox meshes are)"""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    Mi = ob.matrix_world.inverted()
    for z in zs:
        co = Mi @ Vector((0, 0, z))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=(0, 0, 1), dist=1e-4)
    bm.to_mesh(me)
    bm.free()
    me.update()


def planar_uv(ob, origin, u_axis, v_axis, u_len, v_len, keys, u0=0.0, v0=0.0, u_span=1.0, v_span=1.0, facing=None):
    """unique-texture mapping: for faces whose material key is in keys (and, if facing is a world vector,
    whose normal points along it), uv = u0 + u_span * ((p - origin).u_axis / u_len), same for v"""
    me = ob.data
    M = ob.matrix_world
    N3 = M.to_3x3().inverted_safe().transposed()
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    ks = [m.get("z03a_key") if m else None for m in me.materials]
    for p in me.polygons:
        if ks[p.material_index] not in keys:
            continue
        if facing is not None and (N3 @ p.normal).normalized().dot(facing) < 0.5:
            continue
        for li in p.loop_indices:
            co = M @ me.vertices[me.loops[li].vertex_index].co - origin
            uv[li].uv = (u0 + u_span * co.dot(u_axis) / u_len, v0 + v_span * co.dot(v_axis) / v_len)
    me.update()
