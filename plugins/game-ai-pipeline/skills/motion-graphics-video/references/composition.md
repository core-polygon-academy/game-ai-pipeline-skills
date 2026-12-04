# Composition: engine contract

The scaffold's `comp/` is an HTML page whose GSAP **master timeline is always paused**. `window.renderFrame(n)` seeks it to frame `n`, and `tools/render.mjs` screenshots each frame. Everything below is the contract that lets shots be written in parallel and rendered deterministically.

## Files

| File | Role | Edited by |
|---|---|---|
| `comp/config.js` | `window.COMP_CONFIG`: fps, frames, width, height, `fonts` (every face used), `fontSample` (one glyph per script) | setup; equals CANON's Deliverable |
| `comp/index.html` | Loads fonts.css, comp.css, config, GSAP (+ MotionPathPlugin, CustomEase), `lib/engine.js`, `lib/fx.js`, the UI kit, then one `<script>` per shot in film order | setup; frozen once shot work starts |
| `comp/comp.css` | Stage, CSS motion forced off, tokens (CANON colours/fonts as CSS variables), helpers `.layer .abs .cover` | setup / UI kit |
| `comp/fonts.css` + `fonts/` | Local font files only (`font-display: block`), with their licences | setup |
| `comp/lib/engine.js`, `fx.js` | `window.COMP`, `renderFrame`, `compReady`, image sequences, preview / `window.FX` helpers | the template; extend with care, since every shot uses them |
| `comp/ui/` | UI-kit factories (`ui.js`, `ui.css`, `README.md`) and a gallery page | UI-kit work |
| `comp/shots/sNN.js` | One shot each | only that shot's owner |

## Shot contract: `COMP.register(id, spec)`

```js
COMP.register('s02', {
  in: 120, out: 300,   // CANON window: in inclusive, out exclusive (absolute frames)
  lead: 0,             // frames visible BEFORE `in` (incoming transition)
  tail: 0,             // frames visible AFTER `out` (outgoing transition)
  z: undefined,        // optional z-index; default = registration order (later = on top)
  build(root, tl, ctx) { /* create DOM in root, add tweens to tl */ },
});
```

- `root` is the shot's own `<section class="shot">` (absolute, full stage, `overflow:hidden`). All of the shot's DOM goes inside it.
- `tl` is the shot's sub-timeline. Its local time 0 is `in − lead`, and it is padded to its window so end states hold.
- `ctx` = `{ id, in, out, start, end, fps, at(absFrame) → local s, s(frames) → s, local(absFrame) → local frame, asset(path) → URL }`.
  Place tweens with **`ctx.at(absoluteFrame)`** and give durations with `ctx.s(n)`, so beats copied from CANON stay correct if `lead` changes.
- `build` runs once at boot, in registration order. A throw fails the render.

### Transitions

A shot is visible only while `in − lead ≤ f < out + tail`, and later sections stack on top.
- **The incoming shot owns its transition.** It sets `lead: L` and animates its own `root` on during `[in − L, in)`, for example `FX.wipeIn(tl, root, {at: ctx.at(in − L), dur: ctx.s(L)})`. By `in` it must cover the frame, because the outgoing shot is cut exactly there.
- An outgoing-owned transition (a vehicle driving across and wiping to the next shot) uses `tail` plus a `z` above the incoming shot. Only the outgoing file changes.
- When shots are split between parallel builders, give each batch boundary to the incoming batch, and state in both tickets that the outgoing shot sets no `tail`.

## Deterministic rendering

`renderFrame(n)`:
1. seeks the master (events fire, so `tl.call` callbacks must be idempotent; prefer `tl.set`);
2. toggles each shot's visibility;
3. swaps image-sequence frames;
4. awaits every `<img>` decode and the fonts, then two `requestAnimationFrame`s.

`compReady` resolves after the shots are built and the master is primed (seeked to the end and back), the fonts are loaded and checked, the preloads are decoded and the first frame is shown.

A frame must be a pure function of its number:
- **All motion is tweens on the shot's `tl`** (or FX/UI helpers given that `tl`). A `gsap.to()` on the global timeline plays in real time, and the engine fails the render if one exists after boot. `gsap.set()` at build time is fine.
- **No CSS `animation` or `transition`** (`comp.css` forces both off), no timers, no `requestAnimationFrame` motion, no `<video>` (use PNG sequences), no `Date.now()` / `performance.now()`.
- **Randomness from `FX.rng(seed)`**, with its own seed per shot, so editing one shot never reshuffles another. (`Math.random` is seeded too, but it is shared across shots.)
- **2D transforms only.** The engine sets `gsap.defaults({force3D: false})`. GPU-layer promotion makes a frame rendered late in a worker's chunk differ by tens of levels on edges from a fresh render. Avoid `translateZ`, `will-change` and 3D rotations unless the shot needs them.
- **`fromTo`** whenever several tweens animate the same property. Avoid relative values (`+=`) on properties another tween also writes.
- Images outside `<img>` (CSS backgrounds, SVG `<image>`) go through `COMP.preload(path)`, which returns the URL to use, so the render waits for them.
- **Asset paths are relative to the video project root:** `ctx.asset('plates/s02/bg_v01.png')`. A missing file gives a 404, which fails the render. That is intended.

## Image sequences (captures, 3D renders, frame-by-frame FX)

```html
<img data-seq="capture/mascot/wave_v01/frame_%04d.png" data-seq-in="1680" data-seq-fps="30"
     data-seq-start="0" data-seq-count="142" data-seq-mode="loop">
```

The index is `start + floor((f − in) × seqFps / fps)`, wrapped by the mode: `hold` (the default, which stops on the last file), `loop` or `pingpong`. `loop` and `pingpong` need `count`. Before `data-seq-in`, the first file is held. Sequences update only while their shot is visible.

## FX helpers (`window.FX`)

All of these add tweens to the `tl` you pass and return it. Times are in local seconds.

| Helper | Use |
|---|---|
| `f(n)` | frames → seconds |
| `rng(seed)` | seeded PRNG `() → [0,1)` for scatter and jitter |
| `el(tag, attrs, parent, style)` | create an element (`attrs.text`, `attrs.html`) |
| `parallax(tl, [{el, depth}], {at, dur, x, y, scale, ease, origin})` | 2.5D camera move: layers move by `(x,y)·depth` and scale by `1+(scale−1)·depth`. depth 0 is the sky, 1 the focus plane, >1 the foreground |
| `hop(tl, el, {at, height, dur, squash, dx})` | squash-and-stretch hop pivoting at the feet |
| `pop / popOut(tl, el, {at, dur, from, overshoot, origin})` | back-overshoot pop for bubbles, labels and badges |
| `typeOn(tl, el, {at, step, locale})` | types on one grapheme per step (Intl.Segmenter keeps combining marks attached, which is safe for Thai, Hindi and emoji) |
| `float(tl, el, {at, dur, amp, period, axis})` | sine bob for idles and floating objects |
| `wipeIn / fadeIn / slideIn / irisIn` | transitions for an incoming `root` or any element |

## Building a 2.5D shot

- Stack a plate as layers (sky, mid, foreground cut-outs), give each a depth, and run one `FX.parallax` push-in across the shot.
- Characters are cut-outs whose `transformOrigin` sits at the feet. Give them `hop`, a small rotation wobble on beats, and `float` idles, so nothing ever freezes dead still.
- Text is HTML: typeset to CANON's specs, entering on a beat.
- Keep at least one thing moving at all times, for example a slow parallax, a float or particles.

## UI kit

When the same graphic recurs (speech bubble, chip, badge, title, counter, button), build it once as a factory in `comp/ui/ui.js`:

```js
UI.bubble(parent, opts) → { el, body, in(tl, at, o?), out(tl, at, o?), ...actions }   // each method returns its end time (s)
```

- Components start hidden.
- `el` is the positioned wrapper that shots may tween.
- `body` belongs to the kit's own animation.
- Each component takes a `seed`.

Document the components in `comp/ui/README.md`. Show them all in `comp/uikit.html`, which loads the same CSS and JS plus one gallery shot. Render that page and view it before any shot uses the kit.

## Preview, render, encode

```sh
node tools/serve.mjs                 # http://127.0.0.1:8765/comp/index.html?play=1  (space, ← →, shift = ±10) or ?f=450
node tools/render.mjs --out frames/film [--from 0 --to N] [--workers 4] [--comp comp/uikit.html] [--force]
tools/encode.sh frames/film renders/film.mp4 [mix.wav]
```

- `render.mjs` reads the size and frame count from `comp/config.js`. It splits `[from, to)` into contiguous chunks, one per worker, and names frames by absolute number (`frame_00450.png`), written atomically.
- Rendering is resumable: existing frames are skipped unless `--force`. Delete a shot's frames after editing it.
- It exits 1 on any console error, page error, failed request or HTTP ≥ 400. Expect roughly 5–25 frames/s depending on the shot.
- Ranges from separate runs can share one folder. `encode.sh` checks that the frames are contiguous and encodes them to the delivery spec.
