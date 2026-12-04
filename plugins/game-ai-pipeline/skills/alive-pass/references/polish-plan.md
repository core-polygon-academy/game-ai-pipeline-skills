# Stage 5: polish plan

The polish pass is a long-horizon task whose tickets each close rows of a **gap list**: every visible difference between the demo shot and the approved concept, one row each. The gap list is both the plan's source and its scoreboard. z03's run (`blender/art/z03/.long-horizon/`, `alive/GAPS.md`) is the model: 16 tickets, 48 rows, 43 closed.

## 1. Baseline and gap list

Shoot the baseline (`A/baseline/`, with the uncapped fps per view in `perf.json`) and the compare sheets. Then walk each sheet region by region (left / centre / right × top / mid / floor) and write `A/GAPS.md` with these columns:

| # | Element | Where in the view | Baseline state | Ticket | Status | Evidence |

Done when every item the concept shows and the shot lacks or shows wrongly has a row, including lighting, materials and air, not only objects. Rows also cover what the demo **overdoes**: an accent brighter, wider or more saturated than the concept paints it, a light cast the concept's white surfaces do not have. Write these with the baseline state "over" (z06's LED strips read as bright bands where the concept draws thin lines; nobody wrote that row, and the user caught it after the pass). Expect 30–60 rows for a hall-sized area. Where a concept element conflicts with the build data (z03's noodle stall sits at the riser pillar, not where the concept drew it), the build data wins: keep the row and note the decision.

## 2. Project profile

Write `.long-horizon/profile.md` in the area's art folder; z03's `profile.md` is the template. It must carry:

- **Pipeline rule**: as in SKILL.md stage 3 (headless builds and checks, scripts rebuild from the untouched source blend, the Blender MCP only as a sketchpad in its own `_mcp_<ticket>` scene). Low AO samples while iterating, full samples on a ticket's final run.
- **Verify**: build log clean; scene facts (objects, triangles, materials) by query; the ticket's views shot and laid beside the concept in `evidence/`, judged element by element, both for what is missing and for what is overdone; `npm run build` passes, 0 console errors; walk regression for geometry changes. Run the skill's `scripts/accent_share.py` with a `--hue` per accent colour the concept uses sparingly (z06: `teal=150-200`); a ratio past ~1.5× or under ~0.5× of the concept is a flag to look at that view again, not a pass/fail.
- **Budgets**: an fps floor set from the baseline (z03: ≥ 60 uncapped in the main views at 1600×900); mean shot luma within ±15 % of the concept; shots as JPG 90, ≤ 5 MB per ticket. Luma says nothing about colour: z06 met it in every view under an orange sun. Whole-frame colour numbers (mean R−B, even masked to the concept's grey pixels) also rated the orange version closest to the concept, so colour is judged by eye on the check views (target-concept §1), against the light-colour rule below.
- **Light-colour rule**: the key (sun) light stays pale, HSV saturation ≤ 0.5 (z06 shipped `0xffc490`, 0.44; the orange `0xff8a28`, 0.84, turned every lit white wall salmon). Warmth the concept shows goes to lamps, emissives, light pools and the sky, not the key. Lit white and pale surfaces in the check views must read the colour the concept paints its white walls.
- **Resources**, exclusive: the pipeline (anything that rebuilds the GLB), the demo's render/look code, the crowd code, codex image jobs, and the Blender MCP.
- **Fix the look at its source**: a builder who finds the look skews a material (greens go yellow, a grey floor reads orange) and does not hold the look code must not bake a counter-grade into textures or a per-material tint. Log it in `DECISIONS.md` as a look issue for the Look or Integration ticket, or take the look resource for that change. z06 baked five such corrections (pavers, wet floor, crop grade, ivy, soil) around one orange key; when the key was fixed, each became a new error to hunt.
- **Checkpoint**: one commit per ticket on `feat/<area>-alive`; generated binaries (blend, GLB, bakes) committed only by the integration ticket; never push.
- A **State** section the master appends after tickets that change shared ground (new builder module convention, look retuned), so later builders inherit it. It lists every correction that depends on the current look (look-level tints, key scales, texture grades made to survive the light), so whoever changes the look rechecks each one.

## 3. Tickets

Order the tickets so each one is judged under the light it will ship in, and so life lands on finished ground:

1. **Harness, baseline, gap list** (if stage 4 left anything undone).
2. **Element concept sheets**: one `/codex-image-gen` model sheet per element to be modelled (front view + 3/4 view + material swatches on a plain studio background, the approved concept as style `--ref`; z03: `alive/concept/*.prompt.txt`). Builders model from these, not from the busy full-scene concept.
3. **Look**: the lighting, grade, bloom and fog that match the concept, made the demo's default, under the light-colour rule and judged on the check views as well as the hero views. The look carries per-material knobs so later tickets tune without a rebuild (z06 `config.js` DUSK: `keyScale`, `tint`, `emissiveBoost`, `emissiveTint` for an emissive's colour, `emissiveDist` for distance gain). Knobs multiply: judge an emissive by its final on-screen size and brightness at near and far distances, not by each factor alone (z06's strips were `emissiveBoost` 2.2 × up to 4 far gain).
4. **Hero surfaces**: the material that fills the most pixels (z03: the wet steel floor), then its reflections.
5. **Crowd**, as _paper billboards_ the way z03 does it, in two tickets (z03: `alive/sprites/`, `walkable-demo/src/crowd.js`, the README's "Crowd" section):
   - **Sprites**: a cast list (`cast.json`: identity, kind walker / standing / seated, height, costume from the design doc) → codex sheets on flat `#00FF00`, one figure per pose (walkers: 4-frame walk cycle front and back; standing: front, 3/4, back; seated: front) → chroma-key cut with feet on the bottom edge → one atlas.
   - **System**: one `InstancedMesh` of quads that turn about Y to face the camera, alpha-tested, unlit and tinted per person from the look's lights; the sprite per frame is chosen by the angle between heading and camera, walk frames advance with distance walked. Groups in `crowd.json` (queue, walk, stand, sit, rail) placed on anchors the GLB carries (seats, queue lanes, rails) and kept on the floor by a downward ray; people also appear in the floor reflections.
6. **Dressing, one ticket per zone of the frame**: ceiling and services, the hero element, props, signage and floor markings, walls and windows.
7. **Atmosphere** in the demo: steam from anchors, light cones, dust, depth haze.
8. **Integration**: re-judge the look from the start against the concepts (key colour, colour of lit white surfaces, accent size and brightness, view by view and on the check views), not only its luma; work through the look issues builders logged and the State list of look-dependent corrections; then check the budgets, final full-sample rebuild, final compare and before/after sheets, score every gap row (closed / partial / open with evidence), update the READMEs.
   - **Visibility**: the area must not be drawn where it cannot be seen. In the demo's level list, decide whether the zone shows from outside its enclosure (hide it outside, keeping a roof or glass layer if one shows from above, or record why it is visible: window, door, open deck) and whether its art part gets render chunks (measure with the shoot tool before and after; record the numbers if they do not pay). Fly the overview around and over the place: nothing inside should show through glass or openings, and per-zone systems (crowd, fx, lights, reflections) must follow the hidden zone. Central City: README "Visibility", `npm run check:visibility`.

Each ticket's criteria name its gap rows and the views that show them; the verifier closes a row only when the element reads in the final shot, not merely exists in the scene (z03's rows 12, 26 stayed partial for this reason).

## 4. Hand over

Start `/long-horizon-task start "<goal>"` from the area's art folder, the goal naming the approved concept images and the gap list. Tell it the sizing: pipeline tickets took 1–3.5 h each in z03 against estimates under 1 h, because each needs a full rebuild, an AO bake and several shot rounds; z03 took 16 h of active time in all.
