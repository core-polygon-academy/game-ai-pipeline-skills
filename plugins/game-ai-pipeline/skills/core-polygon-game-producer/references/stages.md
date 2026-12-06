# Stage ladder

Seven stages, each ending in a **hand-off artifact**: files in the project folder that the next stage reads. The agent has no memory between sessions, so a stage only counts as done when its artifact exists on disk. The folder names below are the course's teaching layout; accept any equivalent the project already uses (the scan lists the common variants).

| # | Stage | Bucket | Hand-off artifact |
|---|---|---|---|
| 1 | Idea | Ideation and concept | `idea.md` + `references/` |
| 2 | Design doc | Ideation and concept | GDD (`docs/gdd/` or `docs/design/gdd.md`) |
| 3 | Pre-production | Pre-production | approved assets + asset board |
| 4 | Production | Production | playable build from approved tickets |
| 5 | Playtest | Production | bug reports fed back as tickets |
| 6 | Build and deploy | Deployment and shipping | a link anyone can open |
| 7 | Launch | Deployment and shipping | trailer + store page |

The **frontier** is the earliest stage whose exit check fails. Later artifacts do not move it: a project with code but no GDD sits at stage 2.

Skills named here are from the course plugin (`game-ai-pipeline`, may show as `game-ai-pipeline:<name>`) unless marked.

## 1. Idea

**Exit check:** `idea.md` answers Who / Goal / Feeling / Limits; `references/` exists with a `README.md` saying why each image is there.

`idea.md` template (about five lines):

```
# <Working title>
<Who plays, and what they do.>
<The feeling, in one line.>
<Limits: length, controls, device.>
References: references/
```

`references/` layout: `README.md`, `01-character/`, `02-environment/`, `03-props/`, `04-ui/`, `05-style/`, `06-motion/links.md`. One topic per folder; file names say what is in the picture (`forest-path-night.jpg`). A moodboard exported as an image or PDF goes in `05-style/`.

Next moves:
- Blank folder: ask for the idea in the user's own words, or for reference images they already have. Write `idea.md` from the answers.
- Fuzzy idea: run `/grill-me` (Matt Pocock, user-typed) to settle it into `decisions.md`, then write `idea.md`.
- No references: ask the user to drop images in; offer `graphic-design-prompt` for a moodboard brief or `character-from-photo` when they have a photo.
- Several directions and no pick: `design-exploration`.

## 2. Design doc

**Exit check:** the GDD has all nine sections of [gdd.md](gdd.md), each ending in done checks, and no item left under *Open*.

Next moves:
- No GDD: escort the user through [gdd.md](gdd.md).
- GDD with gaps: name the missing sections and fill them one at a time, interviewing for each.
- Section 5 (concept art, style tile) missing: `design-exploration`, images through `codex-image-gen`.
- Engine still open: settle it with [engines.md](engines.md) before section 6 is written.

## 3. Pre-production

**Exit check:** asset list approved, bible sheets approved, assets gathered and reviewed, files renamed and archived, a one-page asset board published (`docs/assets/ASSET-MANIFEST.md`, `docs/assets/board/`).

`asset-preproduction` is the manager for this stage; start there and let it delegate. Reach for a specialist directly when the user asks for one kind of asset:

| Need | Skill |
|---|---|
| Asset list, bibles, gather, review, board | `asset-preproduction` |
| One image or texture | `codex-image-gen` (or `playground-image-gen`, if installed, for fast batches) |
| Design options for a character, prop or place | `design-exploration` |
| 3D character or prop | `image-to-3d-model` (needs Blender MCP) |
| A level, district or campus layout | `landscape-architect-team` |
| Design doc to walkable, polished 3D area | `alive-pass` |
| BGM, SFX, voice | `browser-audio-production` |
| Any job running hours | `long-horizon-task` |

Blender skills need Blender MCP connected; setup is in [engines.md](engines.md).

## 4. Production

**Exit check:** spec approved, tickets approved, every ticket built and its acceptance boxes ticked by a separate verifier.

Follow [production.md](production.md).

## 5. Playtest

**Exit check:** the user has played start to end on the target device; every bug is logged and turned into a ticket; regression run after the fixes.

Bug log in `docs/playtest/bugs.md` (or the shared spreadsheet the team already uses), one row per note:

```
| No. | Kind | Title | Severity | Reproduce Steps | Expected Result | Actual Result | Status |
| BUG-007 | Bug | A light counts twice | High | Touch a light, touch it again fast | Score stays at 2 (ticket 02) | Score shows 3 | Open |
```

Kind is Bug or Improvement. Expected Result cites the ticket done check it breaks. Each open row becomes a new ticket in the production tickets folder. Also check restart, pause/resume and mute, and hand the build to a stranger with no instructions.

## 6. Build and deploy

**Exit check:** a web build is live at a URL; build and upload are part of finishing every ticket.

Hosts: itch.io, GitHub Pages, Vercel, or the user's own server. Single-page three.js ships as-is; Unity needs a WebGL build (`unity_build` through Unity MCP). Then commit and push, or zip the folder with the date and copy it off the machine.

## 7. Launch

**Exit check:** a 60–90 s trailer from real gameplay, a store page (itch.io, Steam, App Store, Google Play), screenshots and key art in the moodboard look, all under `marketing/`.

Trailer: `motion-graphics-video`. Key art: `codex-image-gen` from the GDD's style tile.
