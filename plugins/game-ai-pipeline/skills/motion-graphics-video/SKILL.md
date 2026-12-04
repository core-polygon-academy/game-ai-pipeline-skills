---
name: motion-graphics-video
description: Produce a motion-graphics video (promo, explainer, feature intro, trailer) as an MP4, code-built from HTML + GSAP frames rendered headless and mixed with music, SFX and voice. Use when the user wants a video made from a project or product, or from slides / a deck.
---

# Motion-graphics video

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

You are the **director**: you turn source material (a codebase and its docs, or a slide deck) into a timed film, then build it as code. Every frame is a pure function of its frame number: a paused GSAP timeline in an HTML page, seeked and screenshotted by Playwright, encoded by ffmpeg. That makes the film **deterministic** (re-render any frame byte-identical), parallel (one file per shot) and editable to the frame.

Leading words used throughout:
- **CANON**: `design/CANON.md`, the single source of truth (deliverable spec, cast, shot list with frame windows, VO table, hard rules, user decisions). It overrides the deck. Every later step reads it first.
- **Shot**: one `comp/shots/sNN.js` file owning a frame window.
- **Plate**: a background image. **Cut-out**: an alpha PNG of a character, prop or effect.
- **Bible**: a locked reference sheet for a recurring character or prop. Every image of it is generated from its bible.
- **Beat grid**: the frame positions of the music's beats. Shot boundaries and hits land on it.
- **Cue sheet**: `audio/cue-sheet.json`, where every sound is placed by frame.
- **Animatic**: the full-length film with stub shots (labels and timing) plus music, rendered before any polish.

## Setup

Pick the video project folder: follow the project's convention, else use `<repo>/preproduction/<film>-video/`. Paths below are relative to it.

```sh
${CLAUDE_SKILL_DIR}/scripts/scaffold.sh <dir>
```

This copies the composition template (`comp/`, `tools/`), creates the folder layout, installs gsap and playwright, and smoke-renders 30 frames to `renders/test/smoke.mp4`. **Done when** the smoke render exits 0.

## 1. Intake

Collect everything the film can show:

- **From a project:** read `README` / `CLAUDE.md` / design docs, routes and data files, then list the user-facing features. Find the brand: logo, colour tokens (CSS variables), fonts, mascots, posters, existing art. Note what can be **captured** live (a running app or game driven by Playwright, a 3D model rendered headless).
- **From slides:** extract each slide's text and images.
  - HTML deck: screenshot each slide with Playwright and dump its DOM text.
  - PDF: `pdftoppm -png -r 150`, then `pdftotext -layout`.
  - PPTX: `soffice --headless --convert-to pdf`, then treat it as a PDF.

  One slide is roughly one shot. Its headline becomes on-screen text, and its visuals become plates or UI.

**Done when** you have a numbered feature/message list where each item names its visual source (capture, generated, slide image, UI built in HTML), plus the brand tokens, the audience, the length and the call to action.

## 2. Design deck and CANON

Draft the film as a single-page 16:9 HTML deck (with `web-design-engineer` if it is installed), following [references/design-deck.md](references/design-deck.md): story, timeline with frame windows, storyboard, art direction with style frames, motion language, audio and pipeline. Export it to PNG and view every slide.

Show the user the deck. Ask once (AskUserQuestion) about the choices only they can make: hero/cast, illustrated vs captured footage, voice, and the CTA. **Done when** the user approves, and their answers are written into `design/CANON.md` from the template in that reference. If the user waives review gates, record that in CANON and decide alone from then on, logging each call.

## 3. Pre-production

Build every asset CANON's shot list needs, listed in `ASSET-MANIFEST.md` with one row per file and a status.

1. **Bibles first** for every recurring character or prop, then plates, cut-outs and effects drawn from them: [references/assets.md](references/assets.md) (generation, chroma keying, captures, sidecars, contact sheets).
2. **Audio:** BGM, SFX and VO, sourced with `browser-audio-production`. Measure the **beat grid** and retime CANON's shot windows to land on downbeats, following [references/audio.md](references/audio.md). Write the cue sheet.
3. **UI kit:** the on-screen graphics that recur (speech bubbles, chips, titles, badges, lower thirds) as `comp/ui/` factories, with a gallery page you render and view ([references/composition.md](references/composition.md) § UI kit).

**Done when** every manifest row exists on disk with its sidecar, and every image row has been viewed on a contact sheet against its bible and CANON.

## 4. Composition

Read [references/composition.md](references/composition.md) before writing any shot: the shot contract, transitions, image sequences, the FX helpers and the determinism rules.

1. **Animatic.** In `comp/config.js`, set fps, frames and size from CANON. Register a stub per shot (a label, its frame range, the key on-screen text), render the whole film, encode it with the BGM, and watch it. Fix the timing in CANON now, while it is cheap.
2. **Shots.** Build each shot in its own file against CANON. Shots that don't share a boundary can be built in parallel by subagents. A boundary belongs to the incoming shot (`lead`), so parallel batches never edit the same file.
3. Per shot: render its range, view at least the first, middle, last and every key-beat frame, and check that re-rendering one frame gives an identical file.

**Done when** `node tools/render.mjs --out frames/film` renders every frame with exit 0, and each shot's evidence frames have been viewed against CANON: cast identity, on-screen text, safe margins, and bubbles held long enough to read.

## 5. Mix and encode

```sh
python3 -I tools/mix.py audio/cue-sheet.json renders/<film>-mix_v01.wav --stems renders/stems
tools/encode.sh frames/film renders/<film>_v01.mp4 renders/<film>-mix_v01.wav
```

`mix.py` places every cue at `frame/fps − file_onset_s`, dips the BGM under each VO line, and runs two-pass loudnorm. Listen to the stems around every VO line and every big hit. **Done when** both commands exit 0 and the mix reports the integrated loudness and true peak.

## 6. QC and hand-off

```sh
tools/qc.sh renders/<film>_v01.mp4 renders/<film>_contact_v01.png --every-s 2
```

**Done when** every line is PASS (codec, profile, size, fps, exact frame count, audio format, loudness ±1 LU, true peak, faststart; a silent master carrying a digital-silence track prints N/A for loudness and true peak), and you have viewed the contact sheet plus the frames on both sides of every shot boundary.

Write `renders/QC.md` covering:
- the QC output;
- the path of every deliverable;
- the decisions you made alone;
- what needs human review: VO pronunciation by a native speaker, music licence or Content-ID status, real captures that show placeholder content.

## Long runs

A full film is about 5–15 hours of agent work. When it will run unattended or across sessions, run it with `long-horizon-task`, using [references/long-run.md](references/long-run.md) as the profile and ticket breakdown.
