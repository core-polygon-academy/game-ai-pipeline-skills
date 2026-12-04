// usage: node shoot.mjs <outdir> [query]   views are hard-coded below (glTF frame: x, y up, z = plan y)
import { chromium } from 'playwright-core';
import fs from 'node:fs';
const out = process.argv[2] || '/tmp/z03art/shots';
const query = process.argv[3] || '';
fs.mkdirSync(out, { recursive: true });
const VIEWS = JSON.parse(fs.readFileSync(process.env.VIEWS || '/tmp/pw/views.json', 'utf8'));
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const logs = [];
page.on('console', (m) => logs.push(`${m.type()}: ${m.text()}`));
page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
await page.goto(`http://localhost:5178/?spawn=03:X-B${query}`);
await page.waitForFunction(() => window.__demo && window.__demo.ready, null, { timeout: 120000 });
const info = await page.evaluate(() => {
  const gl = __demo.renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return { gpu: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : '?', log: __demo.level.log.filter((r) => r.id === 'zone_03') };
});
console.log(JSON.stringify(info));
if (process.env.HIDEHUD !== '0') await page.evaluate(() => { const h = document.getElementById('hud'); if (h) h.style.display = 'none'; });
for (const v of VIEWS) {
  await page.evaluate(async (v) => {
    await __demo.teleport(v.pos, Math.atan2(v.look[0] - v.pos[0], v.look[2] - v.pos[2]));
    await __demo.settle();
    __demo.advance(0.5, 30);
    if (v.cam) { __demo.cam.yaw += v.cam.yaw || 0; __demo.cam.setPitch(v.cam.pitch ?? 0.15); if (v.cam.dist) __demo.cam.distance = v.cam.dist; }
    __demo.advance(0.6, 30);
  }, v);
  const b64 = await page.evaluate(async () => {
    const blob = await __demo.snapshot();
    const buf = new Uint8Array(await blob.arrayBuffer());
    let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    return btoa(s);
  });
  fs.writeFileSync(`${out}/${v.name}.png`, Buffer.from(b64, 'base64'));
  const st = await page.evaluate(() => ({ fps: __demo.fps(), calls: __demo.renderer.info.render.calls, tris: __demo.renderer.info.render.triangles, pos: __demo.player.position.toArray().map((x) => +x.toFixed(2)), ground: __demo.player.onGround }));
  console.log(v.name, JSON.stringify(st));
}
console.log(logs.filter((l) => !/vite/.test(l)).slice(0, 20).join('\n'));
await browser.close();
