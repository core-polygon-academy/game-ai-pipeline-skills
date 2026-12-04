#!/usr/bin/env node
// Deterministic frame renderer for comp/index.html. Contract: references/composition.md of the motion-graphics-video skill.
// node tools/render.mjs --out frames/<name> [--from 0] [--to <config frames>] [--workers 4] [--comp comp/index.html] [--force] [--query k=v&..]
//   Size and frame count come from comp/config.js (window.COMP_CONFIG).
//   --from inclusive, --to exclusive (absolute frames). Output: <out>/frame_%05d.png named by ABSOLUTE frame number.
//   Resumable: existing frames are skipped unless --force. Exits 1 on any console error, page error or failed request.
import { chromium } from 'playwright';
import { mkdirSync, existsSync, renameSync, rmSync, readFileSync } from 'node:fs';
import vm from 'node:vm';
import { resolve, relative, sep, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { startServer, ROOT } from './serve.mjs';

const TOOLS = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const opt = (k, d) => { const i = argv.indexOf('--' + k); return i >= 0 ? argv[i + 1] : d; };
const flag = (k) => argv.includes('--' + k);
const comp = resolve(opt('comp', resolve(TOOLS, '../comp/index.html')));
const cfgFile = resolve(dirname(comp), 'config.js');
const cfgBox = { window: {} };
if (existsSync(cfgFile)) vm.runInNewContext(readFileSync(cfgFile, 'utf8'), cfgBox);
const CFG = Object.assign({ fps: 30, frames: 1800, width: 1920, height: 1080 }, cfgBox.window.COMP_CONFIG);
const from = Number(opt('from', 0)), to = Number(opt('to', CFG.frames));
const workers = Math.max(1, Number(opt('workers', 4)));
const outArg = opt('out');
const force = flag('force'), query = opt('query', '');
const timeout = Number(opt('timeout', 60000));
if (!outArg || !(to > from) || !Number.isInteger(from) || !Number.isInteger(to)) {
  console.error('usage: node render.mjs --out <dir> [--from <n>] [--to <m>] [--workers 4] [--comp path] [--force] [--query k=v]');
  process.exit(2);
}
const out = resolve(outArg);
if (!comp.startsWith(ROOT + sep)) { console.error(`--comp must live under ${ROOT}`); process.exit(2); }
mkdirSync(out, { recursive: true });

const name = (n) => resolve(out, `frame_${String(n).padStart(5, '0')}.png`);
const todo = [];
for (let n = from; n < to; n++) if (force || !existsSync(name(n))) todo.push(n);
console.log(`[render] ${comp.slice(ROOT.length + 1)} frames ${from}–${to - 1}: ${todo.length} to render, ${to - from - todo.length} skipped → ${out}`);
if (!todo.length) process.exit(0);

const { server, port } = await startServer(0);
const url = `http://127.0.0.1:${port}/${relative(ROOT, comp).split(sep).join('/')}?render=1${query ? '&' + query : ''}`;
const browser = await chromium.launch({
  args: ['--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none', '--hide-scrollbars',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'],
});
let failed = null;
const cleanup = async () => { await browser.close().catch(() => {}); server.close(); };
process.on('SIGINT', async () => { await cleanup(); process.exit(130); });

// contiguous chunks, one per worker
const n = Math.min(workers, todo.length), size = Math.ceil(todo.length / n);
const chunks = Array.from({ length: n }, (_, i) => todo.slice(i * size, (i + 1) * size)).filter(c => c.length);
let done = 0; const t0 = Date.now();

async function work(id, frames) {
  const page = await browser.newPage({ viewport: { width: CFG.width, height: CFG.height }, deviceScaleFactor: 1 });
  page.setDefaultTimeout(timeout);
  const err = (m) => { if (!failed) failed = `[w${id}] ${m}`; };
  page.on('console', (m) => { if (m.type() === 'error') err(`console error: ${m.text()}`); });
  page.on('pageerror', (e) => err(`page error: ${e.message}`));
  page.on('requestfailed', (r) => err(`request failed: ${r.url()} ${r.failure()?.errorText}`));
  page.on('response', (r) => { if (r.status() >= 400) err(`HTTP ${r.status()}: ${r.url()}`); });
  await page.goto(url, { waitUntil: 'load' });
  await page.evaluate(() => window.compReady);
  for (const f of frames) {
    if (failed) return;
    await page.evaluate((k) => window.renderFrame(k), f);
    if (failed) return;
    const tmp = name(f) + '.part.png';
    await page.screenshot({ path: tmp, clip: { x: 0, y: 0, width: CFG.width, height: CFG.height }, type: 'png', caret: 'hide' });
    renameSync(tmp, name(f));                       // atomic: a half-written frame never counts as done
    if (++done % 30 === 0 || done === todo.length) {
      const fps = done / ((Date.now() - t0) / 1000);
      console.log(`[render] ${done}/${todo.length}  ${fps.toFixed(2)} fr/s`);
    }
  }
  await page.close();
}

try {
  await Promise.all(chunks.map((c, i) => work(i, c).catch((e) => { if (!failed) failed = `[w${i}] ${e.message}`; })));
} finally {
  await cleanup();
  for (let f = from; f < to; f++) rmSync(name(f) + '.part.png', { force: true });
}
if (failed) { console.error(`[render] FAILED ${failed}`); process.exit(1); }
console.log(`[render] ok ${todo.length} frames in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
