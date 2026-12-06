---
name: image-to-3d-model
description: >-
  Create a game-ready 3D model from a text brief or reference image (Hunyuan 3D mesh, Blender
  LODs, Mixamo or Blender rig), packaged as a Unity URP .unitypackage for VR, mobile and WebGL,
  or GLB/glTF for three.js. Use when the user wants a 3D character, mascot, creature or prop
  from an image or description, or wants a generated model optimized, rigged, animated or
  packaged for Unity or three.js.
---

# Image to 3D model

A **pipeline** of stages. Each stage ends on a **check**: a measured fact (triangle count, height in metres, facing axis, avatar validity, clip names), read from script output or the engine, never judged from a glance. Write each check's numbers down as you go; the final report quotes them.

## Setup

- **Name**: one PascalCase asset name `N` (e.g. `Oboon`), used in every file and folder name.
- **Workspace**: `3d/<N>/` with `ref/` (brief, references), `images/` (T-pose), `model/` (Hunyuan and Mixamo downloads), `build/` (script output), `anims/` (`<N>@<Clip>.fbx`), `out/` (deliverables). Where it lives:
  - The project has a `preproduction/` folder (the `asset-preproduction` convention): use `preproduction/characters/<character-id>/3d/`, next to that character's concept art and `ASSET-MANIFEST.md`, and link it from the manifest.
  - Otherwise: `3d/<N>/` in the user's working directory.
  - Keep one copy of each file: point the brief at an existing reference image instead of copying it twice. Create a folder only when something goes into it; delete any still empty at the end.
  - Keep a `PROGRESS.md` there (stage, settings used, checks, what is pending) so a later session can resume.
- **Blender**: the newest install at 4.2 or later, set as `BLENDER`: macOS `/Applications/Blender*.app/Contents/MacOS/Blender`, Windows `C:/Program Files/Blender Foundation/Blender */blender.exe`, Linux `blender` on PATH or the extracted folder's `blender`. Check it with `"$BLENDER" -b --version`. If only an older one exists, ask before installing the current LTS from download.blender.org. Every script here runs headless: `"$BLENDER" -b --python ${CLAUDE_SKILL_DIR}/scripts/<script>.py -- <args>`; each script's docstring lists its arguments and outputs.
- **Browser**: Claude-in-Chrome tools, in a new tab per site; the user is already logged in to Hunyuan and Mixamo. If `list_connected_browsers` is empty, ask the user to connect the extension before the browser stages.
- **Live Blender**: the scripts run headless. If you also inspect files in the user's open Blender (MCP), check `get_scene_info` first and work only in an empty or unsaved default scene. Say so in the report.

## Browser downloads

Downloading needs the user's go-ahead: before the first one, list every file you will download (site, file, approximate size), and wait for a yes.

Before each download, `touch 3d/<N>/.dl_marker`. Chrome either saves straight to `~/Downloads` under the site's filename (Mixamo: the upload name for the rig, the clip name for animations), or asks where to save. The native Save dialog is out of the agent's reach: if it appears, tell the user the exact folder and filename. After the download, find the file with `find 3d/<N> ~/Downloads -newer 3d/<N>/.dl_marker -name '*.<ext>'`, then move and rename it into the workspace yourself, and delete the marker at the end. A `*.crdownload` file, or on macOS a hidden `~/Downloads/.com.google.Chrome.*` one, means the download or a dialog is still waiting. A `name (1).fbx` that differs from `name.fbx` only at byte 28 (the FBX timestamp, `cmp` reports it) is a duplicate download.

## 1. Brief

Collect into `ref/brief.md`:

- **Subject**: description, plus every reference file. Convert a PDF to PNG pages with `pdftoppm -r 100 -png`, and list the identity features to preserve (colours, markings, face, proportions).
- **Targets**: Unity (VR / mobile / WebGL) and/or three.js.
- **Rig**: humanoid, other (quadruped, creature, mechanical) or none.
- **Animations**: which clips, if any.
- **Real height**: 1.8 m for a person-sized character; ask for props and creatures.
- **Unity project**: path, if Unity is a target.

Infer what the request already settles (a bipedal mascot is a humanoid rig) and ask only for the rest. Size the **budget** from the targets:

| Target | LOD triangles | Textures |
|---|---|---|
| Quest, mobile, WebGL (default) | 15k / 7.5k / 3k for characters; about a third of that for props | 2048 source, 1024 per-platform override |
| PC VR, desktop only | up to 50k LOD0 | 2048 |
| three.js | LOD0 only, 10–15k | 1024 WebP |

**Check**: every field above is filled in `ref/brief.md`, plus the budget row.

## 2. T-pose image

Generate `images/<N>_tpose.png` with the `codex-image-gen` skill, passing the references with `--ref`. Write the prompt for image-to-3D input:

- full body, strict T-pose: arms straight out horizontally at shoulder height, legs straight and slightly apart
- front orthographic view, symmetrical
- plain light-grey background, soft even lighting with no hard shadows
- whole body in frame with margin, nothing held
- every identity feature from the brief, named explicitly

For a prop, use: single object, centred, front three-quarter view, plain background.

**Check**: Read the image. Every listed identity feature is present, the pose is a strict T, and nothing is cropped.

## 3. Hunyuan 3D

At https://3d.hunyuan.tencent.com/ (Chinese UI):

1. 立即开始 (Start) → 图生3D (image to 3D) → 单张图片 (single image).
2. `find` the file input and `file_upload` the T-pose PNG.
3. Keep the newest model under 选择模型. Under 模型面数 (face count), pick the smallest option (50k).
4. Click 立即生成 (Generate). Each generation spends 1 credit (counter at top right), so confirm with the user before any regeneration. It takes about 3–4 minutes: wait with a background `sleep`, then screenshot.
5. If the viewer still shows an older model, open 资产 (Assets) and click the newest card (first in the list).
6. 下载 (Download) → GLB, into `model/` (see Browser downloads).

**Check**: the stats panel at top left reads 模型面数 50,000, the GLB file exists, and the front view matches the T-pose image.

## 4. Blender cleanup

Run `optimize.py --src model/<hash>.glb --out build --name <N> --height <m> --lods <budget>`. It:

- applies the importer's quaternion rotation and joins the meshes
- scales to height with feet at Z=0
- welds glTF seam splits and decimates into `<N>_LOD0..n`
- writes 2K textures, including a Unity metallic/smoothness mask converted from glTF's metal/rough layout
- exports `build/<N>.fbx`, a Mixamo upload FBX, front/side previews, and `build/<N>_optimized.blend`

The original normal map is resized and reused, not re-baked: decimation keeps the UVs, and high-to-low bakes of these meshes come out speckled.

**Check**:
- The `SCALE size` height equals the brief.
- Every `LOD` line hits its triangle target.
- Read every preview PNG: no holes, smeared texture or missing faces.

## 5. Rig

Decide from the brief:

- **Humanoid** (upright, two arms, two legs): follow [references/mixamo.md](references/mixamo.md).
- **Other rig**: follow [references/blender-rig.md](references/blender-rig.md).
- **None** (props, static models): go to step 6.

**Check**:
- `rig_lods.py` reports 0 unweighted vertices on every LOD.
- `pose_test.py` rest bounds read Z 0 to the target height on every LOD. Anything else means a broken bind.
- Read the posed renders: limbs bend with no tearing, and LOD2 deforms like LOD0.

## 6. Package

Run every target in the brief:

- **Unity**: [references/unity-urp.md](references/unity-urp.md), which produces `out/<N>.unitypackage`.
- **three.js**: [references/threejs.md](references/threejs.md), which produces `out/<N>.glb` or `.gltf`.

**Check**: as defined at the end of each reference file.

## Report

List each deliverable path and size, then the numbers from every check, then credits spent. Last, list everything left unverified: anything only measured and never watched (for example, Unity animations not seen in Play mode), and any file written into the user's project.
