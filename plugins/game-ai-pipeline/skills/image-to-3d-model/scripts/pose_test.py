"""Pose a rigged .blend (arms down, one knee up, spine twist) and render each LOD, to check skinning.

Blender -b --python pose_test.py -- --blend DIR/NAME_rigged.blend --out DIR/preview

Prints rest and posed bounds per LOD; rest bounds must sit at Z 0..height (anything else is a broken bind).
Bone names follow Mixamo (mixamorig:*); for other rigs pass --bones "UpperArm.L:0,0,-60;UpperArm.R:0,0,60".
"""
import argparse, math, os, sys
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--blend", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--bones", default="mixamorig:LeftArm:0,0,-60;mixamorig:RightArm:0,0,60;"
                                   "mixamorig:LeftUpLeg:-40,0,0;mixamorig:LeftLeg:60,0,0;mixamorig:Spine1:0,20,0")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
os.makedirs(a.out, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=a.blend)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == 'ARMATURE')
meshes = sorted((o for o in sc.objects if o.type == 'MESH'), key=lambda o: o.name)


def bounds(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg); m = e.to_mesh()
    pts = [o.matrix_world @ v.co for v in m.vertices]; e.to_mesh_clear()
    return [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)]


for o in meshes:
    print("REST", o.name, bounds(o))
for spec in a.bones.split(";"):
    name, rot = spec.rsplit(":", 1)
    pb = arm.pose.bones.get(name)
    if pb is None:
        print("MISSING bone", name); continue
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = [math.radians(float(x)) for x in rot.split(",")]
bpy.context.view_layer.update()

lo, hi = bounds(meshes[0])
centre = Vector([(x + y) / 2 for x, y in zip(lo, hi)])
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        sc.render.engine = eng; break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 600, 750
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.37, 0.4, 1); sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sun.data.energy = 3
sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.type = 'ORTHO'
cam.data.ortho_scale = max(hi[0] - lo[0], hi[2] - lo[2]) * 1.2
sc.collection.objects.link(cam); sc.camera = cam
cam.location = centre + Vector((4.5, -9, 0))
cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
for o in meshes:
    print("POSED", o.name, bounds(o))
    for x in meshes:
        x.hide_render = x is not o
    sc.render.filepath = f"{a.out}/posed_{o.name}.png"; bpy.ops.render.render(write_still=True)
print("DONE")
