# Brand-Safety Rules for Image Prompts

Every prompt this skill produces must be **brand-safe**: it describes original, generic
characters and environments and never references a real company, product, logo, celebrity,
game, film, or copyrighted character. This matters for two reasons: (1) major image
generators refuse or silently distort prompts that name protected IP, so brand-free prompts
simply *work more reliably*; and (2) it keeps whatever the user generates clear of trademark
and copyright exposure.

## What to avoid
- **Brand & product names** — companies, product lines, model names, slogans.
- **Logos, mascots, trademarked characters** — including "a character like [X]".
- **Real people / celebrities / public figures** — living or historical, by name or unmistakable likeness.
- **Named franchises, games, films, shows, consoles** — including "in the style of [game/film]".
- **Living artists / studios by name** — "[artist] style", "[studio] style".
- **Copyrighted typefaces by exclusive name** when it implies the actual font asset (describe the letterform instead).

## How to say it safely instead
Describe the **technique, archetype, or generic object** — the thing you actually want the model to draw — rather than the branded shortcut.

| Instead of (unsafe) | Write (safe) |
|---|---|
| "[Console]-style graphics" | "early-2000s low-poly real-time game look, flat-shaded, simple textures" |
| "in [Artist]'s style" | the technique: "Ben-Day dots, bold black outlines, flat primary colors" |
| "a [Brand] can / cup / phone" | "a generic unbranded soda can / paper cup / smartphone with a blank screen" |
| "looks like [Celebrity]" | an original person with the traits you want: "a woman in her 30s, warm smile, short curly hair" |
| "[Franchise] character" | an original archetype: "a friendly cartoon fox mascot in a red scarf" |
| "[Sports team] jersey" | "a generic team jersey in navy and gold, no logos" |
| "[Font name] title" | "a tall condensed geometric sans-serif headline" |

## Positive habits
- Invent **original names** for any characters, mascots, or fictional products.
- **Don't put IP disclaimers in the prompt itself.** Phrases like *"no real brands, logos, or existing characters"* are a rule for *you* while authoring — they don't steer the image model and only clutter the prompt. Achieve safety through what you *describe* (generic objects, invented names, techniques), not through a disclaimer. If reassurance is useful, put it in the brief's notes section for the human, never in the prompt payload. (A style NEGATIVE list is fine — but reserve it for *style drift* like "no anime, no photorealism," not IP.)
- Use **movement / era / technique vocabulary** (see the other reference files) to evoke a period without naming a company that defined it.
- For blank surfaces where a real logo would go, say **"blank label,"** **"unbranded,"** or **"placeholder mark."**

## Final checklist before delivering prompts
Scan every prompt for: a company name · a product/model name · a person's name · a franchise/game/film/console · a living artist's name · a described logo or mascot. If any appears, swap it for the generic technique/archetype equivalent above. When a request is *inherently* about a real brand (e.g. "make our competitor's logo"), don't produce it — offer an original, brand-safe direction instead and say why.
