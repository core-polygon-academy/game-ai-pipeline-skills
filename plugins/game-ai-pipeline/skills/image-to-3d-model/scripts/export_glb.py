"""Export a .blend (optimized or rigged) to GLB/glTF for three.js, optionally merging Mixamo animation clips.

Blender -b --python export_glb.py -- --blend IN.blend --out OUT.glb   (OUT.gltf -> .gltf + .bin + textures)
        [--objects NAME_LOD0] [--anims "A/NAME@Idle.fbx,A/NAME@Walk.fbx"] [--tex 1024]
        [--image-format WEBP|JPEG|AUTO] [--draco]

--objects: comma list of mesh names to include (default: every mesh ending _LOD0, else all meshes).
--anims:   Mixamo "Without Skin" FBX files; clip name = text after '@' (or the file stem).
           Each becomes one NLA track, exported as one named glTF animation.
Re-imports the GLB at the end and prints meshes, triangles, bones, clips and file size.
"""
import argparse, os, sys
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--blend", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--objects")
ap.add_argument("--anims", default="")
ap.add_argument("--tex", type=int, default=1024)
ap.add_argument("--image-format", default="WEBP")
ap.add_argument("--draco", action="store_true")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

bpy.ops.wm.open_mainfile(filepath=a.blend)
sc = bpy.context.scene
meshes = [o for o in sc.objects if o.type == 'MESH']
if a.objects:
    keep = [sc.objects[n] for n in a.objects.split(",")]
else:
    keep = [o for o in meshes if o.name.endswith("_LOD0")] or meshes
arm = next((o for o in sc.objects if o.type == 'ARMATURE'), None)

anims = [p for p in a.anims.split(",") if p]
if anims and arm is None:
    sys.exit("ERROR: --anims needs a rigged .blend")
for path in anims:
    stem = os.path.splitext(os.path.basename(path))[0]
    clip = stem.split("@", 1)[1] if "@" in stem else stem
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new if o.type == 'ARMATURE')
    act = src.animation_data.action; act.name = clip; act.use_fake_user = True
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    ad = arm.animation_data or arm.animation_data_create()
    track = ad.nla_tracks.new(); track.name = clip
    track.strips.new(clip, int(act.frame_range[0]), act)
    print(f"CLIP {clip} frames={tuple(int(f) for f in act.frame_range)}")
if arm and arm.animation_data:
    arm.animation_data.action = None

for img in bpy.data.images:
    if img.size[0] > a.tex:
        img.scale(a.tex, a.tex)

for o in sc.objects:
    o.select_set(o in keep or o is arm)
bpy.ops.export_scene.gltf(filepath=a.out, use_selection=True,
                          export_format='GLTF_SEPARATE' if a.out.lower().endswith(".gltf") else 'GLB',
                          export_image_format=a.image_format, export_draco_mesh_compression_enable=a.draco,
                          export_skins=arm is not None, export_animations=bool(anims),
                          export_animation_mode='NLA_TRACKS', export_yup=True)

# verify: re-import, measure meshes in rest pose (world space), skip the importer's bone-display shapes
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a.out)
shapes = {pb.custom_shape for o in bpy.data.objects if o.type == 'ARMATURE' for pb in o.pose.bones}
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        o.data.pose_position = 'REST'
        print(f"GLB armature bones={len(o.data.bones)}")
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    if o.type == 'MESH' and o not in shapes:
        e = o.evaluated_get(dg); m = e.to_mesh()
        zs = [(o.matrix_world @ v.co).z for v in m.vertices]; e.to_mesh_clear()
        print(f"GLB mesh {o.name} tris={sum(len(p.vertices) - 2 for p in o.data.polygons)} "
              f"height={max(zs) - min(zs):.3f} minZ={min(zs):.3f}")
d = os.path.dirname(os.path.abspath(a.out))
size = os.path.getsize(a.out) if a.out.lower().endswith(".glb") else sum(
    os.path.getsize(os.path.join(d, f)) for f in os.listdir(d))  # .gltf: whole folder (json + bin + textures)
print(f"GLB clips={[act.name for act in bpy.data.actions]} images={len(bpy.data.images)} size_mb={size / 1e6:.2f}")
