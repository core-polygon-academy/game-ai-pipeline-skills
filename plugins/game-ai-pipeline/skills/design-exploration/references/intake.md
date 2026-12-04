# Intake

Intake runs once per exploration. Ask everything in **one message** and wait for one reply.

## Classify

| Type | The idea is mostly… | Visual per option |
|---|---|---|
| `visual` | how something looks: character, creature, building, prop, vehicle, environment, logo, UI skin | one generated image |
| `structural` | how parts connect: system architecture, data flow, pipeline, level layout, org of modules | a Mermaid diagram |
| `textual` | rules or words: mechanic, story premise, quest, naming, monetisation model | none, or a small schematic SVG where a loop or flow carries the idea |
| `mixed` | both, e.g. a boss (look and fight pattern), a shop (look and economy) | an image for the look; the rest in text |

## The intake message

1. **Confirmation line:** "New exploration `preproduction/exploration/<slug>/` · type **<type>**. OK?" The slug is short English kebab-case naming the subject, not the round.
2. **Count and variance:** propose the count (default 5) and variance (Round 1 default **spread**). Ask "how many options, and how far apart?" with the four levels from [deck.md](deck.md#variance) in one line each.
3. **Criteria:** propose 4–6 criteria with weights (all 1 unless the brief stresses something). Pick the ones that would actually separate options for *this* idea. Starting sets to adapt:
   - Character / creature: silhouette readability, personality fit, originality, world fit, production cost
   - Building / environment: gameplay readability, world fit, landmark value, modularity, production cost
   - Architecture: simplicity, scalability, team fit, operating cost, time to first build
   - Mechanic: depth, learnability, fit with core loop, implementation cost
4. **Style lock** (visual and mixed): propose a one-line `style` block and a one-line `frame` (see [visuals.md](visuals.md)), or "vary style" if the brief is about choosing an art direction.

Reuse what the brief already answers instead of asking it. When the user supplied reference images, copy them to `<idea>/refs/` and say they will guide Round 1.

## After the reply

Write `idea.json` ([schema.md](schema.md)). Store the reply's count and variance only for Round 1; set `defaults` to the same count and `subtle`.

Done when `idea.json` exists with type, language, 4–6 weighted criteria, and (visual or mixed) `style` or `vary_style: true` plus `frame`, every value either confirmed by the user or taken from their brief.
