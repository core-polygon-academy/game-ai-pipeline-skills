// Zone 03 walk test: crossings B/C/L (T-023 method), gate aisles, and two steered routes.
// usage: node walk.mjs [query]   (e.g. "&greybox=1")
import { chromium } from 'playwright-core';
import fs from 'node:fs';
const query = process.argv[2] || '';
const X = JSON.parse(fs.readFileSync('/tmp/pw/crossings.json', 'utf8')).filter((c) => c.kind === 'link');
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errs = [];
page.on('pageerror', (e) => errs.push(e.message));
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text()); });
await page.goto(`http://localhost:5178/?spawn=03:X-B${query}`);
await page.waitForFunction(() => window.__demo && window.__demo.ready, null, { timeout: 120000 });
await page.evaluate(() => {
  const D = window.__demo;
  // steered walk along plan waypoints [[x, z], ...]; returns per-leg result
  window.__walk = async (start, pts, opts = {}) => {
    const tol = opts.tol ?? 0.6;
    const yaw0 = Math.atan2(pts[0][0] - start[0], pts[0][1] - start[2]);
    await D.teleport(start, yaw0); await D.settle(); D.advance(0.3, 60);
    D.press('KeyW'); if (opts.run) D.press('ShiftLeft');
    let i = 0, t = 0, best = Infinity, sinceBest = 0, minY = D.player.position.y, maxY = minY;
    const legs = [];
    const steer = () => { const p = D.player.position; const [tx, tz] = pts[Math.min(i, pts.length - 1)]; D.cam.yaw = Math.atan2(tx - p.x, tz - p.z) + Math.PI; };
    while (i < pts.length && t < (opts.maxT ?? 240)) {
      const p = D.player.position; const [tx, tz] = pts[i];
      const d = Math.hypot(tx - p.x, tz - p.z);
      if (d < tol) { legs.push({ wp: i, t: +t.toFixed(1), at: p.toArray().map((v) => +v.toFixed(2)) }); i++; best = Infinity; sinceBest = 0; continue; }
      if (d < best - 0.05) { best = d; sinceBest = 0; } else sinceBest += 0.1;
      if (sinceBest > 4) break;      // no progress for 4 s: stuck
      steer(); D.advance(0.1, 60, steer); t += 0.1;
      minY = Math.min(minY, D.player.position.y); maxY = Math.max(maxY, D.player.position.y);
    }
    D.release('KeyW'); D.release('ShiftLeft');
    const p = D.player.position;
    return { reached: i, of: pts.length, ok: i === pts.length, t: +t.toFixed(1), end: p.toArray().map((v) => +v.toFixed(2)),
             stuckAt: i < pts.length ? pts[i] : null, legs, y: [+minY.toFixed(2), +maxY.toFixed(2)], ground: D.player.onGround };
  };
});
const out = { query, crossings: [], gates: [], routes: {} };
// 1. crossings, T-023 method: own -> 1.5 m past far, progress >= 4 m along the axis
for (const c of X) {
  const ax = [c.far[0] - c.own[0], c.far[2] - c.own[2]]; const L = Math.hypot(...ax); const u = ax.map((v) => v / L);
  const tgt = [c.far[0] + u[0] * 1.5, c.far[2] + u[1] * 1.5];
  const r = await page.evaluate(async ([s, t]) => __walk(s, [t], { maxT: 6, tol: 0.3 }), [c.own, tgt]);
  const prog = (r.end[0] - c.own[0]) * u[0] + (r.end[2] - c.own[2]) * u[1];
  const lat = -(r.end[0] - c.own[0]) * u[1] + (r.end[2] - c.own[2]) * u[0];
  out.crossings.push({ id: c.id, progress: +prog.toFixed(2), lateral: +lat.toFixed(2), endY: r.end[1], farY: c.far[1],
    pass: prog >= 4 && Math.abs(lat) < 1 && Math.abs(r.end[1] - c.far[1]) < 0.5 });
}
// 2. gate aisles: origin = aisle centre on the hinge line; noses face bearing 209.8 (unpaid side)
const front = [Math.sin(209.8 * Math.PI / 180), -Math.cos(209.8 * Math.PI / 180)];
const gates = { 'G-7W': [445.48, 311.5], 'G-7-1': [444.57, 310.98], 'G-7-2': [443.78, 310.53], 'G-7-3': [443.0, 310.09],
  'G-7-4': [442.22, 309.64], 'G-7-5': [441.44, 309.19], 'G-7-6': [440.66, 308.75] };
for (const [id, [x, y]] of Object.entries(gates)) {
  const ox = id === 'G-7W' ? 0.0 : 0.0;
  const start = [x + front[0] * 2.2 + ox, 0, y + front[1] * 2.2];
  const r = await page.evaluate(async ([s, t]) => __walk(s, [t], { maxT: 8, tol: 0.3 }), [start, [x - front[0] * 1.8, y - front[1] * 1.8]]);
  out.gates.push({ id, pass: r.ok, end: r.end });
}
// 3. routes
const R = {
  'B-gates-Board-C (luggage aisle, escalator V-ESC2)': { start: [436.05, 0, 325.71], pts: [[437.27, 323.08], [441.0, 316.3], [444.6, 312.9], [446.4, 309.9], [452.4, 300.5], [464.0, 289.9], [475.2, 277.3], [477.9, 254.5], [478.1, 235.2], [475.0, 223.6], [477.3, 222.2], [489.87, 215.18], [492.5, 213.8]] },
  'Board-avenue-Long Steps-L': { start: [470.0, 0, 285.0], pts: [[475.2, 277.3], [482.0, 291.9], [486.2, 300.6], [489.6, 303.4], [491.2, 305.2], [507.6, 319.4], [510.8, 319.7], [512.29, 321.04]] },
  'C-down-escalator-to-Ram Court': { start: [492.5, 8, 213.8], pts: [[489.87, 215.18], [477.75, 222.18], [474.0, 224.5], [460.0, 250.0], [440.0, 275.0], [433.0, 283.0]] },
};
for (const [name, r] of Object.entries(R)) out.routes[name] = await page.evaluate(async (r) => __walk(r.start, r.pts, { maxT: 300 }), r);
out.errors = errs.filter((e) => !/vite|favicon/i.test(e));
console.log(JSON.stringify(out, null, 1));
await browser.close();
