"""ART-Z03: export the textured zone 03 GLB for three.js (never saves the blend).

    "$B" -b blender/central-city_ART-Z03.blend --python blender/scripts/art_z03/ART-Z03_export.py
        -> blender/export/art/zone_03.glb  (+ blender/export/art/zone_03.report.json)

Same sets, frame shift, node extras (bc_cat, bc_openable) and kit node trees as T-021_export.py (its
functions are reused), plus: TEXCOORD_0, textured materials with WebP images (EXT_texture_webp),
custom normals (bevels with hardened normals). The greybox blender/export/zone_03.glb is left untouched.
"""
import json
import os
import sys
import time

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

# load T-021's helpers without running its export: its module-level main() runs in "plan" mode
_argv = sys.argv
sys.argv = [sys.argv[0], "--", "plan"]
T021 = {"__name__": "T021_lib", "__file__": os.path.join(SCRIPTS, "T-021_export.py")}
exec(compile(open(T021["__file__"]).read(), T021["__file__"], "exec"), T021)
sys.argv = _argv

ROOT = T021["ROOT"]
OUT = os.path.join(ROOT, "blender", "export", "art")
SET = "zone_03"


def export_kwargs(path):
    want = dict(filepath=path, export_format="GLB", use_selection=True, use_visible=False, use_renderable=False,
                use_active_collection=False, use_active_scene=True, export_yup=True, export_apply=True,
                export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
                export_image_format="WEBP", export_image_quality=88, export_cameras=False, export_lights=False,
                export_extras=False, export_animations=False, export_skins=False, export_morph=False,
                export_attributes=False, export_draco_mesh_compression_enable=False, export_gpu_instances=False,
                export_vertex_color="NONE", export_hierarchy_flatten_objs=False, export_shared_accessors=False,
                will_save_settings=False)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    return {k: v for k, v in want.items() if k in props}


def triangles(js):
    """triangles drawn by the scene: TRIANGLES primitives of every mesh, counted once per node that uses it"""
    acc = js.get("accessors", [])

    def mesh_tris(mi):
        t = 0
        for p in js["meshes"][mi]["primitives"]:
            if p.get("mode", 4) == 4:
                t += acc[p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"] // 3
        return t
    per_mesh = [mesh_tris(i) for i in range(len(js.get("meshes", [])))]
    total, stack = 0, list(js["scenes"][0].get("nodes", []))
    while stack:
        nd = js["nodes"][stack.pop()]
        total += per_mesh[nd["mesh"]] if "mesh" in nd else 0
        stack.extend(nd.get("children", []))
    return total


# floor materials whose ORM texture carries the wetness map in its R channel (tex_ai.steel_plate; README "Floor wetness");
# T-012: the floor markings' paint carries the hall wetness the same way (tex_ai.floor_paint, ORM.R = floor_rubber's)
WET_MATS = ("Z03A_floor_rubber", "Z03A_floor_vest", "Z03A_floor_paint")


def tag_wet(js):
    """material.extras.wet_tex on the wet floor materials: the wetness map is the R channel of the material's own
    metallicRoughnessTexture (same texture, same UVs: tiles at 4.8 m like the base colour), so no extra image ships"""
    out = {}
    for m in js.get("materials", []):
        if m.get("name") not in WET_MATS:
            continue
        mr = m.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture")
        if mr is None:
            raise RuntimeError(f"ART-Z03 EXPORT: {m['name']} has no metallicRoughnessTexture to carry the wetness map")
        m.setdefault("extras", {})["wet_tex"] = {"index": mr["index"], "texCoord": mr.get("texCoord", 0), "channel": 0,
                                                 "tile_m": 4.8, "range": [0, 1]}
        out[m["name"]] = mr["index"]
    if len(out) != len(WET_MATS):
        raise RuntimeError(f"ART-Z03 EXPORT: wet floor materials missing, found {sorted(out)}")
    return out


def tag_anchors(js):
    """node extras for the alive-pass anchor empties (T-013): every exported object with a z03_extras custom property
    (JSON) gets it as its glTF node's extras, e.g. {"fx": "steam"} or {"seat": {...}}; export_extras stays off"""
    want = {o.name: json.loads(o["z03_extras"]) for o in bpy.data.objects if "z03_extras" in o and o.select_get()}
    out = {}
    for n in js.get("nodes", []):
        ex = want.get(n.get("name"))
        if ex is not None:
            n.setdefault("extras", {}).update(ex)
            k = "fx:" + ex["fx"] if "fx" in ex else "seat" if "seat" in ex else "other"
            out[k] = out.get(k, 0) + 1
    if sum(out.values()) != len(want):
        raise RuntimeError(f"ART-Z03 EXPORT: {len(want)} anchors selected, {sum(out.values())} tagged in the GLB")
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    owner, sets, notes, hidden = T021["build_sets"]()
    kit_open, oneoff_open = T021["openable_sets"]()
    roots = sets[SET]
    for r in roots:
        r.matrix_world = Matrix.Translation((0.0, T021["SHIFT_Y"], 0.0)) @ r.matrix_world
    vl = bpy.context.view_layer
    for o in vl.objects:
        if o.select_get():
            o.select_set(False)
    objs = []
    for r in roots:
        objs.append(r)
        objs.extend(r.children_recursive)
    for o in objs:
        o.select_set(True)
    vl.update()
    path = os.path.join(OUT, f"{SET}.glb")
    t0 = time.time()
    res = bpy.ops.export_scene.gltf(**export_kwargs(path))
    cat_of = {o.name: c for o, (s, c) in owner.items() if o.parent is None}
    n_open = T021["postprocess"](path, cat_of, kit_open, oneoff_open, os.path.basename(bpy.data.filepath))
    js, rest = T021["glb_read"](path)
    js["scenes"][0].setdefault("extras", {})["bc_art"] = "ART-Z03 textured art pass"
    wet = tag_wet(js)
    anchors = tag_anchors(js)
    T021["glb_write"](path, js, rest)
    rep = {"file": os.path.relpath(path, ROOT), "bytes": os.path.getsize(path), "roots": len(roots),
           "triangles": triangles(js),
           "objects": len(objs), "openable_nodes": n_open, "export_s": round(time.time() - t0, 1),
           "materials": len(js.get("materials", [])), "images": len(js.get("images", [])),
           "image_bytes": sum(js["bufferViews"][im["bufferView"]]["byteLength"] for im in js.get("images", []) if "bufferView" in im),
           "meshes": len(js.get("meshes", [])), "nodes": len(js.get("nodes", [])), "result": list(res),
           "extensions": js.get("extensionsUsed", []), "floor_wet_tex": wet, "anchors": anchors, "notes": notes[:20]}
    json.dump(rep, open(os.path.join(OUT, f"{SET}.report.json"), "w"), indent=1)
    print("ART-Z03 EXPORT", json.dumps(rep), flush=True)


main()
