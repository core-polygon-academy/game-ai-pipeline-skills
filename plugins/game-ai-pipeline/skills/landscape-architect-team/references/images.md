# Images

All images go through `codex-image-gen`: follow its skill for prompt wording and inspection. Call its script directly:

```bash
$SKILL_DIR/../codex-image-gen/generate.sh <out.png> "<prompt>" --ref <img>... 
```

Bash `timeout: 600000`. Each call takes about 70 s and is safe to run in parallel as background Bash jobs. Skip this whole file when `progress.json` has `"images": false`.

## Shot list

| Unit | Shot | File | Refs | Order |
|---|---|---|---|---|
| master | aerial hero, 3/4 high oblique of the whole site, 16:9 | `images/master-aerial.png` | `master/plan.png` | first |
| master | illustrated map, top-down painted map of the plan, 4:3 | `images/master-map.png` | plan, aerial | after aerial |
| master | 1–2 key landmarks, eye level, 16:9 | `images/master-landmark-<id>.png` | plan, aerial | after aerial |
| zone | drone view, high oblique matching camera `D`, 16:9 | `images/z<nn>-drone.png` | zone plan, master aerial | first |
| zone | street shots at cameras `1..N`, eye height, 16:9 | `images/z<nn>-street-<n>.png` | zone plan, zone drone | parallel, after drone |
| specialist | product shot, element in context with a scale cue, 4:3 | `images/<kit\|oneoff>-<id>.png` | master aerial | any |

## Prompt build

Compose each prompt as: shot and camera (angle, lens, aspect) → subject from the JSON (what is in frame, named landmarks, materials, props, people and activity at that time of day) → `style_bible.prompt_block` → "no text, no watermark". When signage is essential, quote the exact text instead of the last clause.

For plan refs, say in the prompt that the first reference image is a top-down layout to match, and the other is the style to match.

Record every prompt in the unit's JSON `images` entry.

## Check

Read every image. Done when it matches its plan layout and camera, carries the style bible's palette and era, and has no warped geometry or garbage text. On a miss, sharpen the prompt on the failed point and regenerate, at most twice; then keep the best and note the flaw.
