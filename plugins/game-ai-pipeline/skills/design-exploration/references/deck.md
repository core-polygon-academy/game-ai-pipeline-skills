# Writing a round

The deck's slide order is fixed by the template: intro → one slide per option → scored grid → head to head → pick. Your job is the content of `round.json`; this file says what good content is.

## Variance

| Level | Each option… |
|---|---|
| `subtle` | keeps the parent's concept and changes one or two attributes (proportion, palette, one component, one parameter) |
| `moderate` | keeps the core premise and takes a different stance on a major attribute (shape language, material, topology, core verb) |
| `wild` | reinterprets the premise itself: a different answer to the brief that a reader could still trace back to it |
| `spread` | runs from safe to wild in order: the first third subtle, the middle moderate, the last third wild; each option carries its own level in `variance` |

In Round 1, "subtle" is measured against the brief and the `refs/` images, since there is no parent.

## Options

- Every option differs from every other on at least one attribute a viewer notices in the thumbnail or a reader notices in the one-liner. Two options that differ only in wording are one option.
- Title: 1–3 words that name the idea, e.g. "Lantern Veil", "Event-sourced core". Avoid "Option A".
- Limits, enforced as WARN by `render_deck.py`: one-liner ≤ 18 words, idea ≤ 70 words, traits ≤ 5 (each ≤ 6 words), pros and cons ≤ 3 each (each ≤ 12 words), delta ≤ 30 words, open question ≤ 25 words.
- `delta` (from Round 2): what changed from the parent, concretely. For hybrids, which parent each element comes from.
- `open_question`: the thing you could not decide from the brief. It often becomes the next round's seed.

## Scoring

Score after the visuals exist, looking at them, never from the plan alone. Use the whole 1–5 range: a round where everything scores 3–4 tells the user nothing. Score each option against the criterion's `hint`, independently of the others, then check the ranking matches your honest read; if it does not, the scores are wrong, or the pick is an overrule.

## Head to head

The top 2–3 by weighted total, plus Claude's pick if it is outside them. 3–5 `rows`, each an aspect where they genuinely differ, with one short sentence per option.

## Claude's pick

- `option`: the one you would build on. It may be below the top scorer; then `overrule` names what the scores miss.
- `reasons`: 2–4 concrete reasons tied to the brief and the criteria.
- `runner_up` with a one-line `runner_up_note`; `hybrid` only when two options' strengths are separable and combine.
- `next_brief`: one or two sentences the user could accept as Round N+1's seed: what to push, what to test.
