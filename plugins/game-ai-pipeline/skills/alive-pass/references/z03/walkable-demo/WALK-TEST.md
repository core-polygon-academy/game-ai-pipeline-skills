# T-023 walk test: Central City in the browser

Run on 2026-10-11 against `blender/export/zone_01..10.glb` + `site/drum/tether.glb` (T-021), dev server `npm run dev` with the T-023 build of `walkable-demo/`. Raw data: `.long-horizon/evidence/T-023_walk_results.json` (spawns, links, controls, load timings) and `T-023_fps.json`.

## How the links were walked

For every link A–L, the test teleports the player (`__demo.teleport`) to the `own` point of that link's crossing in `blender/reports/walk_check.json`: 2 m before the threshold, on the floor height the walk check measured. It faces the `far` point and holds W with a dispatched `KeyboardEvent('keydown', {code: 'KeyW'})`. The simulation then runs for (4 m + 1.5 m) / 1.6 m/s + 0.4 s through `__demo.advance(t, 60)`, because the agent tab is hidden and pauses rAF. W is then released and the position is read. Method and pass rule: D T-023.4.

- **Pass**: the player got past the far point (progress >= 4 m along the crossing axis), stayed within 1 m of the axis, ended within 0.5 m of the far floor height, and never dropped more than 0.5 m below the floor.
- **steered** (the reported result): every frame the camera yaw is re-aimed at a point 1.5 m past the far point, as a player would steer with the mouse.
- **straight**: the heading is fixed at spawn (W only). This run is listed for information.
- Doors count as open, as in the walk check (D T-019.1). Openable leaves, paddles and one-off doors (`userData.bc_openable` plus descendants, 621 nodes) are left out of the collider. They are hidden by default; the HUD toggle *door leaves* shows them as ghosts.
- The order follows the loop: 01→02→03→04→05→06→07, then 06→08→10→09→02, with shortcuts L (03→06) and E (04→06). The lift edges (X-H0, zone lifts) have no cars, so the test spawns on the lift's deck stop. Link H is crossed at +18.

## Links A–L

| link | name | zones | spawned (own point, x y z) | walked across (steered) | end position | zone at end | straight heading | notes |
|---|---|---|---|---|---|---|---|---|
| A | West Garage Door | 01->02 | yes (358 0 399.91) | **PASS** (progress 5.88 / 4 m, lateral 0 m) | 363.87 0 400.17 | 01→02 | pass | pressure-door leaves open (non-colliding), see walk_check.md "Closed barriers" |
| B | Pressure Door W-3 | 02->03 | yes (436.05 0 325.71) | **PASS** (progress 5.88 / 4 m, lateral 0 m) | 438.55 0.03 320.39 | 02→03 | pass | pressure-door leaves open (non-colliding), see walk_check.md "Closed barriers" |
| C | Promenade Escalators | 03->04 | yes (490.77 8 214.8) | **PASS** (progress 5.88 / 4 m, lateral 0 m) | 495.86 8 211.86 | 03→04 | pass | crossed at the test level the walk check used; the level change (escalator / stair) is inside the zones |
| D | Rim Promenade (continuous) | 04->05 | yes (676.12 8 185.11) | **PASS** (progress 5.91 / 4.01 m, lateral 0 m) | 681.67 8 187.15 | 04→05 | pass | - |
| E | Lens Overlook Bridge | 04->06 | yes (600.1 8 278) | **PASS** (progress 5.91 / 4 m, lateral 0 m) | 599.8 8.04 283.91 | 04→06 | pass | - |
| F | Crew Terrace Stair | 05->06 | yes (686.39 8 313.76) | **PASS** (progress 5.9 / 4.01 m, lateral 0 m) | 682 8 317.71 | 05→06 | pass | crossed at the test level the walk check used; the level change (escalator / stair) is inside the zones |
| G | Plaza Steps | 06->07 | yes (647 -6 400.1) | **PASS** (progress 5.91 / 4 m, lateral 0 m) | 641.09 -6 399.8 | 06→07 | pass | - |
| H | Deck Lift | 06->08 | yes (710.89 18 440.4) | **PASS** (progress 5.88 / 4 m, lateral 0 m) | 716.5 18 442.16 | 06→08 | pass | head-house door OO-DL_head-house-door open; deck stop +18 (lift edge from -6 is not walked) |
| I | East Freight Door | 08->10 | yes (838 0 400.09) | **PASS** (progress 5.88 / 4 m, lateral 0 m) | 843.87 0 399.83 | 08→10 | pass | pressure-door leaves open (non-colliding), see walk_check.md "Closed barriers" |
| J | Under-Causeway Catwalk | 10->09 | yes (721.35 -14 609.27) | **PASS** (progress 5.89 / 3.99 m, lateral -0.01 m) | 717.36 -14 604.94 | 10→09 | unreliable (fell in 1 of 3 sessions, and again in verification) | max 0.18 m off axis. The straight heading is **not reliable**: an unguarded void edge lies about 0.4 m beside the axis on the zone 09 side, around (719.5, -14, 606.7). In one of three page sessions the spawn rail push (W-J-R1) sent the straight walk 0.68 m sideways and the player fell. walk_check.md lists the J approach as "passes 15 deg off" (data audit warnings) |
| K | Service Stair S-2 | 09->02 | yes (437.35 0 516.34) | **PASS** (progress 5.91 / 4.01 m, lateral 0 m) | 433.95 0 511.5 | 09→02 | pass | crossed at the test level the walk check used; the level change (escalator / stair) is inside the zones |
| L | Radial Avenue W | 03->06 | yes (509.31 -5.55 318.36) | **PASS** (progress 5.9 / 4.01 m, lateral 0 m) | 513.7 -6 322.31 | 03→06 | pass | crossed at the test level the walk check used; the level change (escalator / stair) is inside the zones |

**12 of 12 pass** (steered). No link failed, so no fail reasons are needed. Link J is the only marginal one; see its notes.

Negative controls check that the collider really blocks. The same walk is offset sideways into the door frame or wall beside the opening:

| link | offset (m) | progress (m, of ~4) |
|---|---|---|
| B | +3 | 1.11 (blocked) |
| B | -3 | 1.1 (blocked) |
| K | +1.6 | 1.45 (blocked) |
| K | -1.6 | 1.46 (blocked) |
| A | +5.5 | 0.71 (blocked) |

## Zone spawns

Each zone's default spawn comes from `manifest.spawns[NN].default`. The player lands on the floor (`onGround`) inside the right zone polygon. Screenshots are 1920×1080 canvas captures saved as `.long-horizon/evidence/T-023_spawn_zNN.png`.

| zone | spawn id | position | on ground | zone at spawn | screenshot |
|---|---|---|---|---|---|
| 01 | 01:X-A | 358 0 399.91 | True | 01 | T-023_spawn_z01.png |
| 02 | 02:X-A | 362 0 399.91 | True | 02 | T-023_spawn_z02.png |
| 03 | 03:X-B | 437.75 0.03 322.09 | True | 03 | T-023_spawn_z03.png |
| 04 | 04:X-C | 494.23 8 212.8 | True | 04 | T-023_spawn_z04.png |
| 05 | 05:X-D | 679.88 8 186.49 | True | 05 | T-023_spawn_z05.png |
| 06 | 06:X-E | 599.9 8 282 | True | 06 | T-023_spawn_z06.png |
| 07 | 07:X-G | 643 -6 400.1 | True | 07 | T-023_spawn_z07.png |
| 08 | 08:X-H18 | 714.65 18.02 441.76 | True | 08 | T-023_spawn_z08.png |
| 09 | 09:X-K | 437.35 0 516.34 | True | 09 | T-023_spawn_z09.png |
| 10 | 10:X-I | 842 0 400.09 | True | 10 | T-023_spawn_z10.png |

All 42 entries in the spawn menu were tried: 30 zone connection points and 12 link thresholds. 42 of 42 put the player on the ground within 0.3 m of the manifest floor height.

## Frame rate

Measured in a visible, headed Google Chrome 154.0.0.0 window started with playwright-core (`channel: 'chrome'`). The viewport was 1920×1080 at DPR 1, so the WebGL drawing buffer was exactly 1920×1080. GPU: ANGLE (Apple, ANGLE Metal Renderer: Apple M2 Pro, Unspecified Version). All 13 parts were loaded. At each spot the test waited 3 s, then counted rAF frames for 6 s and sampled the HUD fps counter every 0.5 s.

The agent's own Chrome tab stayed `document.hidden`, which pauses rAF, after a click, a window resize and a screenshot. That is why this fallback was used (D T-023.4).

| spot | where | rAF fps | HUD fps (min–max) | p95 frame (ms) | draw calls | triangles | screenshot |
|---|---|---|---|---|---|---|---|
| zone 05 interior | zone 05 interior (Corridor A0, L0) | 120.3 | 120–123 | 9.3 | 68 | 866,648 | T-023_fps_z05_interior.png |
| zone 06 pit | zone 06 pit (Shore Walk S-RING3, -6, facing the pit centre) | 120.2 | 120–120 | 9.3 | 148 | 1,709,508 | T-023_fps_z06_pit.png |
| aerial overview | aerial overview (free-fly home, 600/560/1080 looking at 600/0/400) | 120.1 | 120–120 | 9.2 | 178 | 1,773,624 | T-023_fps_aerial_overview.png |

All three spots hold the display's 120 Hz vsync cap, well above the 30 fps target. A CPU+GPU-bound check in the hidden tab gave these frame times: zone 05 9.4 ms, zone 06 11.8 ms, aerial 5.6 ms. Each frame there ran simulate + render + `readPixels` sync at 1920×1080. That is 85–178 fps of headroom even before vsync.

## Console

0 errors and 0 warnings in both runs: the agent tab across the full spawn, link and overview script, and the headed fps run. The only messages were Vite's `[vite] connecting...` / `connected.` debug lines. An earlier run showed one `404 favicon.ico`; `index.html` now has an empty data-URI icon.

## Streaming and load times

Load radius 250 m, unload 400 m (`public/levels.json`), measured to each zone's master.json footprint. site, drum and tether are always loaded. In overview mode, streaming follows the ground point at the view centre. Per-part times in the agent tab. The table lists every load event of the final run (30). A zone appears again when it was unloaded beyond 400 m during a far teleport and then reloaded, which is the streaming at work:

| part | fetch+parse ms | merge ms | BVH ms | draw calls | render tris | collider tris | openable meshes |
|---|---|---|---|---|---|---|---|
| zone_01 | 144 | 103 | 150 | 16 | 43,084 | 42,736 | 9 |
| zone_02 | 938 | 367 | 341 | 16 | 154,486 | 153,010 | 112 |
| tether | 1285 | 2 | 2 | 7 | 1,960 | 1,784 | 0 |
| drum | 77 | 22 | 26 | 6 | 22,752 | 22,752 | 0 |
| site | 109 | 117 | 163 | 5 | 118,622 | 111,882 | 0 |
| zone_04 | 482 | 167 | 253 | 16 | 112,202 | 111,338 | 72 |
| zone_03 | 1236 | 130 | 164 | 17 | 75,108 | 74,388 | 49 |
| zone_07 | 194 | 50 | 71 | 18 | 35,980 | 35,632 | 17 |
| zone_06 | 1266 | 258 | 320 | 18 | 199,748 | 199,580 | 13 |
| zone_10 | 570 | 221 | 333 | 16 | 143,834 | 143,506 | 8 |
| zone_09 | 3284 | 543 | 859 | 17 | 333,966 | 331,674 | 141 |
| zone_08 | 621 | 223 | 277 | 18 | 193,366 | 182,198 | 127 |
| zone_05 | 1826 | 410 | 537 | 15 | 245,128 | 244,252 | 73 |
| zone_02 | 630 | 275 | 318 | 16 | 154,486 | 153,010 | 112 |
| zone_03 | 538 | 107 | 170 | 17 | 75,108 | 74,388 | 49 |
| zone_04 | 1264 | 163 | 228 | 16 | 112,202 | 111,338 | 72 |
| zone_07 | 194 | 58 | 56 | 18 | 35,980 | 35,632 | 17 |
| zone_06 | 1507 | 281 | 361 | 18 | 199,748 | 199,580 | 13 |
| zone_10 | 597 | 230 | 217 | 16 | 143,834 | 143,506 | 8 |
| zone_09 | 3445 | 467 | 656 | 17 | 333,966 | 331,674 | 141 |
| zone_08 | 1255 | 267 | 365 | 18 | 193,366 | 182,198 | 127 |
| zone_05 | 5130 | 287 | 424 | 15 | 245,128 | 244,252 | 73 |
| zone_01 | 160 | 65 | 69 | 16 | 43,084 | 42,736 | 9 |
| zone_02 | 752 | 218 | 285 | 16 | 154,486 | 153,010 | 112 |
| zone_04 | 690 | 179 | 500 | 16 | 112,202 | 111,338 | 72 |
| zone_03 | 1766 | 115 | 134 | 17 | 75,108 | 74,388 | 49 |
| zone_07 | 369 | 41 | 40 | 18 | 35,980 | 35,632 | 17 |
| zone_06 | 1409 | 216 | 259 | 18 | 199,748 | 199,580 | 13 |
| zone_09 | 2129 | 577 | 618 | 17 | 333,966 | 331,674 | 141 |
| zone_08 | 3286 | 249 | 328 | 18 | 193,366 | 182,198 | 127 |

The slowest BVH build is under 1 s (zone_09), so colliders are built on the main thread. A worker was not needed (D T-023.1). A zone that streams in while walking causes one main-thread hitch of up to 1.4 s (merge + BVH) on the frame it finishes.

