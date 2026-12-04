# Schema

Two JSON files hold the whole state. The scripts read nothing else, and the decks and `index.html` are regenerated from them, so edit the JSON and re-render; never hand-edit generated HTML.

## idea.json

```json
{
  "slug": "fah-alt-outfits",
  "title": "Fah — alternate outfits",
  "brief": "The user's idea in their words, plus constraints they gave.",
  "type": "visual",
  "language": "en",
  "accent": "#d9a441",
  "criteria": [
    { "key": "silhouette", "label": "Silhouette readability", "weight": 2, "hint": "Reads at 64 px tall" },
    { "key": "cost", "label": "Production cost", "weight": 1, "hint": "5 = cheapest to model and rig" }
  ],
  "style": "stylised 3D game concept art, soft cel shading, muted Bangkok palette",
  "vary_style": false,
  "frame": "full body, 3/4 front view, neutral standing pose, plain warm-grey background",
  "defaults": { "count": 5, "variance": "subtle" },
  "status": "open",
  "locked": null
}
```

- `type`: `visual` | `structural` | `textual` | `mixed`.
- `language`: the brief's language (`en`, `th`); every prose field in both files is written in it.
- `criteria`: 4–6, fixed for the whole exploration so scores compare across rounds. Every criterion is phrased so 5 is best (cost → "5 = cheapest").
- `style`, `frame`: visual and mixed only; see [visuals.md](visuals.md). `style` is `null` when `vary_style` is true.
- `defaults`: the count and variance for later rounds; Round 1 always defaults to spread.
- `locked`: `{ "round": "r04", "option": "o02" }` while `status` is `locked`.
- `deck-template.html` beside `idea.json`, when present, replaces the skill's template for this exploration (the "themed" flag).

## rNN/round.json

```json
{
  "id": "r02",
  "title": "Push the lantern-veil silhouette",
  "seed": "What this round explores and why, 1–2 sentences.",
  "parents": [ { "round": "r01", "option": "o03", "take": "silhouette" } ],
  "variance": "subtle",
  "created": "2026-10-12",
  "options": [
    {
      "id": "o01",
      "slug": "short-veil",
      "title": "Short Veil",
      "oneliner": "The veil cropped to the shoulders so the arms read.",
      "variance": "subtle",
      "visual": { "kind": "image", "src": "o01-short-veil/image.png" },
      "idea": "Why this option exists and what it is betting on.",
      "traits": ["shoulder-length veil", "bare forearms", "brass lantern clasp"],
      "delta": "Veil shortened from floor length; clasp moved to the chest.",
      "pros": ["…"], "cons": ["…"],
      "open_question": "Does the shorter veil still read as ceremonial?",
      "scores": { "silhouette": 4, "cost": 5 }
    }
  ],
  "head_to_head": { "options": ["o01", "o04"], "rows": [ { "aspect": "Silhouette", "o01": "…", "o04": "…" } ] },
  "claude_pick": {
    "option": "o04", "reasons": ["…", "…"], "overrule": "",
    "runner_up": "o01", "runner_up_note": "…",
    "hybrid": "o04's veil with o01's clasp", "next_brief": "…"
  },
  "user_pick": null
}
```

- `parents`: empty in r01; two or more entries for a hybrid, each with its `take` (what it contributes).
- `visual.kind`: `image` and `svg` take `src` relative to the round folder; `mermaid` takes `code`; `none` gives a text-only slide.
- `scores`: an integer 1–5 for every criterion key.
- `claude_pick.overrule`: required when the pick's weighted total is below the top scorer's; `render_deck.py` refuses to render without it.
- `user_pick`: `{ "options": ["o04"], "note": "the user's reason", "date": "2026-10-12" }`; two or more options for a hybrid.
