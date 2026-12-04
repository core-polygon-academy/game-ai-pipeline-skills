# Build data

Build data is what a 3D artist or a modelling agent builds the environment from without guessing: every walkable surface, wall, opening, level change and placed object as numbers in one frame. It lives in JSON. Drawings and the greybox are generated from it by `scripts/build_tool.py`, so they always agree with it.

**Authority**, highest first: `build.json` and `spec.json` numbers → generated drawings → `zone.json` / `spec.json` text → `plan.svg` → images. When a lower source disagrees, the higher one wins; fix the lower one when you notice.

## Frame and units

Metres. Plan x east, y south (the SVG frame: origin top-left, north up), z up, with z 0 at the master's main datum. Angles: `rot_deg` and `look_deg` are compass bearings, clockwise from north. An element's `rot_deg` is the direction its **front** faces; its origin is the base centre unless its spec says otherwise. Inside an element (spec pivots, `box_offset_m`, one-off `build` parts) the **local frame** is x to the right as seen looking at its front, y toward the front, z up: the front elevation reads x right, z up, and glTF/Three.js exports it as (x, z, y) with the front on +Z. Polygons are lists of `[x, y]`, or `[x, y, z]` for sloped ground.

## Master `build` block

Written in the master pass into `master.json` as `build`. Every zone inherits it; a zone may add local `levels`, never change these.

```json
"build": {
  "target": { "engine": "", "notes": "" },
  "datums": [ { "id": "L0", "z": 0, "name": "street" } ],
  "grid_m": 0.5,
  "structural_grid": { "spacing_m": [12, 12], "origin": [0, 0], "rot_deg": 0, "notes": "" },
  "player": { "height_m": 1.8, "radius_m": 0.4, "step_max_m": 0.3, "slope_max_deg": 35,
              "jump_up_m": 1.0, "jump_gap_m": 2.5, "camera": "third-person" },
  "standards": { "slab_m": 0.3, "wall_m": { "exterior": 0.5, "interior": 0.2 }, "rail_m": 1.1,
                 "door_min_m": [1.0, 2.2], "corridor_min_m": 2.0, "stair_width_min_m": 1.2,
                 "stair_going_min_m": 0.25, "ramp_slope_max": 0.083, "storey_m": 4.0 },
  "modules": [ { "id": "", "size_m": [0, 0, 0], "use": "" } ]
}
```

- `datums`: every main level of the place, named. Coordinates and placements snap to `grid_m`.
- `player`: from the intake's camera and player mode. These numbers decide every stair, gap and doorway, so state them even under `--decide`.
- `modules`: the repeating wall, floor, façade and railing pieces the style bible implies, so artists build a kit rather than one-off meshes.

## Zone `build.json`

Written by the zone architect beside `zone.json`. Every entry has a unique `id`.

```json
{
  "zone": "03",
  "levels": [ { "id": "L+4", "z": 4, "name": "office floor" } ],
  "surfaces": [ { "id": "S1", "level": "L0", "kind": "floor|road|path|plaza|bridge|catwalk|terrain|water|planting|void|roof",
                  "polygon": [[0, 0]], "z": 0, "thickness_m": 0.3, "material": "", "walkable": true, "access": "open|service|closed" } ],
  "rooms": [ { "id": "R1", "name": "", "level": "L0", "polygon": [[0, 0]], "ceiling_z": 3.0, "use": "", "access": "public|staff|service|closed",
               "floor": "", "walls": "", "ceiling": "", "light": "", "open_to": ["R2"] } ],
  "walls": [ { "id": "W1", "level": "L0", "kind": "exterior|interior|parapet|glazing|fence", "line": [[0, 0], [0, 0]],
               "base_z": 0, "top_z": 4, "thickness_m": 0.3, "material": "",
               "openings": [ { "kind": "door|window|arch|shutter", "operation": "swing|slide|multi-slide|fold|zigzag|roll|lift|open",
                               "at_m": 0, "width_m": 1.2, "sill_m": 0, "head_m": 2.4, "ref": "" } ] } ],
  "structure": [ { "id": "C1", "kind": "column|beam|truss|roof|canopy", "pos": [0, 0], "line": [[0, 0]], "polygon": [[0, 0]],
                   "size_m": [0.5, 0.5], "base_z": 0, "top_z": 8 } ],
  "volumes": [ { "id": "B1", "name": "", "footprint": [[0, 0]], "base_z": 0, "top_z": 12, "roof": "flat|shed|gable|vault|dome|truss", "notes": "" } ],
  "vertical": [ { "id": "V1", "kind": "stair|ramp|escalator|lift|ladder", "from": { "pos": [0, 0], "z": 0 }, "to": { "pos": [0, 0], "z": 4 },
                  "width_m": 1.5, "steps": 24, "ends_outside": false } ],
  "placements": [ { "id": "TM-01", "ref": "kit:<id>|oneoff:<id>|prop:<id>", "variant": "", "state": "new|worn|damaged|broken",
                    "level": "L0", "z": 0, "pos": [0, 0], "line": [[0, 0]], "rot_deg": 0, "size_m": [0, 0, 0], "mount": "floor|wall|ceiling|hung", "room": "R1" } ],
  "sections": [ { "id": "A", "kind": "section|elevation", "cut": [[0, 0], [0, 0]], "look_deg": 0, "depth_m": 20, "why": "" } ],
  "plan_views": [ { "id": "station-office", "level": "L0", "title": "", "rooms": ["R-SO-*", "R-BOOTH"] } ],
  "connections": [ { "id": "X1", "neighbor": "02", "pos": [0, 0], "z": 0, "width_m": 4, "via": "" } ]
}
```

- **surfaces**: everything you stand on or see as ground, one polygon per level and material. `z` defaults to the level's datum; give `[x, y, z]` vertices for slopes. Mark service or secret areas with `access`.
- **rooms**: the **interior floor plan**. Every walkable `floor` surface is divided into named rooms that cover it, public halls included; a room the player sees but cannot enter is `closed`. `ceiling_z` is absolute. `floor`, `walls`, `ceiling` and `light` name the finishes and fittings from the style bible. Rooms joined without a wall list each other in `open_to`; every other room is entered through a door or arch in its walls or by a vertical connector.
- **plan_views**: close-up interior sheets of a group of rooms (`rooms` takes ids or `*` patterns). A level-wide interior plan wider than 50 m makes small rooms illegible, so every room under 60 m² on such a level appears in a plan view.
- **walls**: centre line, absolute `base_z` / `top_z`. `at_m` is the distance along the line from its first point to the opening's near edge; an opening stays within one segment. `operation` says how a door moves (swing, slide, fold, roll…). Doors and shutters named in a kit spec carry `ref`.
- **volumes**: the massing of buildings and landmarks the player sees but does not enter (entered interiors are built from surfaces and walls).
- **vertical**: every level change. Stairs give `steps`; the riser is `rise / steps`. Both ends land on a surface at their `z`, or set `ends_outside` when the end lies in a neighbour zone.
- **placements**: one entry per instance, never "x6". Linear things (rails, fences, light strips, kerbs) use `line`, with `size_m` `[thickness, height]`. A placement takes its size from its spec (by `variant`: the variant's name, `code`, or a code word in its name such as `G-7W`; else the spec's `size_m`), from the `zone.json` prop's `size_m`, or from its own `size_m`. A one-off placement's `size_m` is its **envelope**: the reserved box the specialist designs inside. Furniture and fixtures inside a room are placements too (desks, lockers, consoles, sinks, WCs, shelving), each tagged with its `room`, with 0.9 m clear in front of every door, desk and locker.
- **sections**: at least 2, roughly perpendicular, chosen so every walkable level and every vertical connector is cut or lies within `depth_m` beyond the cut. Add an `elevation` (a cut placed outside, looking at the face) for each landmark face and main frontage. `why` names what the cut explains.
- **connections**: where the walk crosses into a neighbour, on a walkable surface; the neighbour lists the same point (within 1 m, same `z`, similar width).

`zone.json` props each carry an `id`, a `count` equal to their placements, and a `size_m` `[w, d, h]` unless every placement gives one. A prop built from a spec sets `placed_as` (`oneoff:<id>` or `kit:<id>`) and is placed by that ref; a prop that is really a level change or structure (escalators, a stair) is built as that element with `"prop": "<prop id>"`, which counts toward the prop. `kit_used` counts equal kit placements.

## Tool

```bash
T=$SKILL_DIR/scripts/build_tool.py
python3 $T check <project> [zone-id | spec:<id> ...]   # no ids: everything; exit 1 on any error
python3 $T draw  <project> [zone-id ...]   # zones/<nn>-*/drawings/: plan-<level>, interior-<level> (+ interior-<level>-<view>), section-<id>
python3 $T pack  <project>                 # build/: greybox.obj + .mtl (with ceilings), zones/<nn>.obj + .png preview, placements.csv, rooms.csv, check.txt
```

`check` enforces the rules above against the master `build` block: ids and levels resolve, risers within `step_max_m`, ramp slopes, stair and door minimums, openings on their wall, both ends of every connector on a surface, counts against `zone.json`, one-off specs inside their envelopes, reciprocal connections, every walkable surface reachable on foot from a connection, section coverage, and rooms: every floor divided into rooms (80% coverage), each room on its floor with headroom over the player and a way in, and furniture inside its room. Specs need numeric `size_m`, `origin`, `front`, an `ortho.svg`, and complete `moving_parts`. Warnings are judgement calls: resolve each, or leave it with a reason in `progress.json` issues.

Read the drawing PNGs after `draw`: they show what the data says, so a wrong-looking drawing is wrong data. An interior plan must read as a buildable floor plan: every room named and entered, furniture clear of walls and door swings.

## Build pack (lead architect)

After every zone and one-off is done:

1. Run `check` on the whole project and fix every error, in the data, by re-dispatch, or by recording a `failed` unit.
2. Run `draw` and `pack`.
3. Write `build/README.md` for the artist: frame and units, the room schedule (`rooms.csv`), OBJ axes (right-handed Y-up: X east, Y up, Z south), datums, player numbers and standards from the master `build` block, the authority order, the file index (per zone: `build.json`, drawings; per spec: `spec.json`, `ortho.svg`), and every open warning or issue.

Done when `check` reports 0 errors, every zone has its drawings (including an interior plan for every level with rooms), `build/` holds the greybox, `placements.csv`, `rooms.csv` and `check.txt`, and the README lists every remaining warning.

## Retrofit

`build <slug>` adds build data to a project made before this file existed. Run it as a rolling queue through the subagent slots:

1. Add the master `build` block (ask the intake's build-target questions, or decide and record assumptions under `--decide`).
2. One specialist subagent per spec: add the build fields and `ortho.svg` per `specialist.md`, keeping every existing value.
3. One zone subagent per zone: write `build.json` from `zone.json`, `plan.svg` and the specs, interiors included (rooms, interior walls and doors, furniture), add `id` and `size_m` to props, run `draw` and `check` for the zone, and move plan positions only where the data proves them wrong (record each move in `zone.md`).
4. Build pack, then rebuild the deck.
