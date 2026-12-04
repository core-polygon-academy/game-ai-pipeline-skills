# SVG plans

The SVG plan is the authoritative layout; images and illustrated maps follow it. Draw it by hand as SVG text.

## Frame

- One coordinate frame for the whole project: 1 SVG unit = 1 metre, origin top-left, north up.
- Master `plan.svg`: `viewBox="0 0 <width_m> <height_m>"`.
- Zone `plan.svg`: `viewBox` = the zone polygon's bounding box plus a 10% margin, **in the same frame**, so a zone plan overlays the master plan exactly. Draw the neighbouring margin faintly (opacity 0.35) so edge continuity is visible.
- Drill plans use the parent frame too.

## Layers

Group content into `<g id="...">` layers in this order: `ground`, `water`, `vegetation`, `roads`, `paths`, `buildings`, `landmarks`, `props`, `kit`, `zones` (master only: zone polygons with id labels), `cameras`, `labels`, `legend`.

- Fill buildings and areas from the style-bible palette; stroke widths stay legible at the rendered size (≥ 0.5% of the viewBox width for main outlines).
- Every building, landmark, area and kit placement carries a text label or a numbered key in the legend.
- Legend block: scale bar in metres, north arrow, colour key, kit symbols.
- Zone plans place every prop from `zone.json` with a symbol, and kit elements with the kit's symbol, at their `build.json` positions. `plan.svg` is the illustrated plan; the measured per-level plans and sections are generated from `build.json` (`build.md`).

## Camera markers

Zone plans carry one marker per shot: a numbered circle at the eye position plus a translucent view cone (60° wedge) pointing where the camera looks. `D` marks the drone shot (cone from above the zone, pointing at its centre); `1..N` mark the street shots at eye height. Every camera marker matches an `images` entry in `zone.json`.

## Orthographic sheet

Each specialist draws `specialists/<id>/ortho.svg`: front, side and top views of the default variant in third-angle layout (top above front, side to the right), 1 SVG unit = 1 cm, on one sheet.

- Dimension lines with values for every number in `size_m` and every height in `dimensions`.
- The origin marked with a cross in every view, the front marked with an arrow in the top view.
- Each moving part's pivot as a circled dot, its travel drawn dashed (an arc for rotation, an outlined end position for slides).
- A 1.8 m player silhouette in the front view; a title block with name, id, variant and scale.

## Render

```bash
$SKILL_DIR/scripts/render_svg.sh plan.svg plan.png [width_px]
```

Default width 1600 px. Read the PNG after rendering; done when every label is legible and nothing is clipped.
