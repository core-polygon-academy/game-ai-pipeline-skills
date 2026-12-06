# Escorting a GDD

Build the GDD with the user, not for them: interview one section at a time, write what they decide, and move to the next section only when the current one passes its done checks. Where the user has no answer yet, propose a concrete default from `idea.md` and the references, mark it `[ASSUMPTION]`, and keep going. Unanswered questions go under an *Open* heading at the bottom of the section they belong to.

For a large game, run `/grill-me` (user-typed) first to clear the big decisions into `decisions.md`, then come back here.

## Layout

One master doc linking short sub-docs, so each stage reads only what it needs:

```
docs/gdd/00-master.md      pitch, pillars, core loop, scope, links to every doc
docs/gdd/01-characters.md  characters
docs/gdd/02-world.md       places and levels
docs/gdd/03-flow.md        game flow and screens
docs/gdd/04-ui.md          wireframes
docs/gdd/05-assets.md      named asset and sound lists
docs/gdd/06-tech.md        engine, platform, storage, limits
```

A small game fits in a single `docs/design/gdd.md` with the same nine sections as headings.

## The nine sections

1. **Pitch, pillars, player.** One-line pitch built on player verbs; three or four pillars, each testable; a named target player.
2. **Character, camera, control.** Device and aspect ratio included.
3. **Core loop with numbers.** Seconds or counts at every step (0.6 s per note, 12 s to answer).
4. **Named lists** of characters, places and props: short name, role, size. Names become file names (`chr_lala_point.png`).
5. **Look.** Gameplay concept art, a style tile, and art-style rules in words (Bright, Calm, Readable).
6. **Screens and flow.** Wireframes with numbered regions and a rule under each number.
7. **Named sound list.** Prefixes `mus_`, `amb_`, `sfx_`, `vo_`; one job per file; game-specific rules.
8. **First version scope.** *Out* written as plainly as *In*.
9. **Done checks.** True/false sentences. They become the playtest checklist and the tickets' acceptance criteria.

Each section ends with its own done checks. When code later changes a tuned number, the GDD is updated to match: the code wins.
