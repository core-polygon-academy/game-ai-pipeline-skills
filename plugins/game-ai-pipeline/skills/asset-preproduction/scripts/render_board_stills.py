"""Transparent 3/4-front stills of GLB / rigged .blend models for the asset board.
"$BLENDER" -b --python $SKILL_DIR/scripts/render_board_stills.py -- OUT_DIR name=path[:clip[:frame]][@scale] ...
@scale = orthographic frame size in metres (same value for a group = same pixels per metre)."""
import math, os, sys
import bpy
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
out = os.path.abspath(args[0]); os.makedirs(out, exist_ok=True)
for spec in args[1:]:
    name, rest = spec.split("=", 1)
    rest, scale = (rest.split("@") + ["0"])[:2]
    parts = rest.split(":"); path = parts[0]
    clip = parts[1] if len(parts) > 1 else None
    frame = int(parts[2]) if len(parts) > 2 else 30
    if path.endswith(".blend"):
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    sc = bpy.context.scene
    for o in sc.objects:
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)
    for o in sc.objects:
        ad = o.animation_data
        if ad:
            for t in ad.nla_tracks:
                t.mute = True
            ad.action = None
        if clip and o.type == 'ARMATURE' and ad:
            act = bpy.data.actions[clip]; ad.action = act
            if hasattr(ad, 'action_slot') and act.slots:
                ad.action_slot = act.slots[0]
    sc.frame_set(frame)
    meshes = [o for o in sc.objects if o.type == 'MESH' and o.visible_get()]
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        e = o.evaluated_get(dg); m = e.to_mesh(); pts += [o.matrix_world @ v.co for v in m.vertices]; e.to_mesh_clear()
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (lo + hi) / 2
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"  # Blender 4.2-4.5
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = 1000
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (1.0, 0.96, 0.9, 1); bg.inputs[1].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN")); sun.data.energy = 3.2
    sun.data.color = (1.0, 0.914, 0.78); sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"
    s = float(scale) or max(hi - lo) * 1.15
    cam.data.ortho_scale = s
    az, el = math.radians(-25), math.radians(8)
    d = Vector((math.sin(-az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * 20
    # group renders: aim at a fixed height so every model shares one baseline
    aim = Vector((ctr.x, ctr.y, s / 2 if float(scale) else ctr.z))
    cam.location = aim + d
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{out}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print(f"STILL {name} size_m={tuple(round(x, 3) for x in (hi - lo))} frame_m={s:.3f}")
