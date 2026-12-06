---
name: alive-pass
description: >-
  Takes a game or fiction place from architecture design doc to a lived-in 3D scene: greybox
  walkable demo, a modelled and textured area, target concept art painted over demo
  screenshots, then a polish loop that converges each area on its concept. Use when the
  user wants a design doc turned into a walkable greybox, or a 3D area (landscape or interior)
  polished, dressed or made to feel alive like its concept art; starts at whatever stage the
  project has reached.
---

# Alive pass

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

A place goes through five stages, each closed by a **gate**: the user looks at the result and approves or picks before the next stage starts. The skill's job is to carry one area of a project from wherever it stands to _alive_: crowded, lit, worn and dressed like its approved concept art.

Reference run: zone 03 of Central City, bundled in [references/z03/](references/z03/README.md). Every "z03: `<path>`" in this skill and its references is relative to that folder, which mirrors the original project layout; its README maps each stage to its files. Its files are the worked example for every stage; read them when a step says "as in z03". Zone 06 is the second run; `references/z03/blender/art/z06/.long-horizon/DECISIONS.md` shows what an early wrong light colour costs (T-002.3 and the workarounds after it). The bundle holds text, code and a few downscaled images only; GLBs, blends, textures and shot PNGs stay in the original Central City project (branch `feat/z03-alive`, not bundled), needed only to run the z03 demo itself.

## Start: find the stage

Ask which project and area if the request does not name them, then check what exists and enter at the first stage whose output is missing:

| Stage | Output that marks it done |
|---|---|
| 1 Design doc | Concept art plus a floor plan or section for the area |
| 2 Greybox walkable | A browser demo the user can walk through the area in |
| 3 Base art pass | The area modelled and textured, loading in the demo |
| 4 Target concept | One approved concept image per chosen view |
| 5 Polish | `.long-horizon/` in the area's art folder: hand over to `/long-horizon-task resume` |

Record the stage, the area, its paths and every gate answer in `ALIVE.md` in the area's art folder (z03: `blender/art/z03/`). Read it first on every later run; it is how the next session knows what the user already approved.

## Gates

At each gate, show the work, then ask. **Image gates** (concept picks, variant rounds) use a picker page, not AskUserQuestion: write `A/<round>/picker.json` (views, each with its demo shot and variants, a one-line pitch per variant, `flag` for drift, `rec` for your suggestion, optional general `questions`), run [`scripts/picker/build_picker.py`](scripts/picker/build_picker.py) `picker.json`, check it headless (no page errors, no broken images), `open` the `index.html`, and wait. The user ticks picks, writes notes and requests another round per view, then pastes the exported feedback back; parse that text, not the page. Non-image gates (run mode, scope) use AskUserQuestion. The stage after a gate starts only on the user's answer; a gate the user already passed (recorded in `ALIVE.md`) is not asked again.

## 1. Design doc

Look for the area's architecture design: concept art, floor plans, sections, elevations, a room schedule (z03: `zones/03-ticket-hall/` with `zone.md`, `build.json`, `drawings/`, plus `images/z03-*.png`). If none exists, ask the user for one; if they have none, offer `/landscape-architect-team`, which writes the design and its build pack.

Done when the doc gives the area's footprint and heights (plan or section) and at least one concept image of its mood. **Gate:** the user confirms this doc is the source. Numbers in the build data outrank the concept images, which show mood, not scale.

## 2. Greybox walkable demo

Build a three.js walkable from the doc's greybox (z03: `build/zones/<nn>.obj` → `walkable-demo/`): third-person capsule with BVH collision, spawn points per area, a free-fly overview camera, a HUD. Copy the z03 demo's structure (`walkable-demo/src/`, `README.md`, `WALK-TEST.md`) rather than designing anew; `/threejs-builder` covers a project starting from nothing. Stream zones by distance and give each one a visibility decision in the level list (hidden while the camera is outside its enclosure, or why it shows from outside), checked by a script; Central City's `tools/check_visibility.mjs` and README "Visibility" are the model.

Done when `npm run build` passes and a walk test reaches every connection the plan lists. **Gate:** the user walks it and names the area to polish; record it in `ALIVE.md`.

## 3. Base art pass

Model and texture the chosen area with a headless, scripted Blender pipeline that rebuilds from the untouched greybox every run (z03: `blender/scripts/art_z03/run_all.sh`, notes in `blender/art/z03/README.md`). Textures come from `/codex-image-gen` as tileable maps; the export is one GLB the demo loads for the area, with the greybox kept as the far level of detail.

**Pipeline rule** (stages 3 and 5): builds, bakes, exports and every check run headless (`Blender -b`); the build scripts are the record, and nobody edits a `.blend` by hand. A builder may also use the Blender MCP as a _sketchpad_ when a live look helps (blocking out a shape, judging proportions, trying an imported asset), choosing per task; the result counts once it is written into the build scripts and comes out of a headless rebuild. The MCP drives the user's open Blender, so the agent works in a new scene `_mcp_<ticket>` it deletes afterwards, leaves the user's scenes and file untouched (no save, close, revert or file open), and only one agent uses it at a time. Verifiers stay headless. Write this rule into each long-horizon `profile.md`.

Done when every greybox element in the area is either replaced by a modelled one or listed in `ALIVE.md` as kept on purpose, and the walk test still passes. **Gate:** the user walks the textured area and accepts it as the base to polish. A flat, empty base (z03 before the pass: clean walls, an empty floor, no people) is the expected state here; the next stages add the life.

## 4. Target concept

Shoot the area at 2–4 pinned views, paint 3–4 lived-in concept variants over each shot, and let the user pick. Read [references/target-concept.md](references/target-concept.md) before shooting.

Done when every view has one approved image saved in the project's images folder and recorded in `ALIVE.md`. **Gate:** the user picks per view (a variant, a hybrid for another round, or a new direction).

## 5. Polish

Make each area **converge** on its approved concept: rounds of work per area, each scored against the gap list, run with `/long-horizon-task`. Read [references/polish-plan.md](references/polish-plan.md) before planning.

**Gate:** the user sets a mode per area. **quality** loops rounds until the area converges, then moves to the next area. **time** gives the area a fixed round budget, then moves on. Record the modes in `ALIVE.md`.

Done when every quality area has converged and been approved (or accepted by the user at a stall), and every time area has used its round budget. The run's `FINAL.md` closes the alive pass: each area's score and round history, and the final demo | concept sheets.

**Touch-ups while it runs.** The user will walk the demo mid-pass and ask for fixes ("too bright", "too orange"). These touch the files the running ticket holds (z06: the dusk look in `config.js` was being edited by T-012), so before editing, pause the task (`/long-horizon-task` pause) or wait for the current ticket, then record the touch-up as a ticket or a State entry in `profile.md` so later tickets build on it. Otherwise the touch-up and the ticket's work end up tangled in the same files and one commit.
