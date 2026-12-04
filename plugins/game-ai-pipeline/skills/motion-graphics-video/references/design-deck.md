# Design deck and CANON

## The deck

`design/<film>_design_v01.html`: one self-contained 16:9 page (1920×1080 stage, arrow keys between slides). Slides are `.slide` elements in `#stage`, and `window.__show(i)` shows slide `i`, so `node tools/shoot-deck.mjs <deck> design/export_v01` exports one PNG per slide. View every PNG before showing the deck.

| # | Slide | Carries |
|---|---|---|
| 1 | Cover | Working title, length, format, date |
| 2 | Brief | Audience, the one message, the features to show (from intake), CTA, where it will be published |
| 3 | Story | The through-line in one sentence (e.g. "a day in the life of one player") and the three-act shape: hook → features → payoff/CTA |
| 4 | Timeline | Every shot as a bar on the frame ruler, with on-screen text, VO and key SFX under it, and music sections above it |
| 5–6 | Storyboard | A thumbnail per shot (style frame or rough), plus a caption with the frame window and the action |
| 7 | Art direction | 3–5 style frames, palette swatches with hex, type specimens, cast line-up |
| 8 | Motion language | Easing, transition vocabulary (wipe, iris, push), how text enters, hold times, a camera rule (2.5D parallax, push-ins) |
| 9 | Audio | BGM mood and tempo, SFX list, voice approach (none / character lines / narrator) and language |
| 10 | Pipeline | Sources → bibles → plates/cut-outs → captures → HTML/GSAP shots → Playwright frames → ffmpeg mix and encode |
| 11–12 | Assets, plan | Asset counts by type, open questions, the schedule |

**Style frames** are 3–5 hero frames generated with `codex-image-gen` against the brand references (a poster, screenshots, the logo). They set the look, and the shots copy them. Generate them with no text baked in; lay all text over them in HTML, exactly as the film will.

**Timing defaults:**
- 30 fps.
- A 60 s film has 8–12 shots of 4–7 s.
- The first 4 s carry the logo or hook.
- The last 5 s are the end card with the CTA.
- A text or speech bubble stays on screen for at least 2.5 s (75 frames), longer for long lines: about 15 characters per second of reading.

## Approval questions

Ask one AskUserQuestion round, and put the recommended option first:

- **Hero / cast:** who carries the story (a mascot, a generic user, the product UI alone).
- **Footage:** fully illustrated / hybrid (illustrated plus short real captures) / mostly real captures.
- **Voice:** none (music, SFX and text only) / short character lines / narrator. Also the language.
- **CTA wording**, and any review gates the user wants: for example a pause after the bibles, or none.

## CANON template

`design/CANON.md`. Keep it short and exact: every ticket and every shot file reads it first.

```markdown
# <Film> — canon (approved YYYY-MM-DD)
Single source of truth. The deck is `design/<deck>.html`; where they disagree, this file wins.

## User decisions at approval
- <answer per question, verbatim where it matters; review gates kept or waived>

## Deliverable
`renders/<film>_v01.mp4`: 1920×1080, 30 fps CFR, exactly N frames (S s), H.264 High, yuv420p, CRF 18, +faststart;
AAC 48 kHz stereo 192 kbps, −14 LUFS ±1 integrated, true peak ≤ −1 dBTP.

## Hard rules
- <e.g. no humans in generated art; mascot colour X, never Y; no text baked into images; product name spelling>

## Cast (bibles in `bibles/`)
| ID | Who | Look (locked by bible) |

## Style
- Worlds: <rendering style, palette, lighting>
- Graphics: <fonts with weights per role, colour tokens with hex, bubble/chip specs>
- Image prompts end with "no text, no letters, no watermark, no logos, no UI".

## Shot list (frames at FPS; `in` inclusive, `out` exclusive)
| Shot | Frames | Time | Content | On-screen text | VO / key SFX |

Readability: bubbles ≥ 75 frames; titles inside the 90 % action-safe area (96 px / 54 px at 1080p).

## Voice cues
| Cue | Speaker | Line | Romanization | English | Shot |

## Folder layout
design/ bibles/ plates/ cutouts/ capture/ audio/ comp/ scripts/ tools/ frames/ renders/ ASSET-MANIFEST.md
```

When the beat grid moves a shot boundary (see `audio.md`), edit the shot list here first; the shots read their windows from CANON.
