# Specialists

A specialist designs one element family (shared kit) or one unique set piece (one-off) down to what a 3D artist and a level designer need.

## Dispatch (lead architect)

Unit ids are `kit/<id>` or `oneoff/<id>`. Mark each `running`, then launch one `general-purpose` Agent per element through the subagent slots (SKILL.md, at most `parallel` running at once), with:

```
You are the specialist for <kit element | one-off piece> "<name>" (id <id>) of the landscape project at <project path>.
Read $SKILL_DIR/references/specialist.md (section "Specialist"),
$SKILL_DIR/references/plans.md (section "Orthographic sheet"),
$SKILL_DIR/references/images.md (skip if images are off),
<project>/master/master.json and master.md<, and for a one-off: the requesting zone.json files
and the envelope size_m of its placement in their build.json>.
Why it matters: <why>. Work into <project>/specialists/<id>/ and <project>/images/. Images: <on|off>.
Run unattended. Reply with status, files written, and how each "Done when" item is met.
```

Set each unit `done` or `failed` from the reply and the files on disk.

## Specialist

Design the element so it is unmistakably of this place: derive its form from the style bible's architecture language, its materials from the palette, its wear from the timeline.

Write `spec.json` and its readable twin `spec.md`:

```json
{
  "id": "", "name": "", "scope": "kit|oneoff", "zones": ["01"],
  "concept": "",
  "dimensions": { "height_m": "", "width_m": "", "depth_m": "", "notes": "" },
  "size_m": [0, 0, 0], "origin": "base centre", "front": "",
  "moving_parts": [ { "part": "", "motion": "", "pivot_m": [0, 0, 0], "axis": "", "range": "", "duration_s": 0, "sound": "" } ],
  "modular": [ { "piece": "", "size_m": [0, 0, 0], "reuse": "" } ],
  "collision": "",
  "materials": [ { "name": "", "part": "", "texture_notes": "" } ],
  "variants": [ { "name": "", "difference": "", "where": "", "size_m": [0, 0, 0] } ],
  "states": [ { "name": "new|worn|damaged|broken", "look": "" } ],
  "mechanics": "",
  "placement_rules": "",
  "images": [ { "file": "", "prompt": "" } ]
}
```

- `mechanics`: how players and NPCs interact (opens, lights, breaks, climbable, displays info); "none" is a valid answer when stated.
- `placement_rules`: spacing, orientation, where it goes and never goes, as a zone architect would apply them.
- `size_m`: `[width, depth, height]` in metres of the default variant's bounding box; a variant of another size gives its own. `dimensions` keeps the prose detail. A one-off fits inside the envelope its zone reserved.
- `origin` and `front`: the point that sits on a placement's `pos` and the face that points along its `rot_deg` (see `build.md`, "Frame and units"). When the origin is not the base centre of the `size_m` box, add `box_offset_m` `[x, y]`: the box centre in the local frame, measured from the origin (on the spec or on a variant).
- `moving_parts`: one entry per part that moves, with its pivot in the element's local frame (metres from `origin`; x to the right as seen looking at the front, y toward the front, z up), its axis, travel (degrees or metres) and time. Empty when nothing moves.
- `light`: on anything that emits light, per variant: type (point, spot, area), colour hex, intensity, `range_m`, and cone angle for spots, so the engine can light it.
- `modular`: the separate meshes an artist makes and how often each repeats inside the element; `collision`: the simple shape that stands in for it (box, hull, per part).
- `build`: only on a piece the player walks into or onto (catwalks, decks, interiors): its `surfaces`, `rooms`, `walls`, `structure`, `vertical` and furniture `placements` in the `build.json` schema, in the element's local frame. The zone architect transforms them into the zone's `build.json` at the placement's `pos` and `rot_deg`.

Draw `ortho.svg` per `plans.md` ("Orthographic sheet") and render `ortho.png`.

Done when every field is filled, there are at least 2 variants (kit) and 3 states, `build_tool.py check <project> spec:<id>` (see `build.md`) reports 0 errors, `ortho.png` shows every dimension in `size_m` and every pivot, and the image exists (images on).
