# Unity URP 2022.3: VR, mobile, WebGL

Packaging branch of step 6. Everything runs through the Unity MCP (`unity_execute_code` takes a C# method body). Send the instance's `port` on every call.

## Before writing

- Run `unity_list_instances`, then `unity_project_info`. The project must report URP and Unity 2022.3.x. If several instances are open, ask the user which one.
- Every asset lives in a single `Assets/<N>/` folder: `Models/`, `Textures/`, `Materials/`, `Prefabs/`, `Animations/`. That keeps it removable by deleting one folder.
- A shared or client project is the user's to approve: name the project and the folder, and wait for a yes before copying anything in.
- Copy in with `cp`:
  - `build/<N>_Rigged.fbx` (or `build/<N>.fbx` if unrigged) → `Models/`
  - `build/Textures/*.png` → `Textures/`
  - `anims/<N>@*.fbx` → `Animations/`

Every block below starts with the same three lines. Set them once per run:

```csharp
string N = "NAME"; string R = "Assets/" + N; bool rigged = true;
string model = R + "/Models/" + N + (rigged ? "_Rigged" : "") + ".fbx";
```

## 1. Import settings

```csharp
// (header lines)
AssetDatabase.Refresh();
foreach (var t in new[] { "BaseColor", "Normal", "MetallicSmoothness" }) {
    var ti = (TextureImporter)AssetImporter.GetAtPath($"{R}/Textures/{N}_{t}.png");
    ti.textureType = t == "Normal" ? TextureImporterType.NormalMap : TextureImporterType.Default;
    ti.sRGBTexture = t == "BaseColor"; ti.maxTextureSize = 2048; ti.mipmapEnabled = true;
    foreach (var (plat, fmt) in new[] { ("WebGL", TextureImporterFormat.Automatic), ("Android", TextureImporterFormat.ASTC_6x6) }) {
        var ps = ti.GetPlatformTextureSettings(plat);
        ps.overridden = true; ps.maxTextureSize = 1024; ps.format = fmt; ti.SetPlatformTextureSettings(ps);
    }
    ti.SaveAndReimport();
}
var mi = (ModelImporter)AssetImporter.GetAtPath(model);
mi.animationType = rigged ? ModelImporterAnimationType.Human : ModelImporterAnimationType.None; // Generic for blender-rig.md rigs
if (rigged) mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
mi.importAnimation = false; mi.materialImportMode = ModelImporterMaterialImportMode.None;
mi.bakeAxisConversion = false; // with the scripts' axis_forward='Z' export, this lands the model facing +Z
mi.useFileScale = true; mi.globalScale = 1f; mi.importBlendShapes = false; mi.importCameras = false; mi.importLights = false;
mi.SaveAndReimport();
return "imported";
```

## 2. Material and prefab

The prefab is built in a preview scene, so the user's open scene stays untouched.

```csharp
// (header lines)
var mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = N + "_Mat", enableInstancing = true };
mat.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>($"{R}/Textures/{N}_BaseColor.png"));
mat.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>($"{R}/Textures/{N}_Normal.png")); mat.EnableKeyword("_NORMALMAP");
mat.SetTexture("_MetallicGlossMap", AssetDatabase.LoadAssetAtPath<Texture2D>($"{R}/Textures/{N}_MetallicSmoothness.png")); mat.EnableKeyword("_METALLICSPECGLOSSMAP");
mat.SetFloat("_Smoothness", 1f); mat.SetFloat("_SmoothnessTextureChannel", 0f);
AssetDatabase.CreateAsset(mat, $"{R}/Materials/{N}_Mat.mat");
var scene = UnityEditor.SceneManagement.EditorSceneManager.NewPreviewScene();
var inst = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model), scene);
inst.name = N;
foreach (var r in inst.GetComponentsInChildren<Renderer>(true)) r.sharedMaterial = mat;
foreach (var s in inst.GetComponentsInChildren<SkinnedMeshRenderer>(true)) s.quality = SkinQuality.Bone4;
if (rigged) {
    var anim = inst.GetComponent<Animator>(); if (anim == null) anim = inst.AddComponent<Animator>(); // == null, never ??: Unity fake-null
    anim.avatar = AssetDatabase.LoadAllAssetsAtPath(model).OfType<Avatar>().First();
    anim.applyRootMotion = false; anim.cullingMode = AnimatorCullingMode.CullUpdateTransforms;
}
var lg = inst.GetComponent<LODGroup>(); // auto-created from the _LOD0.._LODn names
var lods = lg.GetLODs(); float[] h = { 0.5f, 0.2f, 0.03f };
for (int i = 0; i < lods.Length && i < h.Length; i++) lods[i].screenRelativeTransitionHeight = h[i];
lg.SetLODs(lods); lg.RecalculateBounds();
PrefabUtility.SaveAsPrefabAsset(inst, $"{R}/Prefabs/{N}.prefab");
UnityEditor.SceneManagement.EditorSceneManager.ClosePreviewScene(scene);
AssetDatabase.SaveAssets();
return "prefab saved, LODs=" + lods.Length;
```

## 3. Verify the model

Measure the baked skinned mesh, not renderer bounds: skinned bounds are padded.

```csharp
// (header lines)
var scene = UnityEditor.SceneManagement.EditorSceneManager.NewPreviewScene();
var inst = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>($"{R}/Prefabs/{N}.prefab"), scene);
var log = new System.Text.StringBuilder();
foreach (var r in inst.GetComponentsInChildren<Renderer>()) {
    var m = new Mesh();
    if (r is SkinnedMeshRenderer s) s.BakeMesh(m, true); else m = r.GetComponent<MeshFilter>().sharedMesh;
    var vs = m.vertices.Select(v => r.transform.TransformPoint(v)).ToArray();
    float top = vs.Max(v => v.y); var upper = vs.Where(v => v.y > top * 0.7f).ToArray();
    log.AppendLine($"{r.name}: tris={m.triangles.Length / 3} height={vs.Min(v => v.y):F3}..{top:F3} upperZ={upper.Min(v => v.z):F3}..{upper.Max(v => v.z):F3} mat={(r.sharedMaterial ? r.sharedMaterial.name : "NONE")}");
}
var anim = inst.GetComponent<Animator>();
if (anim && anim.avatar) {
    int mapped = System.Enum.GetValues(typeof(HumanBodyBones)).Cast<HumanBodyBones>().Count(b => b != HumanBodyBones.LastBone && anim.GetBoneTransform(b));
    var lh = anim.avatar.isHuman ? anim.GetBoneTransform(HumanBodyBones.LeftHand) : null;
    log.AppendLine($"avatar valid={anim.avatar.isValid} human={anim.avatar.isHuman} bones={mapped} leftHandX={(lh ? lh.position.x.ToString("F3") : "n/a")}");
}
log.AppendLine("LODs: " + string.Join(" | ", inst.GetComponent<LODGroup>().GetLODs().Select(l => l.screenRelativeTransitionHeight + ":" + string.Join(",", l.renderers.Select(x => x.name)))));
UnityEditor.SceneManagement.EditorSceneManager.ClosePreviewScene(scene);
return log.ToString();
```

Reading the output:

- **Height**: `height` runs from 0 to the brief's height.
- **Facing**: Unity's forward is +Z. The face or front features protrude on the +Z side, so `upperZ` reaches further positive than negative. On a humanoid, `leftHandX` is negative. If it's backwards, flip `bakeAxisConversion` in block 1, reimport, and measure again.
- **Avatar**: `valid` and `human` are True, with at least 15 bones mapped (fingers are optional).

## 4. Animations

Each clip builds its own avatar (`CreateFromThisModel`). Copying the model's avatar fails because the rigged FBX has an extra armature node above the hips ("Transform hierarchy does not match"), and Humanoid retargeting bridges the two avatars anyway.

```csharp
// (header lines)
var defs = new (string clip, bool loop)[] { ("Idle", true), ("Wave", true), ("Walk", true), ("Happy", false), ("Dance", true) }; // match anims/
foreach (var d in defs) {
    var mi = (ModelImporter)AssetImporter.GetAtPath($"{R}/Animations/{N}@{d.clip}.fbx");
    mi.animationType = ModelImporterAnimationType.Human; mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
    mi.bakeAxisConversion = false; mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.importAnimation = true;
    var clips = mi.defaultClipAnimations;
    for (int i = 0; i < clips.Length; i++) {
        var c = clips[i]; c.name = d.clip; c.loopTime = c.loopPose = d.loop;
        c.lockRootRotation = c.keepOriginalOrientation = true; c.lockRootHeightY = c.keepOriginalPositionY = true;
        c.lockRootPositionXZ = c.keepOriginalPositionXZ = true; clips[i] = c;
    }
    mi.clipAnimations = clips; mi.SaveAndReimport();
}
return "clips imported";
```

Read the clips back in a separate call. Inside the importing call, `LoadAllAssetRepresentationsAtPath` returns stale results. Print each clip's `length`, `humanMotion` and `isLooping`.

A gesture under about 1 s (Mixamo's 16-frame Waving variant is 0.5 s) is a cycle. Loop it, and give its exit transition `exitTime = 4` (4 cycles). The 142-frame Waving variant (raise, wave, lower) is a one-shot instead: no loop, `exitTime` about 0.95, like Happy.

The controller has Idle as default. Each looping clip besides Idle gets a bool `Is<Clip>`; each gesture gets a trigger `<Clip>` and returns to Idle by itself.

```csharp
// (header lines)
var bools = new[] { "Walk", "Dance" }; var gestures = new (string clip, float exitTime)[] { ("Wave", 4f), ("Happy", 0.95f) };
System.Func<string, AnimationClip> Clip = c => AssetDatabase.LoadAllAssetRepresentationsAtPath($"{R}/Animations/{N}@{c}.fbx").OfType<AnimationClip>().First();
string cp = $"{R}/Animations/{N}_Animator.controller"; AssetDatabase.DeleteAsset(cp);
var ctrl = UnityEditor.Animations.AnimatorController.CreateAnimatorControllerAtPath(cp);
var sm = ctrl.layers[0].stateMachine;
var idle = sm.AddState("Idle"); idle.motion = Clip("Idle"); sm.defaultState = idle;
foreach (var b in bools) {
    ctrl.AddParameter("Is" + b, AnimatorControllerParameterType.Bool);
    var s = sm.AddState(b); s.motion = Clip(b);
    var go = idle.AddTransition(s); go.hasExitTime = false; go.duration = 0.2f; go.AddCondition(UnityEditor.Animations.AnimatorConditionMode.If, 0, "Is" + b);
    var back = s.AddTransition(idle); back.hasExitTime = false; back.duration = 0.2f; back.AddCondition(UnityEditor.Animations.AnimatorConditionMode.IfNot, 0, "Is" + b);
}
foreach (var g in gestures) {
    ctrl.AddParameter(g.clip, AnimatorControllerParameterType.Trigger);
    var s = sm.AddState(g.clip); s.motion = Clip(g.clip);
    var go = idle.AddTransition(s); go.hasExitTime = false; go.duration = 0.2f; go.AddCondition(UnityEditor.Animations.AnimatorConditionMode.If, 0, g.clip);
    var back = s.AddTransition(idle); back.hasExitTime = true; back.exitTime = g.exitTime; back.duration = 0.25f;
}
AssetDatabase.SaveAssets();
var root = PrefabUtility.LoadPrefabContents($"{R}/Prefabs/{N}.prefab");
root.GetComponent<Animator>().runtimeAnimatorController = ctrl;
PrefabUtility.SaveAsPrefabAsset(root, $"{R}/Prefabs/{N}.prefab"); PrefabUtility.UnloadPrefabContents(root);
return $"states={sm.states.Length} params={ctrl.parameters.Length}";
```

**Animation check**: drive the Animator by hand in a preview scene. A camera render there shows the bind pose, because skinning doesn't refresh in edit mode, so measure instead of screenshotting:

1. Call `anim.Rebind()`, then `anim.Update(1/30f)` in a loop.
2. Set each parameter in turn.
3. After each, confirm `GetCurrentAnimatorStateInfo(0).IsName(...)` and that the gesture triggers return to Idle on their own.
4. During a gesture, `BakeMesh` every LOD and count vertices within 0.15 m of the moving hand bone (`GetBoneTransform`). Every LOD must have them at both the rest and the raised position.

## 5. Export

```csharp
// (header lines)
string outPath = "/ABSOLUTE/PATH/3d/" + N + "/out/" + N + ".unitypackage";
AssetDatabase.SaveAssets(); AssetDatabase.ExportPackage(R, outPath, ExportPackageOptions.Recurse);
return new System.IO.FileInfo(outPath).Length.ToString();
```

**Check**:
- `unity_console_log` type `error` shows nothing new.
- `tar xzf` the package into a temp folder; every `*/pathname` lists the model, prefab, material, all 3 textures and, when rigged, every clip and the controller.
- Block 3's numbers pass.

Report that `Assets/<N>/` is still in the user's project and isn't committed.
