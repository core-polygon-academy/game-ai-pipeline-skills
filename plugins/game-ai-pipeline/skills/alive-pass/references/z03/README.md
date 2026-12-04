# z03 reference run (bundled)

Central City zone 03, "Ticket Hall & Gate Line", taken from design doc to alive. Copied read-only from
the original Central City project (`<central-city>` below and in the logs), branch `feat/z03-alive`
(`walkable-demo/README.md` and `walkable-demo/tools/check_visibility.mjs` from a later commit, `6f38dac`, for the "Visibility" section; `blender/art/z06/.long-horizon/DECISIONS.md`
from `feat/z06-alive`). Paths mirror the original project, so a "z03: `<path>`" in the skill is `references/z03/<path>`.

The bundle is text, code and a few downscaled JPGs. GLBs, blends, textures, sprites and shot PNGs are not here; open the
original project to run the z03 demo itself.

| Stage | Files |
|---|---|
| 1 Design doc | `zones/03-ticket-hall/` (`zone.md`, `zone.json`, `build.json`, `plan.svg` + `plan.jpg`, `drawings/` plan L0 and sections A, B), `images/z03-drone.jpg`, `images/z03-street-*.jpg` |
| 2 Greybox walkable | `walkable-demo/` (`README.md`, incl. "Visibility" and "Crowd"; `WALK-TEST.md`; `package.json`; `src/`; `tools/check_visibility.mjs`) |
| 3 Base art pass | `blender/scripts/art_z03/` (`run_all.sh`, build, bake, export, texture and per-element modules), `blender/art/z03/README.md`, `build_log.txt`, `tex/sets.json`, `ai_src/` prompts, `walk.mjs`, `shoot.mjs`, `views.json` |
| 4 Target concept | `blender/art/z03/alive/` (`views.json`, `shoot_alive.mjs`, `compare.py`), approved concepts `images/z03-concept-view*.jpg` |
| 5 Polish | `blender/art/z03/.long-horizon/` (`profile.md`, `plan.json`, `tickets/T-001..T-016.md`, `DECISIONS.md`, `PROGRESS.md`, `FINAL.md`, `evidence/` text logs and four compare sheets), `alive/GAPS.md`, `alive/concept/*.prompt.txt` (element sheets), `alive/sprites/` (cast list, cut/atlas scripts, two sample prompts), `alive/check_crowd.mjs`, `alive/check_reflect.mjs`, `alive/baseline/perf.json`, `alive/final/shoot.json`, `walkable-demo/src/crowd.js` |
| Zone 06 lesson | `blender/art/z06/.long-horizon/DECISIONS.md` (wrong key-light colour, T-002.3 and after) |

Example sheets in `blender/art/z03/.long-horizon/evidence/`: `T-002_compare_v1.jpg` (baseline vs concept),
`T-003_concepts_vs_sheets.jpg` (element sheets), `T-015_compare_v1.jpg` and `T-015_compare_v2.jpg` (near the end of the pass).
