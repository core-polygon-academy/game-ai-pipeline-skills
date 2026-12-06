# Asset board

The **board** is one 16:9 slide that shows the team the whole pre-production at a glance. It is a view of the manifest: the manifest stays the source of truth, and every number on the board is read from it.

Files, in `docs/assets/board/`:

- `Preproduction Asset Board.html`: a fixed 1920×1080 stage. A small script scales it to fit any browser window; the export renders it 1:1.
- `Preproduction Asset Board.png` (1920×1080) and `Preproduction Asset Board@2x.png` (3840×2160).
- `stills/<entity>.png`: renders of the 3D models.

## Build

If the `web-design-engineer` skill is installed, run it; its checkpoints (design system, v0) are this stage's checkpoints. Otherwise build the slide directly, settling the design system before the first draft. Either way, the brief is:

- **Artifact:** a single slide at a fixed 1920×1080, read on a laptop or in team chat. High information density.
- **Design system:** the project's style guide bible (palette hex values, fonts, title emblem), so the board looks like the game it documents.
- **Header:** project, scope tier, engine, date, manifest path, and status chips with counts from the manifest (approved, awaiting user review, blocked).
- **Panels:** one per manifest category that has rows. Visual categories (characters, backgrounds, props, UI, bibles) get thumbnails and most of the area; audio and other text-only rows get a compact list.
- **Thumbnails:** `<img src>` the real asset files by path relative to the board folder; copy nothing. A picture that exists only as run output (anything under `.long-horizon/`, such as a turnaround render) is not an asset file: copy it into `stills/` and link that, so the board survives the run being archived. 3D models appear as stills, and characters stand in one lineup at true relative height.
- **Captions:** the spec the team acts on. 3D: height, triangles, bones, clip names. 2D: size and states. Audio: duration and loop.
- **Gaps:** blocked and pending rows appear with their reason.

## Stills

```bash
"$BLENDER" -b --python $SKILL_DIR/scripts/render_board_stills.py -- \
  docs/assets/board/stills name=path[:clip[:frame]][@scale] ...
```

It renders a transparent orthographic 3/4-front still of a GLB or rigged `.blend`. Pose rigged models in their idle clip. Give every character the same `@scale` (frame size in metres) so they share pixels per metre and one baseline; the lineup then sizes each `<img>` by its model's height.

## Export

```bash
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
B="$PWD/docs/assets/board/Preproduction Asset Board"
for s in 1 2; do
  out="$B.png"; [ $s = 2 ] && out="$B@2x.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1920,1080 \
    --force-device-scale-factor=$s --virtual-time-budget=8000 --allow-file-access-from-files \
    --screenshot="$out" "file://${B// /%20}.html"
done
sips -g pixelWidth -g pixelHeight "$B.png" "$B@2x.png"
```

`--virtual-time-budget` gives web fonts and images time to load before capture; `--allow-file-access-from-files` lets the relative asset paths resolve. Then read the 1× PNG: clipped text, overflowing panels or broken images mean fix the HTML and export again.
