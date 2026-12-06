---
name: codex-image-gen
description: >-
  Generate image files through the local Codex CLI (gpt-6-sol image generation). Use
  whenever a task needs an actual image file produced: illustration, concept art,
  character design, icon or sprite, photograph, poster, or a texture for Blender or a
  game engine; also for variations or edits of an existing image given as reference.
  For prompt-writing only, with no file wanted, graphic-design-prompt fits instead.
---

# Codex image generation

Codex CLI has a built-in image tool. `generate.sh` (next to this file) runs it headless, collects the output from its own Codex session folder under `~/.codex/generated_images/` (so parallel calls never swap images), and copies it to the path you name. Each call takes about 70 s and ~35k Codex tokens. A [watchdog](#watchdog) guards every run, so a call always ends, within about 9 minutes at the defaults.

## Steps

1. **Write the prompt** as one dense paragraph: subject, style, composition, lighting, palette, then the asset constraints for the kind (table below). End every prompt with "no text, no watermark" unless the image needs text; then quote the exact wording.

2. **Generate.** Name the output by asset, inside the project (`textures/`, `icons/`, `concept/`, `images/`):
   ```bash
   ${CLAUDE_SKILL_DIR}/generate.sh <out.png> "<prompt>" [--ref in.png]... [--count N]
   ```
   Pass the Bash tool `timeout: 600000`. `--ref` attaches reference images for style matching, variations, or edits. `--count N` writes `<out>_1.png … <out>_N.png`. For several *different* assets, launch each call as its own background Bash job so they run in parallel. Progress goes to stderr as `[gen hh:mm:ss]` lines (attempt, session started, image ready); on success the script prints `path WxH alpha=…` per file, and exit 1 means every attempt failed, with the Codex log tail printed.

3. **Inspect** every file with the Read tool against the brief. Done when each image matches the subject and satisfies its kind's checks below. On a miss, sharpen the prompt on the failed point and regenerate; after two misses, show the user the best result and say what is off.

4. **Report** each path with its size and what was checked.

## Kinds

| Kind | Add to prompt | Check after |
|---|---|---|
| Texture (Blender / game) | "seamless tileable, top-down orthographic, flat even lighting, no baked shadows or highlights, fills the frame" | `magick in.png -roll +50%+50% seam-check.png`, then Read it and delete it: seams show as a cross through the centre. Resize to power of two: `magick in.png -resize 1024x1024! in.png` |
| Icon / sprite | "centered single object, transparent background, clear silhouette, readable at small size" | Transparency is real: `magick in.png -format '%[fx:p{0,0}.a]' info:` prints `0` |
| Character design | "full body, neutral A-pose or turnaround front/side/back, plain background" | Anatomy, hands, consistent costume across views |
| Concept art / illustration | medium and era ("gouache matte painting", "80s anime cel") plus camera and mood | Composition reads at thumbnail size |
| Photograph | camera, lens, lighting ("35mm, f/1.8, golden hour, shallow depth of field") | No warped hands, faces, or text |
| Poster | aspect ("vertical 2:3"), hierarchy, and exact quoted text | Text spelled exactly as quoted |

## Watchdog

`generate.sh` polls each Codex run every 2 s and recovers on its own:

| Symptom | Action |
|---|---|
| No session id within 60 s (a **stall**: Codex hung before starting) | kill, retry |
| Image saved, Codex still running 30 s later | stop Codex, keep the image |
| Attempt passes `--timeout` (default 240 s) | kill, retry |
| Auth error in the log | stop, no retry |
| Computer goes to sleep (drops Codex's connection) | on macOS `caffeinate -is` holds it awake while Codex runs; on Windows and Linux, ask the user to keep it awake. A lid-close sleep still happens, logs `clock jumped Ns`, and hits the timeout on wake |

`--retries N` (default 1) sets the extra attempts. Every kill takes Codex's whole process tree, including when the script itself is killed, so stopping a `generate.sh` job is the way to stop its Codex. Raise `--timeout` for `--count` above 2; when `timeout × (retries + 1)` passes 9 minutes, run the call as a background job.

Output is roughly 1250 px on its longest side. A texture comes back as an albedo (colour) map only: normal, roughness, and height maps are separate derivations, made in Blender or by generating each map with the albedo passed as `--ref`.
