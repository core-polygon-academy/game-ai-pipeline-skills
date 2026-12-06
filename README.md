# Game AI Pipeline Skills

The Claude Code skills used in the Core Polygon Academy course **AI Pipeline for Game Production**: ideation, 2D, 3D, audio, asset bible and trailer.

## Install

Inside Claude Code:

```
/plugin marketplace add core-polygon-academy/game-ai-pipeline-skills
/plugin install game-ai-pipeline@core-polygon-academy
```

Restart Claude Code and the skills are ready. Not sure where to start? Ask "what's next for my game?" in your project folder, or run `/game-ai-pipeline:core-polygon-game-producer`. Ask in plain words ("give me five variations of this character") or call one by name, e.g. `/game-ai-pipeline:design-exploration`.

Update to the latest version with `/plugin marketplace update core-polygon-academy`.

The course also uses Matt Pocock's **grill-me** skill, from his own plugin:

```
/plugin install mattpocock-skills@claude-plugins-official
```

### Install for a whole project

Add this to a project's `.claude/settings.json`. Anyone who opens and trusts the folder in Claude Code is offered the plugin:

```json
{
  "extraKnownMarketplaces": {
    "core-polygon-academy": {
      "source": { "source": "github", "repo": "core-polygon-academy/game-ai-pipeline-skills" }
    }
  },
  "enabledPlugins": { "game-ai-pipeline@core-polygon-academy": true }
}
```

## Skills by course section

| Section | Skill | What it does |
|---|---|---|
| All stages | `core-polygon-game-producer` | Reads the project folder, finds its production stage, sets up the engine and its MCP bridge, and walks you to the next step with the right skill |
| 05 Ideation and Concept | `graphic-design-prompt` | Art-directed image prompt brief for any visual |
| 05 Ideation and Concept | `character-from-photo` | Original character, profile and character sheets from a reference photo |
| 05 Ideation and Concept | `design-exploration` | 3–10 scored design variations as a slide deck, iterated round by round |
| 07 Pre-production: 2D | `codex-image-gen` | Image files through the Codex CLI |
| 08 Pre-production: 3D | `image-to-3d-model` | Game-ready 3D model from an image or brief, packaged for Unity or three.js |
| 08 Pre-production: 3D | `long-horizon-task` | Hours-to-days tasks as tickets worked by subagents, with crash-safe resume |
| 08 Pre-production: 3D | `landscape-architect-team` | City, zone or level design: master plan, zones, concept art and build pack |
| 08 Pre-production: 3D | `alive-pass` | Design doc to greybox walkable to a lived-in, polished 3D scene |
| 09 Audio and VFX | `browser-audio-production` | BGM and SFX from Pixabay, voiceover from Google AI Studio |
| 10 Asset Bible | `asset-preproduction` | Asset list, bible sheets, gathering, review and a one-page asset board |
| 13 Shipping and Marketing | `motion-graphics-video` | Code-built motion-graphics trailer or explainer as an MP4 |
| Playtest | `simulate-playthrough` | Traces the game code to answer pacing questions ("how long until chapter 2?") and checks each system is actually wired up |
| Any stage | `research-first-workflow` | Researches the domain first, saves principles and a reading list to `research/`, then does the task citing them |
| Any stage | `trashcan` | Backs files up to `trashcan/` before an agent deletes or rewrites them, and restores them on request |
| Any stage | `explain-simply` | Recaps finished work in plain words (cause, changes, problems, your next step) in `docs/explanations/` |
| Any stage | `long-horizon-task-clean-up` | Finds finished or abandoned `long-horizon-task` runs, archives each to one zip, and restores them |

Several skills call each other: `design-exploration`, `landscape-architect-team` and `alive-pass` make images through `codex-image-gen`, and `alive-pass` runs its polish pass with `long-horizon-task`. Install the whole plugin rather than copying single folders.

## What you need

| Tool | Needed by |
|---|---|
| [Claude Code](https://claude.com/claude-code) | all |
| [Codex CLI](https://github.com/openai/codex), signed in | `codex-image-gen` and every skill that makes images: `character-from-photo`, `design-exploration`, `landscape-architect-team`, `alive-pass`, `asset-preproduction`, `motion-graphics-video`, `image-to-3d-model` |
| [Blender](https://www.blender.org/download/) 4.2+ | `image-to-3d-model`, `alive-pass`, `asset-preproduction`, `long-horizon-task` (for Blender work) |
| Python 3 | `design-exploration`, `landscape-architect-team`, `long-horizon-task`, `long-horizon-task-clean-up`, `trashcan`, `alive-pass`, `motion-graphics-video` |
| Node.js 20+ (npm, Playwright) and Google Chrome | `alive-pass`, `motion-graphics-video` |
| ffmpeg | `motion-graphics-video`, `asset-preproduction` |
| ImageMagick 7 (`magick`) | `codex-image-gen`, `motion-graphics-video`, `alive-pass`, `landscape-architect-team` |
| Claude in Chrome extension | `image-to-3d-model` (Hunyuan 3D, Mixamo), `browser-audio-production` (Pixabay, Google AI Studio) |
| Unity 2022.3 LTS (URP) | optional: `image-to-3d-model` Unity export |

The skills run on Windows, macOS and Linux:

- **macOS:** `brew install python node ffmpeg imagemagick librsvg`
- **Windows:** `winget install Git.Git Python.Python.3.12 OpenJS.NodeJS.LTS Gyan.FFmpeg ImageMagick.ImageMagick`. Claude Code on Windows runs commands in Git Bash, which the skills' shell scripts need. If `python3` opens the Microsoft Store, turn off the `python3` entry under Settings › Apps › Advanced app settings › App execution aliases; the skills then fall back to `python` or `py -3`.
- **Linux (Debian/Ubuntu):** `sudo apt install python3 nodejs npm ffmpeg imagemagick librsvg2-bin`, plus Google Chrome or Chromium.

Then `npm install -g @openai/codex` on all three. Scripts that use Chrome find it on PATH or in its default install folder; set `CHROME` to its executable if it lives elsewhere. Set `BLENDER` to the Blender executable the same way.

## Example project

`alive-pass` bundles a worked example: zone 03 ("Ticket Hall & Gate Line") of Central City, from the experimental project Hybrid Core. Paths written as `<central-city>` in its logs refer to that project's root, which is not included.

## For maintainers

The skills are kept in a separate working folder and copied in with:

```
scripts/sync-skills.sh [source_dir]   # default ~/.claude/skills
```

The script refuses to finish if a copied file contains a home-directory path or `~/.claude/skills`. Skills refer to their own files through `${CLAUDE_SKILL_DIR}` (in `SKILL.md`) and `$SKILL_DIR` (in reference files). Bump `version` in both `plugin.json` and `marketplace.json` for each release so installed copies update.

## License

[MIT](LICENSE) © 2026 Core Polygon. The bundled Hybrid Core example in `alive-pass` is covered by the same license.
