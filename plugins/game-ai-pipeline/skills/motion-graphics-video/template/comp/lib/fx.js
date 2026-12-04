/* Shared motion helpers (window.FX). Documented in references/composition.md § "FX helpers".
 * Every helper ADDS tweens to the timeline you pass (a shot's tl) and returns that tl. Nothing runs on its own.
 * Timing arguments are in SECONDS of the shot's local timeline: use ctx.at(absFrame) for positions and
 * FX.f(frames) / ctx.s(frames) for durations.
 */
(function () {
  'use strict';
  const FPS = COMP.fps, W = COMP.W, H = COMP.H;
  const f = (n) => n / FPS;

  /** Seeded PRNG (mulberry32) → () => [0,1). Use for scatter / jitter so every frame is reproducible. */
  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /** Create an element. FX.el('img', {class:'abs', src: ctx.asset('plates/..')}, parent, {left:'10px'}) */
  function el(tag, attrs, parent, style) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === 'text') e.textContent = v; else if (k === 'html') e.innerHTML = v; else e.setAttribute(k, v);
    }
    if (style) Object.assign(e.style, style);
    if (parent) parent.appendChild(e);
    return e;
  }

  /**
   * 2.5D parallax camera move. layers: [{ el, depth }] — depth 0 = static (sky), 1 = moves with the camera
   * (foreground), >1 = closer than the camera's focus plane. All layers move by (x, y) * depth and scale by
   * 1 + (scale - 1) * depth around `origin`.
   * opts: { at = 0, dur, x = 0, y = 0, scale = 1, ease = 'sine.inOut', origin = '50% 50%' }
   */
  function parallax(tl, layers, opts) {
    const o = Object.assign({ at: 0, x: 0, y: 0, scale: 1, ease: 'sine.inOut', origin: '50% 50%' }, opts);
    for (const { el: e, depth } of layers) {
      tl.fromTo(e, { x: 0, y: 0, scale: 1, transformOrigin: o.origin },
        { x: o.x * depth, y: o.y * depth, scale: 1 + (o.scale - 1) * depth, duration: o.dur, ease: o.ease }, o.at);
    }
    return tl;
  }

  /**
   * Squash-and-stretch hop (pivot at the feet). The element ends where it started unless `dx` is set.
   * opts: { at, height = 120, dur = f(18), squash = 0.18, dx = 0, land = true }
   * Phases: anticipation squash (15 %), stretched rise (35 %), fall (30 %), landing squash + settle (20 %).
   */
  function hop(tl, e, opts) {
    const o = Object.assign({ height: 120, dur: f(18), squash: 0.18, dx: 0, land: true }, opts);
    const d = o.dur, q = o.squash;
    tl.set(e, { transformOrigin: '50% 100%' }, o.at);
    tl.to(e, { scaleX: 1 + q, scaleY: 1 - q, duration: d * 0.15, ease: 'power2.out' }, o.at);
    tl.to(e, { y: -o.height, x: `+=${o.dx / 2}`, scaleX: 1 - q * 0.6, scaleY: 1 + q * 0.6, duration: d * 0.35, ease: 'power2.out' }, o.at + d * 0.15);
    tl.to(e, { y: 0, x: `+=${o.dx / 2}`, scaleX: 1, scaleY: 1, duration: d * 0.3, ease: 'power2.in' }, o.at + d * 0.5);
    if (o.land) {
      tl.to(e, { scaleX: 1 + q, scaleY: 1 - q, duration: d * 0.08, ease: 'power1.out' }, o.at + d * 0.8);
      tl.to(e, { scaleX: 1, scaleY: 1, duration: d * 0.12, ease: 'back.out(3)' }, o.at + d * 0.88);
    }
    return tl;
  }

  /** Pop-in with overshoot. opts: { at, dur = f(12), from = 0, overshoot = 2.2, origin = '50% 50%', y = 0 } */
  function pop(tl, e, opts) {
    const o = Object.assign({ dur: f(12), from: 0, overshoot: 2.2, origin: '50% 50%', y: 0 }, opts);
    tl.fromTo(e, { scale: o.from, autoAlpha: 0, y: o.y, transformOrigin: o.origin },
      { scale: 1, autoAlpha: 1, y: 0, duration: o.dur, ease: `back.out(${o.overshoot})` }, o.at);
    return tl;
  }

  /** Pop-out (reverse of pop). opts: { at, dur = f(8), origin } */
  function popOut(tl, e, opts) {
    const o = Object.assign({ dur: f(8), origin: '50% 50%' }, opts);
    tl.to(e, { scale: 0, autoAlpha: 0, transformOrigin: o.origin, duration: o.dur, ease: 'back.in(2)' }, o.at);
    return tl;
  }

  /**
   * Type text on, one grapheme per step (script-safe: Intl.Segmenter keeps combining vowels/tone marks/emoji with their
   * consonant). Replaces e's text with spans. opts: { at, step = f(2) per grapheme, locale }
   */
  function typeOn(tl, e, opts) {
    const o = Object.assign({ step: f(2) }, opts);
    const text = e.textContent;
    const seg = new Intl.Segmenter(o.locale, { granularity: 'grapheme' });
    e.textContent = '';
    const spans = [...seg.segment(text)].map(({ segment }) => el('span', { text: segment }, e));
    spans.forEach((s, i) => tl.fromTo(s, { opacity: 0 }, { opacity: 1, duration: 0.001, immediateRender: true }, o.at + i * o.step));
    return tl;
  }

  /** Gentle sine bob (floating islands, idle). opts: { at, dur (total), amp = 12, period = f(60), axis = 'y' } */
  function float(tl, e, opts) {
    const o = Object.assign({ amp: 12, period: f(60), axis: 'y' }, opts);
    const half = o.period / 2, reps = Math.max(1, Math.ceil(o.dur / half)) - 1;
    tl.fromTo(e, { [o.axis]: -o.amp }, { [o.axis]: o.amp, duration: half, ease: 'sine.inOut', repeat: reps, yoyo: true }, o.at);
    return tl;
  }

  // ---- shot transitions (run them on the INCOMING shot's tl inside its `lead` window; see README) ----

  /**
   * Wipe the incoming shot's root (or any element) on with clip-path.
   * opts: { at, dur = f(10), dir = 'left'|'right'|'up'|'down' (direction of travel), ease = 'power3.inOut' }
   */
  function wipeIn(tl, e, opts) {
    const o = Object.assign({ dur: f(10), dir: 'left', ease: 'power3.inOut' }, opts);
    const from = { left: 'inset(0 0 0 100%)', right: 'inset(0 100% 0 0)', up: 'inset(100% 0 0 0)', down: 'inset(0 0 100% 0)' }[o.dir];
    tl.fromTo(e, { clipPath: from }, { clipPath: 'inset(0% 0% 0% 0%)', duration: o.dur, ease: o.ease }, o.at);
    return tl;
  }

  /** Cross-fade the incoming element on. opts: { at, dur = f(8) } */
  function fadeIn(tl, e, opts) {
    const o = Object.assign({ dur: f(8) }, opts);
    tl.fromTo(e, { autoAlpha: 0 }, { autoAlpha: 1, duration: o.dur, ease: 'none' }, o.at);
    return tl;
  }

  /** Push/slide the incoming element in from off-stage. opts: { at, dur = f(12), dir = 'left'|'right'|'up'|'down' } */
  function slideIn(tl, e, opts) {
    const o = Object.assign({ dur: f(12), dir: 'left', ease: 'power3.out' }, opts);
    const v = { left: { x: W }, right: { x: -W }, up: { y: H }, down: { y: -H } }[o.dir];
    tl.fromTo(e, v, { x: 0, y: 0, duration: o.dur, ease: o.ease }, o.at);
    return tl;
  }

  /** Iris (circle) reveal centred at (cx, cy) px. opts: { at, dur = f(14), cx = W/2, cy = H/2 } */
  function irisIn(tl, e, opts) {
    const o = Object.assign({ dur: f(14), cx: W / 2, cy: H / 2, ease: 'power2.inOut' }, opts);
    tl.fromTo(e, { clipPath: `circle(0px at ${o.cx}px ${o.cy}px)` },
      { clipPath: `circle(${Math.hypot(W, H)}px at ${o.cx}px ${o.cy}px)`, duration: o.dur, ease: o.ease }, o.at);
    return tl;
  }

  window.FX = { f, rng, el, parallax, hop, pop, popOut, typeOn, float, wipeIn, fadeIn, slideIn, irisIn };
})();
