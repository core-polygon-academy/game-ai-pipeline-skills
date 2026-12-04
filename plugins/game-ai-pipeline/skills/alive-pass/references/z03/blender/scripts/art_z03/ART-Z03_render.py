"""ART-Z03 preview renders (never saves the blend).

    "$B" -b blender/central-city_ART-Z03.blend --python blender/scripts/art_z03/ART-Z03_render.py -- [views] [--size 960]
views: spawn, gate, board, esc, steps, drone, street1, street2 (default: all) -> blender/art/z03/renders/<view>.png
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "blender", "art", "z03", "renders")


def w(px, py, z):
    """plan -> Blender world"""
    return Vector((px, 800.0 - py, z))


# eye (plan x, y, z), target (plan x, y, z), lens
VIEWS = {
    "spawn": ((437.6, 322.6, 1.7), (446.0, 307.5, 1.6), 20),
    "gate": ((440.5, 318.0, 1.7), (452.0, 300.0, 3.5), 18),
    "board": ((452.0, 296.0, 1.7), (469.9, 282.9, 9.0), 18),
    "esc": ((462.0, 238.0, 1.7), (486.0, 218.0, 5.0), 20),
    "steps": ((481.2, 287.7, 1.7), (512.7, 323.6, -3.0), 20),
    "drone": ((438.0, 343.0, 60.0), (467.3, 278.4, 0.0), 24),
    "gallery": ((440.0, 236.0, 9.7), (466.0, 270.0, 6.0), 20),
}


def setup(size):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = size
    sc.render.resolution_y = int(size * 9 / 16)
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    sc.view_settings.exposure = 0.3
    sc.render.use_compositing = False
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 24), ("use_gtao", True), ("use_raytracing", False), ("use_shadows", True)):
        if hasattr(ee, attr):
            setattr(ee, attr, val)
    wd = bpy.data.worlds.new("ART_Z03_world")
    wd.use_nodes = True
    bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.55, 0.62, 0.72, 1)
    bg.inputs["Strength"].default_value = 1.2
    sc.world = wd
    sun = bpy.data.lights.new("ART_sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(3)
    so = bpy.data.objects.new("ART_sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(-40))
    sc.collection.objects.link(so)
    # interior fill: large area lights under the roof of the hall (stand-in for the hall lighting the demo lacks)
    for i, (px, py) in enumerate([(445, 305), (462, 286), (470, 255), (490, 230), (495, 300), (430, 280)]):
        L = bpy.data.lights.new(f"ART_fill{i}", "AREA")
        L.energy = 60000
        L.size = 30
        L.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new(f"ART_fill{i}", L)
        lo.location = w(px, py, 15.5)
        sc.collection.objects.link(lo)
    for o in sc.objects:
        if o.type == "CAMERA":
            o.data.clip_end = 20000


def camera(name, eye, tgt, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.1
    cd.clip_end = 20000
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = w(*eye)
    d = w(*tgt) - co.location
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return co


def hide_roof(flag):
    for c in ("Z03_roof",):
        cc = bpy.data.collections.get(c)
        if cc:
            cc.hide_render = flag
    for n in ("DRUM_roofdeck",):
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = flag


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = 960
    if "--size" in a:
        size = int(a[a.index("--size") + 1])
        a = [x for x in a if x not in ("--size", str(size))]
    views = a or list(VIEWS)
    os.makedirs(OUT, exist_ok=True)
    setup(size)
    sc = bpy.context.scene
    for v in views:
        eye, tgt, lens = VIEWS[v]
        cam = camera(f"ART_cam_{v}", eye, tgt, lens)
        sc.camera = cam
        hide_roof(v == "drone")
        sc.render.filepath = os.path.join(OUT, f"{v}.png")
        bpy.ops.render.render(write_still=True)
        print("ART-Z03 rendered", sc.render.filepath, flush=True)


main()
