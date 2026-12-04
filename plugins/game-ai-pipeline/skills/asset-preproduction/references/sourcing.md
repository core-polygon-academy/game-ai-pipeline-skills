# Sourcing and creation

## Images

Choose the route by kind:

- **Project-specific** (characters, story backgrounds, event illustrations, anything a bible covers): generate with the `codex-image-gen` skill. Pass the bible sheets and the style guide as `--ref`.
- **Generic** (textures, photo reference, icons, UI patterns): web-search first; fall back to generation.

Run several generations as parallel background `generate.sh` jobs. Delegate to sub-agents only when the user asks, or for runs above about 10 images. Give each sub-agent the bible paths, the manifest rows it owns and the files it may write.

## Audio

1. **Browser test.** The Chrome tools respond, and a Pixabay page loads and shows search results.
2. **Pass:** follow the `browser-audio-production` skill for BGM, SFX, ambient and voice-over.
3. **Fail:** tell the user what failed and ask them to fix it (extension connection, sign-in, permissions).
4. **Still failing:** write `docs/assets/AUDIO-SOURCING-SHEET.md` with one row per cue: cue ID, kind, search terms, mood, duration / loop need, target filename and target folder. The user downloads the files and the skill picks them up. Make labelled `-placeholder` UI SFX with ffmpeg/sox only if the user allows it. Mark voice-over rows `blocked` until real recordings exist.

## 3D models

- **Download:** ask the user once per session for permission to use the browser on Sketchfab, the Unity Asset Store or a similar free-licence source. Prefer models with the right poly budget, PBR textures and a suitable export format (FBX/GLB).
- **Create:**
  1. Follow the `image-to-3d-model` skill, one entity at a time. Its reference image is the entity's T-pose or orthographic bible sheet, and its target is the project's engine. Its `3d/<Name>/` workspace sits in the preproduction root; copy the file from `3d/<Name>/out/` into `assets/models/` and point the manifest row there.
  2. For simple or procedural objects, or when its generator is down: a Blender MCP if one is configured (check `claude mcp list`), otherwise headless Blender (`blender --background --python tools/<script>.py`) driven by the orthographic bible sheets.
  3. If Blender is absent, mark the row `blocked: Blender not installed`.
- **Unity projects:** the deliverable is the `.unitypackage` that `image-to-3d-model` produces. It is imported into the production project only on the user's word.

## Licence policy

- **Accept automatically:** CC0 / public domain; CC-BY (record the attribution text); named platform licences (Pixabay, Unsplash, Pexels, Sketchfab Standard / CC, Unity Asset Store EULA).
- **Ask the user first:** any other licence, including CC-BY-NC, CC-BY-SA, editorial-only and custom terms.
- **Reject:** files without a stated licence, such as wallpaper sites, image-search thumbnails and re-uploads.

Before downloading, check the licence on the asset's own page.

## Provenance

Every acquired asset gets a sidecar next to it with the same basename:

- `<asset>.prompt.md` for generated assets: the exact prompt, the reference paths used, the tool and model, the date, and the attempt number.
- `<asset>.source.md` for sourced assets: the page URL, title, creator, licence and its URL, the download date and the original filename.

The manifest's Source column links to the sidecar. Sidecars move, rename and archive together with their asset. Projects that already keep prompts elsewhere (for example a `*-prompt.md` convention) keep their convention.
