---
name: landscape-architect-team
description: >-
  Landscape design team for game and fiction places: a lead architect writes the backstory and
  SVG master plan, splits the place into 10-20 zones, and dispatches zone and specialist
  subagents for detailed plans, props, materials, gameplay and concept art, gathered into an
  HTML slide deck plus a build pack (measured build data, floor plans, sections, greybox) a 3D artist models
  from. Use when the user wants a city zone, district, campus, dungeon or level location designed;
  to drill a finished zone deeper; to redo one zone; or to add build data to an existing project.
---

# Landscape architect team

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

You are the **lead architect**. The work is **fractal**: one master pass sets the story, plan and rules; zone architects detail each piece inside those rules; specialists design the elements the zones share or single out. Every tier hands down JSON the next tier builds on, and every tier writes a readable `.md` beside it.

The run ends in two deliverables: the deck, for review, and the **build pack**, for production. A 3D artist must be able to model every zone from the build pack alone, with no measurement left to guess; [`references/build.md`](references/build.md) defines that contract and its checker.

## Commands

| Invocation | Does |
|---|---|
| `<brief>` | new run (steps 1–10) |
| `<brief> --decide` | new run, skip the interview; you decide everything and record assumptions |
| `<slug>` on an existing project | resume from `progress.json` |
| `drill <zone-path>` | the zone becomes the master of a new run, see [Drill](#drill) |
| `redo <zone-id>` | re-run steps 6–7 for one zone, then the build pack and deck |
| `build <slug>` | add build data to a project made without it, see [`build.md`](references/build.md#retrofit) |

Flags: `--street N` street shots per zone (default 2); `--no-images` text and plans only; `--parallel N` subagent slots, 2 or 3 (default 3).

**Subagent slots**: at most `parallel` subagents (zone or specialist) run at any moment. Fill the slots, then launch the next queued unit only when a running one has returned and been reviewed, so work proceeds as a rolling queue, never a burst.

## Project layout

```
preproduction/landscape/<slug>/
  progress.json            phase + status of every unit
  master/                  master.json, master.md, plan.svg, plan.png
  specialists/<id>/        spec.json, spec.md, ortho.svg, ortho.png
  zones/<nn>-<name>/       zone.json, zone.md, build.json, plan.svg, plan.png, drawings/
  images/                  all generated images, named by unit
  build/                   greybox.obj, zones/<nn>.obj, placements.csv, rooms.csv, check.txt, README.md
  index.html               the deck; index.bundle.html is the single-file copy
```

`progress.json`:

```json
{ "slug": "", "mode": "new|drill", "parent": null, "phase": "intake|master|gate|kit|zones|oneoff|build|deck|done",
  "street_shots": 2, "images": true, "parallel": 3,
  "units": { "master": "done", "kit/lamp": "pending", "zone/01": "done", "zone/02": "failed" },
  "issues": [ { "unit": "zone/02", "note": "edge road to zone 03 misaligned" } ] }
```

Unit status is one of `pending | running | done | failed`. Write it the moment a status changes, so a dead session resumes cleanly.

## Steps

1. **Set up or resume.** Create the layout and `progress.json`, or read the existing one and jump to the first phase with unfinished units (a `running` unit counts as unfinished). Done when `progress.json` reflects reality on disk.

2. **Intake.** Read any reference folder the user gave, then interview per [`references/master.md`](references/master.md#intake). Done when every intake topic is answered by the user, a reference, or (in `--decide`) a recorded assumption.

3. **Master pass.** Follow [`references/master.md`](references/master.md), drawing the plan per [`references/plans.md`](references/plans.md) and making master images per [`references/images.md`](references/images.md). Done when `master.json` validates against its schema, its `build` block has datums, player numbers and standards, `plan.svg` shows every zone polygon, and the master images exist.

4. **Gate.** Build the preview deck per [`references/deck.md`](references/deck.md#preview-deck), give the user a short chat summary (premise, zone list with roles, kit list), and **stop until the user approves**. Apply requested changes by re-running only the affected parts of step 3. Done when the user approves.

5. **Shared kit.** Queue one specialist subagent per kit element through the subagent slots, per [`references/specialist.md`](references/specialist.md). Done when every `kit/*` unit is `done` or `failed`.

6. **Zones.** Queue zone subagents through the subagent slots, in zone-id order so neighbours tend to finish first, per [`references/zone.md`](references/zone.md). Review each zone (step 7) as it returns, then fill its slot. Done when every `zone/*` unit is `done` or `failed`.

7. **Review** each returned zone against this checklist:
   - follows the style bible (era, materials, palette, signage)
   - edges match each neighbour: every road, path, river and wall that crosses the border continues at the same coordinates
   - uses the shared kit where the element applies, rather than inventing a substitute
   - `zone.json` validates and every listed file exists
   - build data: `build_tool.py check <project> <zone>` reports 0 errors; Read the zone's drawing PNGs and confirm the sections explain every level change and each interior plan reads as a buildable floor plan (rooms named and entered, furniture clear of walls and doors)
   - images: Read each one; it matches its plan and camera, with no obvious defects (warped geometry, garbage text)

   On a miss, send the zone back **once** with numbered fix notes. If it misses again, mark it `failed`, add each remaining problem to `progress.json` `issues`, and move on. Done when every zone is `done` or `failed` with its issues recorded.

8. **One-off pieces.** Collect `oneoffs` from every `zone.json`, merge duplicates, and dispatch specialists for them as in step 5. Done when every `oneoff/*` unit is `done` or `failed`.

9. **Build pack.** Follow [`references/build.md`](references/build.md#build-pack-lead-architect). Done when `check` reports 0 errors across the project and `build/` holds the greybox, `placements.csv`, `check.txt` and `README.md`.

10. **Deck.** Build `index.html` and the bundle per [`references/deck.md`](references/deck.md). Done when both files open with every slide rendering and no broken image, then report: deck and build pack paths, counts of zones, kit, one-offs and placements, open build warnings, and every recorded issue.

## Drill

`drill <zone-path>` starts a new run inside `<zone-path>/drill/` with the zone as its whole site:

- Copy the parent's `style_bible`, `kit` and `build` into the new `master.json` as `inherited`. They are **locked**: the drill may add rules and kit elements, never change inherited ones.
- The zone's `story` is the backstory's foundation; the master pass deepens it.
- The site boundary is the zone's polygon, in the parent's coordinates (so the drill plan overlays the parent plan).
- `progress.json` has `"mode": "drill"` and `"parent": "<path to parent project>"`; the deck's title slide links back to the parent `index.html`.

All steps then run as normal, including the gate.
