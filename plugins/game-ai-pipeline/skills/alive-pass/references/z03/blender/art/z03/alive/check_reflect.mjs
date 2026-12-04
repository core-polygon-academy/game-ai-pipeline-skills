// Zone 03 alive pass, T-006: check that the floor reflections toggle changes the floor pixels.
//
//   node blender/art/z03/alive/check_reflect.mjs <outdir> [--look hall] [--query "&crowd=0"] [--only v1,v2]
//        [--url http://localhost:5178/]
//
// Per view (alive/views.json, default v1 and v2): the render loop is stopped, the view is set up as in
// shoot_alive.mjs, and the same frame is snapshotted with __demo.looks.setFx('reflect', true), false,
// then true again. Writes <outdir>/<id>_on.png, <id>_off.png and <outdir>/reflect_check.json: pixels whose
// largest channel differs by more than 8/255 between on and off (whole frame, lower / upper half), the
// same count between on and on-again (control, should be 0), mean luma, whether the pass ran, and the
// console errors. Exit code 1 when a view changes fewer than 1000 pixels, the control is not 0, or the
// page logged an error.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const C = path.resolve(HERE, '../../../..'); // central-city

function loadPlaywright() {
  for (const base of [path.join(C, 'walkable-demo'), '/tmp/pw', HERE]) {
    try { return createRequire(path.join(base, 'package.json'))('playwright-core'); } catch { /* next */ }
  }
  throw new Error('playwright-core not found (looked in walkable-demo/node_modules and /tmp/pw/node_modules)');
}

const a = { out: null, look: null, query: '', only: ['v1', 'v2'], url: 'http://localhost:5178/' };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  const k = argv[i];
  if (k === '--look') a.look = argv[++i];
  else if (k === '--query') a.query = argv[++i];
  else if (k === '--only') a.only = argv[++i].split(',').map((s) => s.trim());
  else if (k === '--url') a.url = argv[++i];
  else if (k.startsWith('--')) throw new Error(`unknown option ${k}`);
  else a.out = path.resolve(k);
}
if (!a.out) throw new Error('usage: node check_reflect.mjs <outdir> [--look id] [--query "&x=1"] [--only v1,v2]');
fs.mkdirSync(a.out, { recursive: true });
let views = JSON.parse(fs.readFileSync(path.join(HERE, 'views.json'), 'utf8'));
views = (Array.isArray(views) ? views : views.views).filter((v) => a.only.includes(v.id));

const { chromium } = loadPlaywright();
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const logs = [];
page.on('console', (m) => { if (m.type() === 'error' && !/\[vite\]/.test(m.text())) logs.push(`error: ${m.text()}`); });
page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
const url = `${a.url}?spawn=03:X-B${a.look ? `&look=${a.look}` : ''}${a.query}`;
await page.goto(url);
await page.waitForFunction(() => window.__demo && window.__demo.ready, null, { timeout: 120000 });

const report = { date: new Date().toISOString(), url, views: {}, errors: logs };
let ok = true;
for (const v of views) {
  const r = await page.evaluate(async (v) => {
    const d = __demo;
    d.renderer.setAnimationLoop(null); // one fixed frame for all three snapshots
    const h = document.getElementById('hud'); if (h) h.style.display = 'none';
    const yaw = Math.atan2(v.look[0] - v.pos[0], v.look[2] - v.pos[2]);
    await d.teleport(v.pos, yaw); await d.settle(); d.advance(0.5, 30);
    d.cam.yaw += v.yaw || 0; d.cam.setPitch(v.pitch ?? 0);
    if (v.dist) { d.cam.boom = v.dist; d.cam.distance = v.dist; }
    if (v.fov) { d.camera.fov = v.fov; d.camera.updateProjectionMatrix(); }
    d.advance(0.6, 30); await d.settle(); d.advance(0.1, 30);
    const shots = [];
    for (const on of [true, false, true]) {
      d.looks.setFx('reflect', on);
      const blob = await d.snapshot();
      shots.push({ blob, fx: d.looks.fx.reflect, active: d.looks.reflect.active });
    }
    const pix = async (blob) => {
      const bm = await createImageBitmap(blob);
      const c = new OffscreenCanvas(bm.width, bm.height);
      const g = c.getContext('2d'); g.drawImage(bm, 0, 0);
      return g.getImageData(0, 0, bm.width, bm.height);
    };
    const [on, off, on2] = await Promise.all(shots.map((s) => pix(s.blob)));
    const W = on.width, H = on.height;
    let diff = 0, lower = 0, ctrl = 0, lOn = 0, lOff = 0;
    for (let i = 0; i < W * H; i++) {
      const o = i * 4;
      const dm = Math.max(Math.abs(on.data[o] - off.data[o]), Math.abs(on.data[o + 1] - off.data[o + 1]), Math.abs(on.data[o + 2] - off.data[o + 2]));
      const dc = Math.max(Math.abs(on.data[o] - on2.data[o]), Math.abs(on.data[o + 1] - on2.data[o + 1]), Math.abs(on.data[o + 2] - on2.data[o + 2]));
      if (dm > 8) { diff++; if (i >= (W * H) / 2) lower++; }
      if (dc > 8) ctrl++;
      lOn += 0.299 * on.data[o] + 0.587 * on.data[o + 1] + 0.114 * on.data[o + 2];
      lOff += 0.299 * off.data[o] + 0.587 * off.data[o + 1] + 0.114 * off.data[o + 2];
    }
    const b64 = async (blob) => {
      const buf = new Uint8Array(await blob.arrayBuffer());
      let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
      return btoa(s);
    };
    return {
      size: [W, H], changed_gt8: diff, changed_pct: +(100 * diff / (W * H)).toFixed(2), changed_lower_half: lower,
      changed_upper_half: diff - lower, control_on_vs_on_again: ctrl,
      luma_on: +(lOn / (W * H)).toFixed(1), luma_off: +(lOff / (W * H)).toFixed(1),
      state: shots.map((s) => ({ fx: s.fx, active: s.active })),
      png: { on: await b64(shots[0].blob), off: await b64(shots[1].blob) },
    };
  }, v);
  for (const k of ['on', 'off']) fs.writeFileSync(path.join(a.out, `${v.id}_${k}.png`), Buffer.from(r.png[k], 'base64'));
  delete r.png;
  report.views[v.id] = r;
  if (r.changed_gt8 < 1000 || r.control_on_vs_on_again !== 0) ok = false;
  console.log(`${v.id}: reflect on vs off ${r.changed_gt8} px changed (${r.changed_pct} %; lower half ${r.changed_lower_half}, upper ${r.changed_upper_half}) · control ${r.control_on_vs_on_again} · luma on ${r.luma_on} / off ${r.luma_off} · pass ran ${r.state.map((s) => s.active).join('/')}`);
}
if (logs.length) ok = false;
fs.writeFileSync(path.join(a.out, 'reflect_check.json'), JSON.stringify(report, null, 1));
console.log(`console errors ${logs.length}${logs.length ? `: ${logs.slice(0, 3).join(' | ')}` : ''} · ${ok ? 'PASS' : 'FAIL'}`);
await browser.close();
process.exit(ok ? 0 : 1);
