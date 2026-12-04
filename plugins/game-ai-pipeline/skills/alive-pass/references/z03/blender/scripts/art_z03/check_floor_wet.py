"""ART-Z03: check that the floor materials of zone_03.glb carry the wetness map (contract in blender/art/z03/README.md).

    python3 blender/scripts/art_z03/check_floor_wet.py [path/to/zone_03.glb]

For each material with extras.wet_tex: prints the extras, decodes the referenced texture's image from the GLB and
compares its R channel with the source wetness (tex/floor_wet.png: R = floor_rubber, G = floor_vest) and with the
ORM's own G (roughness) to show the channels stay separate. Exit code 1 if a floor material lacks the map.
"""
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GLB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "blender", "export", "art", "zone_03.glb")
WET = os.path.join(ROOT, "blender", "art", "z03", "tex", "floor_wet.png")
WANT = {"Z03A_floor_rubber": 0, "Z03A_floor_vest": 1}       # material -> channel of floor_wet.png


def read_glb(p):
    b = open(p, "rb").read()
    jl = struct.unpack_from("<I", b, 12)[0]
    js = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl = struct.unpack_from("<I", b, off)[0]
    return js, b[off + 8:off + 8 + bl]


def image_of(js, binv, tex_index):
    t = js["textures"][tex_index]
    src = t.get("source", t.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
    im = js["images"][src]
    bv = js["bufferViews"][im["bufferView"]]
    data = binv[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    return im, np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), dtype=np.float32) / 255.0


def main():
    js, binv = read_glb(GLB)
    ref = np.asarray(Image.open(WET).convert("RGB"), dtype=np.float32) / 255.0
    print(f"glb {os.path.relpath(GLB, ROOT)}  materials {len(js['materials'])}  textures {len(js['textures'])}")
    found = {}
    for i, m in enumerate(js["materials"]):
        wt = m.get("extras", {}).get("wet_tex")
        if not wt:
            continue
        mr = m["pbrMetallicRoughness"].get("metallicRoughnessTexture", {})
        im, a = image_of(js, binv, wt["index"])
        w = a[..., wt.get("channel", 0)]
        line = (f"material[{i}] {m['name']}: extras.wet_tex={json.dumps(wt)}  metallicRoughnessTexture.index="
                f"{mr.get('index')} (same={mr.get('index') == wt['index']})  image '{im.get('name')}' "
                f"{im.get('mimeType')} {a.shape[1]}x{a.shape[0]}  wet mean {w.mean():.3f}  wet>0.8 {np.mean(w > 0.8):.3f}"
                f"  rough mean {a[..., 1].mean():.3f}")
        ch = WANT.get(m["name"])
        if ch is not None:
            r = ref[..., ch]
            if r.shape != w.shape:
                r = np.asarray(Image.fromarray((r * 255).astype(np.uint8)).resize(w.shape[::-1], Image.BILINEAR),
                               dtype=np.float32) / 255.0
            line += (f"  |GLB R - floor_wet.png[{'RG'[ch]}]| mean {np.abs(w - r).mean():.4f}"
                     f"  corr(wet, rough) {np.corrcoef(w.ravel(), a[..., 1].ravel())[0, 1]:+.2f}")
        print(line)
        found[m["name"]] = True
    missing = [k for k in WANT if k not in found]
    print("missing:", missing or "none")
    sys.exit(1 if missing else 0)


main()
