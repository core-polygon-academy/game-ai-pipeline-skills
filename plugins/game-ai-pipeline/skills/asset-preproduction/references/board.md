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

`BLENDER` is the Blender 4.2+ executable (macOS `/Applications/Blender.app/Contents/MacOS/Blender`, Windows `C:/Program Files/Blender Foundation/Blender <version>/blender.exe`, Linux `blender`).

```bash
"$BLENDER" -b --python $SKILL_DIR/scripts/render_board_stills.py -- \
  docs/assets/board/stills name=path[:clip[:frame]][@scale] ...
```

It renders a transparent orthographic 3/4-front still of a GLB or rigged `.blend`. Pose rigged models in their idle clip. Give every character the same `@scale` (frame size in metres) so they share pixels per metre and one baseline; the lineup then sizes each `<img>` by its model's height.

## Export

```bash
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"   # Windows: "/c/Program Files/Google/Chrome/Application/chrome.exe"; Linux: google-chrome
B="$PWD/docs/assets/board/Preproduction Asset Board"
url="file://${B// /%20}.html"; command -v cygpath >/dev/null && url="file:///$(cygpath -m "$B" | sed 's/ /%20/g').html"   # Git Bash
for s in 1 2; do
  out="$B.png"; [ $s = 2 ] && out="$B@2x.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1920,1080 \
    --force-device-scale-factor=$s --virtual-time-budget=8000 --allow-file-access-from-files \
    --screenshot="$out" "$url"
done
magick identify -format '%f %wx%h\n' "$B.png" "$B@2x.png"
```

`--virtual-time-budget` gives web fonts and images time to load before capture; `--allow-file-access-from-files` lets the relative asset paths resolve. Then read the 1× PNG: clipped text, overflowing panels or broken images mean fix the HTML and export again.
