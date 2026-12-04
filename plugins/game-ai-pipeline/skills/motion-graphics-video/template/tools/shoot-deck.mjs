// Export each slide of a 16:9 HTML deck to PNG. Usage: node tools/shoot-deck.mjs <deck.html> <outdir> [scale]
// Deck contract: slides are .slide elements inside #stage (1920x1080); window.__show(i) shows slide i; .nav is hidden.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
const [deck, out, scale = '1'] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: Number(scale) });
await page.goto('file://' + resolve(deck));
await page.evaluate(() => document.fonts.ready);
await page.addStyleTag({ content: '.nav{display:none!important}' });
await page.waitForTimeout(1500);
const n = await page.evaluate(() => document.querySelectorAll('.slide').length);
for (let i = 0; i < n; i++) {
  await page.evaluate((k) => window.__show(k), i);
  await page.waitForTimeout(300);
  await page.locator('#stage').screenshot({ path: `${out}/slide-${String(i + 1).padStart(2, '0')}.png` });
}
await browser.close();
console.log(`exported ${n} slides to ${out}`);
