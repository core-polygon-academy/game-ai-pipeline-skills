# Stage 5: polish plan

The polish pass makes each area **converge** on its approved concept: the demo shot reads as the concept, not merely as a full, finished room. Work is a loop of **rounds** per area, each closing rows of a **gap list** (every visible difference between the demo shot and the concept, one row each). The gap list is the plan's source and its scoreboard. z03's run (`blender/art/z03/.long-horizon/`, `alive/GAPS.md`) is the model, and Central City z07 (94 % of rows closed) shows the bar.

**Score** of an area = closed rows ÷ rows that are not conflict rows (§2). An area **converges** when its score is ≥ 90 % and the side-by-side sheet reads as the concept: same light and colour, same density, same hero elements, judged by eye.

## 1. Areas and mode (gate)

Split the work into **areas**. An area is the views that share one approved concept set, plus the sibling rooms or sub-areas that are judged against it. A sibling without its own concept is judged against the converged shot of its type's hero area, so a type's hero area always runs before its siblings.

Each area gets a **mode**:

- **quality**: rounds continue until the area converges (§5 stop rules), then the next area starts.
- **time**: the area gets a fixed round budget (default 2), then the next area starts, at whatever score it reached.

**Gate** (AskUserQuestion; non-image): list the areas in run order, each with a suggested mode. Suggest quality for places the player walks through and looks at (halls, lobbies, streets, shopfronts) and time for staff, service and back-of-house rooms. The user confirms or changes each area's mode and the order. Record the areas, their order and their modes in `ALIVE.md`.

## 2. Baseline and gap list

Shoot the baseline (`A/baseline/`, with the uncapped fps per view in `perf.json`) and the compare sheets. Then walk each sheet region by region (left / centre / right × top / mid / floor) and write `A/GAPS.md` with these columns:

| # | Area | Element | Where in the view | Baseline state | Ticket | Status | Evidence |

Done when every item the concept shows and the shot lacks or shows wrongly has a row, including lighting, colour, materials and air, not only objects. Rows also cover what the demo **overdoes**: an accent brighter, wider or more saturated than the concept paints it, a light cast the concept's white surfaces do not have. Write these with the baseline state "over" (z06's LED strips read as bright bands where the concept draws thin lines; nobody wrote that row, and the user caught it after the pass). Expect 30–60 rows for a hall-sized area.

**Conflict rows**: where the concept conflicts with the build data, the build data wins. z03's noodle stall sits at the riser pillar, not where the concept drew it; z09's depot concept paints a glazed shop wall where the plan has a block wall. Mark these rows `conflict` when the gap list is written, with the decision. They stay on the sheet and out of the score, so no round spends effort on them.

## 3. Project profile

Write `.long-horizon/profile.md` in the area's art folder; z03's `profile.md` is the template. It must carry:

- **Pipeline rule**: as in SKILL.md stage 3 (headless builds and checks, scripts rebuild from the untouched source blend, the Blender MCP only as a sketchpad in its own `_mcp_<ticket>` scene). Low AO samples while iterating, full samples on a ticket's final run.
- **Convergence**: each area's mode, the score threshold and the stop rules, copied from §1 and §5 so builders and verifiers read them.
- **Verify**: build log clean; scene facts (objects, triangles, materials) by query; the ticket's views shot and laid beside the concept in `evidence/`, judged element by element, both for what is missing and for what is overdone; `npm run build` passes, 0 console errors; walk regression for geometry changes. Run the skill's `scripts/accent_share.py` with a `--hue` per accent colour the concept uses sparingly (z06: `teal=150-200`); a ratio past ~1.5× or under ~0.5× of the concept is a flag to look at that view again, not a pass/fail.
- **Budgets**: an fps floor set from the baseline (z03: ≥ 60 uncapped in the main views at 1600×900); mean shot luma within ±15 % of the concept; shots as JPG 90, ≤ 5 MB per ticket. Luma says nothing about colour: z06 met it in every view under an orange sun. Whole-frame colour numbers (mean R−B, even masked to the concept's grey pixels) also rated the orange version closest to the concept, so colour is judged by eye on the check views (target-concept §1), against the light-colour rule below.
- **Light-colour rule**: the key (sun) light stays pale, HSV saturation ≤ 0.5 (z06 shipped `0xffc490`, 0.44; the orange `0xff8a28`, 0.84, turned every lit white wall salmon). Warmth the concept shows goes to lamps, emissives, light pools and the sky, not the key. Lit white and pale surfaces in the check views must read the colour the concept paints its white walls.
- **Resources**, exclusive: the pipeline (anything that rebuilds the GLB), the demo's render/look code, the crowd code, codex image jobs, and the Blender MCP.
- **Fix the look at its source**: a builder who finds the look skews a material (greens go yellow, a grey floor reads orange) and does not hold the look code must not bake a counter-grade into textures or a per-material tint. Log it in `DECISIONS.md` as a look issue for the next round that holds the look, or take the look resource for that change. z06 baked five such corrections (pavers, wet floor, crop grade, ivy, soil) around one orange key; when the key was fixed, each became a new error to hunt.
- **Checkpoint**: one commit per ticket on `feat/<area>-alive`; generated binaries (blend, GLB, bakes) committed only by the integration ticket; never push.
- A **State** section the master appends after tickets that change shared ground (new builder module convention, look retuned), so later builders inherit it. It lists every correction that depends on the current look (look-level tints, key scales, texture grades made to survive the light), so whoever changes the look rechecks each one.

## 4. Foundation tickets

These run once, before any area's first round, so every round is judged under the light it will ship in and life lands on finished ground:

1. **Harness, baseline, gap list** (if stage 4 left anything undone).
2. **Element concept sheets**: one `/codex-image-gen` model sheet per element to be modelled (front view + 3/4 view + material swatches on a plain studio background, the approved concept as style `--ref`; z03: `alive/concept/*.prompt.txt`). Builders model from these, not from the busy full-scene concept.
3. **Look**, before any dressing: the lighting, grade, bloom and fog that match the concepts, made the demo's default, under the light-colour rule. Judge it on likeness, view by view beside the concept, as well as on the check views: key colour, the colour of lit white surfaces, warm pools, sun streaks, floor sheen, accent size and brightness. Luma alone does not pass it. A project whose areas sit under different light (exteriors and interiors, day and night) gets one look ticket per light family. The look carries per-material knobs so later tickets tune without a rebuild (z06 `config.js` DUSK: `keyScale`, `tint`, `emissiveBoost`, `emissiveTint` for an emissive's colour, `emissiveDist` for distance gain). Knobs multiply: judge an emissive by its final on-screen size and brightness at near and far distances, not by each factor alone (z06's strips were `emissiveBoost` 2.2 × up to 4 far gain).
4. **Hero surfaces**: the material that fills the most pixels (z03: the wet steel floor), then its reflections.
5. **Crowd**, as _paper billboards_ the way z03 does it, in two tickets (z03: `alive/sprites/`, `walkable-demo/src/crowd.js`, the README's "Crowd" section):
   - **Sprites**: a cast list (`cast.json`: identity, kind walker / standing / seated, height, costume from the design doc) → codex sheets on flat `#00FF00`, one figure per pose (walkers: 4-frame walk cycle front and back; standing: front, 3/4, back; seated: front) → chroma-key cut with feet on the bottom edge → one atlas.
   - **System**: one `InstancedMesh` of quads that turn about Y to face the camera, alpha-tested, unlit and tinted per person from the look's lights; the sprite per frame is chosen by the angle between heading and camera, walk frames advance with distance walked. Groups in `crowd.json` (queue, walk, stand, sit, rail) placed on anchors the GLB carries (seats, queue lanes, rails) and kept on the floor by a downward ray; people also appear in the floor reflections.

## 5. The convergence loop

Areas run one at a time in the order recorded in `ALIVE.md`. Each area runs rounds:

- **Round 1** dresses the whole area, one ticket per zone of the frame: ceiling and services, the hero element, props, signage and floor markings, walls and windows. Add the area's crowd placement and atmosphere (steam from anchors, light cones, dust, depth haze). Every non-conflict row of the area is assigned to a round-1 ticket.
- **Round 2 onwards** is one ticket (split it if it would exceed L), taking the largest open gaps by on-screen area. Light, colour and hero surfaces come before props.
- **Every round ends with a scoring pass**, done by a fresh verifier:
  - Shoot the area's views and sibling surveys, and lay each beside its concept.
  - Re-judge every row of the area: a row closes only when the element reads in the shot, not merely exists in the scene (z03's rows 12 and 26 stayed partial for this reason).
  - Add rows for new gaps the round exposed.
  - Append the round's score and sheet path to the area's history in `GAPS.md`.

**A round ticket passes when its work is sound**: budgets met, no regression, rows judged honestly. A score below the threshold is the loop's input, not a failure. The master adds the next round with `L add` and keeps `L retry` / `L fail` for broken work. This keeps the loop alive where "fail twice, park the leftovers" would end it.

**Stop rules**, checked after each scoring pass:

- **time**: the area's round budget is used, so record the score and start the next area.
- **quality**: the score is ≥ 90 % and the master judges the sheet a match. The area converges, and approval follows (below).
- **stall** (quality only): two rounds in a row each gain under 5 points, or round 6 ends without convergence. Then `L pause`, notify, and show the user the sheet with the remaining rows. The user chooses: push on (more rounds), accept the area as it stands, or repaint the concept (stage 4 for that view).

**Approval** of a converged area:

- **The first quality area of each light family** (§4 Look) sets the look reference for every later area under that light, so pause and wait for the user's approval of its sheet.
- **Every later area**: notify the user with the sheet, mark it `converged, awaiting approval` in `ALIVE.md`, and start the next area. When the user rejects one with notes, add a round ticket for that area at the front of the queue, carrying the notes.

## 6. Integration

After the last area: re-judge the look across all areas against the concepts. Work through the look issues builders logged and the State list of look-dependent corrections, check the budgets, and run the final full-sample rebuild. Then make the final compare and before/after sheets, score every gap row (closed / partial / open / conflict, with evidence) and update the READMEs.

- **Visibility**: the area must not be drawn where it cannot be seen. In the demo's level list, decide whether the zone shows from outside its enclosure (hide it outside, keeping a roof or glass layer if one shows from above, or record why it is visible: window, door, open deck) and whether its art part gets render chunks (measure with the shoot tool before and after; record the numbers if they do not pay). Fly the overview around and over the place: nothing inside should show through glass or openings, and per-zone systems (crowd, fx, lights, reflections) must follow the hidden zone. Central City: README "Visibility", `npm run check:visibility`.

## 7. Hand over

Start `/long-horizon-task start "<goal>"` from the area's art folder. The goal names the approved concept images, the gap list, the areas with their modes, and the threshold. The plan holds the foundation tickets and each area's round 1; later rounds are added as the loop runs.

Sizing:
- Pipeline tickets took 1–3.5 h each in z03, against estimates under 1 h, because each needs a full rebuild, an AO bake and several shot rounds. z03 took 16 h of active time for 2 views.
- The ETA covers the foundation tickets and the time-mode areas (rounds × ticket time). Quality areas are open-ended: state that at plan approval, and report each area's score after every round alongside the long-horizon progress line.
