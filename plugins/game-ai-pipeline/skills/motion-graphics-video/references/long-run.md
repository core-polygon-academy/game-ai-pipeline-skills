# Long runs with `long-horizon-task`

Steps 1–2 (intake, deck, approval) run interactively. Once CANON is approved, plan steps 3–6 as tickets and run them unattended. Copy the profile below to `.long-horizon/profile.md`, filling in the paths and the project's hard rules.

## Ticket breakdown (a 60 s, 10-shot film)

| Ticket | Size | Deps | Resource | Builds |
|---|---|---|---|---|
| Scaffold | M | — | comp, manifest | `scaffold.sh`, `config.js`, fonts, tokens, manifest, stub shot per CANON window, full-length stub render |
| Bibles | M | — | bibles | turnarounds, pose sheets, line-up, `STYLE.md` |
| Plates act A | M | Bibles | plates_a | plates + cut-outs for the first half; contact sheet |
| Plates act B | M | Bibles | plates_b | plates, cut-outs, props and FX for the second half; contact sheet |
| 3D render | S | — | render3d | mascot PNG sequences (if a model exists) |
| Capture | M | — | devserver | product capture sequence(s) |
| BGM + SFX | M | — | browser | music, beat grid, SFX, cue sheet |
| VO | M | BGM + SFX | browser | voice lines, `VO.md`, cue-sheet `vo` |
| UI kit | M | Scaffold | uikit | `comp/ui/` + gallery render |
| Composite A | L | Plates A, UI kit (+ 3D) | comp_a | shots of the first half, evidence frames |
| Composite B | L | Plates B, UI kit (+ capture) | comp_b | shots of the second half; owns the A→B boundary via `lead` |
| Finish | M | VO, Composite A, Composite B | comp_a, comp_b, manifest | cue re-timing, mix, full render, encode, QC, manifest final |

- Run two image tickets at once, at most.
- Give composite tickets a fallback: if a capture is late, build an illustrated placeholder in the same slot and swap it later.
- User gates (for example after the bibles) are optional tickets. Drop them when the user waives review.
- Expect 5–7 h of wall time with `max_parallel` 3.

## Profile template

```markdown
# Profile: <film> (local)
Motion-graphics production: codex-image-gen images, HTML + GSAP composition rendered by Playwright (tools/render.mjs),
ffmpeg mix/encode (tools/mix.py, tools/encode.sh), Playwright captures, browser sourcing in the user's Chrome.
Paths: video project root `PV=<abs path>`. Read `$PV/design/CANON.md` first in every ticket (it overrides the deck).
Composition contract: $SKILL_DIR/references/composition.md.

**Hard rules**
- <CANON hard rules: cast limits, mascot colours, no text in generated images>
- Every generated/downloaded file: sidecar (.prompt.md / .source.md) + manifest row; versioned names, never overwrite an accepted version.
- No edits outside $PV unless the ticket names the file; captures drive the product from outside.
- Browser: download only listed files; never sign in, buy or accept terms for the user (block instead); close tabs; clear ~/Downloads of what you fetched.
- <commit policy; user's uncommitted files to leave alone>

## Verify
- Paths exist; images `magick identify` (size, alpha); audio/video `ffprobe`.
- The verifier VIEWS images and evidence frames against CANON and the named bible (identity: species, colours, outfit).
- Composition: the ticket's frame range renders with exit 0; re-rendering one frame is byte-identical; evidence
  frames saved to .long-horizon/evidence/<id>_*.png and viewed (first, last, every key beat, both sides of each boundary).
- Final: tools/qc.sh all PASS; contact sheet viewed.

## Cleanup
- Kill journaled background processes (servers, generators); delete the ticket's temp files (`<id>-*` in the system temp folder) and $PV/tmp files.
- frames/ and renders/test are regenerable and may be deleted; never delete accepted versioned files.

## Checkpoint
- Versioned files + manifest rows (git only if the user commits per ticket).

## Resources
- browser (exclusive), devserver (exclusive), comp_a / comp_b (separate shot files), uikit, manifest (structural edits).
- index.html, lib/, ui/ are frozen once composite tickets start.
```

**Builder prompts for composite tickets** must name:
- the exact shot files the builder owns;
- the frame range it renders;
- which boundary it owns;
- the hold rule (bubbles ≥ 75 frames);
- the instruction to read `comp/ui/README.md` and composition.md before writing any code.
