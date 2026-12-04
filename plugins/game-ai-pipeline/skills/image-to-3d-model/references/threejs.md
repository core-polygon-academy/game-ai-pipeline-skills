# three.js: GLB / glTF

Packaging branch of step 6 for the web.

```
export_glb.py --blend build/<N>_rigged.blend --out out/<N>.glb --anims "anims/<N>@Idle.fbx,anims/<N>@Walk.fbx" --draco
export_glb.py --blend build/<N>_optimized.blend --out out/<N>.glb        # static model, no rig
```

- **Format**: `.glb` gives one binary file; `.gltf` writes JSON, a .bin and separate textures. Use `.gltf` only when the user asks for it.
- **Textures**: default `--tex 1024 --image-format WEBP`. GLTFLoader reads WebP natively. Use `JPEG` when an older pipeline rejects WebP.
- **`--draco`** compresses geometry, and the loader then needs `DRACOLoader`. Without the flag, the GLB loads with GLTFLoader alone.
- **LODs**: three.js has no automatic LOD from file names, so the default exports LOD0 only. For a static model, export each LOD as its own file (`--objects <N>_LOD1`) and switch them with `THREE.LOD`.
- **Clips**: each Mixamo FBX becomes one named animation. The name is the text after `@`.

```js
const loader = new GLTFLoader();
loader.setDRACOLoader(new DRACOLoader().setDecoderPath('/draco/')); // only with --draco
const gltf = await loader.loadAsync('/models/<N>.glb');
const mixer = new THREE.AnimationMixer(gltf.scene);
mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, 'Idle')).play();
// each frame: mixer.update(delta)
```

## Integrating into an existing three.js project

When the target project already has a 3D asset pipeline (an asset registry or manifest, its own export or optimize scripts, a clip-per-file library), follow that pipeline from the rigged FBX onward, not `export_glb.py`. Read its asset docs first.

- **One rig per Mixamo upload.** Mixamo fits the skeleton to each uploaded mesh, so the clips match this character only. Register a new rig or skeleton family for it, rather than reusing another character's rig.
- **Bone names in three.js.** GLTFLoader drops the `:` (`PropertyBinding.sanitizeNodeName`), so `mixamorig:Head` becomes `mixamorigHead`. Use the sanitized names for attach points and `getObjectByName`.
- **Keep leaf bones** when the project's importer runs on these FBXs (see mixamo.md, "Leaf bones").
- **Materials.** If the project rebuilds materials from engine files (e.g. Unity `.mat`), take this character's material from `build/<N>_optimized.blend` instead; the Mixamo FBX's own material is messy (base colour wired in twice).
- **Check binding** after export: every animation channel of every clip GLB targets a node name that exists in the character GLB.
- **Verify in the game**, not only in a viewer. If the scene is behind a login that writes to a shared or remote database, don't create a test account just to look. Use a dev route or a local-only bypass, and say what you could not see.

**Check**: the script's re-import lines show:
- `height` equal to the brief and `minZ` 0
- triangles equal to LOD0
- `bones` 25 on a Mixamo rig
- `clips` listing every requested clip
- `images` 3
- `size_mb` under 5 for the web
