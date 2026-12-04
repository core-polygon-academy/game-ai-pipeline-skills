# Central City: walkable demo

A third-person walk through the Central City blockout in the browser. Built with three.js
and three-mesh-bvh on Vite. The player collides as a 1.75 m capsule and is drawn as **Fah**,
the game's skinned character, with her Unity Idle / Walk / Run / Jump clips
(`../blender/export/characters/fah.glb`, see `../blender/art/characters/fah/README.md`). The
grey capsule with its facing nose shows until the model has loaded, if it fails to load, or
with `?capsule=1`. Zone 03 has ambient NPCs from the same game. The space **Capybara** greets players behind
the gate line, and 14 **BeeBobo** bots stand, walk and cheer around the hall (`public/npcs.json`; see
`../blender/art/characters/README.md`). A billboard **crowd** of about 180 travellers queues, walks, stands,
sits and leans on the +8 gallery rail around zone 03 (see [Crowd](#crowd-zone-03)).

The level is the Blender export (`../blender/export/zone_01..10.glb`, `site.glb`, `drum.glb`,
`tether.glb`). Zones stream in and out by distance. Spawn points come from
`../blender/export/manifest.json`. `city.glb` (45.8 MB, 44k nodes) is never loaded. The
browser walk test of links A–L is in [WALK-TEST.md](WALK-TEST.md).

## Run

```bash
cd walkable-demo
npm install          # pinned: three 0.186.1, three-mesh-bvh 0.9.16, vite 8.3.4
npm run dev          # http://localhost:5178/
npm run build        # production bundle in dist/
npm run preview      # serves dist/ on http://localhost:5179/ (level files included)
```

Requires Node 20.19+.

## Controls

| Input | Action |
|---|---|
| W A S D / arrow keys | move, relative to the camera |
| Shift | run (4 m/s, walk is 1.6 m/s) |
| Space | jump (1.0 m high; a running jump clears 2.5 m) |
| Drag with the left or right mouse button | orbit the camera |
| Double-click | pointer lock (mouse orbits freely; Esc releases it) |
| Mouse wheel | boom length (1.2 to 10 m, default 3.5 m) |
| R | respawn at the current spawn point |
| H | hide or show the HUD |
| O | overview: free-fly camera over the whole city (O again to return to the player) |
| Overview: W A S D / E Q / Shift | fly along the view / strafe / up and down / x4 speed (60 m/s base) |

Zone 03 loads its textured art pass (`../blender/export/art/zone_03.glb`, see `../blender/art/z03/README.md`); `?greybox=1` loads the grey blockout instead. Zone 03 also has two detail levels: the art pass is loaded within 100 m of the zone and dropped past 150 m, and the greybox (2.1 MB, 17 draw calls, 75k tris) stands in further out.

Zone 06 (Garden Pit) loads its base art pass the same way (`../blender/export/art/zone_06.glb`, 55.7 MB, 706k tris, 61 draw calls, see `../blender/art/z06/README.md`), with the same two detail levels (100 m / 150 m: the greybox, 9.4 MB, 18 draw calls, 200k tris, stands in further out) and `?greybox=1` for the grey blockout. Its 4,632 fill plants and 8 cafe pendant pods carry glTF extras `nocollide: true`, so the player walks through them (the collider keeps 558k of the 706k triangles). Uncapped 114–178 fps in its eight base views (1600×900, M2 Pro, `blender/art/z06/alive/shoot_z06.mjs --uncapped`); walk regression `blender/art/z06/alive/walk_z06.mjs` (12 routes).

Zone 03 is split into **render chunks** (`chunk: { cell_m: 24 }` in `public/levels.json`, `CHUNK` in `config.js`, step 1 of visibility culling). Each merged material × layer mesh is cut along a 24 m world grid (by triangle centroid; cells line up across parts) and, within a cell, into `shell` (roots with `bc_cat` wall / structure / volume) and `fill` (floors, props, kit, stairs). Chunks under 200 triangles join one `misc` chunk per bucket. Each chunk is its own mesh (`userData.chunk { cell, cls }`), so three.js frustum-culls the hall cell by cell instead of drawing all of it whenever any part is in view. The art pass goes from 69 meshes to 364 and the greybox from 17 to 97; the merge takes about 100 ms longer per load. In the alive views (uncapped, 1600×900, M2 Pro) fps went up 3–21 % (v1 86 → 89, v2 105 → 114, g_gates 82 → 101, b_island 72 → 86, ceil 122 → 144, s_column 117 → 142), with 6–24 % fewer scene triangles; the images are unchanged. 16 m cells added draw calls without culling more, and 40 m cells culled less. The shell / fill split is for the next step, a baked visibility set, which will hide a zone's fill chunks when only its shell can be seen.

Zones 06 and 07 (the Garden Pit and the core under the Lens) are **hidden while the camera is outside the drum** (`hide_outside: "drum"` on their parts, `envelopes.drum` in `public/levels.json`, `Level.updateVisibility` in `src/level.js`, called every frame with the render camera's position). The drum envelope is a cylinder (centre 600, 400, R 240 m, + 5 m margin) from y −24 up to 30 m over the +18 roof deck, because from the roof deck the pit shows through the Lens glass. Outside it, the zones are not drawn: no merged meshes, no crowd (`crowd.js` asks `level.zoneHidden`) and no floor reflection pass (`reflect.js`); their pool lights, fixtures, light cones, steam and finches already follow the part group's visibility. Zone 06 keeps its `roof` layer drawn (`hide_keep_layers`: the Lens, ring beam, louvres), moved into a stand-in group `zone_06_kept`, and `hide_opaque` draws the Lens glass opaque meanwhile, so from outside it reads as a pale skylight instead of glass over an empty pit. Both zones stay loaded and keep their colliders. The HUD shows `· 06, 07 hidden`. In the overview views this takes a frame from about 9,600 draw calls (11,600 with zone 07 drawn) to about 2,700. This is a hand-set rule; the baked visibility set (the next step after the render chunks) will replace it.

## Visibility

Every zone in `public/levels.json` carries a visibility decision, and `npm run check:visibility` (`tools/check_visibility.mjs`) fails until it does. When a zone is added, or gets its art pass:

1. **Seen from outside the drum?** A zone whose footprint (`master/master.json`) lies inside an envelope (`envelopes.drum`) needs either `"hide_outside": "drum"` (not drawn while the camera is outside the drum; add `hide_keep_layers` / `hide_opaque` if a roof of it must stay, like zone 06's Lens) or `"outside_visible": "<why>"` naming the window, door or open deck it is seen through. Zones 01 and 10 lie outside the drum and need neither.
2. **Render chunks for an art pass.** A part with `lod` or an `/art/` url needs `"chunk": { "cell_m": 24 }` or `"chunk_skip": "<measurement>"`. Measure with the zone's shoot tool (`blender/art/z<NN>/alive/shoot_*.mjs --uncapped`) before and after: chunks paid off in the zone 03 hall (+3–21 % fps) but not in zone 06 or the 90 m zone 07 core, where they added 2–4x the draw calls.
3. **Run the check and look from outside.** `npm run check:visibility`, then fly the overview (O) around and over the drum: the HUD lists hidden zones (`· 06, 07 hidden`), and nothing inside should show through glass or openings. From the roof deck and inside the zone it must be drawn.

Per-zone dressing follows a hidden part on its own when it uses the part group: pool lights, fixtures, light cones, steam and finches check `group.visible`, the crowd asks `level.zoneHidden(zone)`, the reflection pass asks it for its site. New per-zone systems must do the same.

## Lighting looks

The HUD's look dropdown (or `?look=hall|dusk|plaza_dusk|bright|brightToon|airport|indoor|pbr|toon|original`) switches the whole scene's lighting. By default the look follows the zone the player is in: **dusk** in zone 06, **plaza_dusk** in zone 07, **hall** everywhere else (`LOOKS.zones`, see "Dusk look and the zone-aware default" below); `?look=<id>` or a look picked in the HUD pins one look everywhere, and the HUD entry **Auto** (or `?look=auto`) returns to the zone-aware default. The hall look work targets zone 03:

| look | what |
|---|---|
| **Hall (PBR, concept night)**, the default outside zones 06 and 07 | Zone 03 as in its concept views (`images/z03-concept-view1_1/2_1`): indoor at night, a warm ~3800 K downlight key with a cool fill from above and only a dim warm bounce, so the ceiling (roof deck darkened to 32 % albedo by `tint`) reads as a dark void over lit white walls. 16 pool lights: the warm-white linear fixtures' pools hang 2.4 m over the floor (`decor_m`), so each one is a distinct warm pool on the dark floor; pools from cyan fittings (LED lines) are cyan at 40 % (`poolTint`). A hall reflection map (dark ceiling with warm light rows, pale walls, warm wall lamps, cyan lines) on floors at 35 % roughness, warm-grey haze from 30 m, strong bloom (threshold 1.1) on the Board's light bar and the fixtures, a high-contrast grade. Final tuning (T-016) below: "Hall look defaults". Neutral tone mapping. |
| **Dusk (PBR, zone 06 concept)**, the default in zone 06 | The Garden Pit at dusk as in its concepts (`images/z06-concept-view1..4_3`): a world-direction sky dome (teal-violet overhead, violet mid, an orange-coral band low toward the sun; colour only), a low warm key from the west-north-west with shadow maps, a cool blue hemisphere fill, the doc's emissive sources (ES-1, WF-6, grow bars, HS-1 pods, RB-12S) brighter with view distance so far lines still read, and a grade with warm highlights and cool shadows. Details below. Neutral tone mapping. |
| **Plaza dusk (PBR, zone 07 concept)**, the default in zone 07 | The Elevator Foot plaza after sunset (`images/z07-concept-view*`): a navy starry sky with streaky clouds and a violet-to-orange band low over the terraces, no sun (a weak pale key from above, no shadows), a lightly cool fill, lamps / Screen / ES-1 as the light, tamed tube and car bloom. Built on dusk. Details below. |
| **Bright (PBR, Apex-style day)** | High-key stylized daylight on the standard PBR materials: a strong warm key, a pale sky-blue hemisphere with a warm floor bounce, a daylight reflection map (blue sky dome, hot sun), airy blue haze from 40 m, a saturated grade with cool shadows and warm highlights. Neutral tone mapping. |
| **Bright toon (Super Mecha Champions-style)** | The same daylight on the toon twins: 2 flat cel tones with a light shadow side, navy ink lines, a white rim on the characters, a pastel lift in the grade. |
| **Airport (PBR, indoor night)** | For indoor spaces with no sun, styled after an airport terminal at night. Even neutral-white light from almost straight above (the downlight field), a bright floor bounce that lights the ceilings and trusses, and rows of hanging linear light fixtures over the open floor. Floors at 50 % roughness reflect them, and the sky outside is a dark night blue. It is about half as bright as the Bright look, so the LED fittings and screens still glow. Neutral tone mapping. |
| **Indoor (PBR, airport light, no fixtures)** | The airport lighting without the hanging fixtures, so every visible light belongs to the model. The overhead light and floor bounce are raised a little (key 1.25, hemisphere 1.0) to make up for the fixtures' light; mean screen brightness is within 1–4 % of Airport in the test views. |
| **Night (PBR, neon)** | Standard PBR materials under a dim blue night: a weak overhead key, a night reflection map (lamp rows, turquoise LED lines, coloured signs) and floors at 60 % roughness for a wet sheen. ACES tone mapping. |
| **Night toon (anime, neon)** | Every standard material is swapped for a `MeshToonMaterial` twin with 3 cel bands (normal maps dropped), plus ink outlines and a cyan rim and flat lift on the characters. Neutral tone mapping. |
| **Original (day blockout)** | The daylight lighting from before, drawn straight to the canvas with no post effects. |

The night looks place 10 pool lights on clusters of emissive geometry (LED lines, lamps, screens, the Board), always the clusters nearest the player, so the fittings cast pools of light. The lights fade in and out as the player moves. The airport and indoor looks use 12 and the hall look 16; in the airport and hall looks they are shared between those clusters and the light fixtures.

Pool lights are not `THREE.PointLight`s: three.js shades every point light for every fragment, and 12 of them cost more than half the frame (airport ran at 71 fps uncapped in v1). They are a loop in the material shader (`poolHook` in `looks.js`): up to 16 view-space positions and colours in uniform arrays, each shaded with the material's own direct-light BRDF and the same inverse-square windowed falloff, skipped where the fragment is outside its range. The image is the same (airport mean luma within 0.5 %), and airport v1 now runs at 153 fps uncapped, hall at 158.

The airport and hall fixtures (`decor.lines`; airport cool white, hall warm white) are generated, not modelled. Per loaded part, the rows run parallel to its walls: the dominant direction of the vertical faces in materials matching `walls` (`turn_deg` turns the rows). Rows are 6 m apart, with a 5 m bar every 6 m along each row, hung 7 m up on two cables. A bar is placed by raycasting against the colliders only where there is a floor near `floor_y`, at least 1.8 m clear of walls and props above head height, a ceiling at least 6 m up over the bar's centre and both ends (so outdoor floors get none), and nothing within 0.6 m of the bar itself; it is skipped where another part's bar is already within a row. Each part's bars are 3 instanced meshes (housing, glowing diffuser, cables), and each bar is a pool light candidate. `floor_y` 0 suits zone 03; zones with other floor heights get no fixtures.

- **bloom**: a mip-chain bloom on the HDR buffer (13-tap downsample, tent upsample). The threshold is a soft knee that passes only the excess over it, and the first downsample is Karis-averaged, so a one-pixel LED line's glow follows its coverage smoothly instead of blinking as the camera moves (which `UnrealBloomPass`'s hard cut did). At night only the emissives glow; in the bright looks, only the hottest highlights.
- **LED pixels**: the Board, signs and screens draw their emissive texture as round LED dots with dark gaps and a slight per-dot shimmer. The dots fade out once they get smaller than about 1.5 px, which avoids moiré.
- **atmosphere**: a grade after tone mapping: cool shadows and pink highlights, lift, saturation, vignette, grain and a chromatic fringe at the edges.
- **ink lines**: outlines from the depth buffer. `1/z` is linear across a plane in screen space, so its second difference picks out creases and silhouettes. The lines fade out between 45 and 140 m.
- **reflections**: wet floor reflections in zone 03 (below). On in the hall, night (PBR), airport and indoor looks (`LOOKS.<id>.reflect`); the other looks have none.
- **air**: steam, light cones, dust motes and a depth haze (below). The hall look (`LOOKS.hall.fx.air`) and, since T-011 of the zone 06 alive pass, the dusk look (`LOOKS.dusk.fx.air`: mist, Mere steam, haze, falls flow, finches; see "Air in zone 06") have settings; in the other looks the toggle stays off.

Floor reflections (`src/reflect.js`, `REFLECT` in `config.js`, T-006 of the zone 03 alive pass): the hall floor is flat at y = 0, so it is a planar mirror. Before the scene, a second camera (the player camera mirrored in the floor and flipped in x, so the winding stays the same) renders the scene at half resolution into a half-float target, with a clip plane 2 cm above the floor so the floor, its flush overlays and everything under it stay out. A floor point lies on the mirror, so it finds its reflection in that image at its own screen position mirrored in x; four dual-filter downsamples give blur levels. The `FLOOR` materials (`floor|vinyl|concrete|tactile`) sample it where they are flat and within 3–10 cm of y = 0, in two layers: the material's own glossy reflection (the look's env map) is replaced by the mirror image, blurred by the material roughness and stretched along screen y (the soft sheen of the dry plate, `base`, `blur`, `streak`), and a water film is laid on top where the T-005 wetness map (`roughnessMap.r` on materials with `userData.wet_tex`) is wet: a sharp mirror weighted by Schlick Fresnel (F0 0.04), so puddles mirror strongly at grazing angles and hardly at all at your feet (`strength`, `f0`, `coat_lod`, `wet_edge`). The normal map's deviation from the flat normal ripples the lookup (`distort`). The pass runs only while the player (or the overview focus) is inside zone 03's bounds + 12 m and that floor is in view; otherwise the floors skip it. The billboard crowd is in the scene, so it is mirrored too; `looks.reflect.addSource(crowd)` (in `main.js`) also tells it when reflections are on (`crowd.setReflection`). Cost: one more scene render at a quarter of the pixels (v1 159 → 119 fps uncapped, v2 183 → 136, g_gates 160 → 131; 1600×900, M2 Pro).

Air (`src/fx.js`, `AIR` in `config.js` as `LOOKS.hall.fx.air`, T-015 of the zone 03 alive pass; `?fx=0` leaves it out entirely): one post pass right after the ink pass. It renders its own small scene at half resolution into a half-float target, testing every fragment by hand against the scene depth (the depth texture of the composer target the scene was just drawn into), then lays a depth haze over the scene and that target over the haze.

- **Steam**: soft particles from every glTF anchor with `extras.fx = "steam"` (the noodle stall's pots, T-013; T-014's wall vents). `gltfmerge.js` keeps such empty nodes as `group.userData.anchors` (world position, up axis, extras) because merging drops the nodes. Per anchor: `kind` (`pot` by default, `vent`: a thinner, slower plume), `radius_m`, and optionally `dir` (a world direction; otherwise the node's up axis). Particles are stateless (position from time and seed in the vertex shader), so `__demo.advance()` shows the same plume as the live loop. A pot's path is raycast once: up to just under the roof over it, along under the roof to its nearest open edge, where a second plume (`spill`) rises free and slows to rest; a vent's steam leaves along its direction for `jet_m` and then rises. Each puff fades out within `soft_m` (0.35 m) in front of whatever is behind it, so steam meets the pillar, roof and counter without a hard line (`?fxsoft=0` draws a hard depth test for comparison). Colour: lit by the look 4× a second, hemisphere + key + the pool light slots + emissive fixtures within 3.5 m (the stall's warm lamps). The crowd's billboards are alpha-tested and write depth, so steam behind a person is hidden and steam in front of one is drawn over it; glass writes no depth, so steam behind glass draws over it.
- **Light cones**: `looks.js` finds the down-facing fixtures of every loaded part (`emissiveSpots`: connected down-facing patches of `lamp_white` / `lamp_warm` no wider than 0.9 m, so linear bars and soffits are skipped): in zone 03 the 175 roof downlights, the Permit Counter's 5 pendants and the Great Board's soffit spots. Each gets an additive truncated cone down to the floor (raycast): narrow and faint (`high_gain`) under the +16 m roof downlights, wider under pendants and soffit spots. The cone is brightest where the shaft faces the camera and fades at its silhouette, when seen along its axis, near the camera, beyond 35–70 m and where it meets geometry. The 160 nearest are drawn (one instanced mesh).
- **Dust**: 8000 points in a 12 m box ahead of the camera, drifting slowly and twinkling, lit only inside the 16 nearest light cones; elsewhere they are invisible.
- **Haze**: `max × (1 − exp(−density × (d − start)))`, a little denser higher up, in the look's warm grey; not on the sky.

None of it is in the main scene, so the planar reflection pass does not draw it. Cost: one 0.5x render of up to ~250 steam quads, 160 cone instances and 8000 points, plus one full-screen composite with a 4-tap joint-bilateral upsample (so half-res steam does not halo over nearer silhouettes): v1 117 → 102 fps uncapped, v2 within run-to-run noise (96–133 fps both ways); 1600×900, M2 Pro. Mean screen luma v1 0.89 / v2 0.97 of the concept with air on (0.83 / 0.91 off).

All the standard materials (except in Original) also get specular anti-aliasing: roughness widens where the shading normal changes quickly across a pixel, which cuts the floor sparkle under the pool lights.

Z-fighting: the zone 03 art pass has LED strips, plates, tactile and paint lines modelled flush with the floor (or 3–4 mm above it), LED strips flush with their panels, and trim flush with the white prop shells; the neighbouring greybox zones' floors also overlap it at the borders. These flickered at a distance, worst on the floor LED strip along the tactile path through the gates, where the bloom made the flicker obvious. Two fixes: the renderer uses a reversed depth buffer (`reversedDepthBuffer`, needs `EXT_clip_control`), which with the looks' 32-bit float depth keeps mm-scale gaps apart; and `DEPTH_BIAS` in `config.js` adds a polygon offset that pushes greybox and base floors / shells back and pulls emissive materials forward, so exactly coplanar overlays still win. A still-camera test (vary only `camera.near`, count pixels that change) went from up to 119k fighting pixels to 0–12 in the test views. The source fix belongs in the Blender export (lift overlays 2–5 mm, cut the greybox floor under the art pass).

All tuning is in `LOOKS` in `config.js`. Measured at 60 fps in headless Chrome on an M2 Pro (1600×900) in all eight looks; uncapped, the hall look runs 152–200 fps in the five zone 03 test views (`blender/art/z03/alive/shoot_alive.mjs --uncapped`). Known gaps: real reflections exist only for the flat zone 03 floor (above) and zone 06's floor at the player's level (T-004); other floors reflect the generic night or sky map; there are no shadow maps, so the sun doesn't cast shadows in the bright looks; and the sky is a screen-space gradient.

URL parameters: `?look=hall|dusk|plaza_dusk|bright|brightToon|airport|indoor|pbr|toon|original|auto` (default: auto, by zone: dusk in 06, plaza_dusk in 07, hall elsewhere), `?capsule=1` (capsule only, no character), `?npcs=0` (no NPCs), `?crowd=0` (no billboard crowd), `?fx=0` (no air pass: steam, light cones, dust, haze), `?fxsoft=0` (steam with a hard depth test), `?spawn=05:X-D` (any spawn id, `link:F`, or a zone id such as `?spawn=06` for its
default point) and `?mode=overview`.

The HUD shows fps, mode, position (city metres), zone id, ground or air, speed, camera
distance, and loaded parts. It also has these controls:

- a look dropdown and six effect toggles: bloom, LED pixels, atmosphere, ink lines, reflections, air (see Lighting looks)
- a spawn dropdown: **Zones** lists the 30 connection points of zones 01–10, with each zone's
  default first; **Links** lists the thresholds of links A–L
- an overview toggle
- a roofs / ceilings toggle: GLB roots with `bc_cat === 'roof'` and `Z<NN>_ceilings`
- a door-leaves toggle: openable parts drawn as ghosts. They never collide.
- a collider wireframe toggle

### Hall look defaults and zone 03 switches (alive pass, T-016)

`LOOKS.hall` (the default look) after the final tuning:
- exposure 1.8, hemisphere cool sky / dim warm ground 2.1, warm key 1.3, neutral tone mapping, bloom threshold 1.1.
- Floor: `floorDiffuse` [1.5, 1.7, 2.0] multiplies only the diffuse light of the floors that carry a wetness map (the zone 03
  steel and paint), and `tint` gives floor_rubber / floor_vest a slightly blue albedo [0.9, 0.97, 1.1]: blue-grey steel, while
  the water film keeps the warm reflections. Greybox floors elsewhere are unchanged.
- Pools: 16 slots; low pools (counter, stall, pod) 7 m / 22, pools hung more than 6 m over the player (`pools.high`, the
  modelled ceiling fixtures) 13 m / 90 so they reach the floor; `pools.near_m` 1.5 (no hot spot on the fitting's own fascia or
  glass); cyan pools at 40 %.
- Generated linear fixtures (`decor`) are warm white in every zone except those listed in `decor.zones_off` (`['03']`, whose
  ceiling is modelled); sites inside an off zone's polygon are dropped even when a neighbouring part's rows reach over it.
- Crowd reflections: the billboards are drawn at `CROWD.reflection.strength` (0.25) in the mirror pass (`crowd.reflectPass`).

Switches: `?crowd=0` (no crowd), HUD **reflections** toggle (or `__demo.looks.setFx('reflect', false)`), HUD **air** toggle /
`?fx=0` (no steam, cones, dust, haze), `?fxsoft=0` (hard-edged steam), `?look=<id>` for the other looks (all 8 load with 0 console
errors).

Performance (T-016 final GLB, `blender/art/z03/alive/shoot_alive.mjs --uncapped`, hall with crowd + reflections + air, 1600×900
headless Chrome, M2 Pro, two runs; keep the display awake while measuring, a sleeping display throttles the GPU 3–5×):

| view | fps uncapped | draw calls frame / scene | triangles frame / scene |
|---|---|---|---|
| v1 | 104.1 / 104.7 | 508 / 243 | 4.72 M / 2.36 M |
| v2 | 116.3 / 117.0 | 294 / 136 | 2.33 M / 1.16 M |
| g_gates | 108.9 / 109.0 | 449 / 217 | 4.11 M / 2.05 M |
| b_island | 101.1 / 100.8 | 503 / 242 | 4.78 M / 2.36 M |
| ceil | 146.3 / 146.2 | 292 / 143 | 2.29 M / 1.19 M |

Capped: 60 fps in every view. zone_03.glb 31.2 MB, 473,797 triangles, 69 merged draw calls, load 0.55–0.72 s (fetch, merge,
BVH). Mean screen luma vs the concepts: v1 0.96 / 0.89 (view1_1 / view1_2), v2 1.08 / 1.05 (view2_1 / view2_2).

### Dusk look and the zone-aware default (zone 06 alive pass, T-002)

`LOOKS.zones = { '06': 'dusk', '07': 'plaza_dusk' }`: while the player (in overview: the point the view centre looks at) is inside zone 06's polygon the
look is `dusk` (zone 07: `plaza_dusk`, see "Plaza dusk" below), elsewhere `LOOKS.default` (`hall`); between zones (on a link) the current look stays. Crossing a boundary on foot eases
the continuous settings (exposure, hemisphere and key colour / intensity / direction, fog, bloom, grade, emissive distance gain) over
`LOOKS.blend_s` (1.2 s, smoothstep); materials, sky and shadows switch at the start of the blend. A teleport or spawn switches at once.
`looks.auto(zone, snap)` / `looks.pin(id)` (`'auto'` un-pins) are the API; `__demo.looks.zoneAuto` tells which mode is on. Zone 07
(the Elevator Foot Plaza in the middle of the pit) has its own look since T-001 of the zone 07 alive pass.

### Plaza dusk (zone 07 alive pass, T-001)

`LOOKS.plaza_dusk` (`PLAZA_DUSK` in `config.js`; decisions D T-001.1-5 in `blender/art/z07/.long-horizon/DECISIONS.md`) lights the
zone 07 concepts (`images/z07-concept-view1_3`, `view2_2`, `view3_2`, `view4_2`): the plaza at the pit floor a little after zone 06's
dusk. It spreads `DUSK` (pools, wet-floor settings, air carry over, so walking 06 -> 07 eases only the continuous settings) and changes:
- **Sky**: a 4096 x 2048 `skyDome` (built once per look and cached) with `gain`, streaky value-noise `clouds` (lit pink low, dark navy
  high) and seeded `stars` above 20 deg; a violet-to-orange band 4-23 deg over the terrace rim, deep navy overhead. `warm.dir` points
  the band's warm side west without a low key. The `plaza` reflection room (navy top, a dim band, grey-blue low walls, cyan lines,
  cool flood pods, the Screen, two warm lamps) is what the Lens glass mirrors (`envBy.glass_lens` 0.9): grey-blue cells, dark lattice.
  `skyDome.overview` (new key, any look may use it) replaces dome keys in overview mode: the drone view's top edge (+6 deg) sees past
  the pit rim to the backdrop mountains, so there the band sits low (orange 1.5-3 deg, violet 3.6, navy from 4.6); the walk views never
  see below the rim and keep the high band. `setMode` swaps the two cached domes.
- **Haze**: `hazeColor` (new key) replaces the air haze colour of the look's `fx.air` without a new air object (plaza_dusk keeps
  dusk's, so the 06 -> 07 walk does not rebuild the mist and finches; the colour is eased in the boundary blend). 0x4a5878: the
  backdrop mountains (GB_snow, 1.4-3.3 km) are only haze at that range and read dark navy instead of zone 06's grey slate.
- **Light**: no sun. A weak pale key from high up (`0xdfe7f4` x 0.6, no shadow maps), a lightly cool hemisphere (`0xa4adc2` x 2.2)
  balanced against the GLB's warmed off-white so the shells read neutral, exposure 2.1, softer bloom (threshold 1.6, knee 1.0).
- **Per-material knobs** (no rebuild needed): `emissiveBoost` (first matching key wins: `Z07A_lamp_white` 0.45 tube battens / truss
  lamps, `Z07A_lamp_warm` 1.2 car cabin / canopies, `Z07A_screen_lcd` 0.85), `emissiveTint`, `emissiveDist` (near 0.7, far 3),
  `keyScale`, `tint` (backdrop mountains `GB_snow` near black, the wing hex glazing `Z07A_glass_hex` [1.1, 0.97, 0.88]), `envBy`
  (material-name substring -> x reflection map; new, every other look has none), `alphaBy` (new: material-name substring -> x the
  material's alpha, capped at 1, by a shader hook only on materials some look names; `Z07A_glass_hex` x4 turns the ~0.2 alpha glazing
  cells into grey-blue glass, so the dusk band through the zone 06 Lens no longer shows as a pink band in the gates view), `poolTint`
  (amber warm pools, cool-white pools for white fittings, softer cyan).
- **Floors**: `floorDiffuse` [0.68, 0.62, 0.56] and `envBy.terrazzo` 0.35 keep the terrazzo a neutral cool white (an up-facing floor
  sees only the hemi's sky colour); re-measured with the mirror pass (T-002) and kept.
- Numbers (T-001b, zone_07.glb from T-005): luma / concept apron 0.94, gates 1.10, screen 0.96, overview 0.97; 115-129 fps uncapped
  at load 5.3 (greybox control 155-164); zone 03 and zone 06 shots unchanged.

### Mirror terrazzo and the Reflecting Pool (zone 07 alive pass, T-002)

Decisions D T-002.1-4 in `blender/art/z07/.long-horizon/DECISIONS.md`.
- `REFLECT.zones['07'] = { planes: [-6] }`: while the zone under the focus is 07 the planar pass mirrors at the plaza level (plaza,
  vestibule, platform, lounge, the pool at -6.05); the -10 basement and the +6 catwalk get none (the camera under -6 skips the pass).
- `PLAZA_DUSK.reflect`: dusk's wet-floor settings with `f0` 0.12 (the polished terrazzo's ORM.R = 1 makes the whole floor a Fresnel
  coat), `coat_lod` 0.3, streaks 0.6 over 0.22 uv x1.6, `fade_m` [90, 180] (the overview camera is 40-90 m from the floor).
- `poolFloorSpec` (new look key, default 1): x the pool lights' specular on floor materials only. plaza_dusk 0.1: the cyan pools
  0.6 m over the ES-1 floor strips drew hot spots on the mirror floor beside the pool; the mirror shows the strips themselves.
- `REFLECT.water.by` (new): material name -> water keys over the defaults and the look's `reflect.water`, on that material alone
  (its own uniforms). `Z07A_water`: no glow, no ripples, `f0` 0.25, sharp, `replace` 1 (a black still pool), and the new
  `tilt_deg` / `depth_m` keys: a stylised mirror whose normal leans 16 deg toward the viewer, the point 10 m along the tilted
  reflection mirrored in the plane and looked up in the planar image (`uReflVP`). A level mirror at a 2 m eye height shows only what
  stands under ~1 m at the Screen's range; tilted, the pool carries The Screen as the screen concept paints it. Zone 06's Mere keeps
  the shared uniforms.

Lamps and the Screen (zone 07 alive pass T-003, D T-003.1-8), all inert unless a look sets them:
- `pools.fixed` [{ at, color, distance_m, intensity }]: pool-light candidates at fixed positions beside the emissive clusters, with
  their own colour, range and power; `pools.fixed_bias` (x their distance when the nearest `count` are chosen), `pools.skip_cool`
  (cool emissive clusters get no pool: no cyan halos round ES-1 / WF-6 / the Screen), `pools.skip_near_fixed_m` (a cluster that close
  to a fixed pool is the same source). plaza_dusk: the 8 banner-mast flood pods, both Comfort Ring benches, the HD-1 pair, the
  kiosk, the survey beacon and the Screen's blue-white wash; T-010: the six root-fin CB-3C (5000 K, 1 m out, F135 / F180 swung into the
  bay between them so the root face the screen camera sees is lit).
- `poolDecals` [{ at, r_m, color, gain, lift }]: cheap fake floor pools, one instanced draw (`look_pool_decals`) of discs 3 cm over the
  floor that multiply the shaded floor by the lamp's tint and, with `lift` (0-1, default 0), brighten it x (1 + lift x falloff)
  (a 2x-multiply blend: a tint alone only darkened the mirror floor's reflections to brown); face up, so the mirror pass culls them.
  plaza_dusk (T-003 attempt 2, D T-003.7): golden r 8 m pools round all 8 mast feet, the benches, HD-1, the kiosk, the beacon,
  the 9 CB-3C (5000 K) and the Screen's blue-white wash (r 16 m, 12 m out along its face normal: the screen view's foreground).
- `lampGlows` [{ at, r_m, color, gain }] (T-003 attempt 2): soft additive halos round small warm lamps, one instanced draw
  (`look_lamp_glows`) of camera-facing quads; they face whichever camera draws them, so the mirror pass doubles each halo and the
  streak pass smears it into the lamp's warm floor reflection; `lampGlowFade` [near, far] m (default [6, 16]) fades a halo out near
  the camera so a lamp beside the player does not fog its own wall. plaza_dusk: the 8 flood pods, both canopies, HD-1, kiosk, beacon,
  and (T-010) the 9 CB-3C lenses (6 root fins, 3 on the wing wall): 23 of the 24 slots used.
- plaza_dusk `farGlow.Z07A_glass_hex` (T-010): the wing's hex glazing a faint warm-white glow fading in from 18 to 34 m (none from inside
  the vestibule, so the gates view's grey-blue band holds).
- T-009 (integration, D T-009.1-3): the lamp halos sized to the concepts' glints (mast flood pods r 1.0 m, CB-3C lenses r 0.35 m);
  zone 06 seen from the plaza through plaza_dusk keys only (zone 06 art and its own dusk look untouched): `emissiveBoost.Z06A_lamp_warm` 5,
  `emissiveTint.Z06A_lamp_white` [1, 0.8, 0.55] (its lamps golden), `emissiveBoost.Z06A_led_turq` 0.75 (the tier ES-1 rails keep their
  turquoise under the neutral haze); the sky band warmer (orange 4-9 deg, salmon 13, rose 18). Measured (A/shots/alive_T-009/perf.json):
  luma / concept 0.96 / 1.02 / 1.05 / 1.09, warm share 0.65 / 0.87 / 0.52 / 0.54x (short where the concepts paint zone 06 lights and floor
  streaks that no data source has), uncapped fps 85.6-99.8 at load 7 with zone 06 art and the zone 07 crowd.
- The Screen is `Z07A_screens_lcd`: the shared `screens` LED-dot path, with its own pitch key `Z07A_screens` (12 texels, ~2 px cells
  from the plaza) ahead of `screens` in `led.pitch` and its own boost.

`LOOKS.dusk` (`config.js`; decisions D T-002.1-6 in `blender/art/z06/.long-horizon/DECISIONS.md`):
- **Sky** (`skyDome`): an equirect texture made from elevation stops (dark below the horizon, orange-coral 0-5 deg, mauve and violet to
  35 deg, slate-teal overhead); within `warm.deg` of the horizon it is warmed and brightened toward the key's azimuth and cooled
  opposite. Colour only: no clouds, mountains or trees. It shows through the Lens, the Tether opening and the greenhouse glazing.
- **Key**: warm orange (0xff8a28 x 3.4) from bearing 285 at 35 deg, with **shadow maps** (`shadow`: PCF 2048 px over a 90 m box that
  follows the focus, snapped to texels; `intensity` 0.75 leaves a quarter of the key in shadow). Casters are the modelled art only:
  roof-layer meshes (Lens, louvres, roof deck), transparent, emissive and greybox `GB_*` meshes do not cast; everything receives.
  Under the reversed depth buffer the shadow bias sign is flipped (a conventional negative bias self-shadows every surface).
  `keyScale` multiplies the key per material (`roof`: roof-layer meshes x 0.15, so the low sun does not light the louvre field from the
  side; frosted glass x 0.2). Fill: hemisphere 0x6e98b8 / 0x4e4c50 x 2.8; exposure 2.25.
- **Emissives**: `emissiveBoost` (ES-1 `led_turq` 2.2, HS-1 `lamp_warm` 2.6, grow bars `lamp_white` 1.5, RB-12S `beacon_amber` 1.8)
  and `emissiveDist`: emissive x mix(0.75, 4, smoothstep(8, 70 m, view distance)), so near rails stay crisp under the bloom
  (threshold 1.2) and one-pixel strips across the pit still glow. `farGlow` gives the greenhouse glass (`glass_hex`) a white-green glow
  that fades in beyond 30-70 m (the far greenhouses read lit, the one you stand in does not). Pools: 16 slots; white fittings (grow
  bars) get white-green pools (`poolTint.neutral`), only the warm fittings (HS-1, RB-12S) warm ones. No generated fixtures (`decor`).
- **Grade**: shadows 0x18304a, highlights 0xffd080, split 0.22, saturation 1.2, contrast 1.1. Fog cool violet-teal from 45 m.
- **Look-level holds until the material tickets**: `tint` pavers x 0.33 (the cream pavers would put tree_cafe 23 % over the concept;
  T-003 replaces this with the wet paver material) and frosted glass a cool blue. Reflections since T-004 (below); no air yet.

Measured (zone 06 alive views, 1600x900 uncapped, `blender/art/z06/alive/baseline/perf.json` "T-002"): mean luma / concept
street1 1.01, street2 0.89, prow 0.92, tree_cafe 1.10; warm share 0.13-0.31; 105-116 fps (hall in the same session 111-118 fps).
Zone 03 in its default hall look is unchanged (same shots within run-to-run noise, same walk result).

### Reflections (zone 06) and water (zone 06 alive pass, T-004)

Floor reflections in zone 06 reuse the zone 03 planar pass (`src/reflect.js`, one extra scene render at a quarter of the
pixels). The pit has floors on five levels, so the mirror plane moves: while the zone under the player (or the overview
focus) is 06, the plane is the entry of `REFLECT.zones['06'].planes` (+8 Prow / T1, +5, +2, -2, -6 pit floor) nearest
the focus height. Floors on the player's level reflect; the others keep the env map. Floors are the `FLOOR` names as
before plus the GLB materials tagged `extras.floor` / `extras.wet_tex` (T-003: pavers, rubber_grey, grating_deck,
chequer), except `REFLECT.floorSkip` (soil, moss, lawn, rock); the wetness map (`ORM.R`) masks the water film as in
zone 03 (`looks.js` `isFloor`). New `LOOKS.<id>.reflect` keys (all off by default, so zone 03 is unchanged):
- `coat_streak` 0..1, `streak_len`, `streak_gain`: one more quarter-resolution pass smears the first blur level along
  screen y (25 taps, mostly toward the viewer), and the sharp water film is mixed with it: lights run into the long
  vertical streaks of the concepts (dusk 0.6 / 0.18 uv / x1.8).
- `fade_m` [start, end]: reflections fade out with view distance (dusk 40-80 m).
- `wet`: material-name substring -> [scale, offset] on its wetness map (dusk: `grating_deck` x1.6 + 0.25, the Prow
  grating's map is mostly dry).
Dusk also sets `floorDiffuse` [0.72, 0.86, 1.05]: the low orange key no longer turns the wet grey floors pink-orange.
The mirror pass reuses the key's shadow map from the last main render (`hooks.shadowReady`; it is not redrawn).

Water (`patchWater`, on `REFLECT.water.materials`: the Warm Mere at -6.5 and the Heat Run at -6.3): flat water within
`band_m` (0.7 m) of the mirror plane takes the same image as the floors; at the pit level the plane is -6, half a metre
over the water, so the falls and walls are offset by about a metre in the mirror, which the ripples hide. Five travelling
waves in world xz tilt the normal (`ripple_f`, `ripple_tilt`, `ripple_speed`), which moves the lookup (`distort`) and the
Schlick Fresnel (`f0`, `strength`); `replace` is the share of the water's own colour the mirror takes over (0.5 keeps the
turquoise under the reflection); `glow` x `glow_i` is a turquoise underwater glow (x (1 - Fresnel), with a slow caustic
shimmer). Without the pass (other levels, looks without `reflect`) only the glow and ripples are added to the material's
own env reflection. Defaults in `REFLECT.water`, per look in `LOOKS.<id>.reflect.water` (dusk `glow_i` 1.2).

Water is not walkable (`WATER` in `config.js`, `gltfmerge.js` `waterWalls`; decision D T-004.1 in
`blender/art/z06/.long-horizon/DECISIONS.md`): meshes in `WATER.materials` (`Z<nn>A_water`, `_water_edge`) render as
before but leave the collider, and invisible wall quads are added to the collider where open water meets anything
walkable. A 0.25 m grid over the flat water: a cell is open water when the water covers its centre and no collider surface
lies within `solid_m` (0.25 m below to 0.8 m above the water; the beds are 0.4 m down, the boardwalk, kerbs and stepping
stones count as solid). The open water shrinks by `erode_m` (the player radius, so the capsule still rests on the edge it
is stopped at), pockets under `pocket_m2` and the water within `island_m` of a stone-sized island (`island_m2`) are shut,
and the shut cells keep an invisible floor at the water surface, so the two stepping-stone crossings of the Heat Run walk
as before. Walls run from 0.6 m under to 2.6 m over the water (over a jump from the 0.5 m kerb top). The player is stopped
at the kerb, the boardwalk edge or the bank and cannot get into the water, so nothing traps. Zone 06: 2,600 wall quads,
built in about 130 ms at load (`level.log` `waterWallQuads`, `waterWallMs`; `group.userData.waterWalls` holds the
segments). The greybox `GB_water` stays walkable. Test: `blender/art/z06/alive/walk_z06.mjs` routes `mere_kerb`,
`mere_tip`, `boardwalk_side`, `heatrun_block` (`"expect": "blocked"`: walk and jump into the water, must stop short and
walk back out) and `heatrun_stones`, `heatrun_stones2`.

Measured (`blender/art/z06/alive/baseline/perf.json` "T-004", 1600x900 uncapped, load ~5): mean luma / concept street1
1.00, street2 0.91, prow 1.06, tree_cafe 1.13; dusk 87-95 fps in the four views (hall in the same session 92-101).
Zone 03 is unchanged (shots within run-to-run noise with `&crowd=0`, same walk result, `check_reflect.mjs` passes).

### Air in zone 06 (zone 06 alive pass, T-011)

`LOOKS.dusk.fx.air` (`AIR_DUSK` in `config.js`; decisions D T-011.1-3 in `blender/art/z06/.long-horizon/DECISIONS.md`) runs
the zone 03 air pass (`src/fx.js`, above) with zone 06's sources and no light cones or dust (the pit has no downlights).
It exists only in the dusk look, so zone 03 in the hall look is unchanged (`AIR` keeps every old default).
- **Mist** from every GLB anchor with `extras.fx = "mist"` (47: the 41 GH-2 / GH-1 / GH-3 trough and sill nozzles of
  T-007 and the six falls anchors). `steam.anchors` maps an anchor tag to its default kind; `extras.kind`, then
  `<fx>_<extras.stage>` pick a more specific one: `nozzle` (a jet along `extras.dir` for `extras.len_m` x `jet_scale`,
  then `drift_m` on along its heading, sinking by `sink`, so the mist hangs over the crops; `down` lets a jet point
  down), `mist_top` / `mist_base` (spray clouds at the hood lips and the plunge pools; `free`: straight up, no roof
  search). New anchors from a rebuilt GLB are picked up with no code change.
- **Steam off the water**: `steam.water` samples the up-facing triangles of `Z<nn>A_water` (the Warm Mere and the Heat
  Run) at a 7 m minimum spacing (seeded, at most 110; 82 today) and puts a low `pool` wisp emitter on each. `steam.far`
  [40, 170, 3] thickens puffs with distance (the grazing path through a steam layer), so the Mere still reads from the
  Prow; `range_m` per kind keeps far emitters on (pool 260 m, falls 220-240 m, nozzles 60 m).
- **Haze**: cool slate (0x58687c) from 12 m, density 0.007, at most 0.22, a little denser higher up: the far side of the
  pit softens and long aisles end in a pale glow.
- **Falls flow**: the textures of `Z<nn>A_water_falls` (colour and normal map, v runs down the fall) scroll down at
  0.45 uv/s (2.7 m/s; texture offset only).
- **Finches** (`Finches` in `fx.js`): 2 x 2 atlas `public/fx/finch_z06.webp` (spread, perched, folded, pecking; cut from
  `blender/art/z06/alive/concept/finch.png` by `blender/art/z06/alive/sprites/finch_atlas.py`), one instanced mesh in the
  main scene (depth-tested, full resolution; hidden with the air toggle). Flocks in config (city metres): the Grove
  (9 over the tree tops), the First Tree (16, 12 perched 1.3 m outside its collider crown hull), the GH-2 vault (7, four
  perched on spots on the white irrigation pipe and the sill rail, which the collider leaves out). Fliers loop round
  their flock in bounding flight (wing beats, then a folded glide) and face their screen heading; a bird is never under
  `min_px` (22 px) on screen, so far flocks read as in the concept. Lit like the crowd (hemisphere + a little key).

Measured (`blender/art/z06/alive/baseline/perf.json` "T-011", T-009's interim GLB 744,495 tris, 1600x900 uncapped, load
7-8 with a Blender build running): mean luma / concept street1 0.96, street2 0.97, prow 1.02, tree_cafe 1.12 (0.90 / 0.91
/ 0.99 / 1.10 without air); dusk with air 69-84 fps (`?fx=0` 77-83, greybox control 128-144 in the same session).
Air costs about 6 fps (one half-resolution render of up to ~1,600 puffs plus the composite). Zone 03: shots within
run-to-run noise, same walk result.

### Air in zone 07 (zone 07 alive pass, T-008)

`LOOKS.plaza_dusk.airLook` (config.js; decisions D T-008.1-4 in `blender/art/z07/.long-horizon/DECISIONS.md`): per-look
settings over dusk's shared `fx.air` object, applied by `Air.setLook` (`src/fx.js`) and eased by the 1.2 s boundary blend,
so the 06 -> 07 walk rebuilds no mist or finches. Looks without `airLook` (zone 03's hall, zone 06's dusk) are unchanged
(`AIR` / `AIR_DUSK` untouched; the composite's new branches are off when the glow gain and the hall volume are 0).
- **Haze**: from 30 m (the plaza stays crisp), density 0.01, at most 0.28, x 1.4 higher up, in a neutral light grey
  (`haze.color` 0x7c7e86 since T-009; T-008's grey-blue 0x6a7894 turned the far zone 06 terraces haze-blue where the concepts paint them neutral) that turns into the look's navy `hazeColor` x 0.73 between 600 and 1400 m, so the far terraces
  and the Lens field soften to the concepts' paler, less saturated tiers while the backdrop mountains keep their navy.
- **Glow**: bright saturated pixels (the far ES-1 rails, lamps) are not hazed and gain (keep - 1) x haze (keep 10), so the
  rails still read as glowing lines (overview turquoise 0.59 x the concept, 0.42 x without); warm lamps over 1.2 (linear)
  add 4 x haze, which the bloom after the air pass turns into a halo round the far lamps.
- **Hall**: a haze volume over the boarding platform, cradle and car beyond the G-7C gate line (world box x 603-617.5,
  y -10..2, z 391-409; max 0.13, 0.12 / m, 0x8a96aa) by the length of the view ray inside it.
- **skipWater**: the `steam.water` wisps on `Z07A_water` stay off in this look (the Reflecting Pool is a still mirror); the
  Mere's 82 emitters are unchanged.
- **Beacons** (`Beacons` in `fx.js`): the RB-12S portal pair turns. `gltfmerge.js` keeps the GLB nodes named by
  `FX_ANCHORS` (config.js, `/^Z07_BL-RB12S-P[NS]$/`) as anchors; one instanced draw (+1 in the mirror) of an amber flare
  per beacon that flashes as each of its 2 beams faces the camera, plus the two beam shafts sweeping round at 40 rpm;
  `__demo.air.beacons.stats()` gives each beacon's beam bearing. The drum geometry stays merged (a few pixels at the apron).

Measured (T-008, `blender/art/z07/.long-horizon/evidence/T-008_measures.txt`, load 6.8-8.3 with another ticket shooting):
fps uncapped 75.6-100.2 (T-008 start src 71.2-98.8, greybox 99.9-154), +2 draw calls; luma / concept 0.95 / 1.09 / 1.05 /
1.07 (apron / gates / screen / overview, zone 07 crowd in); zones 03 and 06 within run-to-run noise.

## Coordinates

The app uses city metres as they are, with no recentering. X points east, Y up and Z
south, which is plan y (see `../build/README.md`). The OBJ and GLB files load at their
true positions, and spawn points use the same frame.

## Files

| File | What |
|---|---|
| `src/config.js` | Player numbers from `../master/master.json` → `build.player` (height, radius, eye, step, slope, jump), speeds, gravity, camera tuning, and zone footprints |
| `src/level.js` | Loads OBJ / GLB parts listed in `public/levels.json` (at most 2 at a time) and builds one BVH collider per part. Streams parts by distance to their zone footprint, with hysteresis (`load_margin_m` 250 / `unload_margin_m` 400). A part with `lod` has a near and a far version; only the most detailed loaded one is drawn and collides, and the near one is only dropped once the far one is in, so the part never blinks out. Parts with no `zone` and no `bounds` (site, drum, tether) always load. Also has the roof and door toggles, collider wireframe, raycast, clearance, zone lookup, and per-part load timings in `level.log` |
| `src/gltfmerge.js` | Flattens a T-021 GLB (up to 12k mesh nodes) into one merged mesh per material × layer, about 16 draw calls per zone, plus one world-space collider geometry. Layers: `solid`, `roof` (bc_cat roof), `open` (`userData.bc_openable` and descendants, left out of the collider and hidden by default) and `backdrop` (`backdrop_names`: TETHER_upper, SITE_mountains / valley / river, left out of the collider and drawn without fog, so the upper tether is its own far LOD). GB_glass is drawn at 35 % opacity. Empty nodes with glTF extras `fx` or `seat` are kept as `group.userData.anchors`. Nodes with glTF extras `nocollide: true` (and their descendants) render as usual but stay out of the collider (zone 06's fill plants and cafe pendant pods); GLBs without the extra are unaffected. Water materials (`WATER` in `config.js`) also stay out of it, and `waterWalls` adds invisible walls round open water (see "Reflections (zone 06) and water") |
| `src/spawns.js` | Builds the spawn list from `manifest.json` (`spawns[NN].points`, `links[A..L]`) |
| `src/flycam.js` | Overview free-fly camera. Streaming follows the ground point at the view centre |
| `src/character.js` | Fah on top of the capsule: loads the GLB into the player group and runs an `AnimationMixer`. Idle / Walk / Run blend by horizontal speed, with weights eased over `blendTime`. Walk and run play at speed ÷ clip ground speed, clamped to 0.6–1.6×. `Jump` plays once on take-off (vertical speed > 1 m/s) and holds its last frame. A fall shows that pose only after 0.15 s in the air, so kerbs and stair edges do not flash it. Fades with the capsule when the boom pulls in under 1 m. Tuning is in `CHARACTER` in `config.js` |
| `src/npcs.js` | Ambient NPCs from `public/npcs.json`. Each is a `SkeletonUtils` clone with its own `AnimationMixer`; the clips are shared. Behaviours: `idle` (plays Victory now and then), `walk` (closed loop, clip rate = speed ÷ clip ground speed, pauses at corners, waits while the player or another NPC is in the way), `greeter` (turns toward the player, waves once on approach). Each NPC stands on the floor with one downward ray, never touches the colliders, and is hidden and frozen beyond 90 m. The player is pushed out of NPC footprints. BeeBobo screen faces are swapped per bot (4 shared materials) |
| `src/crowd.js` | The billboard crowd: one `InstancedMesh` of Y-axis billboards plus one of blob shadows, groups from `public/crowd.json` (see [Crowd](#crowd-zone-03)). Tuning is in `CROWD` in `config.js` |
| `public/crowd.json`, `public/crowd/` | Crowd groups in city metres; the runtime sprite atlas (`crowd_atlas.webp` 2048², 1.4 MB, + `crowd_atlas.json`) |
| `public/npcs.json` | NPC models (url, radius, height, walk clip speed, faces) and placements in city metres `[x, z]`: `pos` + `look_at`, or a walk `path` |
| `src/player.js` | The capsule controller: segment-vs-triangle shapecast push-out, slope limit (35°), edge step-up (≤ 0.3 m), ground snap, and constant-gravity jump |
| `src/camera.js` | Third-person boom with the pivot at eye height (1.6 m). Pulls in using 5 probe rays plus a closest-point clearance pass |
| `src/looks.js` | Lighting looks: per-look lights, fog, sky and env map; material switching (PBR in place, toon twins); emissive-cluster pool lights (drawn by a shader loop, not scene lights); the airport / hall light fixtures; LED dot-matrix and character rim shader hooks; the post chain (MSAA HDR render, ink, bloom, output, grade) |
| `src/fx.js` | Air (T-015, zone 06 T-011): steam from the GLB's `extras.fx = "steam"` / `"mist"` anchors and off the water surfaces, light cones under down-facing fixtures, dust motes and a depth haze, in one post pass (`AirPass`) inserted after the ink pass by `looks.attachAir`; the falls' texture scroll and the finch billboards (`Finches`, main scene). Tuning in `LOOKS.hall.fx.air` (`AIR`) and `LOOKS.dusk.fx.air` (`AIR_DUSK`) in `config.js` |
| `public/fx/finch_z06.webp` | Finch atlas (2 x 2 poses, 256², 22 KB), cut from `blender/art/z06/alive/concept/finch.png` by `blender/art/z06/alive/sprites/finch_atlas.py` |
| `src/reflect.js` | Wet floor reflections for zones 03 and 06: the mirrored-camera pass (plane per zone / level), its blur levels and streak image, the floor shader patch (`patchFloor`) applied by `looks.js` to the floor materials, and the water patch (`patchWater`). Tuning in `REFLECT` and `LOOKS.<id>.reflect` in `config.js` |
| `src/hud.js` | Dev HUD |
| `src/main.js` | Setup, input, frame loop, and the `window.__demo` test hooks |
| `public/levels.json` | The level part list (10 zone GLBs plus site / drum / tether), `manifest` url, margins, `backdrop_names` |
| `WALK-TEST.md` | T-023 browser walk test: links A–L, zone spawns, fps, load times |

### `/city/` route

`vite.config.js` serves the whole `central-city/` folder read-only under `/city/`, in both
`dev` and `preview`. Level files stay where the pipeline writes them and are not copied
into `public/`, so a re-export in Blender shows up on reload. `public/levels.json` points
at `/city/blender/export/zone_NN.glb`. Give a part a `zone` (master.json footprint) or a
`bounds` object `{minX,maxX,minZ,maxZ}` to stream it; leave both out and it always loads.
Optional keys: `roof_pattern` and `nocollide_pattern` (regex on OBJ mesh names) and
`backdrop_names` (GLB node names that never collide).
Per part, `lod: { near_m, out_m, far_url? }` makes `url` the near version (loaded within
`near_m` of the footprint, dropped past `out_m`) and `far_url` (default `greybox_url`) the
stand-in beyond, streamed by the global margins.

The T-021 GLBs need no decoders: there is no compression and no GPU instancing. The OBJ path
still expands `EXT_mesh_gpu_instancing` into its collider, and meshopt decoding is wired
into the loader. The GLB merge path (`gltfmerge.js`) does not expand `InstancedMesh`.
Draco is not wired in.

## Test hooks (`window.__demo`)

- `player.position` / `player.velocity`: live `THREE.Vector3`; `player.onGround`
- `character` (`state`: idle / walk / run / jump, `weights`, `actions`), `characterReady`: a promise for the
  loaded `Character`, or `null` with `?capsule=1` or after a load failure
- `npcs` (`list` of NPCs with `def`, `position`, `current` action), `npcsReady`: a promise for the loaded `Npcs`,
  or `null` with `?npcs=0` or after a load failure
- `crowd` (`count`, `drawn`, `people`, `groups`, `check()`, `inView(camera)`, `setEnabled(on)`, `reflectables`,
  `setReflection(on, strength)`), `crowdReady`: a promise for the loaded `Crowd`, or `null` with `?crowd=0` or
  after a load failure
- `zone`: the zone id under the player; `spawns`
- `spawn(id)` (async; a spawn id or a zone id), `teleport([x, floorY, z], yawRad)` (async; loads
  the parts within 30 m first), `settle()` (async; waits for everything in the load radius)
- `setMode('walk' | 'overview')`, `mode`, `fly` (position; `fly.home()`)
- `air` (null with `?fx=0`): `stats()` (emitters by kind with their raycast legs, particles, cones, dust), `cfg`, `configure(cfg)`, `time`
- `looks`: `set(id)`, `setFx('bloom' | 'led' | 'grade' | 'ink' | 'reflect' | 'air', on)`, `id`, `fx`, `slots` (pool light records: position, colour, intensity, distance),
  `reflect` (the floor reflection pass: `active` = it ran last frame, `inZone`, `planeY` / `site` (the mirror plane and zone),
  `stats.ms`, `addSource(src)`, `set(cfg, on)` to try reflect settings live), `zoneId` (the zone the reflections follow)
- `snapshot()`: renders one frame and resolves to a PNG `Blob` of the canvas
- `fps()`: the HUD fps counter
- `advance(seconds, fps = 60, onStep)`: steps the simulation in fixed frames. Use it from
  automation, because a hidden tab pauses `requestAnimationFrame`.
- `cameraCheck()`: returns `{ distance, clearance, lineOfSight, inside }`
- `cam.yaw` / `cam.setPitch(rad)`, `level.raycast(origin, dir, far)`, `level.clearance(point)`
- Keys: `window.dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyW' }))`

## Crowd (zone 03)

`src/crowd.js` draws the zone 03 crowd from the T-007 sprite atlas in one draw call (plus one for the blob
shadows): an `InstancedMesh` of quads that turn about Y to face the camera, alpha-tested with
alpha-to-coverage and depth-writing, with per-instance position, size, pivot offset, lean and atlas rect in
instanced attributes. Per frame each person gets a sprite: walkers front or back by the angle between their
heading and the camera (with hysteresis), standing people front / ¾ (mirrored for the other side) / back,
seated people front. Walk frames advance with the distance walked (`CROWD.walk.cycle_m` per 4-frame cycle);
frames 2 and 3 are drawn mirrored so the legs swap, except for one-sided luggage (`noMirror`). The sprites
are `MeshBasicMaterial` (the looks leave them alone) tinted per person on the CPU from the look: hemisphere +
key as the ambient plus every lit pool light (`looks.slots`) by inverse-square falloff, darkened toward the
feet in the shader. People dither out between 70 and 80 m; each stands on the floor with one downward ray
(again after every 0.4 m walked; a few are re-checked every frame for LOD swaps). The player walks through
them; walkers sidestep or stop for the player.

`public/crowd.json` holds the groups (all in city metres, `y` = the floor level, `ids` = atlas identities
by unique prefix, `enabled: false` = an anchor for a later ticket):

| type | fields | behaviour |
|---|---|---|
| `queue` | `line` (head first), `toward`, `count`, `spacing_m`, `jitter_m`, `serve_s` | the head is served now and then (turns, fades out), the rest walk up one place, a newcomer fades in at the tail |
| `walk` | `path`, `mode` (`loop` / `pingpong` / `fade`), `count`, `speed`, `lane_m`, `both`, `sidestep_m`, `pause_s` | walk the path (fade: in at the start, out at the end, back as someone new); slow behind the person ahead in the same lane; sidestep / stop for the player |
| `stand` | `center` + `radius` + `count`, or `spots` `[[x, z, yaw_deg]]`; `face` (`[x, z]` or `'center'`), `face_jitter_deg` | idle sway, an occasional turn |
| `sit` | `seats` `[[x, z, yaw_deg]]` = the feet, in front of the seat | still, faint sway |
| `rail` | `line`, `side` (`left` / `right` of the line), `count`, `back_m`, `depth_m`, `min_gap_m` | stand behind the balustrade looking across it |

Current layout (178 people): three queues at the Permit Counter windows, people at the PP-4 presses and
waiting near the counter, two queues in the belt lanes at the gate line, travellers from Pressure Door W-3
through the gates into the nave and to the Avenue, four lanes along the nave and two flows to the escalator
foot, a Ram Court loop, standing groups at Board Island and around the hall, five seated at the WS-3D bench,
two on the vestibule perches, 14 at the +8 gallery rail and 6 walking the gallery. Anchors: `pc_staff`
(waist-up clerks for T-010) and `stall_stools` (T-013). Reflections (T-006): draw `crowd.reflectables` in
the reflection pass; `crowd.reflection` holds `{ enabled, strength }` (`CROWD.reflection`).

Checks: `node blender/art/z03/alive/check_crowd.mjs` (from `central-city/`) prints the count, the feet check
(every person against a fresh floor ray and the group's level, 5 cm), the path check (every walk path and
queue line as horizontal rays at 0.3 / 1.0 / 1.6 m on the centre, lane edges and sidestep: hits = walls or
props) and the people in view per test view. The atlas copy is rebuilt by
`python3 blender/art/z03/alive/sprites/export_runtime.py` after the T-007 atlas changes.

### Zone 06 (zone 06 alive pass, T-006)

The Crowd main.js creates is zone 03's and stays as it was (`public/crowd.json`, `crowd/crowd_atlas.*`). Every entry of
`CROWD.zones` in `config.js` adds a child crowd, `crowd.zones['06']`, with its own groups file `public/crowd_z06.json`,
atlas `public/crowd/crowd_atlas_z06.{webp,json}` (the T-005 sprites; rebuilt by
`python3 blender/art/z06/alive/sprites/export_runtime.py`) and its own billboard + blob meshes (2 draw calls; a zone with
nobody drawn hides them, so the crowd stays within 4 calls). The file's `settings` override `CROWD` for that zone
(people dither out between 140 and 155 m: the pit is 240 m across; walk frames mirror for every z06 walker). `update`,
`setEnabled` and the reflection hooks reach the children; `check()` / `inView()` stay per zone.

Points come from the art GLB, not from coordinates: `blender/scripts/art_z06/z06_anchors.py` (last in `BUILDERS`) writes
one empty per point, `a06_anchor_crowd-<group>-<k>` with node extras `{fx: 'crowd', crowd, k, role, type, yaw}`
(`fx` so that `gltfmerge.js` keeps them in `group.userData.anchors`, D T-006.1); a group in `crowd_z06.json` names them
with `anchor` and gets its line / path / spots / seats in `k` order, its floor level per point (the anchor height = the
floor the collider has under it) and `yaw` (degrees) on spots and seats; the `role: 'face'` anchor is the queue's
`toward` / the stand group's `face`. The zone 06 crowd builds once the art part of zone 06 is loaded
(`crowd.zones['06'].ready`); with `?greybox=1` it has no anchors and stays empty. `?crowd_anchors=<url>` reads the same
anchor list as JSON (`z06_anchors.dump()`), for layout work without a GLB rebuild. The builder logs, per group, the floor
under every point, the clearance and, for everyone who does not walk, the distance to every walk route of
`alive/walk_routes.json` (at least 0.7 m, else `BLOCKS ROUTE`).

New in `crowd.js` for it: type `work` (spots facing a task, small turns, a little more sway: harvest, tag tying), seated
identities with a `back` view show it from behind (drawn `CROWD.seat.back_m` = 0.5 m behind the feet, over the seat;
zone 03's seated sprites have no back view and draw as before), and per-point levels on paths and lines.

Layout: 103 people in 31 groups on 150 anchors, placed where the four dusk concepts paint them (each group's `note` in
`crowd_z06.json` names its view and GAPS row): the Grow-Wheel harvest pair, its queue, a family in front of it, a
gardener at the inner troughs and GH-2 commuters on the aisle's east lane, the part of the aisle street1 sees right of the
player (street1, D T-006.4); the Sluice Clock engineer, a barrow gardener, a kid at the water's edge, Shore Walk
strollers, Boardwalk and falls platform visitors (street2); Telltale crew, rail visitors, a crate carrier and a commuter from link E (prow); Tree Island bench
sitters (backs to the camera), a time-punch queue at the WS-3D pillar (D T-006.2), wish-tag crew, the cafe's HD-1 queue,
stools and tea drinkers, running kids, commuters and a barrow gardener (tree_cafe); plus a Pool Walk loop and Grove Path
walkers. Checks: `node blender/art/z06/alive/check_crowd_z06.mjs` (from `central-city/`): count, feet against a fresh floor
ray, walk paths / queue lines as rays (centre, lane edges and the sidestep edge at 0.3 / 1.0 / 1.6 m), the walk-route
clearance, and people in view plus crowd draw calls per view. Measured (1600x900 uncapped, M2 Pro, `perf.json` "T-006"):
feet 0 cm off, 0 path hits, nobody within 0.7 m of a walk route, crowd draw calls 4 in every view (both zones' billboard +
blob meshes), dusk 93.4–101 fps with the crowd and within 2 fps of `&crowd=0`; zone 03's crowd, shots and walk unchanged.

### Zone 07 (zone 07 alive pass, T-007)

A third child crowd, `crowd.zones['07']` (`CROWD.zones` entry `{zone: '07', url: '/crowd_z07.json', atlas:
'/crowd/crowd_atlas_z07.json'}`), built like zone 06's: groups in `public/crowd_z07.json`, sprites
`public/crowd/crowd_atlas_z07.{webp,json}` (the z07 T-004 cast, rebuilt by `python3 blender/art/z07/alive/sprites/export_runtime.py`),
points from the GLB empties `a07_anchor_crowd-<group>-<k>` that `blender/scripts/art_z07/z07_anchors.py` (last in `BUILDERS`) writes
with the same extras, floor / clearance / path-ray / 0.7 m route checks in the build log. Layout iteration without a rebuild:
`"$B" -b blender/central-city_ART-Z07.blend --python blender/scripts/art_z07/z07_anchors.py -- dump <file>` and `?crowd_anchors=<url>`.
Zone settings: dither out between 96 and 112 m (T-009; was 120-140 m, which drew a few dithered zone 07 figures from zone 03 views 115 m and more away), floor-reflection strength 0.5 (the mirror terrazzo), noMirror for the one-sided
luggage and tablet walkers; the docking queues use a fixed id rotation (`shuffle: false`, T-009: random picks put 4-6 identical camel coats in the line); the light is the shared CPU tint from the current look (plaza_dusk), unchanged.

Layout (201 people in 49 groups on 316 anchors, each group's `note` names its view and GAPS row): the docking queue north of the
QS-N belts into the SPD-4G portal and on to G-7C aisle 1, a second row beside it, spectators behind it facing the station (phones raised,
a child on a father's shoulders) and a few south of the belts; line keepers in white inside the belt corridor (the WF-6 strip and the
G_gangway route stay free), a guard at the portal, short queues at both BP-1 issuers and both HD-1 machines (apron); travellers,
crew and a family walking in from link G through G-7C aisles 2-4 and the G-7W luggage aisle onto the platform and the gangway, the
attendant at the end gate, staff by the booth and on the platform, travellers waiting in the vestibule (gates); bench A / B sitters,
people at the pool rim, Screen watchers, strollers on the gold spokes under the stay-cables and on promenade arcs (r 19, 33, 36, 39, 42.6,
43), a kid in yellow running a spoke, a clerk with a tablet, travellers from link G, visitors at Climber No.1 and the Tension Wall.

`crowd.js` change for it: every crowd, zone 03's own included, hides its billboard + blob meshes while nobody is drawn (before, only
the child zones did; zone 03's crowd drew 2 empty calls everywhere), so the pit draws zone 06 + zone 07 = 4 crowd calls; zone 03
draws exactly as before whenever one of its people shows. Checks: `node blender/art/z07/alive/check_crowd_z07.mjs` (from
`central-city/`): count, feet, path rays, route clearance, people in view per view (walk and overview views) with zone 06 / 03 counts
and the crowd draw calls. Measured (z07 T-007): feet 1.5 cm max, 0 path hits, nearest static person 1.2 m from a walk route, crowd
calls 4 in every zone 07 view; people in view apron 99, gates 14, screen 23, overview 113; uncapped dusk fps with the crowd 88-102
vs 84-105 with `&crowd=0` in the same run (load 6-7).

## Tuning notes

- Gravity is derived so that a running jump on flat ground covers exactly `jump_gap_m`:
  g = 8·jump_up / (jump_gap / run_speed)² ≈ 20.5 m/s². The jump speed is √(2·g·jump_up).
- A contact steeper than the slope limit acts as a wall and only pushes horizontally. A
  triangle edge (not a face) that sits up to `step_max_m` above the feet lifts the capsule
  vertically, which handles stairs and kerbs.
- Mech numbers (`build.player.mech`) are exported from `config.js` as `MECH` for later use.

## Known issues (T-023)

- Streaming runs on the main thread. When a zone finishes loading, its merge and BVH build cost
  0.1–1.4 s on that frame; zone_09 and zone_05 are the slowest. From most of the city all ten
  zones are within 250 m, so this mostly happens once at start-up. The BVH build stays under
  1 s per zone, so no worker is used (D T-023.1).
- Lifts have no cars. To change level at a lift, use the spawn menu or `teleport`.
- Link J (Under-Causeway Catwalk): an unguarded void edge lies about 0.4 m beside the
  crossing line on the zone 09 side, around (719.5, -14, 606.7). Steer along the catwalk;
  walking blind on the walk-check axis can drop you off. See WALK-TEST.md.
- Doors are always open: openable leaves are hidden and never collide. There is no door
  interaction yet.
- `npm run build` gives one 903 kB JS chunk, mostly three.js. That is under `chunkSizeWarningLimit` (1500 kB), so there is no warning.

