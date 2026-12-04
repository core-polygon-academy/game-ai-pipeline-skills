# Render & Illustration Techniques — Prompt Cheat-Sheet

Use this to choose the **artistic / render style** — the *medium and material look* of the
image, independent of era or movement. Each entry: **Look · Visual signals · Prompt
keywords (the payload) · Best for · Avoid/negative.**

Two cross-cutting rules that make styles land reliably:
1. **One aesthetic per prompt.** Blending opposites (`photorealistic pixel art`) muddies output. Compatible combos are fine (`3D render with cel shading`).
2. **Anchor + negative do the work together.** Name the look you want *and* exclude its common drift (flat→3D, 3D→anime, riso→clean vector). Renderer/tool names (`octane`, `Blender Cycles`, `linocut`, `risograph`) are strong signals.

## Table of contents
Flat vector · Isometric · Low-poly 3D · Stylized/clay 3D · Photoreal 3D · Pixel art ·
Watercolor/gouache · Ink/line/engraving/woodcut · Riso/screen-print · Collage/papercraft ·
Cel/anime (and how to avoid it) · Claymation · Photographic · Technical/diagrammatic

---

## Flat Vector Illustration
**Look:** Clean minimal shapes, solid fills, no depth — the "tech blog" illustration style.
**Signals:** No gradients (or subtle 2-stop); crisp geometric shapes; uniform or no outline; solid color blocks; generous negative space; no cast shadows or a single flat offset shadow.
**Keywords:** `flat vector illustration`, `flat design`, `solid color fills`, `bold clean shapes`, `minimalist`, `geometric`, `limited color palette`, `vector art`, `no gradients`, `negative space`.
**Best for:** Web/landing spot art, app onboarding, editorial explainers, icon sets, infographics.
**Avoid/negative:** `3D, realistic shading, drop shadow, gradient mesh, bevel, photorealistic, texture, ambient occlusion`.

## Isometric Illustration / Isometric 3D
**Look:** Parallel 3D projection (no vanishing point), often flat-shaded — the "tech scene / tiny city block" look.
**Signals:** 30°/parallel axonometric angle; equal foreshortening on all axes; clean edges; flat or two-tone per-face shading (light top, mid + dark sides); consistent light direction.
**Keywords:** `isometric illustration`, `isometric 3D`, `axonometric view`, `30 degree angle`, `no perspective distortion`, `flat shading`, `clean vector lines`, `vibrant colors`, `diorama scene`, `game-tile aesthetic`.
**Best for:** Product/system diagrams, tech infographics, app landing pages, dashboards, cutaways.
**Avoid/negative:** For flat iso add `flat isometric, no gradients`; negative `perspective, vanishing point, photorealistic, blurry`.

## Low-Poly 3D
**Look:** Faceted angular 3D from minimal visible polygons — crystalline stylized-game surfaces.
**Signals:** Visible flat triangular facets; hard faceted (flat-normal) shading, no smoothing; simplified silhouettes; often bright gradient palette; sharp light-catching edges.
**Keywords:** `low poly 3D`, `low-poly render`, `faceted geometry`, `flat-shaded polygons`, `angular`, `triangulated mesh`, `minimalist geometry`, `crystalline facets`, `Blender low poly`.
**Best for:** Game art, hero graphics, abstract backgrounds, mascot/prop icons, editorial tech.
**Avoid/negative:** `smooth shading, high detail, photorealistic, subdivision surface, soft edges`.

## Stylized 3D Render (soft clay / inflated, matte)
**Look:** Rounded chunky toy-like 3D with a soft matte clay finish — the ubiquitous "3D illustration" / inflated-icon look.
**Signals:** Inflated rounded edges/bevels, no sharp corners; matte diffuse surfaces, low specular; soft global illumination / ambient occlusion; pastel or candy palette; gentle contact shadows; even studio light.
**Keywords:** `stylized 3D render`, `soft clay render`, `inflated 3D`, `matte finish`, `rounded edges`, `smooth plastic`, `pastel colors`, `soft global illumination`, `ambient occlusion`, `cute 3D icon`, `studio lighting`.
**Best for:** App icons, hero images, product-marketing spots, 3D mascots, packaging visuals.
**Avoid/negative:** `photorealistic, gritty texture, harsh reflections, sharp edges, realistic materials, noise`.

## Photorealistic 3D / CGI Product Render
**Look:** Indistinguishable-from-photo CGI — accurate materials, physically-based lighting, studio-clean.
**Signals:** PBR materials (real glass/metal/plastic); ray-traced reflections and soft shadows; subsurface scattering; HDRI/studio light; controlled depth of field; seamless backdrop; high micro-detail, no noise.
**Keywords:** `photorealistic 3D render`, `CGI product render`, `octane render`, `Blender Cycles`, `physically based rendering`, `ray-traced reflections`, `subsurface scattering`, `HDRI studio lighting`, `three-point lighting`, `white cyclorama`, `product visualization`, `8K ultra detailed`.
**Best for:** E-commerce, packaging mockups, hero product shots, ad key visuals, spec sheets.
**Avoid/negative:** `cartoon, illustration, stylized, low poly, flat shading, matte clay, plastic toy, oversaturated`.

## Pixel Art (8-bit / 16-bit)
**Look:** Deliberately low-res, grid-aligned images from visible square pixels — retro game-sprite aesthetic.
**Signals:** Hard pixel grid, no anti-aliasing; limited palette; dithering for gradients; 1px outlines; blocky forms. 8-bit = tiny palette/coarse; 16-bit = richer palette, more shading.
**Keywords:** `pixel art`, `8-bit` / `16-bit`, `sprite art`, `retro game graphics`, `limited color palette`, `dithering`, `pixel perfect`, `pixelated`, `1px outline`.
**Best for:** Game assets, retro branding, icons, playful editorial, stickers.
**Avoid/negative:** `anti-aliasing, smooth gradients, blurry, high resolution, realistic, 3D`. Specify a grid/resolution to avoid "faux-pixel" mush.

## Watercolor / Gouache Painterly
**Look:** Hand-painted — watercolor is translucent and soft-edged; gouache is opaque, matte, flatter, more saturated.
**Signals (watercolor):** Transparent washes, blooms/bleeds, soft feathered edges, visible paper grain, white paper showing through. **(gouache):** Opaque matte coverage, chalky flat areas, visible brushstrokes, rich body color.
**Keywords (watercolor):** `watercolor painting`, `transparent washes`, `soft feathered edges`, `color bleed`, `wet-on-wet`, `paper texture`, `loose brushwork`, `pigment blooms`.
**Keywords (gouache):** `gouache painting`, `opaque matte paint`, `flat chalky color`, `visible brushstrokes`, `rich pigment`, `painterly`.
**Best for:** Editorial illustration, book/children's art, greeting cards, food/travel spots, soft branding.
**Avoid/negative:** `vector, flat design, hard edges, 3D render, photographic, digital gradient`.

## Ink / Line Art / Engraving / Woodcut
**Look:** Monochrome mark-making — clean single-weight line, dense cross-hatched engraving, or bold high-contrast woodcut.
**Signals:** Line art: uniform clean contours, minimal fill. Engraving: hatching, cross-hatching, stippling, tone from line density. Woodcut/linocut: bold chunky black shapes, carved rough edges, gouge marks.
**Keywords (line/ink):** `line art`, `pen and ink`, `clean line drawing`, `cross-hatching`, `stippling`, `black and white`, `fine linework`, `contour lines`, `etching`, `engraving`, `vintage illustration`.
**Keywords (woodcut):** `woodcut print`, `linocut`, `bold black shapes`, `high contrast`, `carved texture`, `rough hand-cut edges`, `relief print`.
**Best for:** Logos, editorial spot art, book/newspaper illustration, tattoo flash, woodcut posters.
**Avoid/negative:** `color, gradient, photorealistic, 3D, soft shading, blurry`. For pure line: `no shading, outline only`.

## Risograph / Screen-Print Texture
**Look:** Retro duplicator/screen-print — limited spot inks, grainy texture, charming misregistration.
**Signals:** 2–4 flat spot colors (often fluoro pink/blue/yellow); halftone dots; grain/noise; slight layer offset; ink overlap multiply-blends into a third color; matte paper texture; imperfect coverage.
**Keywords:** `risograph print`, `riso texture`, `screen print`, `limited spot colors`, `duotone`, `halftone dots`, `grainy texture`, `misregistration`, `ink overprint`, `fluorescent pink and blue`, `paper grain`.
**Best for:** Posters, zines, event flyers, album/editorial art, indie packaging.
**Avoid/negative:** `clean vector, smooth gradient, photorealistic, full color CMYK photo, glossy, perfect registration`.

## Collage / Paper Cut-Out / Papercraft
**Look:** Assembled from layered paper — flat cut shapes with real edges and shadows, or sculpted paper 3D.
**Signals:** Layered paper with torn/scissor-cut edges; drop shadows between layers for depth; visible paper fiber; matte stock; papercraft adds folds, creases, glue tabs.
**Keywords:** `paper cut-out`, `layered paper collage`, `torn paper edges`, `handmade collage`, `construction paper`, `drop shadows between layers`, `paper texture`, `papercraft`, `folded paper sculpture`, `diorama`, `mixed media collage`.
**Best for:** Editorial, children's content, packaging, seasonal/craft campaigns, explainer heroes.
**Avoid/negative:** `flat vector, digital gradient, 3D render, photorealistic, smooth`. Flat collage: `no perspective`.

## Cel / Anime-Style 2D  (and how to AVOID it)
**Look:** 2D animation cel — crisp ink outlines, flat color fills, hard two-tone shading.
**Signals:** Clean ink outlines; flat color fields; hard-edged 2-tone shadows (no soft gradients); rim light; simplified rendering; large expressive eyes / anime proportions on characters.
**Keywords:** `cel shading`, `anime style`, `2D anime illustration`, `ink line outline`, `flat color fields`, `two-tone shading`, `crisp lineart`, `rim light`, `toon shaded`, `manga style`.
**Best for:** Character art, game/VTuber assets, youth branding, webcomics.
**AVOIDING anime (client doesn't want it):** Put anime terms in the *negative* AND anchor to a contrasting style — that anchor is what actually pulls it away. Negative: `anime, manga, cel shading, cartoon, chibi, big eyes, toon shaded, 2D anime`. Positive anchor: `photorealistic` OR `Western editorial illustration` OR `3D render`.

## Claymation / Stop-Motion
**Look:** Handmade clay puppets on a miniature set — tactile, imperfect, physical charm.
**Signals:** Matte clay texture with fingerprints, dents, mild asymmetry; soft rounded sculpted forms; visible seams/tool marks; miniature practical set, real lighting, shallow depth of field; slight handmade wobble.
**Keywords:** `claymation`, `stop motion`, `clay figures`, `handmade clay texture`, `plasticine`, `fingerprint texture`, `matte clay`, `miniature set`, `practical lighting`, `shallow depth of field`, `slight imperfections`, `macro photography`.
**Best for:** Character-driven ads, quirky branding, holiday/food campaigns, explainer heroes.
**Avoid/negative:** `smooth CGI, glossy plastic, perfect symmetry, digital render, photorealistic skin, clean surfaces`.

## Photographic Styles (brief)
Anchor with a camera/lighting vocabulary; the modifiers define the sub-style.
- **Studio product:** `studio product photography`, `seamless white background`, `softbox lighting`, `soft shadows`, `high-key`, `sharp focus`, `commercial catalog shot`.
- **Editorial:** `editorial photography`, `magazine spread`, `styled scene`, `natural window light`, `shallow depth of field`, `lifestyle context`, `muted tones`.
- **Cinematic:** `cinematic`, `anamorphic`, `dramatic lighting`, `teal and orange grade`, `film grain`, `moody`, `wide shot`, `35mm`, `lens flare`.
- **Macro:** `macro photography`, `100mm macro lens`, `extreme close-up`, `f/2.8 bokeh`, `fine detail`.
- **Flat-lay:** `flat lay`, `top-down view`, `overhead shot`, `arranged neatly`, `even soft lighting`, `styled props`, `negative space`.
- **Avoid/negative (all):** `illustration, cartoon, 3D render, painting, oversaturated, distorted, deformed hands, watermark`.

## Technical / Diagrammatic Styles
Precision and labeling matter more than "art." Specify diagram type, components, and label style. Keep labels short — generators struggle with dense type.
- **Blueprint:** `blueprint`, `white lines on blue background`, `technical drawing`, `orthographic`, `dimension lines`, `annotations`, `drafting style`, `cyanotype`.
- **Schematic / line diagram:** `schematic diagram`, `line diagram`, `flat 2D`, `clean thin strokes`, `labeled components`, `flowchart / network`, `monochrome or 2-color`, `exploded view`, `patent-style line art`.
- **Flat infographic:** `flat infographic`, `data visualization`, `icons and labels`, `clean grid layout`, `limited palette`, `minimalist`, `vector`, `charts and callouts`.
- **Whiteboard sketch:** `hand-drawn whiteboard sketch`, `marker doodle style`, `stick figures`, `rough arrows`, `loose linework`, `napkin sketch`, `black marker on white`.
- **Avoid/negative (all):** `photorealistic, 3D render, painterly texture, gradient shading, blurry, decorative, garbled text`.
