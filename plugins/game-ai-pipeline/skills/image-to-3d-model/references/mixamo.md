# Mixamo: humanoid rig and animations

Humanoid branch of step 5, plus the animation download used by the Unity and three.js packaging. Mixamo's skeleton (`mixamorig:*`) maps to Unity Humanoid automatically.

## Before you start

- **Browser connected**: call `list_connected_browsers`. An empty list means the Claude extension is not connected; ask the user to open Chrome with it signed in, rather than falling back to a Blender-only rig. Mixamo's auto-rig deforms far better.
- **Nothing carries over between sessions**: an auto-rig left half-done in an earlier tab or session is gone. Start from Upload Character every time.
- **One active upload per account**: confirming a new rig replaces the account's current uploaded character (a "Change character … previous character will not be saved" dialog). Read the name in the viewport header first, and tell the user which character gets replaced (they can re-upload it later).
- **Upload size**: the `file_upload` tool takes at most 10 MB per call. Check `ls -l build/mixamo/<N>_LOD0_upload.fbx` (15k tris with 2048² embedded textures is about 8 MB). If it is over, re-export the upload FBX with 1024² textures; Mixamo only needs them for its preview.

## Rig

1. Open https://www.mixamo.com in a new tab. Click Upload Character, then `find` the dialog's file input and `file_upload` `build/mixamo/<N>_LOD0_upload.fbx`. Upload and processing take about 30 s. The textures come embedded.
2. **Orient**: the model must stand upright and face the camera. If it doesn't, fix it with the rotate arrows, then click Next.
3. **Skeleton LOD** (combobox, set with `form_input` before placing markers):
   - `No Fingers (25)` for mittens, paws or stylized hands
   - `2 Chain Fingers` or `Standard` only when the fingers are modelled as separate digits
4. **Markers**: `zoom` into the model area (e.g. a 430 px wide region), and work out each target in the zoomed image. Map it back to page coordinates with `page = region_origin + zoomed / (zoomed_width / region_width)`. Then `left_click_drag` each marker from its palette circle on the left onto the model. With **Use Symmetry** on, dropping one wrist, elbow or knee places its mirror too; place the chin and groin on the centre line.
   - chin: the jaw line below the mouth, where head meets body. On a trunk or snout, use the head-to-collar junction under it, on the centre line.
   - wrists: where hand or paw meets forearm, just inside the mitten
   - elbows: midway between the shoulder joint and the wrist (on a short-sleeved shirt, about the sleeve edge)
   - knees: midway between the belt or thigh top and the ankle, centred on each leg
   - groin: where the legs split (just below the belt on a chibi body)
   - Zoom again to check all 8 markers before clicking Next.
5. Click Next. The auto-rig takes 1–2 minutes (the button reads PLEASE WAIT…). On **Review** the model plays a test motion. Zoom in on it over 3 frames, about 1 s apart: the arms lower with no tearing at the armpits or neck, and the texture still shows. If anything tears, go Back and move the markers. Otherwise click Next, then confirm the "Change character" dialog (see above).
6. Download (no animation selected): FBX Binary, T-pose. Mixamo names the file after the upload (`<N>_LOD0_upload.fbx`); move it to `model/rigged-model.fbx` (see Browser downloads in SKILL.md).
7. Build the LODs from the rig:

   ```
   rig_lods.py --rigged model/rigged-model.fbx --out build --name <N> --material-blend build/<N>_optimized.blend
   pose_test.py --blend build/<N>_rigged.blend --out build/preview
   ```

   Mixamo re-poses the arms slightly (arm span 1.53 → 1.64 m on a 1.8 m character), so `rig_lods.py` decimates the *rigged* LOD0, which carries its weights with it. It keeps Mixamo's 0.01 armature scale as imported, because applying transforms to the parented armature breaks the bind.

**Leaf bones**: a No Fingers skeleton ends in `LeftHand` / `RightHand`, and those bones hold all the hand weights (about 900 vertices on a 7.5k-vertex mascot). Any FBX import of this rig or its clips must keep leaf bones (`ignore_leaf_bones=False`, the Blender default, which the scripts here use). A project pipeline that imports with `ignore_leaf_bones=True` (common for rigs that end in `_end` helpers) silently drops the hands. Print the bone list after import: expect 25 bones, `HeadTop_End` and `*Toe_End` included.

**Check**: the SKILL.md step 5 check, plus 25 bones (No Fingers) with `LeftHand` and `RightHand` present.

## Animations

For each clip in the brief:

1. Open the Animations tab. Triple-click the search box, type the name and press Enter. A genre filter popup opens: close it by clicking empty toolbar space, not Escape, because Escape also clears the search. Click the result card. The viewport header reads "<CLIP> ON <CHARACTER>".
2. **Pick the right variant.** Several cards share a name ("Idle", "Waving", "Talking"). The player bar under the viewport shows `frame / total`, so read it before choosing:
   - **Waving**: one card is a 16-frame (0.5 s) wave cycle, another a 142-frame (4.7 s) raise-wave-lower one-shot. Use the one-shot for an emote or greeting, and the cycle only for a looping gesture.
   - **Talking**: several are seated. Pick a standing one (the card thumbnail shows it).
   - **Idle**: a calm standing idle runs about 250 frames (8 s) at 30 fps.
3. **Side panel**: each clip has its own sliders in its own order (Waving: Emotion, Exaggeration, Overdrive, Arm-Space; Talking: Activity Level, Emotion, …), so `zoom` into the panel and locate each slider for every clip.
   - **Character Arm-Space**: drag from 50 to about 70 for round or wide bodies, so the hands clear the belly. Use the same value on every clip of the character.
   - **Emotion**: Talking defaults to 100, which turns the head away and flails. About 50 suits a friendly NPC.
   - **In Place**: tick it for locomotion clips (walk, run).
   - **Trim**: the "N total frames" label next to it is unreliable. Read the two trim textboxes with `find`; they should be 0 and 100.
4. Click Download, then set FBX Binary, **Without Skin** (`form_input` on the Skin combobox), 30 fps, keyframe reduction none. The settings persist after the first clip; `zoom` into the dialog to confirm them each time. If clicking the dialog's Download button by `ref` does nothing, click it by coordinate and watch for the "Downloading asset" toast.
5. Mixamo names each file after the clip (`Idle.fbx`, `Waving.fbx`). Move it to `anims/<N>@<Clip>.fbx`.

Starter sets:
- **Mascot**: Idle, Waving, Walking (In Place), Happy, Silly Dancing.
- **Quest / dialogue NPC**: Idle, Waving (one-shot greeting), Talking (emotion 50, played while a dialogue is open), Walking (In Place).

The preview viewport can stay grey in a background tab; if so, judge the clips later, in the engine. In Place clips still sway the hips by up to about 6 cm, which is fine.

**Check**: one `anims/<N>@<Clip>.fbx` per requested clip, each with In Place (locomotion) and Without Skin set as above, and the same Arm-Space on every clip.
