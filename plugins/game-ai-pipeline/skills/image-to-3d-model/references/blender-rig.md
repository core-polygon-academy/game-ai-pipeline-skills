# Blender rig: non-humanoid

The branch of step 5 for quadrupeds, creatures, mechanical or other rigs that Mixamo can't handle. Unity imports these as **Generic** rigs.

This branch has not yet been run end to end. When a run settles a step, record the working values here and delete the guesswork it replaces.

1. Open `build/<N>_optimized.blend` and work on `<N>_LOD0`, which `optimize.py` has already welded.
2. **Armature**:
   - Prefer a Rigify metarig that matches the anatomy (enable the `rigify` add-on, then add a quadruped, bird or similar metarig).
   - Snap its joints to the mesh. Use the vertex bounds of each limb region and the `build/preview` renders to place them.
   - Generate the rig. Export only deform bones (`use_armature_deform_only=True`); Rigify's control bones stay in Blender.
   - For a simple mechanical rig, build the armature by hand: one bone per moving part, each part's vertices weighted 1.0 to its bone.
3. **Weights**: parent LOD0 to the armature with automatic weights (`parent_set(type='ARMATURE_AUTO')`). If Blender reports "Bone Heat Weighting: failed", weight a voxel-remeshed copy instead, then copy the weights onto LOD0 with a Data Transfer modifier (vertex groups, nearest face interpolated).
4. Export the armature plus LOD0 as `model/rigged-model.fbx`. Then run `rig_lods.py` and `pose_test.py` exactly as in mixamo.md step 7, passing this rig's bone names to `pose_test.py --bones "Bone:x,y,z;..."`. `rig_lods.py` handles any single-armature, single-mesh FBX.
5. Animations made in Blender: store each one as an action. Export them in the same FBX with `bake_anim=True`, or one action per `<N>@<Clip>.fbx`.

**Check**: the SKILL.md step 5 check, using the custom bone list.
