# Stage 4: target concept

The target concept is the picture the polish pass chases. It must be painted _over the demo's own frame_, so every element in it has a place in the real scene and the polish can be measured shot against concept. A concept painted from scratch drifts in camera and layout and cannot be compared.

`A` below is the area's alive folder (z03: `blender/art/z03/alive/`).

## 1. Pin the views

Walk the demo with the user's chosen area in mind and propose 2–4 views: the area's hero view, a view down its longest axis, and a closer view of its focal element. Pin each in `A/views.json` as player position, look-at point, pitch, boom length and fov (format and coordinate notes: z03's `alive/views.json` `about` field). Add a `concept` field later, once the view has an approved image.

Also pin 1–2 **check views** with no concept: walking height, close to lit white or pale surfaces (a wall in the sun, a canopy, a deck). The hero views are wide and full of lamps and accents that hide a light-colour cast; a white wall up close shows it at once. In z06 the orange sun passed every hero view, and the user found it on the upper ring and under the café pergola.

## 2. Build the shoot harness

`A/shoot_alive.mjs`: Playwright drives the running demo, teleports to each view, hides the HUD, waits for the frame to settle, writes `<id>.png` at 1600×900 plus `shoot.json` (fps, draw calls, triangles, console errors). `A/compare.py`: lays each shot beside its concept as `compare_<id>.jpg`, and stacks several shot folders as rows for before/after. Copy both from z03 and change the paths; the skill's `scripts/accent_share.py` runs beside them unchanged (see polish-plan Verify). Stage 5 reuses them for the baseline, every ticket's evidence and the final sheets.

Done when one run writes a clean shot for every view with 0 console errors.

## 3. Paint the variants

Per view, run `/codex-image-gen` with `--count 4` and two kinds of `--ref`: the demo shot (composition) and 1–2 of the design doc's concept images (style, palette). Launch the views as parallel background jobs, at most 6 at a time (more hit HTTP 429). Save as `A/target/<view>_<n>.png` with the prompt beside it in `<view>.prompt.txt`.

The prompt has three parts, in this order:

1. **Lock**: "Repaint the first reference image as finished concept art. Keep its camera, framing, horizon, perspective and every architectural element exactly where it is: walls, columns, ceiling structure, floor lines, signs, the player character in the centre."
2. **Style**: medium and palette from the design doc's concept art, named concretely ("anime-styled semi-realistic game concept art, crisp linework, painterly cel shading, dark teal steel, off-white moulded panels, hazard yellow, cyan LED accents").
3. **Life**, drawn from the design doc's story of the place: who is there and what they are doing (crowds, queues, people seated, staff at work), light (time of day, warm pools, glow, haze), wear (wet floor and reflections, grime, scuffs, stains), dressing (props, luggage, signage, posters, pipes, vents, stalls), air (steam, dust, light cones). Name concrete items the area's spec lists, so the concept adds what the place should hold rather than generic clutter.

End with "no watermark"; allow text only as the doc's own signage.

Vary the four variants along one axis the user can choose between (crowd density, time of day, how worn the place is), stated in the prompt, so the pick is a real choice rather than four near-copies. Run each variant as its own call with only its level of the axis in the prompt (`<view>_<n>.prompt.txt`, one image each): asked for four graded images in one `--count 4` call, codex shuffles or ignores the order.

## 4. Gate

Read every image and flag the ones that moved the camera or rebuilt the architecture; when every variant of a view drifts, regenerate that view once with the Lock part made stricter (name the lines that must hold: "the near wall keeps the same top edge and floor line; do not widen the room or pull the camera back"). Flagged images stay on the page, marked drift, since the user may still prefer one.

Build the picker page (SKILL.md Gates): one section per view with the demo shot first, every variant with its pitch, drift flag and your suggestion, and a general question for any rule the variants disagree on (z09 round 4: some repainted plain ceilings as timber). The viewer's overlay key shows the demo at 50 % over a concept, which is how the user checks drift. A per-view `magick montage` sheet (`<view>_sheet.jpg`, demo first) is still useful for your own review.

A pick of "2 but with 4's lighting" is another round: regenerate from the picked image as `--ref` with the change stated. Approved images go to the project's images folder as `<area>-concept-view<N>_<k>.png` (z03: `images/z03-concept-view2_2.png`) and into `views.json` as the view's `concept`.
