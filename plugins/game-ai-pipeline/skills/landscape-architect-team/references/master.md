# Master pass

The master pass decides everything the zones inherit. A zone architect sees only `master.json` and its own slice, so anything left vague here becomes 10–20 contradictory guesses later.

## Intake

Topics, each answered by the user, a reference, or (`--decide`) an assumption recorded under `## Assumptions` in `master.md`:

1. **Setting and genre**: world, culture, real-world inspirations.
2. **Era and tech level**: year or period, what technology exists here.
3. **Tone**: mood words, and two or three reference works.
4. **Role in the game**: hub, combat arena, story set piece, open-world district; camera and player mode (third-person, top-down, first-person, vehicle).
5. **Scale**: rough site size in metres, or a comparable real place.
6. **Must-haves**: landmarks, events, factions or mechanics the user already has in mind.
7. **Build target**: engine, player size and movement (step, jump, slope), and the main levels; these become the `build` block (`build.md`).

Ask only the topics the references leave open, in one numbered message, each with your suggested answer.

## Backstory

Write `master.md` sections in this order; each is prose plus bullets, specific enough that a zone architect can place props from it:

- **Profile and era**: one-paragraph identity card (what the place is, when, who runs it).
- **Origin**: how and why it was built, by whom, what it replaced.
- **Importance**: what it means to the city or world, economically, politically, spiritually.
- **People**: factions and everyday users, how each acts toward the place, daily and night rhythm.
- **Timeline**: 5–10 major events from founding to the game's present, each leaving a visible trace (scar, monument, ruin, renovation) you name.
- **Landmarks**: 3–6, each with position, silhouette, purpose and story link.

## Zones

Split the site into 10–20 zones. Each zone has one clear role (market, transit hub, slum edge, temple court…), a polygon in plan coordinates, its neighbours, and a 2–4 sentence brief naming which backstory threads, landmarks and timeline traces it carries. Every square metre of the site belongs to exactly one zone, and every landmark to exactly one zone.

## Style bible

The rules every zone and specialist obeys:

- architecture language: forms, roof types, construction logic, how old and new layers meet
- material palette: 6–10 named materials, each with where it is used and how it weathers
- colour palette: 6–10 hex values with roles (base, accent, signage, light)
- lighting: default time of day and weather, plus any story-driven variants
- signage and typography style
- vegetation and water treatment
- `prompt_block`: one sentence of rendering style appended to every image prompt (medium, lens language, palette words, era cues)

## Shared kit

4–8 element families that repeat across many zones (street lamp, wayfinding sign, door type, bench, barrier, LED screen…). For each: id, name, and why it matters to this place. Pick the families players see most and that carry the most identity.

## Build standards

Write the `build` block per [`build.md`](build.md#master-build-block): datums for every main level, player numbers, construction standards and the modular pieces the architecture language implies. Zones build to these numbers, so a missing one becomes ten different guesses.

## `master.json`

```json
{
  "slug": "", "title": "", "era": "", "profile": "",
  "site": { "width_m": 0, "height_m": 0 },
  "backstory": { "origin": "", "importance": "", "people": [ { "name": "", "relation": "" } ] },
  "timeline": [ { "when": "", "event": "", "trace": "" } ],
  "landmarks": [ { "id": "", "name": "", "pos": [0, 0], "zone": "01", "description": "" } ],
  "zones": [ { "id": "01", "slug": "", "name": "", "role": "", "polygon": [[0, 0]], "neighbors": ["02"], "brief": "" } ],
  "style_bible": { "architecture": "", "materials": [ { "name": "", "use": "", "weathering": "" } ],
                   "palette": [ { "hex": "", "role": "" } ], "lighting": "", "signage": "",
                   "vegetation_water": "", "prompt_block": "" },
  "kit": [ { "id": "", "name": "", "why": "" } ],
  "build": { "datums": [], "player": {}, "standards": {}, "modules": [] },
  "inherited": null,
  "images": [ { "file": "", "kind": "", "prompt": "" } ]
}
```

Coordinates are metres in the plan's frame (see `plans.md`).
