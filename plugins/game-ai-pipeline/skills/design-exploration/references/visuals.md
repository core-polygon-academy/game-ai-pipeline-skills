# Visuals

## Images (visual and mixed)

Read the `codex-image-gen` skill once, then call its script directly, one background Bash job per option so a round runs in parallel (Bash `timeout: 600000`, `run_in_background: true`). Use separate tool calls: batching them with `&` and `wait` in one shell stalls every Codex job.

```bash
$SKILL_DIR/../codex-image-gen/generate.sh <rNN>/<oNN-slug>/image.png "<prompt>" [--ref <path>]...
```

Write `<oNN-slug>/image-prompt.md` beside each image: the exact prompt and the refs passed.

**Prompt:** one dense paragraph in English, in this order: the option's design (what makes it *this* option, concretely), then `idea.json` `frame`, then `style` (omit when `vary_style`; the option then states its own style), then "no text, no watermark". The shared `frame` and `style` make the round a fair comparison: the options differ in design, never in camera or rendering.

**References** by the option's own variance:

| Variance | `--ref` |
|---|---|
| subtle | every parent's chosen image (in r01: the `refs/` images) |
| moderate | the parent image for odd-numbered options (o01, o03, …), none for even |
| wild | none |

For a hybrid round, pass each parent's image, and name in the prompt which element comes from which reference.

**Check** every image with Read against its option text and the frame. Regenerate an image that misses the design, breaks the frame, or looks like a sibling option; after two misses keep the best and note the flaw in that option's `cons`. Done when every visual option has `image.png` and `image-prompt.md`, and each image was viewed.

## Diagrams (structural)

Set `visual` to `{ "kind": "mermaid", "code": "…" }`. The template themes it to the deck and loads Mermaid 11 from jsDelivr.

- `flowchart LR` for systems and pipelines; `sequenceDiagram` when the options differ in message order; `stateDiagram-v2` for lifecycles.
- 6–14 nodes. Group with `subgraph` for deployment boundaries or ownership.
- Keep node names identical across options for the parts they share, so the eye finds the difference.
- Quote labels that contain punctuation: `A["API gateway (Kong)"]`.

## Schematics (textual)

When a loop or flow carries the idea, hand-write a small SVG (viewBox `0 0 880 940`, fill `#f2ece2` text on transparent, stroke `#a89e8f`, accent `#d9a441`) to `<oNN-slug>/schematic.svg` and set `{ "kind": "svg", "src": "…" }`. Otherwise use `{ "kind": "none" }`; the slide then lays the text out in two columns.
