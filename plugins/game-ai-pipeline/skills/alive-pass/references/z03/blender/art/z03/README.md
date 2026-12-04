# ART-Z03: zone 03 Ticket Hall & Gate Line, art pass for three.js

Textured and remodelled version of zone 03, built on the accepted blockout (`central-city_T-020.blend`, never written).
The demo loads it by default. `?greybox=1` loads the old grey GLB for comparison.

## Rebuild
```bash
cd central-city
sh blender/scripts/art_z03/run_all.sh          # textures -> Blender pass -> AO bake -> GLB (about 19 min since the alive pass)
sh blender/scripts/art_z03/run_all.sh --no-tex # skip texture generation
sh blender/scripts/art_z03/run_all.sh --ao-samples 64   # quicker, noisier AO
```
| step | script | output |
|---|---|---|
| textures | `blender/scripts/art_z03/tex_gen.py` (numpy + Pillow, procedural, seamless) | `blender/art/z03/tex/*_col/_nrm/_orm/_emi.png`, `sets.json` (tile sizes) |
| AI detail | `tex_ai.py` over the procedural sets, sources in `ai_src/` (codex-image-gen, prompts in `ai_src/gen_batch1.sh`) and `alive/concept/floor_plate.png` | rewrites floor_rubber, floor_vest (wet steel plate, below), fibreglass_wall, shell_white, steel_teal, composite_black, concrete, hazard_stripes; writes `floor_wet.png` |
| materials + UVs | `ART-Z03_build.py` + `z03_materials.py` | `Z03A_*` PBR materials, per-face rules, tangent-projected UVs at real-world tile size |
| modelling | `z03_model.py`, `z03_model2.py`, `z03_model3.py` (shapes in `z03_shapes.py`) | railings, H-columns with hazard guards, lattice roof trusses, escalator balustrades, tactile strips, pit-wall mullions, hull window glass and ribs, TM-7 / stanchions + belts / kago carts / bins / hose reels / plants / boot brushes / Level Bob, per-letter WF-2 signs, NW-3 blades, bevels; Great Board legs, ribbed jack-leg casings with LED pressure bar and roller counter, the Bucket top station, Board soffit downlights; prop polish pass (below) |
| save | | `blender/central-city_ART-Z03.blend` (replaced greybox parts parked in `CHECKS/ART_Z03_replaced`) |
| AO bake | `ART-Z03_bake.py` (Cycles, Metal GPU, 256 samples, 1.6 m distance) | second UV set `LM`; `bake/Z03_AO_floor.png` + `bake/Z03_AO_main.png` (4096^2 each), wired as glTF occlusionTexture on TEXCOORD_1 |
| export | `ART-Z03_export.py` (reuses T-021 sets, frame shift and extras) | `blender/export/art/zone_03.glb` (18.1 MB: 6.4 MB WebP textures), `zone_03.report.json` |
| preview | `ART-Z03_render.py` (EEVEE, preview lighting only) | `blender/art/z03/renders/` |

## Texture sources (AI)
The organic surface detail comes from eight seamless albedo photos generated with codex-image-gen (`ai_src/*.png`, each checked
with a half-offset roll for seams). Dimensions stay procedural so real-world sizes hold: 1.2 m floor tile joints and one bluer
patched tile, 1.2 x 2.4 m wall panels with vents and a grime band at floor level, 0.1 m hazard bands, 20 ribs per 2 m on the
teal steel. Normal maps add the photo's high-pass detail. (The floor was studded navy rubber until T-005 of the alive pass;
`rubber_studs.png` / `rubber_wet.png` in `ai_src/` are no longer used.) The hazard photo's own stripes did not tile, so only its scratches are used; its chips
come from the grime photo's splatter.

## Floor: wet steel plate and the wetness contract (`tex_ai.steel_plate`)
`floor_rubber` (hall, 2048 px) and `floor_vest` (vestibule, 1024 px) keep their material names but are now dark studded
steel plate, wet and walked, after the concept views. One texture repeat is **4.8 m = 4 x 4 plates of 1.2 m** (UVs come from
`sets.json` `tile_m`). Colour: each plate is a quarter-turned / flipped copy of one of the four plates of
`alive/concept/floor_plate.png` with its diamond tread blurred out, recoloured to dark neutral steel. Procedural: 20 x 20 round
studs per plate (60 mm pitch, normal map + polished lighter tops), 14 mm recessed joints with a bevel and grime, plate sag,
hammer marks, broad dust. Wetness (0 dry .. 1 standing water): puddles in the low spots (plate sag + broad dips), a damp film,
boot-trail streaks and boot prints along walking lanes (two along v, one along u in the hall; four lanes in the vestibule),
some prints dusty grey instead of wet. Wetness darkens the albedo by up to 32 % and pulls roughness to 0.05. Hall: mean
wetness 0.25, 7.5 % puddle; vestibule: 0.42, 18 %.

**Contract for the demo (reflections, T-006 of the alive pass):**
- The wetness map is the **R channel of the floor material's own ORM texture** (`floor_*_orm.png`, glTF
  `pbrMetallicRoughness.metallicRoughnessTexture`). glTF ignores R there (roughness = G, metalness = B; occlusion comes from the
  AO atlas on TEXCOORD_1), and the Blender exporter ships the ORM image whole, so no extra image and no extra UVs:
  same texture, TEXCOORD_0, same tiling as the base colour, no `KHR_texture_transform`. In three.js it is
  `texture2D(roughnessMap, vRoughnessMapUv).r` (the loader sets roughnessMap and metalnessMap to that texture).
- The GLB marks the materials: `materials[i].extras.wet_tex = {index, texCoord: 0, channel: 0, tile_m: 4.8, range: [0, 1]}`
  on `Z03A_floor_rubber` and `Z03A_floor_vest` (three.js: `material.userData.wet_tex`); `index` = the
  metallicRoughnessTexture index. `zone_03.report.json` lists them under `floor_wet_tex`. Export fails if either is missing.
- `tex/floor_wet.png` (1024^2, tiles at 4.8 m): R = hall wetness, G = vestibule wetness, B = 0, read back from the ORM files
  (reference / debugging; the GLB does not use it).
- WebP is lossy (q 88), so R carries a little of G: about 0.01 mean error against `floor_wet.png`; treat it as a soft mask.
- Check: `python3 blender/scripts/art_z03/check_floor_wet.py` (prints the extras and the decoded R channel per material).

## Prop polish pass (`z03_model3.py`)
The kit parts were boxes with a 2-3 cm bevel and read as blocks in the demo. They are now moulded shells in the look of
the redesign sheets (`redesign/images/kit-ticket-gate.png`, `kit-vending.png`, `z03-street-1/2.png`): 6-10 cm plan radii,
rounded tops, dark toe-kick plinths, bezelled lit screens, vent grilles, panel joints, latches and turquoise LED lines.
Kit parts keep their object names (openable, material and export rules), only their mesh data is replaced, in kit space.

| what | detail |
|---|---|
| G-7 / G-7W / G-7L gates | moulded cabinet, dark top deck with a turquoise reader pad, orange ticket slot, smoked rounded hood; entry end: fare / arrow screen; exit end: red cross; aisle faces: paddle slot, LED line, service door, latch, vent; ribbed treadle mats |
| TM-7 ticket machines (`z03_model.tm7`) | plinth with floor glow, shell, bezelled fascia with the touch-screen UI, keypad, card reader, ticket slot, retrieval bin, side stripes, vents, grab handle |
| HD-1 / ND-2 / PT-3 vending, LK-4 lockers | skid, plinth with LED, rounded shell, white bezel round a dark fascia, lit LED header; locker cubbies get pulls and status dots |
| WF-7 totem, UR-PS tube station, call bollards | totem: plinth, rounded shell, lit hall map behind the glass; tube face bezel; bollard head with call button and grille |
| Gate Booth | rebuilt from `W-BOOTH` / `BOOTH-RF`: black plinth, dado with black counter nosing, panes between rounded mullions, pass drawer, yellow head band, roof slab with LED fascia, override T-handle |
| column guards, bins, boot brushes, hose cabinets, Level Bob recorder | rounded guards with a black cap; the props use the same shell builders |
| everything else | box-like white / black / yellow / orange / dark-steel parts of the eye-level kit families are rebuilt as soft boxes (`soften_kits`, 89 parts); overhead racks and lamps stay as they were |

Screens are one unique atlas, `tex/screens_*.png` (`tex_ai.py screens`), packed from four codex-image-gen sources in
`ai_src/screen_*.png` (prompts in `ai_src/gen_screens.sh`): ticket machine UI, hall map, gate fare display, vending header.
`z03_shapes.SCREEN_CELLS` holds the cell UVs; `MB.face(uv=...)` writes them.

## Baked ambient occlusion
`ART-Z03_bake.py` packs every face of the near-field zone objects (surfaces, walls, structure, escalators, props, volumes)
into a second UV set. Walking surfaces get their own atlas (about 4 cm per texel); the main atlas keeps its top quarter for
undersides and faces above +12 m. Glass, emissives, the roof and all kit instances point at a white texel. One joined copy
is baked in a single Cycles session with everything farther than 2.6 m from the zone hidden. The demo merges TEXCOORD_1
(`gltfmerge.js`) and also applies 75 % of the AO to direct light, because the demo sun has no shadows.
Faces made by the mesh builder are now oriented explicitly (`MB.face(inside=/toward=)`). Before this, a third of them
pointed inward: the demo hid it by rendering double-sided, but the AO bake turned those faces black.

Detail pass: removed in the alive pass (T-001); its plan and atlases are kept for history only in `_prev/scene-detail-z03/`.

## Numbers (three.js, M2 Pro)
- zone_03: 320k triangles (257k before the prop polish pass; greybox 75k), 43 draw calls (greybox 17), load 0.44 s (fetch, merge and BVH), 33 materials, 62 textures, 20.0 MB GLB
- Walk test (`walk.mjs`, result in `walk_result.json`): links B, C, L pass; routes B to gates to C, Board to Long Steps to L (-6), and C to Ram Court all pass; 0 console errors. Results match the greybox exactly.

## Demo changes (`walkable-demo/`)
- `gltfmerge.js` keeps UVs in the merged meshes. Textured materials get a RoomEnvironment env map and 8x anisotropy and keep their own alpha. The `/glass/` override now applies only to materials that are not already transparent.
- `gltfmerge.js` also merges `uv1` (TEXCOORD_1, white-texel fill where a mesh has none) and patches materials that have an `aoMap` so the bake darkens direct light too (`AO_DIRECT = 0.75`).
- `levels.json`: zone_03 `url` points to the art GLB and `greybox_url` to the old one. `?greybox=1` switches back.

## Known issues (not caused by the art pass)
- The six standard G-7 gate aisles are 0.60 m clear and the player capsule is 0.70 m wide, so only the G-7W luggage aisle is walkable. The same happens in the greybox. The fix belongs in the data (the zone 06 G-7D was widened to 0.80 m the same way, FIX_G7D).
- Kago cart PR-CART-12 stands on the WF-6 L route line at (488.5, 299.6). Players walk around it.
- Lighting is AO only: no baked light pools from the CB-3/CT-2 fittings or clerestory sun. A full lightmap bake would be the next step.
- The live Blender (MCP, connected) had unsaved work in another file, so this pass ran headless and never touched it.

## Alive pass (feat/z03-alive, T-001..T-016)
The pass that took zone 03 from a clean textured model to the concept views (`images/z03-concept-view1_1/1_2/2_1/2_2`):
night hall lighting, wet steel floor with planar reflections, a 203-person billboard crowd, the ceiling kit, the Permit Counter,
queues and luggage, signage, the Board Island stall and pod, wall services and the night windows, steam / light cones / haze.
Working folder `alive/` (concept sheets, sprites, views, shots; gap list `alive/GAPS.md`: 43 of 48 rows closed, final sheets in
`alive/final/`). Decisions: `.long-horizon/DECISIONS.md` (D T-0xx.n).

Builder modules, in the order `ART-Z03_build.run()` calls them (each a module with `run(B)`, logging through `B.log`):

| # | module | adds |
|---|---|---|
| 1 | `z03_model.py`, `z03_model2.py`, `z03_model3.py` | base remodel (columns, trusses, props, Board legs, prop polish) |
| 2 | `z03_alive_ceiling.py` (T-009) | secondary trusses, purlins, bracing, ducts, cable trays, AC units, linear LEDs, downlights (Z03_roof); BVH-checked placement; LEDs in front of the Great Board face are re-hung under their chord (T-016) |
| 3 | `z03_alive_counter.py` (T-010) | Permit Counter: fascia glyphs, shutters, lit booths, LED number boxes, pendants, notice board, fire cabinet |
| 4 | `z03_alive_props.py` (T-011) | belted queue stanchions, loaded trolleys, kago carts, hard-case stacks |
| 5 | `z03_alive_signs.py` (T-012) | hanging signs, column hazard/LED wraps and ID boxes, floor markings (`floor_paint`) |
| 6 | `z03_alive_island.py` (T-013) | noodle stall + waiting pod (canopy strips `lamp_pod`, T-016), steam and seat anchors |
| 7 | `z03_alive_walls.py` (T-014) | wall services, glass tube column, raised rim glazing, night backdrop, banners, vent steam anchors |

Run (from `central-city/`):
```bash
sh blender/scripts/art_z03/run_all.sh                              # full: textures + build + AO 256 + GLB (18.6 min, bake 569 s)
sh blender/scripts/art_z03/run_all.sh --no-tex --ao-samples 64     # iterate
node blender/art/z03/alive/shoot_alive.mjs <out> [--uncapped] [--look id] [--only v1,v2]   # concept-matched views + fps
python3 blender/art/z03/alive/compare.py <out> [alive/baseline/bright]                     # demo | concept sheets
node blender/art/z03/alive/check_crowd.mjs [out.json]                                       # crowd feet / path check
```
The texture step regenerates only from committed sources (`ai_src/`, `alive/concept/`); it never calls codex-image-gen, and the
seeded generators reproduce the committed PNGs byte for byte (T-016: 76 of 78 identical, the 2 floor_paint maps changed on purpose).

**Anchors contract (fx / seat).** Empties with a `z03_extras` JSON custom property are exported as glTF nodes whose `extras` is that
JSON (`ART-Z03_export.tag_anchors`; `export_extras` stays off; `zone_03.report.json` `anchors` counts them: 7 `fx:steam`, 11 `seat`).
- `a03_<module>_fx_steam_<n>`: `{fx: "steam", kind: "pot" | "vent", radius_m, dir?: [x, y, z] demo frame, src}` at the emitter;
  the demo (`gltfmerge.js` -> `group.userData.anchors` -> `fx.js`) emits a plume from each, no per-anchor code.
- `a03_island_seat_<stall|pod>_<n>`: `{seat: {group, yaw_deg, seat_h, kind}}` at the sitter's FEET (crowd.json `sit` convention),
  facing out; `crowd.json` sit groups use these positions.

**Pool-light rule.** The demo turns every emissive material into pool-light candidates (area x mean of the emission map, 0.6 m off the
surface, merged in 5 m cells, thinned to 7 m). Only surfaces meant to cast light may be emissive: unlit cells of an emissive atlas use
the non-emissive twin (`no_emi`: `counter_print`, `signs_print`), large glowing cards are unlit (`backdrop_night`), and a fitting that
should glow without flooding its surroundings gets a dimmer material (`lamp_pod`, 1.6 vs `lamp_warm` 5). In the hall look a pool
treats surfaces nearer than 1.5 m as 1.5 m away (`pools.near_m`) and pools hung > 6 m up use 13 m / 90 (`pools.high`).

Perf (T-016 final, `shoot_alive.mjs --uncapped`, hall look with crowd + reflections + air, 1600x900 headless Chrome, M2 Pro;
two back-to-back runs, display awake: a sleeping display throttles the GPU 3-5x):

| view | fps uncapped | draw calls (frame / scene) | triangles drawn (frame / scene) |
|---|---|---|---|
| v1 | 104.1 / 104.7 | 508 / 243 | 4.72 M / 2.36 M |
| v2 | 116.3 / 117.0 | 294 / 136 | 2.33 M / 1.16 M |
| g_gates | 108.9 / 109.0 | 449 / 217 | 4.11 M / 2.05 M |
| b_island | 101.1 / 100.8 | 503 / 242 | 4.78 M / 2.36 M |
| ceil | 146.3 / 146.2 | 292 / 143 | 2.29 M / 1.19 M |

Capped (vsync) 60 fps in all 17 views. zone_03.glb 31.2 MB (9.0 MB WebP textures), 473,797 triangles (instanced count), 54
materials, 69 merged draw calls in the demo; load 0.55-0.72 s (fetch 0.31-0.47 s, merge 0.11 s, BVH 0.13 s). Walk test unchanged
(`walk_result.json`: B/C/L crossings and the three routes pass). Mean luma demo / concept: v1 0.96 (view1_1) / 0.89 (view1_2),
v2 1.08 (view2_1) / 1.05 (view2_2).
