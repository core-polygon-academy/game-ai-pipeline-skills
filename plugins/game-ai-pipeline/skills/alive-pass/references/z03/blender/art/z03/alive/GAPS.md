# Zone 03 alive pass: gap list (concept vs baseline)

Concepts: V1 = `images/z03-concept-view1_1.png` (+ `_2`), V2 = `images/z03-concept-view2_1.png` (+ `_2`).
Baseline: `alive/baseline/{bright,airport}/` shot at commit 02a1c3a (T-001 GLB). Compare sheets: `alive/baseline/compare_v1.jpg`, `compare_v2.jpg`
(row 1 bright, row 2 airport, each demo | concept). Re-shoot: `node blender/art/z03/alive/shoot_alive.mjs <out> --look <id>`,
then `python3 blender/art/z03/alive/compare.py <out> [alive/baseline/bright]` (more dirs stack as rows: new above baseline).

Where: position in the concept frame (L / C / R = left / centre / right third; top / mid / floor = height band).
State: what the baseline shows at the same spot (bright look unless noted).

| # | Element | Where in V1 / V2 | Baseline state | Ticket | Status (T-016) | Evidence (A/final) |
|---|---|---|---|---|---|---|
| 1 | Overall light: indoor night, warm-white downlights on a dark hall, high contrast, cyan accents | whole frame, V1 + V2 | `bright` is flat daylight with a blue sky-tint and pale roof; `airport` is night but cold and grey, no warm pools | T-004 | closed | compare_v1/v1b/v2/v2b: night hall, warm downlights, dark ceiling void, cyan accents; luma v1 0.96/0.89, v2 1.08/1.05 of view1_1/1_2, 2_1/2_2 |
| 2 | Warm light pools on the floor under fixtures and at the counter windows | V1 floor C-R, V2 floor L (stall) and R (pod) | none in `bright`; `airport` has weak neutral pools only | T-004 | closed | v2 (warm pools/reflections under stall and pod), v1_counter (warm pools at the windows); high-tier pools reach the floor (D T-016.2) |
| 3 | Bloom / glow on the Board light bar, LED strips and fixtures | V1 top-L, V2 top-R | mild bloom on the Board bar; LED strips barely glow | T-004 | closed | v1, v2, ceil: bloom on the Board light bar, LED bars and downlights |
| 4 | Floor: dark diamond-plate / studded steel in 1.2 m tiles, scuffed, grime in joints | V1 + V2 floor, whole width | navy fine-studded rubber, uniform, reads as carpet | T-005 | closed | s_floor, v2: dark blue-grey studded steel in 1.2 m plates, grime in joints (floor cooled, D T-016.1) |
| 5 | Wet floor: puddles, boot prints, salt rings | V1 floor C, V2 floor L + C (prints on V2_2) | dry and uniform | T-005 | closed | s_floor, v2, w_services: puddles, damp patches, boot prints |
| 6 | Floor reflections of lights, Board, signs and people | V1 + V2 floor, strongest under counter and stall | none (no reflection pass; `airport` only a faint env sheen) | T-006 | closed | v1, v2, v1_counter, s_floor: planar reflections of lights, Board, signs and people (people at 0.25, D T-016.4) |
| 7 | Yellow tactile strip with a cyan LED line beside it on the floor | V1 floor L (curving), V2 floor C-R (diagonal) | present: yellow strip + cyan line (WF-6); flat, does not glow into the floor | T-012 (paint), T-006 (reflection) | partial | v1 left edge: cyan LED line on the floor with the yellow strip only at the frame edge; v2 has no tactile strip in its foreground (concept's diagonal yellow + cyan line absent from that framing) |
| 8 | Dense crowd of travellers walking the nave (parkas, backpacks, suitcases) | V1 mid L-C, V2 mid whole width | no people at all (only the player and robot NPCs) | T-007 sprites, T-008 placement | closed | v1 (58 people in view), v2 (67): parkas, backpacks, suitcases (T-016_crowd.json) |
| 9 | Queues at the Permit Counter windows | V1 mid R | empty counter | T-008 | closed | v1_counter, q_counter: belted queues pc_q2 (10) and pc_q3 (5) at windows 2 and 3 |
| 10 | Foreground travellers with loaded trolleys / child with parent | V1 floor R | none | T-008 (people), T-011 (trolley) | closed | v1: traveller with loaded orange trolley in the right foreground; v1_counter: child with parent (v1_family) |
| 11 | Seated people at the waiting pod and at the noodle stall stools | V2 mid R (pod), V2 mid L (stall) | none | T-008 (seat anchors from T-013) | closed | v2, b_stall, f_steam: eaters at the stall stools, people seated in the pod |
| 12 | People along the +8 gallery rail | V2 top C-R | none (gallery empty) | T-008 | partial | 7 gal_rail people are in the v2 frustum (check_crowd inView), but zoomed crops of final/v2.jpg do not show them at the rail (T-016 verify) |
| 13 | Staff behind the counter windows | V1 mid R | none; windows are blank wall | T-010 (`staff` group via T-008) | closed | v1_counter, q_counter: clerks behind windows 2 and 3 |
| 14 | Yellow bee helper robots | V1 floor L, V2 floor C-R and mid | present (`npcs.json`); already match the concept style | T-016 (exists; check only) | closed | v1, v2, g_gates, b_island: yellow bee helpers |
| 15 | Player character Fah centre frame | V1 + V2 C | present (`fah.glb`) | T-016 (exists; check only) | closed | every view: Fah centre frame |
| 16 | Great Board: split-flap face with amber/white glyphs, white light bar, cyan status column | V1 top-L, V2 top-R | present and well placed; glyphs read as small grey text, light bar thin | T-004 (glow); content stays | closed | v1, v2, s_sign: split-flap face with amber/white glyphs, light bar, cyan status column; no LED bars across its face (D T-016.4) |
| 17 | Ceiling: dark teal lattice trusses with purlins and bracing over a dark void | V1 + V2 top | trusses present but sparse; roof deck beige, bright, flat | T-009 | closed | ceil, v1: dark teal trusses, purlins, bracing over a dark deck |
| 18 | Long rectangular ducts and pipe bridges overhead | V1 top C-R, V2 top L-C | UR-O bridges present as plain white boxes; no ducts | T-009 | closed | ceil, v2: long ducts and cable trays, UR-O bridges |
| 19 | Boxy AC units hanging from the trusses | V1 top C (fan box), V2 top C | none | T-009 | closed | ceil, v1, w_tube: boxy AC units hung from the trusses |
| 20 | Rows of linear LED fixtures and spot downlights | V1 + V2 top | `bright`: none visible; `airport`: generated `decor.lines` bars, too large and too bright | T-009 | closed | ceil, v1, v2: rows of modelled linear LEDs + spot downlights |
| 21 | Permit Counter: teal fascia band with cyan glyph sign | V1 mid R | teal band present, dim green text, no lit glyphs | T-010 | closed | v1_counter, q_counter: teal fascia with lit cyan glyphs, no glow spot over window 3 (D T-016.2) |
| 22 | Counter windows: roll-up shutters, warm-lit interiors, counter top with dividers | V1 mid R | flat white wall with grey outlines; no openings | T-010 | closed | v1_counter, q_counter: roll-up shutter (01), warm-lit booths, counter top |
| 23 | Red LED queue-number boxes over each window | V1 mid R | none | T-010 | closed | v1_counter, q_counter: red LED 03/02/01 boxes |
| 24 | Pendant lamps on rods over the counter | V1_2 mid R | none (HS-1 pods not visible) | T-010 | closed | v1_counter, q_counter: pendants on rods with light cones |
| 25 | Permit / notice board with pinned papers | V1 mid R (beside presses), V1_2 R edge | none visible | T-010 | closed | v1_counter, q_counter: notice board with pinned papers on the right wall |
| 26 | Red fire-equipment cabinet | V1 mid C, V1_2 mid R | none | T-010 | partial | built (z03_alive_counter fire_cabinet beside the press bank) but not identifiable in the final v1 / v1_counter frames (behind the press bank / queue) |
| 27 | PP-4 permit presses / kiosks row (white, hazard tops) | V1 mid C-R | present (3-4 white kiosks); smaller and plainer than concept | T-010 | closed | v1_counter (left), s_sign: white PP-4 presses with hazard tops |
| 28 | Queue stanchions with orange belts (zig-zag) at the counter and gates | V1 mid R, V1_2 mid R, V2 mid C (yellow rail ring) | few plain stanchions near the gates; none at the counter | T-011 | closed | q_counter, q_gates, g_gates: black stanchions with orange belts, zig-zag at the counter |
| 29 | Orange-frame luggage trolleys loaded with suitcases | V1 floor R, V1_2 floor R | kago carts are empty wire baskets, few in view | T-011 | closed | v1, v1_counter: orange-frame trolleys loaded with cases |
| 30 | Grey hard-case stacks with triangle logo, loose suitcases | V1 floor R edge, V2 floor L | none | T-011 | closed | b_island, s_column, q_counter: grey hard-case stacks with logo, loose suitcases |
| 31 | Overhead cyan-on-dark wayfinding signs over the concourse | V1 mid L-C (row of 3), V2 mid R | almost none; one small sign | T-012 | closed | v1, s_sign: cyan-on-dark hanging wayfinding signs |
| 32 | NW-3 blade sign, lit | V1 mid C-R, V2 mid C | present (black/white/orange blade, unlit), at V2 left-centre | T-012 | closed | v2, v1_counter, s_column: lit NW-3 blade |
| 33 | Columns: hazard bands at the base, teal LED strip up the shaft | V2 mid C (column left of NW-3) | teal H-columns with hazard guards at the base; no LED strip | T-012 | closed | s_column, v2: hazard guard to head height, teal LED strip up the shaft |
| 34 | Column ID box (S-36) on the white riser column | V2 mid R | white UR-R pillar present, blank | T-012 | closed | f_steam, b_stall: S-36 ID box on the UR-R pillar |
| 35 | Floor stencils and chevron arrows | V2_2 floor C | none | T-012 | closed | s_floor, v2: chevron arrows and zone stencil in faded wet paint (D T-016.5) |
| 36 | Noodle stall: awning, paper lanterns, menu boards, steaming pots, counter with stools | V2 L edge (near, lit warm) | ND-2 is a small white vending unit on the riser pillar (V2 C), nothing on the left; position differs from the concept (stall stays at the riser pillar, T-013 decides) | T-013 | closed | v2, b_stall, b_island, f_steam: lantern-lit stall with menu, stools, eaters, cook, steam; stands at the UR-R pillar (centre-right in v2), not the concept's left edge (D T-013.1) |
| 37 | Waiting pod: curved white heated shelter, LED underside, bench with cushions | V2 mid R under the Board | WS-3D is a low white bench block at the right edge, no canopy | T-013 | closed | v2, b_stall: curved white pod with LED underside and orange benches; canopy no longer blows out (D T-016.2) |
| 38 | Vending machines with lit fronts beside the riser column | V2 mid R | one unlit white unit | T-013 | partial | vending units exist (z03_model3 HD-1/PT-3 with lit screens) but none reads as a lit vending bank beside the riser column in v2 / b_stall |
| 39 | Wall services: insulated and orange pipe runs, conduits, junction boxes | V1 top-R / mid R (above the counter), V2 L wall | plain white panel walls, no services | T-014 | closed | w_services, w_tube, v1_counter: insulated + orange pipe runs, conduits, junction boxes |
| 40 | Wall vents / louvres and upper-wall AC units | V1 mid R wall, V2 L wall | none | T-014 | closed | w_services, v1_counter: louvre vents, upper-wall AC units |
| 41 | Wall bulkhead lamps (warm) along the hall walls | V2 L wall (rows of small lights) | none | T-014 | closed | w_services, v2 left wall: warm bulkhead lamps |
| 42 | Lit glass tube column with orange rings | V1 R edge | none | T-014 | closed | w_tube, v1 right: lit glass tube column with orange rings |
| 43 | Wall grime band at floor level | V1 + V2 wall bases | faint, walls read clean and bright | T-014 | closed | w_services: grime band at the wall foot |
| 44 | Window bays with night mountains / lit tether city, chevron banners | V2_2 top-L | hull windows show pale daylight sky (bright) or dark blue (airport); no banners | T-014 | closed | w_window, v2: tall rim bays with the night mountains / tether city, chevron banners |
| 45 | +8 gallery: railing, people, lit underside | V2 top C-R | gallery and yellow rail present, unlit | T-012 (lights) + T-008 (people) | partial | v2: railing and 7 people on the +8 gallery; its underside is not visibly lit in the final frames |
| 46 | Steam plume from the noodle stall | V2 L | none | T-015 (anchor from T-013) | closed | v2, b_island, f_steam: pot steam rising past the stall fascia |
| 47 | Warm depth haze and soft light cones under downlights | V1 + V2 mid-far | `bright`: blue daylight fog; `airport`: none | T-015 (cones, dust), T-004 (fog colour) | closed | v1_counter (warm cones under the pendants), v1/v2 (warm haze in depth) |
| 48 | Gate line with dot-matrix tickers seen far left of V1 | V1 mid L (far) | gates and booth present far left, tickers small and unlit | T-012 (tickers lit) | closed | q_gates, g_gates: lit gate screens and the PAID AREA ticker; v1 far left shows the lit gate line |

## Framing notes (views.json)
- v1 frames the same subjects as V1 (Board top-left, PP-4 row and counter fascia right, player centre) but the counter is farther
  (~25 m) than in the concept (~15 m): in the zone layout the counter and the Board are 33 m apart, so a camera close enough to the
  counter loses the Board. Judge the counter at T-010 in `v1` plus a close shot of its own.
- v2 matches the nave, NW-3, riser column and Board right; the concept's noodle stall stands at the left edge, but ND-2 sits on the UR-R
  riser pillar in the centre-right of the frame (row 36).
- Demo shots are 16:9 (1600x900) and the concepts are 2:1, so the demo half shows a little more floor and roof.

## Performance baseline (`alive/baseline/perf.json`)
Capped (vsync, what a player sees): 60 fps in every view in both looks. Uncapped headroom:
`bright` 180-231 fps (b_island 180, v1 189, g_gates 193, v2 213, ceil 231); `airport` 68-105 fps (b_island 68, v1 71, g_gates 76, v2 91, ceil 105).
Most expensive view: b_island, then v1.

## Status after T-016 (final)
Final shots, compare sheets and before/after sheets are in `alive/final/` (hall look, crowd + reflections + air on, full textured
build, AO 256). Evidence names above are `alive/final/<view>.jpg` / `compare_*.jpg`.
**43 of 48 closed (90 %), 5 partial, 0 open.** Partial: 7 (tactile strip framing), 12 (gallery rail people not readable in v2), 26 (fire cabinet not visible),
38 (vending bank), 45 (gallery underside light).
Per concept: V1 (compare_v1 vs view1_1, compare_v1b vs view1_2): rows 1-6, 8-10, 13-31, 39-43, 47, 48 closed; 7, 26 partial.
V2 (compare_v2 vs view2_1, compare_v2b vs view2_2): rows 1-6, 8, 11, 14-20, 32-37, 39-41, 43-47 closed; 7, 12, 38, 45 partial.
Mean luma demo / concept: v1 0.960 (view1_1) / 0.885 (view1_2), v2 1.079 (view2_1) / 1.053 (view2_2).
Perf (uncapped, 1600x900, M2 Pro): v1 104, v2 117, g_gates 109, b_island 101, ceil 146 fps.
