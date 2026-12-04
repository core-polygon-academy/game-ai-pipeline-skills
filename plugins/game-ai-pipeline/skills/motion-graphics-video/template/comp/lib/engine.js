/* Motion-graphics composition engine. Contract: $SKILL_DIR/references/composition.md
 * Config: window.COMP_CONFIG from comp/config.js (fps, frames, width, height, fonts, fontSample, seed).
 *
 * window.COMP           { fps, frames, W, H, register, asset, shots, master, frame }
 * window.compReady      Promise — resolves after shots are built, fonts + images loaded, frame shown.
 * window.renderFrame(n) Promise — seeks to frame n, toggles shots, swaps image sequences, waits for decode + paint.
 *
 * Determinism: the GSAP master timeline is always paused and only ever seeked; Math.random is replaced by a
 * seeded PRNG; no CSS animation / transition / requestAnimationFrame-driven motion (comp.css forbids CSS motion).
 */
(function () {
  'use strict';
  const CFG = Object.assign({ fps: 30, frames: 1800, width: 1920, height: 1080, fonts: [], fontSample: 'Aa', seed: 0x7a1a2026 },
    window.COMP_CONFIG || {});
  const FPS = CFG.fps, FRAMES = CFG.frames, W = CFG.width, H = CFG.height;
  const params = new URLSearchParams(location.search);
  const RENDER = params.get('render') === '1';
  if (RENDER) document.documentElement.classList.add('render');

  // ---- determinism guards -------------------------------------------------------------------
  // Seeded Math.random (mulberry32). Same sequence on every load; build() order is fixed (registration order).
  let seed = CFG.seed;
  Math.random = function () {
    seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  gsap.registerPlugin(...[window.MotionPathPlugin, window.CustomEase].filter(Boolean));
  gsap.config({ autoSleep: 60, nullTargetWarn: true });
  // 2D transforms only: force3D promotes tweening elements to GPU layers, whose rasterisation depends on what the
  // page rendered before, so a frame late in a worker's chunk could differ from a fresh render.
  gsap.defaults({ force3D: false });
  gsap.ticker.lagSmoothing(0);

  const fail = (msg, err) => { console.error('[COMP] ' + msg, err || ''); };

  // ---- registry -----------------------------------------------------------------------------
  const shots = [];          // in registration (= DOM / z) order
  const master = gsap.timeline({ paused: true });
  let built = false;

  /**
   * COMP.register(id, { in, out, lead = 0, tail = 0, z, build(root, tl, ctx) })
   *  in/out : CANON frame window, in inclusive, out exclusive.
   *  lead   : frames the shot becomes visible BEFORE `in` (incoming transition overlap).
   *  tail   : frames the shot stays visible AFTER `out` (outgoing transition overlap).
   *  z      : optional CSS z-index for the section (default: registration order, later = on top).
   *  build  : called once at boot with the shot's <section>, its own paused sub-timeline (local time 0 = in - lead)
   *           and ctx = { id, in, out, start, end, fps, at(absFrame) → local seconds, s(frames) → seconds,
   *                        local(absFrame) → local frame, asset(path) → URL }.
   */
  function register(id, spec) {
    if (built) return fail(`register(${id}) after boot`);
    if (!/^[a-z0-9-]+$/.test(id)) return fail(`bad shot id "${id}"`);
    if (shots.some(s => s.id === id)) return fail(`duplicate shot id "${id}"`);
    const s = Object.assign({ lead: 0, tail: 0 }, spec, { id });
    if (!(Number.isInteger(s.in) && Number.isInteger(s.out) && s.out > s.in)) return fail(`shot ${id}: bad in/out`);
    s.start = s.in - s.lead; s.end = s.out + s.tail;
    shots.push(s);
  }

  // Paths in shots and data-seq are relative to the video project root (the folder holding comp/ and tools/).
  const ROOT = new URL('../../', document.currentScript.src);   // comp/lib/engine.js → project root
  const asset = (p) => new URL(p, ROOT).href;

  function buildAll() {
    const stage = document.getElementById('stage');
    stage.style.width = W + 'px'; stage.style.height = H + 'px';
    for (const s of shots) {
      const root = document.createElement('section');
      root.className = 'shot'; root.id = s.id;
      if (s.z != null) root.style.zIndex = s.z;
      stage.appendChild(root);
      const tl = gsap.timeline({ paused: false });
      const ctx = {
        id: s.id, in: s.in, out: s.out, start: s.start, end: s.end, fps: FPS,
        at: (f) => (f - s.start) / FPS,
        s: (n) => n / FPS,
        local: (f) => f - s.start,
        asset,
      };
      s.root = root; s.tl = tl; s.ctx = ctx;
      try { if (typeof s.build === 'function') s.build(root, tl, ctx); }
      catch (e) { fail(`build(${s.id}) threw: ${e && e.stack || e}`); }
      // pad the sub-timeline to the full window so end states hold, then place it on the master
      tl.set({}, {}, (s.end - s.start) / FPS);
      master.add(tl, s.start / FPS);
    }
    // pad master to the full programme
    master.set({}, {}, FRAMES / FPS);
    // prime: render every tween once in canonical (forward) order so lazily recorded start values never
    // depend on which frame a worker seeks first; then return to 0.
    master.seek(master.duration(), true);
    master.seek(0, true);
    built = true;
    // stray tweens on the global timeline (gsap.to outside a shot's tl) would play in real time → forbidden
    const stray = gsap.globalTimeline.getChildren(false, true, true).filter(c => c !== master && c.duration() > 0);
    if (stray.length) fail(`${stray.length} tween(s)/timeline(s) created outside a shot timeline — use tl.*, not gsap.to/from`);
  }

  // ---- image sequences ----------------------------------------------------------------------
  // <img data-seq="capture/x/frame_%04d.png" data-seq-in="300" data-seq-fps="30"
  //      data-seq-start="0" data-seq-count="120" data-seq-mode="hold|loop|pingpong">
  function seqIndex(img, f) {
    const d = img.dataset;
    const sin = parseInt(d.seqIn || '0', 10);
    const sfps = parseFloat(d.seqFps || String(FPS));
    const first = parseInt(d.seqStart || '0', 10);
    const count = d.seqCount ? parseInt(d.seqCount, 10) : Infinity;
    const mode = d.seqMode || 'hold';
    let k = Math.floor(Math.max(0, f - sin) * sfps / FPS + 1e-6);
    if (Number.isFinite(count)) {
      if (mode === 'loop') k = k % count;
      else if (mode === 'pingpong') { const p = Math.max(1, 2 * count - 2); k = k % p; if (k >= count) k = p - k; }
      else k = Math.min(k, count - 1);
    } else if (mode !== 'hold') fail(`data-seq-mode=${mode} needs data-seq-count`, img);
    return first + k;
  }
  function seqPath(pattern, n) {
    return pattern.replace(/%0(\d+)d/, (_, w) => String(n).padStart(parseInt(w, 10), '0')).replace('%d', String(n));
  }
  function swapSequences(f, scope) {
    for (const img of scope.querySelectorAll('img[data-seq]')) {
      const url = asset(seqPath(img.dataset.seq, seqIndex(img, f)));
      if (img.src !== url) img.src = url;
    }
  }

  // ---- frame rendering ----------------------------------------------------------------------
  let current = -1;
  const raf2 = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));

  async function decodeAll(scope) {
    const imgs = [...scope.querySelectorAll('img')].filter(i => i.getAttribute('src'));
    await Promise.all(imgs.map(i => i.decode().catch(() => {
      fail(`image failed to decode: ${i.getAttribute('src')}`);
    })));
  }

  async function renderFrame(n) {
    n = Math.max(0, Math.min(FRAMES - 1, Math.round(n)));
    master.seek(n / FPS, false);               // suppressEvents = false: callbacks fire (keep them idempotent)
    const visible = [];
    for (const s of shots) {
      const on = n >= s.start && n < s.end;
      s.root.classList.toggle('on', on);
      if (on) visible.push(s.id);
    }
    for (const id of visible) swapSequences(n, document.getElementById(id));
    await Promise.all(visible.map(id => decodeAll(document.getElementById(id))));
    await document.fonts.ready;
    await raf2();                               // let the compositor paint the new state
    current = n;
    COMP.frame = n;
    if (ui) ui.sync(n);
    return { frame: n, visible };
  }

  // ---- boot ---------------------------------------------------------------------------------
  const FONT_FACES = CFG.fonts;   // e.g. ['400 40px Inter', '900 40px Inter'] — every face the film uses
  const preloads = [];
  /** COMP.preload(url) — for images used outside <img> (e.g. CSS backgrounds); compReady waits for them. */
  function preload(path) {
    const img = new Image(); img.src = asset(path);
    preloads.push(img.decode().catch(() => fail(`preload failed: ${path}`)));
    return img.src;
  }

  let ui = null;
  async function boot() {
    buildAll();
    await Promise.all(FONT_FACES.map(f => document.fonts.load(f, CFG.fontSample)));
    await document.fonts.ready;
    const missing = FONT_FACES.filter(f => !document.fonts.check(f, CFG.fontSample));
    if (missing.length) fail('fonts not loaded: ' + missing.join(', '));
    await Promise.all(preloads);
    await decodeAll(document.getElementById('stage'));
    if (!RENDER) ui = previewUI();
    const f0 = parseInt(params.get('f') || '0', 10) || 0;
    await renderFrame(f0);
    if (!RENDER && params.get('play') === '1') ui.play();
  }

  // ---- preview (?f=n, ?play=1). Real-time playback only drives renderFrame; never used by the renderer. ----
  function previewUI() {
    const stage = document.getElementById('stage');
    const fit = () => { const k = Math.min(innerWidth / W, (innerHeight - 40) / H); stage.style.transform = `scale(${k})`; };
    addEventListener('resize', fit); fit();
    const bar = document.createElement('div'); bar.id = 'comp-ui';
    bar.innerHTML = '<button id="cu-play">play</button><input id="cu-range" type="range" min="0" max="' + (FRAMES - 1) +
      '" value="0"><span id="cu-label"></span>';
    document.body.appendChild(bar);
    const range = bar.querySelector('#cu-range'), label = bar.querySelector('#cu-label'), btn = bar.querySelector('#cu-play');
    let playing = false, t0 = 0, f0 = 0, busy = false;
    const loop = async (now) => {
      if (!playing) return;
      if (!busy) { busy = true; const f = f0 + Math.floor((now - t0) * FPS / 1000); await renderFrame(f % FRAMES); busy = false; }
      requestAnimationFrame(loop);
    };
    const api = {
      sync(n) {
        range.value = n;
        const id = shots.filter(s => n >= s.start && n < s.end).map(s => s.id).join('+');
        label.textContent = `f ${String(n).padStart(4, '0')}  ${(n / FPS).toFixed(2)}s  ${id}`;
      },
      play() { playing = true; btn.textContent = 'pause'; t0 = performance.now(); f0 = current; requestAnimationFrame(loop); },
      pause() { playing = false; btn.textContent = 'play'; history.replaceState(null, '', `?f=${current}`); },
    };
    btn.onclick = () => (playing ? api.pause() : api.play());
    range.oninput = () => { api.pause(); renderFrame(+range.value); };
    addEventListener('keydown', (e) => {
      if (e.key === ' ') { e.preventDefault(); btn.click(); }
      if (e.key === 'ArrowRight') renderFrame(current + (e.shiftKey ? 10 : 1));
      if (e.key === 'ArrowLeft') renderFrame(current - (e.shiftKey ? 10 : 1));
    });
    return api;
  }

  window.COMP = { config: CFG, fps: FPS, frames: FRAMES, W, H, register, asset, preload, shots, master, frame: -1 };
  window.renderFrame = renderFrame;
  window.compReady = new Promise((resolve, reject) => {
    const go = () => boot().then(resolve, (e) => { fail('boot failed', e); reject(e); });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
  });
})();
