// Zone 03 crowd (T-008) checks against the live demo:
//   node blender/art/z03/alive/check_crowd.mjs [out.json] [--url http://localhost:5178/] [--only v1,v2]
// Prints: crowd count; feet check (every person's feet vs a fresh downward ray and the group's floor
// level, tolerance 5 cm); path check (every walk path and queue line as horizontal rays at 0.3 / 1.0 /
// 1.6 m, centre + lane edges + sidestep: hits = walls / props in the way); people in view per
// alive/views.json view (drawn, inside the frustum, not hidden behind the level), per group.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const C = path.resolve(HERE, '../../../..');
function loadPlaywright() {
  for (const base of [path.join(C, 'walkable-demo'), '/tmp/pw', HERE]) {
    try { return createRequire(path.join(base, 'package.json'))('playwright-core'); } catch { /* next */ }
  }
  throw new Error('playwright-core not found');
}
const argv = process.argv.slice(2);
let out = null, url = 'http://localhost:5178/', only = null;
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === '--url') url = argv[++i];
  else if (argv[i] === '--only') only = argv[++i].split(',');
  else out = path.resolve(argv[i]);
}
let views = JSON.parse(fs.readFileSync(path.join(HERE, 'views.json'), 'utf8')).views;
if (only) views = views.filter((v) => only.includes(v.id));
const { chromium } = loadPlaywright();
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`${url}?spawn=03:X-B`);
await page.waitForFunction(() => window.__demo && window.__demo.ready, null, { timeout: 120000 });
const res = await page.evaluate(async (views) => {
  const d = __demo;
  await d.crowdReady;
  await d.teleport([462, 0, 280], 0); await d.settle(); d.advance(0.5, 30);
  const check = d.crowd.check();
  const inView = {};
  for (const v of views) {
    const yaw = Math.atan2(v.look[0] - v.pos[0], v.look[2] - v.pos[2]);
    await d.teleport(v.pos, yaw); await d.settle(); d.advance(0.5, 30);
    d.cam.yaw += v.yaw || 0; d.cam.setPitch(v.pitch ?? 0);
    if (v.dist) { d.cam.boom = v.dist; d.cam.distance = v.dist; }
    d.advance(0.6, 30); await d.settle(); d.advance(0.1, 30);
    inView[v.id] = d.crowd.inView(d.camera);
  }
  return { check, inView };
}, views);
await browser.close();
const c = res.check;
console.log(`crowd count ${c.count} (people placed ${c.people})`);
console.log(`feet: max |feet - floor ray| ${(c.feetMaxAbsDy * 100).toFixed(2)} cm over ${c.people} people; off by > 5 cm (or off their level): ${c.feetBad.length}`);
for (const f of c.feetBad.slice(0, 20)) console.log(`  ${f.group} ${f.ident} @ ${f.x},${f.z} feet ${f.feet} floor ${f.floor} dLevel ${f.dLevel}`);
console.log(`paths: ${c.segments} segment rays, ${c.segmentHits} hits`);
for (const h of c.hits.slice(0, 30)) console.log(`  ${h.group} seg ${h.seg} off ${h.off} h ${h.h}: hit at ${h.hit.d} m ${JSON.stringify(h.hit.at)}`);
for (const [id, v] of Object.entries(res.inView)) console.log(`view ${id}: ${v.inView} people in view · ${JSON.stringify(v.byGroup)}`);
console.log(`page errors ${errors.length}${errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''}`);
if (out) fs.writeFileSync(out, JSON.stringify({ ...res, errors }, null, 1));
