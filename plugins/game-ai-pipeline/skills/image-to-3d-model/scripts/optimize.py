"""Hunyuan GLB -> cleaned, scaled LOD set + Unity textures + FBX + Mixamo upload FBX + previews.

Blender -b --python optimize.py -- --src model.glb --out DIR --name NAME
        [--height 1.8] [--lods 15000,7500,3000] [--tex 2048]

--height 0 keeps the source size. Writes into DIR:
  NAME_optimized.blend            packed working file (meshes NAME_LOD0..n, material NAME_Mat)
  NAME.fbx                        unrigged LOD set for Unity
  mixamo/NAME_LOD0_upload.fbx     LOD0 with embedded textures, for Mixamo
  Textures/NAME_BaseColor.png, NAME_Normal.png, NAME_MetallicSmoothness.png (Unity mask: R metal, A smooth)
  blender_tex/NAME_MR_blender.png glTF-layout metal/rough map used by the .blend material
  preview/NAME_LODi_front.png / _side.png
"""
import argparse, math, os, sys
import bpy, bmesh
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--height", type=float, default=1.8)
ap.add_argument("--lods", default="15000,7500,3000")
ap.add_argument("--tex", type=int, default=2048)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
N, OUT = a.name, os.path.abspath(a.out)
for d in ("Textures", "blender_tex", "preview", "mixamo"):
    os.makedirs(f"{OUT}/{d}", exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a.src)
sc = bpy.context.scene


def select_only(objs, active):
    for o in sc.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = active


# --- flatten: unparent, drop empties, join meshes, apply transforms (glTF stores rotation as a quaternion)
meshes = [o for o in sc.objects if o.type == 'MESH']
select_only(meshes, meshes[0])
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
for o in [o for o in sc.objects if o.type != 'MESH']:
    bpy.data.objects.remove(o, do_unlink=True)
if len(meshes) > 1:
    select_only(meshes, meshes[0]); bpy.ops.object.join()
high = meshes[0]; high.name = f"{N}_high"
select_only([high], high)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# --- scale to height, centre X/Y, feet on Z=0
me = high.data
co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
lo, hi = co.min(0), co.max(0)
s = a.height / (hi[2] - lo[2]) if a.height > 0 else 1.0
co[:, 0] -= (lo[0] + hi[0]) / 2; co[:, 1] -= (lo[1] + hi[1]) / 2; co[:, 2] -= lo[2]; co *= s
me.vertices.foreach_set("co", co.ravel()); me.update()
print(f"SCALE factor={s:.4f} size={tuple(np.round((hi - lo) * s, 3))}")

# --- material images (walk upstream from Principled BSDF sockets)
src_mat = high.active_material
bsdf = next(n for n in src_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def upstream_image(sock):
    stack, seen = [l.from_node for l in sock.links], set()
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n.type == 'TEX_IMAGE' and n.image:
            return n
        for i in n.inputs:
            stack += [l.from_node for l in i.links]
    return None


base_n = upstream_image(bsdf.inputs["Base Color"])
nrm_n = upstream_image(bsdf.inputs["Normal"])
mr_n = upstream_image(bsdf.inputs["Roughness"]) or upstream_image(bsdf.inputs["Metallic"])
print("TEX base", bool(base_n), "normal", bool(nrm_n), "metal/rough", bool(mr_n))


def pixels(img, size):
    c = img.copy(); c.scale(size, size)
    arr = np.empty(size * size * 4, dtype=np.float32); c.pixels.foreach_get(arr)
    bpy.data.images.remove(c)
    return arr.reshape(size, size, 4)


def save_png(arr, path, name, colorspace):
    im = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=True)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(arr.astype(np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    return im


T = a.tex
base_img = save_png(pixels(base_n.image, T), f"{OUT}/Textures/{N}_BaseColor.png", f"{N}_BaseColor", 'sRGB') if base_n else None
# The original normal map is reused, resized: decimation keeps the UV layout, and a high->low
# bake of these meshes produced speckled artifacts.
nrm_img = save_png(pixels(nrm_n.image, T), f"{OUT}/Textures/{N}_Normal.png", f"{N}_Normal", 'Non-Color') if nrm_n else None
if mr_n:
    mr = pixels(mr_n.image, T)
    print(f"METAL mean={mr[..., 2].mean():.3f} ROUGH mean={mr[..., 1].mean():.3f}")
else:
    mr = np.zeros((T, T, 4), np.float32); mr[..., 1] = bsdf.inputs["Roughness"].default_value; mr[..., 3] = 1
mask = np.zeros_like(mr); mask[..., 0] = mr[..., 2]; mask[..., 3] = 1.0 - mr[..., 1]
save_png(mask, f"{OUT}/Textures/{N}_MetallicSmoothness.png", f"{N}_MetallicSmoothness", 'Non-Color')
mr_bl = save_png(mr, f"{OUT}/blender_tex/{N}_MR_blender.png", f"{N}_MR_blender", 'Non-Color')

mat = src_mat.copy(); mat.name = f"{N}_Mat"
for src_node, img in ((base_n, base_img), (nrm_n, nrm_img), (mr_n, mr_bl)):
    if src_node and img:
        mat.node_tree.nodes[src_node.name].image = img


# --- LODs: weld glTF seam splits, mark UV seams so collapse keeps UVs, decimate
def make_lod(src, name, target_tris):
    o = src.copy(); o.data = src.data.copy(); o.name = o.data.name = name
    sc.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data); bm.free()
    select_only([o], o)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.seams_from_islands(); bpy.ops.object.mode_set(mode='OBJECT')
    cur = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if target_tris < cur:
        m = o.modifiers.new("dec", 'DECIMATE'); m.ratio = target_tris / cur; m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    o.data.materials.clear(); o.data.materials.append(mat)
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print(f"LOD {name} tris={tris} verts={len(o.data.vertices)}")
    return o


targets = [int(x) for x in a.lods.split(",")]
lods = [make_lod(high, f"{N}_LOD0", targets[0])]
for i, t in enumerate(targets[1:], 1):
    lods.append(make_lod(lods[0], f"{N}_LOD{i}", t))
bpy.data.objects.remove(high, do_unlink=True)
bpy.ops.outliner.orphans_purge(do_recursive=True)

# --- exports
select_only(lods, lods[0])
bpy.ops.export_scene.fbx(filepath=f"{OUT}/{N}.fbx", use_selection=True, object_types={'MESH'},
                         apply_scale_options='FBX_SCALE_ALL', axis_forward='Z', axis_up='Y',
                         mesh_smooth_type='FACE', use_tspace=True, path_mode='STRIP', add_leaf_bones=False)
select_only([lods[0]], lods[0])
bpy.ops.export_scene.fbx(filepath=f"{OUT}/mixamo/{N}_LOD0_upload.fbx", use_selection=True, object_types={'MESH'},
                         path_mode='COPY', embed_textures=True, mesh_smooth_type='FACE', add_leaf_bones=False)

# --- previews (orthographic front/side, auto-framed)
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        sc.render.engine = eng; break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 640, 800
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.37, 0.4, 1); sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sun.data.energy = 3
sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.type = 'ORTHO'
sc.collection.objects.link(cam); sc.camera = cam
dims = lods[0].dimensions
cam.data.ortho_scale = max(dims.x, dims.z) * 1.1
for lod in lods:
    for o in lods:
        o.hide_render = o is not lod
    for view, loc, rot in (("front", (0, -10, dims.z / 2), (90, 0, 0)), ("side", (10, 0, dims.z / 2), (90, 0, 90))):
        cam.location = loc; cam.rotation_euler = [math.radians(r) for r in rot]
        sc.render.filepath = f"{OUT}/preview/{lod.name}_{view}.png"; bpy.ops.render.render(write_still=True)
for o in lods:
    o.hide_render = False
bpy.data.objects.remove(sun, do_unlink=True); bpy.data.objects.remove(cam, do_unlink=True)

bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{N}_optimized.blend")
print(f"DONE dims={tuple(round(d, 3) for d in lods[0].dimensions)} out={OUT}")
