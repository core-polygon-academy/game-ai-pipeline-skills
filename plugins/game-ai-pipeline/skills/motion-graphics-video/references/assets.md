# Assets: bibles, plates, cut-outs, captures

The `asset-preproduction` skill owns the manifest and bible method; `codex-image-gen` generates the images. This file adds what a motion-graphics film needs on top.

## Rules for every file

- **Versioned names** such as `s02-village-bg_v01.png`. Once a version is accepted, never overwrite it; write `_v02`. Rejected attempts go to a `rejected/` folder beside it.
- **Sidecar for every file:**
  - `<file>.prompt.md` for generated files: generator, model, refs, the full prompt, date;
  - `<file>.source.md` for downloaded or captured files: URL or command, creator, licence, date.
- **One row per file in `ASSET-MANIFEST.md`**, written by whoever made the file.
- **No text inside generated images.** Every prompt ends with "no text, no letters, no watermark, no logos, no UI". All words are HTML, so they stay sharp, spelled right and animatable.
- **CANON hard rules apply to every prompt**, for example species-only casts or a mascot's exact colour. Repeat them in each prompt; the generator keeps no memory between calls.

## Bibles first

Before any shot art, lock each recurring character or prop in `bibles/<id>/`:
- a turnaround (front, ¾, side, back);
- a pose sheet with the poses the shots need (wave, talk, hop, point);
- a cast line-up for relative scale.

Write `bibles/STYLE.md` with the shared style paragraph and one identity line per character (species, colours, outfit). Paste these into every prompt.

Pass the bible sheets as `--ref` on every later generation of that character. When an existing official model or sheet defines a character (a mascot's T-pose, a brand illustration), that file is the bible; generate only the views that are missing.

## Plates (backgrounds)

- **Generate wider than the frame:** about 2400 px wide for a 1920 frame, so a parallax push-in never shows an edge. The generator returns about 1600 px; upscale with `magick in.png -filter Lanczos -resize 2400x -unsharp 0x0.8+0.6+0.02 out.png`, or with an AI upscaler if one is installed.
- **Layer when the shot pushes in:** sky/back, mid and foreground as separate images. Generate the foreground on a key colour and key it.
- **Compose for the shot's layout:**
  - Leave negative space where CANON puts titles or bubbles, and say so in the prompt ("left 45 % empty sky").
  - For split-screen shots, keep each subject inside its own column, and check this with guides on the contact sheet.
  - If a good image is just mis-placed, fix it in post (scale and offset onto the canvas) instead of regenerating.

## Cut-outs (alpha)

The generator gives no reliable transparency. Generate on a flat key colour and key it:

```sh
python3 scripts/key.py raw.png cutouts/characters/hero-wave_v01.png --key green --trim 8
python3 scripts/key.py sheet.png x --key green --split 4 --names a_v01.png,b_v01.png,c_v01.png,d_v01.png
```

Choose the key colour by what the subject does **not** contain:

| Subject | Key colour |
|---|---|
| Most characters and props | `--key green` (#00FF00) |
| Leaves, plants, green clothing | `--key blue` (#0000FF) or `--key magenta` (#FF00FF) |
| Mixed, where the key colour also appears inside the subject | add `--connected`: keys only background reachable from the border |

- Keep the raw key-colour sources in `<folder>/src/`.
- Pose one character per image, with feet visible, on the flat key colour with no floor shadow ("flat pure #00FF00 background, no shadow, no gradient").
- For dress-up or swap sequences, generate every variant from the same base image as `--ref`, at the same framing and canvas size, **untrimmed**, so the variants register on top of each other.
- **Soft glows and particles** (fireflies, sparkles, light rays) key badly. Make them procedurally: a radial-gradient PNG drawn with PIL or magick, or CSS/SVG drawn in the composition.

Inspect every cut-out on the checkerboard contact sheet. Look for:
- key-colour fringe;
- holes inside the subject;
- extra limbs or tails;
- off-model colours against the bible.

## Contact sheets

```sh
scripts/contact.sh plates/contact_act1_v01.png plates/s0*/*.png cutouts/**/*_v01.png --cell 600x400 --cols 4
```

View every contact sheet. Build one per batch; it is the evidence that the batch passes.

## Captures (real product footage)

Real UI or gameplay sells "this exists". Keep it short (2–4 s insets, often inside a device frame) and **capture it as a PNG sequence**, then play it back with `data-seq` (see composition.md). Never use a live `<video>`.

- **Drive the product from outside:**
  - Use a Playwright script, URL debug flags and any exposed debug globals.
  - Seed a capture account through the public API.
  - Change product code only as a last resort, and only with the user's consent.
- **Make time deterministic:**
  - `page.clock.install()` + `pauseAt`, then per frame `clock.runFor(1000/fps)` and step the app's own loop (for three.js: `frameloop='never'` and an `advance()` call).
  - Warm up a few seconds before frame 0 so simulated actors spread out.
  - Simulations seeded from real-time events may still jitter by about 1 % between runs. That is fine: the stored frames are what get composited.
- **Cutscene camera for 3D apps:** override the camera pose before each step (shadow the follow-rig's writes on that instance), hide the local avatar, and ease along a smoothstep dolly.
- **Headless renders of 3D models:**
  - Load the GLB into a three.js page with `alpha: true`, `setClearColor(0, 0)` and a transparent shadow catcher.
  - Drive the animation by `mixer.setTime(n / fps)` with no loop.
  - Fit one camera framing to every frame of every clip, so clips swap in place.
  - Write RGBA frames to `capture/<id>/<clip>_v01/frame_%04d.png`, and note the anchor (feet) pixel in a README.
- A capture shows the product as it is: placeholder avatars, debug text, real names. Crop or frame around it, and list what remains in the hand-off report.
- Record the servers started, accounts created and seeds used in the capture's `README.md`. Stop every process you started.
