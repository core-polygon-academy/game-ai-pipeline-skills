// Visibility rules for the level list (public/levels.json): every zone gets a decision, so a newly added zone
// cannot silently draw while the player is somewhere it cannot be seen from.
//
//   npm run check:visibility        (node tools/check_visibility.mjs [levels.json] [master.json])
//
// Rules (README "Visibility"):
//   1. A zone part whose footprint (master.json polygon) lies inside an envelope (levels.json `envelopes`, the drum)
//      declares either `hide_outside: "<envelope>"` (not drawn while the camera is outside it) or
//      `outside_visible: "<why it can be seen from outside>"`.
//   2. An art-pass part (`lod`, or a url under /art/) declares either `chunk: { cell_m }` (render chunks, per-cell
//      frustum culling) or `chunk_skip: "<reason>"`.
//   3. hide_outside names an existing envelope; hide_keep_layers / hide_opaque only go with hide_outside.
// Exits 1 on any error; prints one line per zone part.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const levelsPath = path.resolve(process.argv[2] ?? path.join(HERE, '../public/levels.json'));
const masterPath = path.resolve(process.argv[3] ?? path.join(HERE, '../../master/master.json'));
const levels = JSON.parse(fs.readFileSync(levelsPath, 'utf8'));
const master = JSON.parse(fs.readFileSync(masterPath, 'utf8'));
const envelopes = levels.envelopes ?? {};
const zones = new Map(master.zones.map((z) => [z.id, z]));

// polygon inside envelope e: every vertex within its radius (+ margin) of its centre
const insideOf = (poly) => Object.entries(envelopes)
  .filter(([, e]) => poly.every(([x, z]) => Math.hypot(x - e.center[0], z - e.center[1]) <= e.radius_m + (e.margin_m ?? 0)))
  .map(([name]) => name);

const errors = [];
for (const p of levels.parts) {
  if (!p.zone) continue;
  const z = zones.get(p.zone);
  const err = (msg) => errors.push(`${p.id}: ${msg}`);
  if (!z) { err(`zone ${p.zone} not in ${path.basename(masterPath)}`); continue; }
  const inside = insideOf(z.polygon);
  const art = !!p.lod || /\/art\//.test(p.url);
  // rule 1
  let vis = 'outside zone';
  if (p.hide_outside) {
    if (!envelopes[p.hide_outside]) err(`hide_outside "${p.hide_outside}" is not in envelopes (${Object.keys(envelopes).join(', ') || 'none'})`);
    vis = `hidden outside ${p.hide_outside}${p.hide_keep_layers ? ` (keeps ${p.hide_keep_layers.join(', ')}${p.hide_opaque ? ', opaque' : ''})` : ''}`;
  } else if (typeof p.outside_visible === 'string' && p.outside_visible.trim()) {
    vis = `visible from outside: ${p.outside_visible}`;
  } else if (inside.length) {
    err(`zone ${p.zone} lies inside ${inside.join(', ')}: add hide_outside: "${inside[0]}" or outside_visible: "<why it can be seen from outside>"`);
    vis = 'NO DECISION';
  }
  // rule 3
  if (!p.hide_outside && (p.hide_keep_layers || p.hide_opaque)) err('hide_keep_layers / hide_opaque need hide_outside');
  // rule 2
  let chunk = 'greybox';
  if (p.chunk) {
    if (!(p.chunk.cell_m > 0)) err('chunk.cell_m must be a positive number');
    chunk = `chunk ${p.chunk.cell_m} m`;
  } else if (typeof p.chunk_skip === 'string' && p.chunk_skip.trim()) {
    chunk = `chunk skipped: ${p.chunk_skip}`;
  } else if (art) {
    err('art-pass part: add chunk: { "cell_m": 24 } or chunk_skip: "<reason>"');
    chunk = 'NO CHUNKS';
  }
  console.log(`${p.id.padEnd(8)} ${art ? 'art ' : 'grey'} · ${chunk} · ${vis}`);
}
if (errors.length) {
  console.error(`\n${errors.length} error(s):\n  ${errors.join('\n  ')}`);
  process.exit(1);
}
console.log('\nvisibility rules: ok');
