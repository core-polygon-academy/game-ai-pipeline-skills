---
name: design-exploration
description: >-
  Design exploration for pre-production: turns an idea (concept art, character, building,
  prop, system architecture, mechanic) into 3–10 scored variations presented as an HTML
  slide deck with a recommended pick, then iterates round after round from the chosen
  option as a branching tree under preproduction/exploration/. Use for "give me
  options/variations for…", and to continue one: "pick o3", "next round", "hybrid 2 + 5",
  "lock", "reopen".
---

# Design exploration

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

An **exploration** is one idea's folder. It grows as a tree of **rounds**; each round is a set of **options** shown in a deck that ends in Claude's pick. The user's pick (one option, or a hybrid of several) seeds the next round, from the latest round or any earlier one.

```
<project>/preproduction/exploration/<idea-slug>/
  idea.json          brief, type, criteria, style, defaults, status
  refs/              reference images the user supplied
  index.html         lineage map
  final.md           written on lock
  rNN/               r01, r02, … in creation order, whatever branch they sit on
    round.json       parents, options, scores, picks
    deck.html        (+ deck.bundle.html)
    snap/            check screenshots
    oNN-<slug>/      image.png + image-prompt.md, or schematic.svg
```

`<project>` is the git root of the working directory. When the working directory is not inside a project, ask where to put explorations. JSON formats: [references/schema.md](references/schema.md). Decks and `index.html` are generated from the JSON; to change one, edit the JSON and re-render.

Prose follows `idea.json` `language`; file names, slugs and image prompts are English. Committing is left to the user.

## Route

List `preproduction/exploration/*/idea.json` and match the request to an exploration by topic; when two could match, ask which. Then:

- A new idea → **Intake**, then **Round**.
- "pick oN", "hybrid oA + oB", "go back to r02 o4" → **Pick**, then **Round** unless the user said "stop".
- "next round" after a recorded pick → **Round**.
- "lock oN" / "reopen" → **Lock**.
- "bundle" → `render_deck.py <rNN> --bundle`.
- "themed" → restyle (with the `web-design-engineer` skill if it is installed, otherwise directly) a copy of `assets/deck-template.html` into `<idea>/deck-template.html`. Keep the `/*__DECK_DATA__*/` placeholder, the renderer script, and every class the renderer emits; restyle only the CSS. Then re-render every round.

## Intake

Follow [references/intake.md](references/intake.md). Done when `idea.json` is written from the user's reply.

## Round

1. **Settings.** Count and variance come from the user's message if given ("5 options, wild"), else from the intake reply (r01) or `idea.json` `defaults`. Parents come from the recorded pick.

2. **Plan.** Create `rNN/` (next free number) and write `round.json` with `id`, `title`, `seed`, `parents`, `variance`, and every option's text fields per [references/deck.md](references/deck.md). For a `visual` or `mixed` round of 6+ options, post the option titles with their one-liners in chat and wait for a go-ahead or edits. Done when every option has title, one-liner, variance, idea, traits, and (from r02) delta.

3. **Visuals.** Follow [references/visuals.md](references/visuals.md). Done when every option's `visual` is set and every image or schematic exists and was viewed.

4. **Assess.** Fill in pros, cons, open question and scores for every option, then `head_to_head` and `claude_pick`, per [references/deck.md](references/deck.md). Done when every option has a score for every criterion and `claude_pick` has option, reasons, runner-up and next brief.

5. **Render and check.**
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/render_deck.py <idea>/rNN
   python3 ${CLAUDE_SKILL_DIR}/scripts/render_index.py <idea>
   ${CLAUDE_SKILL_DIR}/scripts/snapshot.sh <idea>/rNN/deck.html
   ```
   Fix every ERROR in the JSON and re-run; shorten fields that WARN. Read each `snap/` screenshot. Done when the renders exit 0 with no WARN, and the screenshots show every image and diagram loaded and no text clipped or shrunk past easy reading. Then `open` the deck.

6. **Report** in chat: the deck path, Claude's pick and its one-line reason, and the reply forms: "pick oN", "hybrid oA + oB (what from each)", "pick oN, stop", "next round, 6 options, wild".

## Pick

1. Write `user_pick` into the picked round's `round.json` (options, the user's reason as `note`, date). When the user picks from an older round, that round is the parent; the tree branches there.
2. Re-render that round's deck and the index. The deck stamps the pick.
3. Unless the user said "stop", start **Round** with the pick as `parents` and the user's words, or the accepted `next_brief`, as the seed.

Done when the pick is in `round.json`, the deck and index are re-rendered, and the next round has started or the user said stop.

## Lock

**lock oN:** set `status: locked` and `locked` in `idea.json`, write `final.md` (the chosen design in full; its lineage as a list of rounds, each with what was picked and why; open questions still standing), and re-render the index. Then offer the hand-off: `asset-preproduction` for bible sheets of a visual design, an ADR for an architecture.

**reopen:** set `status: open` and `locked: null`, keep `final.md`, re-render the index.

Done when `idea.json`, `final.md` and `index.html` agree on the state.
