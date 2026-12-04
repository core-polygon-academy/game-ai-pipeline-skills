# Sheet prompts

Every sheet prompt is one paragraph assembled in this order: **opener → references → IDENTITY / HAIR AND ACCESSORIES → layout → outfit → BODY → RENDERING → background → text**. The `{BLOCKS}` come from the profile's image-prompt guide; the fixed blocks are below. Write sides in **picture directions** ("the right-hand side of the picture") wherever a view is not a plain front view: the generator mirrors one-sided features otherwise.

## Fixed blocks

**Opener**: `<Sheet kind> of {NAME}, a {AGE}-year-old {ROLE}, landscape 1536x1024 (3:2) on a plain cream #F6EFE3 background.`

**References**, concept sheet (photo + style example):
`Two reference images are attached. Reference image 1 (the source photograph) supplies FACIAL IDENTITY, hair colour and skin tone only: copy {IDENTITY}, rendered as a {AGE}-year-old fictional adult; ignore its background, pose and clothing. Reference image 2 is a STYLE EXAMPLE of a different person: copy only its rendering, cream sheet look and layout, never its face, hair or clothing. Do not use any other person's face.`

**References**, every later sheet (photo + concept sheet):
`Two reference images are attached. Reference image 1 (the source photograph) supplies FACIAL IDENTITY ONLY: copy {IDENTITY}, rendered as a {AGE}-year-old fictional adult; ignore its background, pose and clothing. Reference image 2 (this character's own concept sheet) supplies wardrobe, props, rendering style and the cream sheet look; match it exactly. Do not use any other person's face.`

**Remix** (likeness = remix), concept sheet only: swap `FACIAL IDENTITY, hair colour and skin tone only` for `FACIAL IDENTITY and skin tone only` in its references block, then append right after it:
`Reference image 1 gives the FACE ONLY. Her hair, clothing and accessories are the new design described below, chosen to look clearly different from the photograph: in place of the photo's {REPLACE LIST}, she has {HAIR AND ACCESSORIES} and the outfits below.`
Later sheets need no remix block: their concept-sheet reference already carries the new design.

**Rendering**, semi-realistic default:
`Semi-realistic illustrated visual-novel art: natural adult facial proportions and natural eye size, softly modelled skin, detailed individually lit hair strands, soft drawn clothing folds, painterly clean edges, light linework only where forms meet; no anime cel shading, no photoreal pores, no 3D-render plastic.`
For another style, describe its medium and finish in the same shape (proportions, skin, hair, folds, edges, and the two neighbouring styles it is *not*).

**Background**: `Neutral even studio lighting, no scenery, no props on the floor, flat plain cream #F6EFE3 background with a very faint soft ground shadow only.`

**Text**: `Text: elegant dark-brown serif uppercase labels centred under each {figure|portrait|panel}, spelled exactly {"LABEL", ...}, each with a thin dark-brown underline rule; title at top left in larger elegant dark-brown serif uppercase reading exactly "{NAME} — {SHEET TITLE}". No other text, no extra people, no watermark, no logos.`

## Sheets

| Sheet (filename part) | Title | Layout block | Checks |
|---|---|---|---|
| `concept` | `{NAME}` | Left two-thirds: two complete full-body figures head to toe, both shoes visible, OUTFIT A and OUTFIT B, natural relaxed poses, labelled with the outfit names. Right third, behind a thin vertical rule: three stacked head-and-shoulders portraits in OUTFIT B showing the first three expressions, labelled. | Both figures complete with shoes; outfits distinct and as described; three expressions clearly different |
| `turnaround-<outfit>` (one per outfit) | `{NAME} — TURNAROUND · {OUTFIT}` | Four complete full-body views of the SAME person on one shared baseline at identical scale: (1) FRONT, arms relaxed; (2) THREE-QUARTER, turned about 45° toward the VIEWER'S LEFT; (3) SIDE, strict profile, nose toward the VIEWER'S LEFT; (4) BACK. Then spell every one-sided feature per view (see below). Labels FRONT, THREE-QUARTER, SIDE, BACK. | Same face in front/¾/side; one-sided features on the correct side in all four, especially BACK; feet visible |
| `poses` | `{NAME} — POSES` | Two complete full-body FRONT views side by side at identical scale, calm neutral expression: LEFT a T-pose, arms straight out at shoulder height, palms down; RIGHT an A-pose, arms about 45° down and away, palms in. Enough space that the T-pose hands stay in frame and clear of the other figure. OUTFIT A with no bag and nothing in the hands. Labels T-POSE, A-POSE. | Arms at the stated angles; hands in frame; nothing held |
| `expressions` | `{NAME} — EXPRESSIONS` | Eight head-and-shoulders portraits of the SAME person in a 4×2 grid at identical scale and the same slight three-quarter angle, cropped mid-chest, separated by thin rules, each expression described in a few words, in reading order. One outfit throughout. | Same identity in all eight; each expression distinct and matching its label |
| `details` | `{NAME} — DETAILS` | Six bordered callout panels with captions: HAIR (front and back head views side by side), ACCESSORIES (jewellery close-up on the correct wrist/ear), the two PROPS held in hands (one panel each), one signature GARMENT detail (texture, strap or fastening), and PALETTE (a strip of flat swatches labelled with element name and hex, in the profile's order). | Hair back view sides correct; props match the profile; every swatch label spelled exactly |

Name files `<slug>-<sheet>-<style>-v01.png`; a regenerated attempt overwrites the same name, and the sidecar records the attempt number.

## One-sided features per view

For a feature on the character's LEFT (swap for right):

- FRONT: on the VIEWER'S RIGHT.
- THREE-QUARTER and SIDE (facing the viewer's left): the near side; a braid or strap hangs forward, clearly visible.
- BACK: `because the character has turned around, the left side is now on the LEFT-HAND side of the picture`; state where the feature runs and add that it must NOT sit on the right-hand side or down the centre.

## Parallel runs

`generate.sh` collects every new PNG in the shared Codex output folder, so a parallel job can pick up another job's image (it then prints `_1`, `_2` files). Identify each file by its drawn title, keep the one that matches its filename, and delete the strays.

## Sidecar `-prompt.md`

````markdown
# {NAME} — {sheet title} ({style} v01)

- File: `images/<file>.png`
- Date: <date>
- Attempt: <n> (<why earlier attempts were rejected>)
- Dimensions: <WxH>

## Ordered `--ref` inputs

1. `<photo path>`: facial identity only.
2. `<style example or concept sheet path>`: <role>.

## Exact prompt

```text
<the prompt, verbatim>
```

## Visual check

<Each check from the table and each identity anchor: pass, or the defect seen.>

Draft for user review, not approval.
````
