# Bible sheets

A **bible** fixes an entity's design so every later image of it matches. Each entity gets `bible/<type>/<entity>/` (or the project's equivalent) containing its sheet images, their sidecar prompts and `<entity>.bible.md`.

## Which entities get one

| Tier | Entities |
|---|---|
| minimal | recurring characters |
| balanced | recurring characters, locations and props (appearing in two or more assets), plus the style guide |
| maximum | every character, location and named prop, plus the style guide and a colour script |

## The `.bible.md` text is authoritative

The text spec wins over the images. When a sheet disagrees with it, regenerate the sheet. When the project already has an authoritative entity file (for example `data/characters/06-elise.md`), the bible links to it and records only the visual facts that file lacks. Contents:

- links to each sheet and its sidecar prompt
- proportions and height in heads, plus real-world height when known
- palette as hex values
- materials and textures
- outfit or variant list
- identity anchors: the features every image must keep (hairline, scar, cup handle shape)
- do / don't notes from user feedback

## Sheet contents

**Character**
- turnaround: front, ¾, side, back; same scale, neutral pose
- T-pose and A-pose
- expression sheet: 6–8 expressions chosen from the character's voice and story beats
- costume sheet: one full figure per outfit, when the story needs more than one
- detail callouts: hands, accessories, hair construction
- palette swatches with hex values
- height lineup against the other characters, when two or more exist

**Location**
- top-down floor plan **drawn by the agent as SVG**: walls, doors, windows, furniture and recurring props at fixed positions, labelled, with numbered camera markers and view cones. Render it to PNG (`rsvg-convert`, `qlmanage`, or a headless browser) for use as `--ref`.
- 2–3 establishing views, one per camera marker, generated with the plan PNG and the style guide as references. Name each view after its marker.
- lighting / time-of-day variants only where the story uses them
- palette and materials

**Prop** (recurring props)
- orthographic views: front, side, top
- scale against a hand or a character
- material and colour callouts with hex values

**Project-wide**
- style guide: rendering style, line and shading rules, palette, how references were combined
- colour script (maximum tier): one thumbnail per scene in story order, showing the palette and lighting shift

## 3D projects

Make the character turnaround strictly orthographic for use as a modelling reference: front, side and back on a shared baseline at the same scale, T-pose, flat neutral lighting, no perspective, no cast shadows. Draw prop orthographics on the same grid.

## Reusing existing sheets

Inventory what an existing sheet already shows and generate only the missing views, using the existing sheet plus the entity's source reference photo as `--ref`. A user-approved sheet keeps its place and filename unless the user asks to replace it.
