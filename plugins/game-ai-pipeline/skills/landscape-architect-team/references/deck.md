# Deck

Build the deck on a responsive slide engine: a 1920×1080 stage scaled to fit the window, ← → Space to move between slides, and a 1-indexed `data-screen-label` on each slide. If the `web-design-engineer` skill is installed, use the engine in its `references/advanced-patterns.md` section "Responsive Slide Engine"; otherwise write one to that spec. Design the deck's look from the style bible: its palette for backgrounds and accents, its signage style for headings, so the deck feels like a document from inside the world.

`index.html` sits in the project root and references `images/…` and `*/plan.svg` by relative path. A progress shot that exists only in a long-horizon run's `.long-horizon/evidence/` goes into `images/` as `progress-<what it shows>.png` first, so the deck survives the run being archived. Inline the master `plan.svg` only on the zone-index slide, where it carries links.

## Slide order

1. Title: name, era, aerial hero full-bleed (drill: link to the parent deck)
2. Era and profile
3. Backstory: origin and importance
4. Timeline: events with their visible traces
5. People: factions and daily rhythm
6. Master plan: plan with landmark callouts, plus the illustrated map
7. Landmarks: landmark images with descriptions
8. Style bible: material and colour swatches, lighting, signage
9. Shared kit: one card per element (image, `ortho.png`, dimensions, variants)
10. Zone index: the master plan with each zone polygon as a link to its first slide
11. Per zone, three slides:
    - **plan**: zone plan, role, story, gameplay notes
    - **views**: drone view large, street shots beside it, camera numbers matching the plan
    - **detail**: props, materials, lighting, sound, kit used, edges
    - **build**: the generated level plans and sections (`drawings/*.png`), level table, open build warnings
    - **interiors**: the interior plans (`drawings/interior-*.png`) and the room schedule
12. One-off pieces: one slide each, with `ortho.png`
13. Build pack: frame and standards, the greybox path, counts from `build/check.txt`
14. Appendix: assumptions, `progress.json` issues, failed units

With images off, image slots show the relevant plan instead.

## Preview deck

At the gate, build slides 1–8, 10 and a kit slide listing kit names and reasons, as `index.html`. Step 9 overwrites it with the full deck.

## Bundle

```bash
python3 $SKILL_DIR/scripts/bundle_deck.py <project>/index.html
```

Writes `index.bundle.html` with every local image converted to JPEG (max 1600 px, quality 82) and embedded, and SVGs embedded as data URIs.

## Check

Open `index.html` in Chrome (headless screenshot or Claude in Chrome) and step through every slide. Done when every slide renders, no image is broken, the zone-index links land on the right zone, and the bundle opens the same way.
