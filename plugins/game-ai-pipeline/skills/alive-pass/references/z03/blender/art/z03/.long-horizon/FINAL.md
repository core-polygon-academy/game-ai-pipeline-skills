# Zone 03 alive pass — final report

Goal: make zone 03 in the walkable demo look as alive as `images/z03-concept-view1_1.png` (and view1_2, view2_1, view2_2),
with a 2D billboard crowd, the new `hall` look as default, and no use of the scene-detail skill.

Result: 16/16 tickets done, all verified by a separate verifier, one commit per ticket on `feat/z03-alive` (not pushed).
Final GAPS score: **43 of 48 gap rows closed (90 %), 5 partial, 0 open** (`blender/art/z03/alive/GAPS.md`).

Paths: `C` = `preproduction/landscape/central-city`, `A` = `C/blender/art/z03/alive`.

## Where to look first
- Final compare sheets (demo | concept): `A/final/compare_v1.jpg` (view1_1), `compare_v1b.jpg` (view1_2), `compare_v2.jpg` (view2_1), `compare_v2b.jpg` (view2_2)
- Before / after (T-002 baseline | final): `A/final/before_after_v1.jpg`, `A/final/before_after_v2.jpg`
- Live: the demo on http://localhost:5178 (default look `hall`; `?fx=0` turns the air effects off; the HUD has crowd / reflections / air toggles)

## Delivered
| Ticket | What | Main paths |
|---|---|---|
| T-001 | Pipeline rebuilt without scene-detail (old detail folders moved to `C/_prev/scene-detail-z03/`) | `C/blender/scripts/art_z03/run_all.sh` |
| T-002 | Shot + compare harness, baseline, 48-row gap list | `A/shoot_alive.mjs`, `A/compare.py`, `A/views.json`, `A/baseline/`, `A/GAPS.md` |
| T-003 | Per-element concept sheets (codex-image-gen) | `A/concept/` |
| T-004 | `hall` look, now the default (warm pools, bloom, grade) | `C/walkable-demo/src/looks.js`, `config.js` |
| T-005 | Wet studded steel floor (wetness in ORM.R) | `tex_ai.py`, `ART-Z03_export.py`, `check_floor_wet.py` |
| T-006 | Planar wet-floor reflections | `C/walkable-demo/src/reflect.js` |
| T-007 | Crowd billboard sprites + atlas | `A/sprites/`, `C/walkable-demo/public/crowd/` |
| T-008 | Billboard crowd system (≈ 200 people: walkers, queues, seated, rail) | `C/walkable-demo/src/crowd.js`, `public/crowd.json` |
| T-009 | Dense ceiling: trusses, ducts, AC units, modelled LEDs and downlights | `z03_alive_ceiling.py` |
| T-010 | Permit Counter hero: fascia, shutters, LED numbers, pendants, staff, notice board | `z03_alive_counter.py` |
| T-011 | Queue belts, luggage trolleys, hard-case stacks | `z03_alive_props.py` |
| T-012 | Hanging cyan signs, lit NW-3, wrapped columns, floor paint | `z03_alive_signs.py`, `z03_glyphs.py` |
| T-013 | Noodle stall + heated waiting pod; steam and seat anchors in the GLB | `z03_alive_island.py` |
| T-014 | Wall services, glass tube column, grime band, night backdrop, banners | `z03_alive_walls.py` |
| T-015 | Air: soft-particle steam, light cones, dust, haze | `C/walkable-demo/src/fx.js` |
| T-016 | Tuning backlog, full textured rebuild, final sheets, docs, generated binaries committed | `A/final/`, `C/blender/art/z03/README.md` ("Alive pass"), `C/walkable-demo/README.md` |

Final build: `zone_03.glb` 31.2 MB, 473,797 triangles, 69 merged draw calls, load 0.55–0.72 s.
Perf (uncapped, 1600×900, hall + crowd + reflections + air, verifier's run): v1 105, v2 118, g_gates 110, b_island 101, ceil 147 fps
(floor was 60 in v1/v2, 50 elsewhere). Walk regression and crowd checks pass; 0 console errors in all 8 looks.

## Time
Active time 16 h against the first ETA of 1.5–5.5 h of work. Builders took 1–3.6 h per ticket against estimates under 1 h: each
pipeline ticket needs a full rebuild with a 256-sample AO bake (3–21 min each), plus repeated shot rounds. Five builder runs were
interrupted by API drops or stream stalls and resumed from their journals without lost work.

## Partial gap rows (none open)
- 7 tactile strip: framing differs from the concept
- 12 people on the +8 gallery rail: placed and in the v2 frustum, but not readable in the final v2 shot (downgraded by the T-016 verifier)
- 26 fire cabinet: built, but not visible in the main v1 view
- 38 vending bank
- 45 gallery underside light

## Known limits / follow-ups
- Uncapped fps swings 3–5× when the display sleeps or another headless browser/Blender runs; measure with `caffeinate -u` on a quiet machine.
- Floor-paint chevrons still read fairly white in close views (`s_floor`).
- Up close, trolleys and cases are blockier than their concept art; they read correctly at mid distance.
- Pendant lamps at the counter hang from wall arms, not ceiling rods as in the concept.
- Untracked `preproduction/exploration/` was not part of this work and is left out of every commit.

## High-impact decisions to review (1 of 47)
- **D T-005.2**: floor wetness ships as the R channel of the floor's own ORM texture, flagged in `materials[i].extras.wet_tex`;
  the reflection pass (T-006) and floor paint (T-012) read it from there. Reversible: drop `tag_wet` in `ART-Z03_export.py` and write R=1 in `steel_plate`.

All other decisions are low or medium impact and are listed in `DECISIONS.md`.
