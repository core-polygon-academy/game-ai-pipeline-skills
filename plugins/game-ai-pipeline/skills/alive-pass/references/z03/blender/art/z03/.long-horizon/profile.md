# Profile: zone 03 alive pass (headless Blender pipeline + three.js demo + codex-image-gen)

Paths: `C` = the Central City project root (`<central-city>` in the logs).
`A` = `C/blender/art/z03/alive` (this pass's working folder: concept sheets, sprites, views, shots, compare sheets).
Git repo root is `C/../../..`, branch `feat/z03-alive`.

Ground rules for every ticket:
- **Blender runs headless only**: `"/Applications/Blender 4.5.app/Contents/MacOS/Blender" -b ...`. Never use the Blender MCP or
  touch a GUI Blender the user may have open.
- **The pipeline builds from scratch**: `sh blender/scripts/art_z03/run_all.sh --no-tex` (from `C`) rebuilds
  `blender/central-city_ART-Z03.blend` from `central-city_T-020.blend` (never written) and exports
  `blender/export/art/zone_03.glb`. All Blender changes go into the scripts in `C/blender/scripts/art_z03/`, never into a .blend by hand.
  Use `--ao-samples 64` while iterating; the final run of a ticket uses the default (256).
- **The scene-detail skill does not exist.** Do not import, call, restore or reference `sd_lib`, `sd_weather`, `sd_gltf`
  or `$SKILL_DIR/../scene-detail`. Anything it used to add is rebuilt by this pass's own scripts.
- **The demo** is `C/walkable-demo` (Vite dev server on http://localhost:5178, normally already running; if not,
  start it in the background with `npm run dev` and journal it as a SIDE-EFFECT). It serves `C` under `/city/`, so a re-export shows on reload.
- **Images** come from `$SKILL_DIR/../codex-image-gen/generate.sh <out.png> "<prompt>" [--ref in.png] [--count N]`
  (about 70 s each; run independent images as parallel background jobs, at most 6 at a time: 9 at once hit HTTP 429). Keep each prompt next to its image (`<name>.prompt.txt`).
  Style references for every prompt: `C/images/z03-concept-view1_1.png` (and the view the element appears in).
- Coordinates: demo/city metres x = plan x, y up, z = plan y. Blender world Y = 800 − plan y.
- Performance floor (this is what every ticket's "fps ≥ 50" means, set by the master from the T-002 baseline, D T-002.2):
  `node blender/art/z03/alive/shoot_alive.mjs <out> --uncapped` (from `C`) reports ≥ 60 fps in v1 and v2 in the default look, 1600×900 headless,
  i.e. the scene still holds vsync 60 with headroom measured. Baseline uncapped: bright v1 189 / v2 213; airport v1 71 / v2 91 (`alive/baseline/perf.json`).
  Never judge fps from `__demo.fps()` read right after a teleport.

## Verify
- `run_all.sh` output for the ticket's final run (saved to `.long-horizon/evidence/<id>_build.txt`) has no `Traceback` / `Error:`,
  and `blender/export/art/zone_03.report.json` exists with the export result `FINISHED`.
- Scene facts by query (headless Blender or by reading the GLB with a small node/python script): object, triangle and material
  counts against the criteria's numbers.
- Visual criteria: shots from the demo with `node blender/art/z03/alive/shoot_alive.mjs` (built in T-002) at the
  concept-matched views, plus compare sheets (demo | concept) in `.long-horizon/evidence/<id>_*.png|jpg`.
  The verifier opens these images and judges each named element against the concept view the criterion names.
- Demo code: `npm run build` in `C/walkable-demo` succeeds; the shoot run logs 0 `pageerror` and 0 console errors.
- Walk regression (tickets that change geometry): `node blender/art/z03/walk.mjs` still passes the routes recorded in
  `blender/art/z03/walk_result.json` (links B, C, L; B → gates → C; Board → Long Steps → L; C → Ram Court).

## Cleanup
- Source files: `git -C <repo> diff --stat` shows what the ticket touched; restore any file the ticket should not have
  changed with `git checkout -- <path>` (the last ticket commit is the accepted state).
- Generated binaries (`central-city_ART-Z03.blend`, `zone_03.glb`, `zone_03.report.json`, `bake/*.png`, `build_log.txt`):
  rerun `sh blender/scripts/art_z03/run_all.sh --no-tex` from the restored scripts, or `git checkout --` them.
- Remove `/tmp/z03alive_<id>*` scratch files and any background process the journal lists (vite servers it started, Blender runs).
- Temporary Blender objects carry the prefix `_tmp_<id>_`; none may survive into the saved blend.

## Checkpoint
After verification the master commits on `feat/z03-alive`: the ticket's scripts, demo code, configs and small assets
(`alive/**` images, textures, json). Message: `feat(z03-alive): <id> <title>` with the Co-Authored-By trailer.
The generated `central-city_ART-Z03.blend`, `zone_03.glb`, its report and the AO bakes are committed only by T-016
(they rebuild deterministically from the scripts). Never push.

## Resources
- `z03_pipeline` (exclusive): anything that edits `blender/scripts/art_z03/*`, `tex/*`, or runs `run_all.sh`.
- `demo_render` (exclusive): `walkable-demo/src/looks.js`, `config.js` LOOKS, `gltfmerge.js`, and the post chain.
- `demo_crowd` (exclusive): `walkable-demo/src/crowd*.js`, `public/crowd*.json`, `npcs.*`.
- `codex` (allows 1 ticket at a time to keep image jobs from piling up).
Any ticket that runs `run_all.sh` also takes `z03_pipeline`, because a rebuild overwrites the GLB the demo serves.

## Repo size
Shots go into `A/shots/<id>/` as **JPG (quality 90)** only, and only the final round plus the compare sheets are kept
(earlier rounds stay in `/tmp/z03alive_<id>*` and are deleted). Target ≤ 5 MB of shots per ticket.

## State after T-004
- Default look is `hall`. Pool lights are a shader loop (`poolHook`), not THREE.PointLights (D T-004.1).
- The hall darkens the roof deck / ceiling panels in the look (`LOOKS.hall.tint`); relax it when the modelled ceiling (T-009) lands.
- Changes to floor/ceiling materials shift the image luma: retune `LOOKS.hall` key/pools/exposure to keep v1/v2 mean luma within ±15 % of the concept.

## State after T-009
- New Blender builders: a module `blender/scripts/art_z03/z03_alive_<name>.py` with `run(B)`, called from `ART-Z03_build.run()`
  (add your call after `z03_alive_ceiling.run`; log through `B.log`). Overhead geometry built after the ceiling hook is not avoided by
  the ceiling's clearance logic: anything hanging above +6.5 m (signs on rods, pendants high up) must check its own clearance against the ceiling parts (`Z03_roof`).
- `LOOKS.hall.decor` is null (the modelled fixtures replace the generated bars, in every zone); exposure 1.7.
- The modelled fixtures hang at +9.6 / +12.6 m, so their pools (distance 7) do not reach the floor: v1 floor third went 72 → 51 luma.
  Wider pools (distance 13, intensity 90) tested fine (v1 0.848 / v2 0.962 of concept): T-016 decides.
- Triangles now 393k (zone 03). Repeated units share meshes in the blend.
- Perf can swing 3–5× when the machine is busy: rerun once before blaming geometry.
