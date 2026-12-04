# Color & Composition — Image Breakdown Cheat-Sheet

Use this for the **Color design** and **Composition & layout** sections of the brief.

---

## Part 1 — Color design

### Color schemes (color-wheel relationships)
| Scheme | Definition | Mood / effect | When to use |
|---|---|---|---|
| **Monochromatic** | One hue in varying tints/shades/tones. | Calm, unified, elegant; low tension. | Minimal/luxury branding, moody scenes, single-color wash. |
| **Analogous** | 2–4 adjacent hues (yellow-orange-red). | Serene, natural, comfortable — sunset-like; harmonious. | Nature scenes, soothing designs, backgrounds where nothing must fight for attention. |
| **Complementary** | Two opposite hues (blue/orange). | Maximum contrast, energy, vibrancy; grabs the eye. | Making a subject pop, action, CTAs, high-impact posters. One dominant, one accent. |
| **Split-complementary** | Base hue + the two hues beside its complement. | Strong but softer contrast; less tension. | Complementary punch with more nuance — safe high-contrast choice. |
| **Triadic** | Three hues 120° apart. | Bold, playful, vibrant yet balanced. | Energetic, youthful, illustrative work. Let one dominate. |
| **Tetradic** | Four hues = two complementary pairs. | Rich, complex, energetic; hardest to balance. | Complex illustrations; must let one dominate and mute the rest. |

Rule of thumb: more colors + further apart = more energetic and harder to balance. Pick ONE dominant, add the rest as support/accent.

### Color mood / psychology
**Warm (red/orange/yellow):** energy, passion, appetite, comfort; advances toward viewer; action & urgency.
**Cool (blue/green/purple):** calm, trust, freshness, professionalism; recedes; serenity & tech-clean.

**Hue associations (Western default):** red = passion/danger/urgency · orange = friendly/playful/affordable · yellow = optimism/warmth/caution · green = nature/health/growth/money · blue = trust/calm/corporate · purple = luxury/creativity/mystery · pink = soft/romantic/playful (hot pink = bold) · black = power/elegance/luxury/mystery · white = purity/simplicity/space · brown = earthy/rustic/vintage · gold = wealth/prestige/celebration.

**Saturation & value as mood levers:** high saturation = loud/youthful; low/muted = calm/sophisticated/vintage. Dark/low-key = moody/dramatic; light/high-key = airy/optimistic. Pastel = high value + low saturation (soft/sweet). Neon = high saturation + high value (electric/modern). Muted/earthy = low saturation + mid value (grounded/editorial).

### Specifying color in a prompt
- **Name 2–4 concrete colors**, not vague terms: "deep teal, warm coral, cream" beats "nice colors." Hex is fine if the model accepts it (`#0F4C5C teal`).
- **State a 60-30-10 ratio:** 60% dominant base, 30% secondary, 10% accent/pop — e.g. *"muted sage dominant, warm gray secondary, single mustard accent."* Scarcity makes the accent read as focal.
- **Limited vs vibrant:** "limited palette of three colors" / "restrained two-tone" → cohesive, editorial. "vibrant, saturated, colorful" → energetic, busy.
- **Duotone:** "duotone, navy and hot-pink" → two-color mapping; strong graphic/poster look.
- **Set temperature & mood:** "warm palette," "cool desaturated palette," "high-key pastel," "dark moody low-key."
- **Name the scheme:** "complementary orange-and-blue," "analogous autumn palette," "monochromatic blue."

---

## Part 2 — Composition & layout

| Framework | What it does | When to reach for it |
|---|---|---|
| **Rule of thirds** | Key elements on 1/3 lines — balanced but dynamic. | Safe default; off-center portraits and horizons. |
| **Golden ratio / spiral** | Focal point slightly off-center via ~1.618 spiral; organic balance. | Refined, "classical," naturally satisfying flow. |
| **Central / symmetrical** | Subject dead-center, mirrored balance. | Formal, calm, iconic; product hero, symmetrical architecture. |
| **Diagonal / dynamic** | Diagonals/triangles create movement and tension. | Action, drama, motion; breaking a static frame. |
| **Leading lines** | Lines guide the eye to the subject, adding depth. | Landscapes, architecture; direct attention. |
| **Framing** | Foreground elements frame the subject. | Depth, context, focus; "picture within a picture." |
| **Figure-ground** | Clear subject/background separation. | Instant readability; logos, posters, silhouettes. |
| **Visual hierarchy** | Size/contrast/color/position rank importance. | Anytime there's more than one element, especially with text. |
| **Focal point** | Single dominant point the eye lands on first. | Every image needs one — via contrast, isolation, sharpness. |
| **Negative space** | Empty area around the subject. | Minimalism, scale, drama; leaves room for text. |
| **Balance** | Distributes visual weight. Symmetric = formal/stable; asymmetric = dynamic/modern. | Symmetric for calm; asymmetric for energy. |
| **Depth (fg-mg-bg)** | Distinct foreground/midground/background. | Landscapes, cinematic scenes; combat flatness. |

**Camera angle & shot type (from film):** close-up = intimate/detail · medium = conversational · wide/establishing = context/scale/isolation · eye-level = neutral/relatable · low angle = powerful/heroic · high angle = small/vulnerable · bird's-eye/top-down = map-like overview/pattern.

### Expressing composition in a prompt
- **State the rule:** "rule-of-thirds composition," "centered symmetrical," "golden-ratio spiral," "strong diagonal composition."
- **Specify shot + angle:** "extreme close-up, eye-level" / "wide establishing shot, low angle" / "overhead flat-lay, bird's-eye."
- **Place the subject & frame:** "subject on the left third," "framed by an archway," "surrounded by negative space."
- **Force depth:** "foreground props, midground figure, blurred background" / "layered foreground, midground, background."
- **Direct the eye:** "leading lines converging on the subject," "clear focal point, high contrast against a plain background."
- **Leave room for text:** "generous empty space at the top for a headline," "low-contrast area on the right for overlaid copy."
