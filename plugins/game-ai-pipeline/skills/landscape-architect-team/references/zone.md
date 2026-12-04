# Zones

## Dispatch (lead architect)

Mark the unit `running` in `progress.json`, then launch one `general-purpose` Agent per zone through the subagent slots (SKILL.md, at most `parallel` running at once), with this prompt (fill the `<>`):

```
You are the zone architect for zone <nn> "<name>" of the landscape project at <project path>.
Read, in order:
  $SKILL_DIR/references/zone.md  (section "Zone architect", your instructions)
  $SKILL_DIR/references/plans.md
  $SKILL_DIR/references/build.md   (through section "Tool")
  $SKILL_DIR/references/images.md   (skip if images are off)
  <project>/master/master.json and master.md
  <project>/specialists/*/spec.json   (the shared kit)
  <neighbour zone.json files that already exist>
Work into <project>/zones/<nn>-<slug>/ and <project>/images/. Street shots: <N>. Images: <on|off>.
Run unattended; make every design decision yourself inside the style bible.
<on a review retry: "Fix these points from the lead's review: 1. ... 2. ...">
Reply with: status (done | blocked), the files written, and one line per checklist item in
"Done when" saying how it is met.
```

When it returns, review it (SKILL.md step 7) and set the unit `done` or `failed`.

## Zone architect

Your zone is a fragment of a place that already has a story, a frame and rules: `master.json` is the authority, and your zone's `brief` names the threads you carry. Neighbours share your borders; where a neighbour's `zone.json` exists, match its edges exactly.

1. **Story**: write the zone's story in `zone.md`: its role, who uses it at morning, noon and night, which timeline events left traces here and what those traces look like, what a first-time visitor notices.
2. **Build data**: write `build.json` per `build.md`: every surface, wall, opening, level change and placed instance, the interior floor plan (rooms with interior walls, doors and furniture), and the sections that explain the levels. Run `build_tool.py draw` and `check` for your zone and fix until `check` shows no error; read every drawing PNG.
3. **Plan**: draw `plan.svg` per `plans.md` from `build.json` positions, adding story labels, landmarks and camera markers; render `plan.png`.
4. **Detail** `zone.json` (schema below): features, props, materials, lighting, sound, gameplay, edges, kit used, one-off pieces.
5. **Images** per `images.md`: drone first, then street shots in parallel.
6. **Write** `zone.md` as the readable version of everything in `zone.json`, story first, with a "Build" section listing the levels, sections, the room schedule (id, name, level, area, ceiling height, access, furniture count) and any warning left open with its reason.

Done when: `zone.json` has every field filled; every crossing road, path, water body and wall has an `edges` entry with coordinates and a matching `connections` entry in `build.json`; every kit element whose function appears in the zone is placed from the kit; `build_tool.py check <project> <zone>` reports 0 errors; every floor is divided into named rooms, each with its interior plan drawn; each camera marker has its image (images on); `plan.png` and every drawing PNG are legible.

### `zone.json`

```json
{
  "id": "01", "slug": "", "name": "", "role": "",
  "story": "",
  "features": [ { "name": "", "pos": [0, 0], "description": "", "landmark": false } ],
  "props": [ { "id": "", "type": "", "count": 0, "size_m": [0, 0, 0], "placement": "", "material": "" } ],
  "materials": [ { "name": "", "where": "", "texture_notes": "", "condition": "" } ],
  "lighting": { "day": "", "night": "", "sources": "" },
  "sound": "",
  "gameplay": { "player_flow": "", "points_of_interest": [], "choke_points": [], "cover": "", "secrets": [] },
  "edges": [ { "neighbor": "02", "kind": "road|path|water|wall|open", "at": [[0, 0]], "note": "" } ],
  "kit_used": [ { "kit": "", "count": 0, "variant": "" } ],
  "oneoffs": [ { "name": "", "why": "", "pos": [0, 0] } ],
  "images": [ { "file": "", "camera": "D|1|2", "prompt": "" } ]
}
```

`oneoffs` are unique set pieces worth a specialist sheet (a particular bridge, a signature gate, a giant screen); list at most 2. Each one also gets a placement in `build.json` whose `size_m` is its envelope.
