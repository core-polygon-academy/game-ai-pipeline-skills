"""Mixamo rigged FBX -> rigged LOD set (weights carried by decimating the rigged LOD0) + Unity FBX.

Blender -b --python rig_lods.py -- --rigged rigged.fbx --out DIR --name NAME
        [--ratios 0.5,0.2] [--material-blend DIR/NAME_optimized.blend]

Writes DIR/NAME_Rigged.fbx (armature NAME, meshes NAME_LOD0..n) and DIR/NAME_rigged.blend.
--material-blend appends NAME_Mat from the optimize.py output, so the .blend (and any GLB made
from it) carries the full material; Unity ignores FBX materials either way.

Mixamo's transforms are kept as imported (armature scale 0.01, mesh scale 100): applying
transforms on the parented armature + mesh breaks the bind and moves the deformed mesh.
"""
import argparse, os, sys
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--rigged", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--ratios", default="0.5,0.2")
ap.add_argument("--material-blend")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
N, OUT = a.name, os.path.abspath(a.out)
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=a.rigged)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == 'ARMATURE'); arm.name = N
lod0 = next(o for o in sc.objects if o.type == 'MESH'); lod0.name = lod0.data.name = f"{N}_LOD0"
print("BONES", len(arm.data.bones), "unweighted", sum(1 for v in lod0.data.vertices if not v.groups))


def select_only(o):
    for x in sc.objects:
        x.select_set(x is o)
    bpy.context.view_layer.objects.active = o


def clean_weights(o):
    select_only(o)
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_clean(group_select_mode='ALL', limit=0.01)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def rest_bounds(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg); m = e.to_mesh()
    pts = [o.matrix_world @ v.co for v in m.vertices]; e.to_mesh_clear()
    return [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)]


clean_weights(lod0)
lods = [lod0]
for i, r in enumerate([float(x) for x in a.ratios.split(",")], 1):
    o = lod0.copy(); o.data = lod0.data.copy(); o.name = o.data.name = f"{N}_LOD{i}"
    sc.collection.objects.link(o)
    select_only(o)
    m = o.modifiers.new("dec", 'DECIMATE'); m.ratio = r; m.use_collapse_triangulate = True
    bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
    bpy.ops.object.modifier_apply(modifier="dec")
    clean_weights(o)
    lods.append(o)

if a.material_blend:
    with bpy.data.libraries.load(a.material_blend, link=False) as (src, dst):
        dst.materials = [m for m in src.materials if m == f"{N}_Mat"]
    if dst.materials:
        for o in lods:
            o.data.materials.clear(); o.data.materials.append(dst.materials[0])
        print("MATERIAL appended", dst.materials[0].name)

for o in lods:
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print(f"LOD {o.name} tris={tris} verts={len(o.data.vertices)} restBounds={rest_bounds(o)} "
          f"unweighted={sum(1 for v in o.data.vertices if not v.groups)}")

for x in sc.objects:
    x.select_set(x.type in ('ARMATURE', 'MESH'))
# axis_forward='Z' + Unity bakeAxisConversion=false is the combination that lands the model facing +Z.
bpy.ops.export_scene.fbx(filepath=f"{OUT}/{N}_Rigged.fbx", use_selection=True, object_types={'ARMATURE', 'MESH'},
                         apply_scale_options='FBX_SCALE_ALL', axis_forward='Z', axis_up='Y', add_leaf_bones=False,
                         bake_anim=False, use_armature_deform_only=True, mesh_smooth_type='FACE', use_tspace=True,
                         path_mode='STRIP')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{N}_rigged.blend")
print("DONE", OUT)
