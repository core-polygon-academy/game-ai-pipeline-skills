// Lighting looks (LOOKS in config.js): 'hall' (the default: the zone 03 concept night, warm pools,
// dark ceiling, cyan accents), 'original' (the daylight blockout lighting), 'pbr' / 'toon'
// (night neon, standard or cel-shaded materials), 'bright' / 'brightToon' (stylized daylight,
// standard or cel-shaded) and 'airport' / 'indoor' (indoor night, terminal lighting, with or without
// hanging fixtures). A look's `shading` picks the material set.
//
// The night looks share one rig: a dim blue hemisphere, a weak overhead key, and a pool of point
// lights placed on clusters of emissive geometry (LED lines, lamps, screens) nearest the player, so
// the fittings light the floor around them. The airport look adds a near-vertical neutral key (the
// downlight field), a bright floor bounce that lights the ceilings, and its `decor`: rows of hanging
// linear light fixtures generated over each part's open floor, which join the pool candidates. The bright looks use a strong warm key, a sky-blue
// hemisphere with a warm bounce, and a daylight reflection map. All render through an HDR chain:
//   RenderPass (MSAA, half float, float depth) -> InkPass (toon outlines from depth) ->
//   MipBloomPass (soft-threshold mip-chain bloom) -> OutputPass (tone map, sRGB) ->
//   GradePass (split tone, lift, saturation, vignette, grain, chromatic fringe).
// With every effect off the scene renders straight to the canvas, so 'original' is the old path.
// Floor reflections (src/reflect.js, the `reflect` fx, looks with LOOKS.<id>.reflect): a planar mirror
// pass rendered before the scene and sampled by the FLOOR materials.
// Air (src/fx.js, the `air` fx, looks with LOOKS.<id>.fx.air): steam, light cones, dust and depth haze,
// a pass right after the ink pass that reads the scene's colour and depth (attachAir; off with ?fx=0).
//
// Materials are switched in place: standard materials keep their loaded values in
// userData.lookBase and get env map / roughness / emissive per look; the toon look swaps each
// mesh to a MeshToonMaterial twin and back. The LED dot-matrix and character rim are shader hooks
// driven by shared uniforms, so toggling them never recompiles.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { aoDirect } from './gltfmerge.js';
import { Reflection, patchFloor, setFloorDiffuse } from './reflect.js';
import { LOOKS, DEPTH_BIAS, ZONES } from './config.js';

const LOOK_IDS = ['hall', 'bright', 'brightToon', 'airport', 'indoor', 'pbr', 'toon', 'original'];
const LINES = LOOKS.airport.decor.lines;
const TONE = {
  none: THREE.NoToneMapping, aces: THREE.ACESFilmicToneMapping,
  neutral: THREE.NeutralToneMapping, agx: THREE.AgXToneMapping,
};
const FLOOR = /floor|vinyl|concrete|tactile/i;
const SCAN_EVERY = 0.25;  // s between scene scans for newly loaded meshes / parts
const POOL_EVERY = 0.5;   // s between pool light reassignments
const POOL_FADE = 2.5;    // 1/s, pool light fade in / out
const POOL_MAX = Math.max(...Object.values(LOOKS).map((l) => l?.pools?.count ?? 0));

// Shared uniform objects: every hooked material points at the same ones.
const U = {
  ledAmount: { value: 0 },
  ledTime: { value: 0 },
  rim: { value: 0 },
  charLift: { value: 0 },
  rimColor: { value: new THREE.Color(0x8fe8ff) },
  specAA: { value: 0 },
  // pool lights (see poolHook): view-space position + cutoff range, and linear colour x intensity
  poolPos: { value: Array.from({ length: POOL_MAX }, () => new THREE.Vector4()) },
  poolCol: { value: Array.from({ length: POOL_MAX }, () => new THREE.Vector3()) },
  poolNear: { value: 0 },  // LOOKS.<id>.pools.near_m: the falloff treats surfaces nearer than this as this far
};

// Chain a shader hook after any existing onBeforeCompile (aoDirect) and extend the cache key.
function addHook(m, key, fn) {
  const prev = m.onBeforeCompile;
  const prevKey = m.customProgramCacheKey();
  m.onBeforeCompile = function (sh, r) { prev.call(this, sh, r); fn(sh); };
  m.customProgramCacheKey = () => `${prevKey}|${key}`;
}

// LED panel: the emissive map is sampled once per LED cell (pitch texels) and drawn as round dots
// with dark gaps and a slight per-dot shimmer; the lit base colour is darkened so the gaps read.
// The pattern fades out once a cell is under ~1.5 screen pixels (no moire at a distance).
function ledHook(m, pitch, led) {
  const P = pitch.toFixed(1);
  addHook(m, `led${pitch}`, (sh) => {
    sh.uniforms.uLedAmount = U.ledAmount;
    sh.uniforms.uLedTime = U.ledTime;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uLedAmount;\nuniform float uLedTime;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
#ifdef USE_EMISSIVEMAP
	{
		vec2 ledTex = vec2( textureSize( emissiveMap, 0 ) );
		vec2 ledP = vEmissiveMapUv * ledTex / ${P};
		vec2 ledW = fwidth( ledP );
		float ledPx = max( ledW.x, ledW.y );
		float ledOn = uLedAmount * ( 1.0 - smoothstep( 0.35, 0.7, ledPx ) );
		vec2 ledId = floor( ledP );
		vec3 ledCell = textureLod( emissiveMap, ( ledId + 0.5 ) * ${P} / ledTex, 0.0 ).rgb;
		float ledR = length( fract( ledP ) - 0.5 );
		float ledAA = ledPx + 0.03;
		float ledDot = 1.0 - smoothstep( 0.34 - ledAA, 0.34 + ledAA, ledR );
		float ledSeed = fract( sin( dot( ledId, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 );
		float ledFlicker = 0.93 + 0.07 * sin( uLedTime * 3.1 + ledSeed * 6.2832 );
		vec3 ledRad = emissive * ledCell * ( ledDot * ${led.gain.toFixed(2)} + 0.03 ) * ledFlicker;
		totalEmissiveRadiance = mix( totalEmissiveRadiance, ledRad, ledOn );
		diffuseColor.rgb *= mix( 1.0, ${led.dark.toFixed(2)}, ledOn );
	}
#endif`);
  });
}

// Skinned characters: a fresnel rim (anime back-light, cool cyan) and a flat lift of their own
// albedo, so they stay readable against the dark hall.
function rimHook(m) {
  addHook(m, 'rim', (sh) => {
    sh.uniforms.uRim = U.rim;
    sh.uniforms.uRimColor = U.rimColor;
    sh.uniforms.uCharLift = U.charLift;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uRim;\nuniform vec3 uRimColor;\nuniform float uCharLift;')
      .replace('#include <opaque_fragment>', `{
		float rimF = 1.0 - saturate( dot( normal, normalize( vViewPosition ) ) );
		outgoingLight += uRimColor * uRim * smoothstep( 0.65, 0.85, rimF ) + diffuseColor.rgb * uCharLift;
	}
	#include <opaque_fragment>`);
  });
}

// Specular anti-aliasing: widen the highlight where the shading normal (normal map included)
// changes quickly across a pixel, so fine floor detail doesn't sparkle under point lights.
function specHook(m) {
  addHook(m, 'specaa', (sh) => {
    sh.uniforms.uSpecAA = U.specAA;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uSpecAA;')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
	{
		vec3 saX = dFdx( normal ), saY = dFdy( normal );
		float saK = min( 0.5 * ( dot( saX, saX ) + dot( saY, saY ) ), 0.25 ) * uSpecAA;
		roughnessFactor = sqrt( saturate( roughnessFactor * roughnessFactor + saK ) );
	}`);
  });
}

// Pool lights as a shader loop instead of THREE.PointLights. Each pool is an inverse-square point
// light with the same windowed falloff (decay 2) and the material's own direct-light BRDF
// (RE_Direct), so it shades exactly like a PointLight, but a fragment outside a pool's range skips it.
// Three.js evaluates every point light for every fragment, which made 12 pools cost ~60 % of the
// frame in the airport look; most fragments sit in at most 2-3 pools' 12 m range.
function poolHook(m) {
  addHook(m, `pools${POOL_MAX}n`, (sh) => {
    sh.uniforms.uPoolPos = U.poolPos;
    sh.uniforms.uPoolCol = U.poolCol;
    sh.uniforms.uPoolNear = U.poolNear;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform vec4 uPoolPos[ ${POOL_MAX} ];\nuniform vec3 uPoolCol[ ${POOL_MAX} ];\nuniform float uPoolNear;`)
      .replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>
	for ( int i = 0; i < ${POOL_MAX}; i ++ ) {
		vec4 pp = uPoolPos[ i ];
		vec3 lv = pp.xyz - geometryPosition;
		float d2 = dot( lv, lv );
		if ( d2 >= pp.w * pp.w ) continue;
		float d = sqrt( d2 );
		directLight.direction = lv / max( d, 1e-4 );
		directLight.color = uPoolCol[ i ] * getDistanceAttenuation( max( d, uPoolNear ), pp.w, 2.0 );
		directLight.visible = true;
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}`);
  });
}

// > 0 pushes greybox / base floors back (steps), -1 pulls an emissive overlay forward, 0: no bias.
function depthBias(m, skinned) {
  for (const [k, steps] of Object.entries(DEPTH_BIAS.back)) if ((m.name || '').includes(k)) return steps;
  if (!skinned && m.emissive && m.emissive.getHex() !== 0 && m.emissiveIntensity > 0) return -1;
  return 0;
}

function setBias(m, sign) {
  if (!sign) return;
  m.polygonOffset = true;
  m.polygonOffsetFactor = sign * DEPTH_BIAS.factor;
  m.polygonOffsetUnits = sign * DEPTH_BIAS.units;
}

function ledPitch(name, led) {
  for (const [k, v] of Object.entries(led.pitch)) if ((name || '').includes(k)) return v;
  return 0;
}

const _tintCol = new THREE.Color();
// Albedo multiplier of a look's `tint` (material-name substring -> factor or [r, g, b]), 1 when none matches.
function tintOf(name, tint) {
  if (!tint) return 1;
  for (const [k, v] of Object.entries(tint)) if ((name || '').includes(k)) return v;
  return 1;
}

function boostOf(name, boosts) {
  if (!boosts) return 1;
  for (const [k, v] of Object.entries(boosts)) if ((name || '').includes(k)) return v;
  return 1;
}

// Cel steps for MeshToonMaterial (sampled at dot(N, L) * 0.5 + 0.5).
function gradientTexture(bands) {
  const data = new Uint8Array(bands.map((b) => Math.round(b * 255)));
  const t = new THREE.DataTexture(data, bands.length, 1, THREE.RedFormat);
  t.minFilter = t.magFilter = THREE.NearestFilter;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
}

// Vertical sky gradient, drawn screen-aligned behind the scene.
function skyTexture([top, horizon]) {
  const c = document.createElement('canvas');
  c.width = 2; c.height = 256;
  const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 256);
  const hex = (h) => `#${h.toString(16).padStart(6, '0')}`;
  gr.addColorStop(0, hex(top)); gr.addColorStop(0.6, hex(horizon)); gr.addColorStop(1, hex(horizon));
  g.fillStyle = gr; g.fillRect(0, 0, 2, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// A dark 40 x 14 x 40 m room lit only by glowing boxes ([hex, k, position, scale]), prefiltered as a
// reflection map.
function glowRoom(renderer, wall, glows) {
  const s = new THREE.Scene();
  const box = new THREE.BoxGeometry(1, 1, 1);
  const room = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: wall, side: THREE.BackSide }));
  room.scale.set(40, 14, 40); room.position.y = 5;
  s.add(room);
  for (const [hex, k, p, sc] of glows) {
    const m = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: new THREE.Color(hex).multiplyScalar(k) }));
    m.position.set(...p); m.scale.set(...sc); s.add(m);
  }
  const pm = new THREE.PMREMGenerator(renderer);
  const tex = pm.fromScene(s, 0.03).texture;
  pm.dispose();
  return tex;
}

// Night: lamp rows overhead, turquoise LED lines low on the walls and a few coloured signs, so
// glossy floors and metals pick up neon.
function nightEnvironment(renderer) {
  return glowRoom(renderer, 0x0a0e1c, [
    ...[-2, -1, 0, 1, 2].map((i) => [0xfff1dc, 5, [i * 7, 11.5, 0], [1.2, 0.2, 24]]),
    [0x19f0d0, 5, [-19.5, 1, 0], [0.2, 0.25, 30]],
    [0x19f0d0, 5, [19.5, 1, 0], [0.2, 0.25, 30]],
    [0xff4fa8, 1.2, [0, 6, -19.5], [14, 3, 0.2]],
    [0x4fb8ff, 3.5, [0, 5, 19.5], [16, 5, 0.2]],
    [0xffa040, 4, [12, 3, -19.5], [3, 1.2, 0.2]],
  ]);
}

// Airport: rows of white linear lights under a grey ceiling, a dark-blue glazed wall (night outside),
// yellow wayfinding signs, thin turquoise LED lines and a pale floor.
function airportEnvironment(renderer) {
  return glowRoom(renderer, 0x262c38, [
    ...[-3, -2, -1, 0, 1, 2, 3].map((i) => [0xf2f6ff, 6, [i * 5, 11.8, 0], [0.3, 0.1, 30]]),
    [0x0a1630, 1, [0, 5, 19.4], [36, 8, 0.2]],
    [0xffc400, 2.5, [-8, 6, -19.4], [6, 1.2, 0.2]], [0xffc400, 2.5, [8, 6, -19.4], [6, 1.2, 0.2]],
    [0x19f0d0, 3, [-19.4, 0.3, 0], [0.2, 0.12, 30]], [0x19f0d0, 3, [19.4, 0.3, 0], [0.2, 0.12, 30]],
    [0xb8b0a4, 0.5, [0, -1.9, 0], [36, 0.2, 36]],
  ]);
}

// Hall (the zone 03 concept): a dark ceiling void with rows of warm-white linear lights, lit
// off-white walls all round (they are what a wet steel floor mirrors), warm lamp spots at wall
// height, cyan LED lines low on the walls, a dark floor.
function hallEnvironment(renderer) {
  return glowRoom(renderer, 0x07080b, [
    ...[-3, -2, -1, 0, 1, 2, 3].map((i) => [0xffdcb0, 7, [i * 5, 11.8, 0], [0.4, 0.12, 30]]),
    [0xc8d0dc, 0.3, [0, 3.5, 19.4], [38, 7, 0.2]], [0xc8d0dc, 0.3, [0, 3.5, -19.4], [38, 7, 0.2]],
    [0xc8d0dc, 0.3, [19.4, 3.5, 0], [0.2, 7, 38]], [0xc8d0dc, 0.3, [-19.4, 3.5, 0], [0.2, 7, 38]],
    ...[-12, -4, 4, 12].flatMap((z) => [[0xffb870, 6, [-19.2, 6, z], [0.2, 0.5, 0.5]], [0xffb870, 6, [19.2, 6, z], [0.2, 0.5, 0.5]]]),
    [0x19f0d0, 4, [-19.2, 0.3, 0], [0.2, 0.12, 30]], [0x19f0d0, 4, [19.2, 0.3, 0], [0.2, 0.12, 30]],
    [0x0e1014, 1, [0, -1.9, 0], [36, 0.2, 36]],
  ]);
}

// Reflection environment for the bright looks: a blue sky dome over a warm ground with a hot sun,
// so metals and glossy paint pick up sky colour and a warm glint.
function dayEnvironment(renderer) {
  const s = new THREE.Scene();
  const geo = new THREE.SphereGeometry(50, 48, 24);
  const top = new THREE.Color(0x4a90e8), horizon = new THREE.Color(0xeef6ff), ground = new THREE.Color(0xb0a08a);
  const col = [], c = new THREE.Color(), pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i) / 50;
    if (y >= 0) c.copy(horizon).lerp(top, Math.pow(y, 0.6)).multiplyScalar(1.2);
    else c.copy(horizon).lerp(ground, Math.min(1, -y * 5)).multiplyScalar(0.9);
    col.push(c.r, c.g, c.b);
  }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  s.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  const sun = new THREE.Mesh(new THREE.SphereGeometry(3, 16, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xfff0d0).multiplyScalar(40) }));
  sun.position.set(-20, 40, 15);
  s.add(sun);
  const pm = new THREE.PMREMGenerator(renderer);
  const tex = pm.fromScene(s, 0.02).texture;
  pm.dispose();
  return tex;
}

// Luminance-weighted hue and mean luminance of a texture (for emissive-mapped light colours).
const _avgCache = new WeakMap();
function textureTint(tex) {
  if (_avgCache.has(tex)) return _avgCache.get(tex);
  let out = { color: new THREE.Color(1, 1, 1), lum: 1 };
  try {
    const c = document.createElement('canvas');
    c.width = c.height = 32;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(tex.image, 0, 0, 32, 32);
    const d = g.getImageData(0, 0, 32, 32).data;
    const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    let r = 0, gg = 0, b = 0, w = 0, sum = 0;
    for (let i = 0; i < d.length; i += 4) {
      const lr = lin(d[i]), lg = lin(d[i + 1]), lb = lin(d[i + 2]);
      const l = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
      r += lr * l; gg += lg * l; b += lb * l; w += l; sum += l;
    }
    if (w > 0) out = { color: new THREE.Color(r / w, gg / w, b / w), lum: sum / (d.length / 4) };
  } catch { /* image not readable: keep white */ }
  _avgCache.set(tex, out);
  return out;
}

// Light-pool candidates from one merged part group: emissive triangles binned into cells,
// weighted by area x brightness, then thinned so no two are closer than spacing_m.
function emissiveClusters(group, pools) {
  const cells = new Map();
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const ab = new THREE.Vector3(), ac = new THREE.Vector3(), n = new THREE.Vector3();
  for (const mesh of group.children) {
    const layer = mesh.userData.layer;
    if (!mesh.isMesh || layer === 'open' || layer === 'backdrop') continue;
    const m = mesh.userData.lookStd || mesh.material;
    if (!m.emissive) continue;
    const ei = m.userData.lookBase?.emissiveIntensity ?? m.emissiveIntensity;
    const color = m.emissive.clone();
    let lum = 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b;
    if (m.emissiveMap) {
      const t = textureTint(m.emissiveMap);
      color.multiply(t.color);
      lum *= t.lum / Math.max(1e-4, 0.2126 * t.color.r + 0.7152 * t.color.g + 0.0722 * t.color.b) * 0.6;
    }
    const power = lum * ei;
    if (power < 0.05) continue;
    const pos = mesh.geometry.attributes.position;
    const idx = mesh.geometry.index;
    const tris = idx ? idx.count / 3 : pos.count / 3;
    for (let t = 0; t < tris; t++) {
      const i0 = idx ? idx.getX(t * 3) : t * 3, i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1, i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
      a.fromBufferAttribute(pos, i0); b.fromBufferAttribute(pos, i1); c.fromBufferAttribute(pos, i2);
      n.crossVectors(ab.subVectors(b, a), ac.subVectors(c, a));
      const area = n.length() * 0.5;
      if (area <= 0) continue;
      n.normalize();
      const x = (a.x + b.x + c.x) / 3, y = (a.y + b.y + c.y) / 3, z = (a.z + b.z + c.z) / 3;
      const k = `${Math.floor(x / pools.cell_m)},${Math.floor(y / pools.cell_m)},${Math.floor(z / pools.cell_m)}`;
      let e = cells.get(k);
      if (!e) cells.set(k, e = { w: 0, x: 0, y: 0, z: 0, nx: 0, ny: 0, nz: 0, r: 0, g: 0, b: 0, p: 0 });
      const w = area * power;
      e.w += w; e.x += x * w; e.y += y * w; e.z += z * w;
      e.nx += n.x * w; e.ny += n.y * w; e.nz += n.z * w;
      e.r += color.r * w; e.g += color.g * w; e.b += color.b * w; e.p += power * w;
    }
  }
  const list = [...cells.values()].filter((e) => e.w > 0.02).sort((p, q) => q.w - p.w);
  const out = [];
  for (const e of list) {
    const p = new THREE.Vector3(e.x / e.w, e.y / e.w, e.z / e.w);
    if (out.some((o) => o.position.distanceTo(p) < pools.spacing_m)) continue;
    const nrm = new THREE.Vector3(e.nx, e.ny, e.nz).divideScalar(e.w);
    if (nrm.length() > 0.3) p.addScaledVector(nrm.normalize(), pools.lift_m);
    const col = new THREE.Color(e.r, e.g, e.b);
    const mx = Math.max(col.r, col.g, col.b, 1e-4);
    col.multiplyScalar(1 / mx);
    const power = e.p / e.w;
    out.push({ position: p, color: col, strength: THREE.MathUtils.clamp(power / 2, 0.5, 1.2) * Math.min(1, Math.sqrt(e.w) / 1.5), group });
  }
  return out;
}

// Light fixtures that shine down (spot downlights, pendant mouths, lamp shades) in one merged part
// group, for the light cones of src/fx.js: the down-facing (normal y < -0.7) triangles of emissive
// materials matching S.materials, binned into S.cell_m cells, joined into connected patches; a patch
// is one fixture when it is no wider than S.max_m (so linear bars and soffits are skipped) and has at
// least S.min_area_m2. Returns [{ position (patch centre), radius, color (max 1), power, mesh }].
function emissiveSpots(group, S) {
  const cells = new Map();
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const ab = new THREE.Vector3(), ac = new THREE.Vector3(), n = new THREE.Vector3();
  for (const mesh of group.children) {
    const layer = mesh.userData.layer;
    if (!mesh.isMesh || layer === 'open' || layer === 'backdrop') continue;
    const m = mesh.userData.lookStd || mesh.material;
    if (!m.emissive || !S.materials.test(m.name || '')) continue;
    const ei = m.userData.lookBase?.emissiveIntensity ?? m.emissiveIntensity;
    const color = m.emissive.clone();
    if (m.emissiveMap) color.multiply(textureTint(m.emissiveMap).color);
    const power = Math.max(color.r, color.g, color.b) * ei;
    if (power < 0.05) continue;
    color.multiplyScalar(1 / Math.max(color.r, color.g, color.b, 1e-4));
    const pos = mesh.geometry.attributes.position, idx = mesh.geometry.index;
    const tris = idx ? idx.count / 3 : pos.count / 3;
    for (let t = 0; t < tris; t++) {
      a.fromBufferAttribute(pos, idx ? idx.getX(t * 3) : t * 3);
      b.fromBufferAttribute(pos, idx ? idx.getX(t * 3 + 1) : t * 3 + 1);
      c.fromBufferAttribute(pos, idx ? idx.getX(t * 3 + 2) : t * 3 + 2);
      n.crossVectors(ab.subVectors(b, a), ac.subVectors(c, a));
      const area = n.length() * 0.5;
      if (area <= 0 || n.y / (area * 2) > -0.7) continue;
      const x = (a.x + b.x + c.x) / 3, y = (a.y + b.y + c.y) / 3, z = (a.z + b.z + c.z) / 3;
      const key = `${Math.floor(x / S.cell_m)},${Math.floor(y / S.cell_m)},${Math.floor(z / S.cell_m)}`;
      let e = cells.get(key);
      if (!e) cells.set(key, e = { w: 0, x: 0, y: 0, z: 0, x0: x, x1: x, z0: z, z1: z, mesh, color, power });
      e.w += area; e.x += x * area; e.y += y * area; e.z += z * area;
      for (const p of [a, b, c]) { e.x0 = Math.min(e.x0, p.x); e.x1 = Math.max(e.x1, p.x); e.z0 = Math.min(e.z0, p.z); e.z1 = Math.max(e.z1, p.z); }
    }
  }
  const out = [], seen = new Set();
  for (const k0 of cells.keys()) {
    if (seen.has(k0)) continue;
    seen.add(k0);
    const stack = [k0], f = { w: 0, x: 0, y: 0, z: 0, x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity, e: cells.get(k0) };
    while (stack.length) {
      const k = stack.pop(), e = cells.get(k);
      f.w += e.w; f.x += e.x; f.y += e.y; f.z += e.z;
      f.x0 = Math.min(f.x0, e.x0); f.x1 = Math.max(f.x1, e.x1); f.z0 = Math.min(f.z0, e.z0); f.z1 = Math.max(f.z1, e.z1);
      const [i, j, l] = k.split(',').map(Number);
      for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) for (let dl = -1; dl <= 1; dl++) {
        const kk = `${i + di},${j + dj},${l + dl}`;
        if (!seen.has(kk) && cells.has(kk)) { seen.add(kk); stack.push(kk); }
      }
    }
    const wide = Math.max(f.x1 - f.x0, f.z1 - f.z0);
    if (wide > S.max_m || f.w < S.min_area_m2) continue;
    out.push({
      position: new THREE.Vector3(f.x / f.w, f.y / f.w, f.z / f.w),
      radius: Math.max(Math.sqrt(f.w / Math.PI), wide / 2),
      color: f.e.color, power: f.e.power, mesh: f.e.mesh,
    });
  }
  return out;
}

// Dominant wall direction of a part (radians): the area-weighted mean angle of the normals of its
// vertical faces in materials matching `walls`, taken mod 90 degrees (angle x 4 on the circle) so
// facing and cross walls agree. Part geometry is merged in world space. Samples at most ~60k
// triangles per mesh.
function wallAxis(group, walls) {
  let sn = 0, cs = 0;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  for (const mesh of group.children) {
    if (!mesh.isMesh || !walls.test((mesh.userData.lookStd || mesh.material).name || '')) continue;
    const pos = mesh.geometry.attributes.position, idx = mesh.geometry.index;
    const tris = idx ? idx.count / 3 : pos.count / 3;
    const step = Math.max(1, Math.floor(tris / 60000));
    for (let t = 0; t < tris; t += step) {
      a.fromBufferAttribute(pos, idx ? idx.getX(t * 3) : t * 3);
      b.fromBufferAttribute(pos, idx ? idx.getX(t * 3 + 1) : t * 3 + 1);
      c.fromBufferAttribute(pos, idx ? idx.getX(t * 3 + 2) : t * 3 + 2);
      n.crossVectors(b.sub(a), c.sub(a));
      const area = n.length();
      if (!area || Math.abs(n.y) > 0.2 * area) continue;
      const phi = Math.atan2(n.z, n.x) * 4;
      sn += Math.sin(phi) * area; cs += Math.cos(phi) * area;
    }
  }
  return Math.atan2(sn, cs) / 4;
}

// Linear fixture sites over the open floor of one part group, in rows parallel to its walls
// (wallAxis of the `walls` materials + turn_deg): rows row_m apart, a bar every pitch_m along a row. A bar is kept where its
// centre has a floor near floor_y under it and clear_m of space around head height (the probe sits
// clear_m + 0.4 m up, so the floor never counts), its centre and both ends have a ceiling at least
// min_ceiling_m up (open sky gets none), and nothing is within 0.6 m of it where it hangs (height_m
// up, or 1.2 m under a lower ceiling), and no bar of another part is within row_m (where parts
// overlap; `taken` maps 4 m cells to the bar centres in them).
function lineSites(group, level, P, taken) {
  const ang = wallAxis(group, P.walls) + THREE.MathUtils.degToRad(P.turn_deg);
  const u = new THREE.Vector3(Math.cos(ang), 0, Math.sin(ang)), v = new THREE.Vector3(-u.z, 0, u.x);
  const box = new THREE.Box3().setFromObject(group);
  let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
  for (const x of [box.min.x, box.max.x]) for (const z of [box.min.z, box.max.z]) {
    const pu = x * u.x + z * u.z, pv = x * v.x + z * v.z;
    u0 = Math.min(u0, pu); u1 = Math.max(u1, pu); v0 = Math.min(v0, pv); v1 = Math.max(v1, pv);
  }
  const down = new THREE.Vector3(0, -1, 0), up = new THREE.Vector3(0, 1, 0), o = new THREE.Vector3();
  const half = P.bar_m / 2;
  const sites = [];
  for (let a = Math.ceil(u0 / P.pitch_m) * P.pitch_m; a <= u1; a += P.pitch_m) {
    for (let b = Math.ceil(v0 / P.row_m) * P.row_m; b <= v1; b += P.row_m) {
      const x = a * u.x + b * v.x, z = a * u.z + b * v.z;
      const cx = Math.floor(x / 4), cz = Math.floor(z / 4);
      let near = false;
      for (let i = -2; i <= 2 && !near; i++) for (let j = -2; j <= 2 && !near; j++) {
        near = (taken.get(`${cx + i},${cz + j}`) || []).some(([tx, tz]) => Math.hypot(tx - x, tz - z) < P.row_m);
      }
      if (near) continue;
      const floor = level.raycast(o.set(x, P.floor_y + 2, z), down, 3);
      if (!floor || Math.abs(floor.point.y - P.floor_y) > 0.5 || (floor.face && Math.abs(floor.face.normal.y) < 0.9)) continue;
      const fy = floor.point.y, py = fy + P.clear_m + 0.4;
      if (level.clearance(o.set(x, py, z), P.clear_m) < P.clear_m) continue;
      let ceil = Infinity;
      for (const k of [0, -half, half]) {
        const hit = level.raycast(o.set(x + u.x * k, py, z + u.z * k), up, 40);
        ceil = Math.min(ceil, hit ? hit.point.y : -Infinity);
      }
      if (ceil - fy < P.min_ceiling_m) continue;
      const y = Math.min(fy + P.height_m, ceil - 1.2);
      if ([0, -half, half].some((k) => level.clearance(o.set(x + u.x * k, y, z + u.z * k), 0.6) < 0.6)) continue;
      sites.push({ key: `${cx},${cz}`, x, z, y, ceil, floor: fy });
    }
  }
  return { sites, ang };
}

// Point (x, z) inside a plan polygon [[x, z], ...] (even-odd rule).
function inPolygon(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

// Linear fixtures for the sites: a housing with a glowing diffuser underneath, hung on two cables to
// the ceiling. Three instanced meshes, plus one pool candidate under each bar.
const _lineGeo = {
  housing: new THREE.BoxGeometry(1, 0.07, 0.24),
  diffuser: new THREE.BoxGeometry(1, 0.012, 0.18).translate(0, -0.038, 0),
  cable: new THREE.CylinderGeometry(0.004, 0.004, 1, 4).translate(0, 0.5, 0),
};
function lineFixtures({ sites, ang }, P, mats, group) {
  const n = sites.length;
  const housings = new THREE.InstancedMesh(_lineGeo.housing, mats.housing, n);
  const diffusers = new THREE.InstancedMesh(_lineGeo.diffuser, mats.diffuser, n);
  const cables = new THREE.InstancedMesh(_lineGeo.cable, mats.cable, n * 2);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), q0 = new THREE.Quaternion();
  const p = new THREE.Vector3(), sc = new THREE.Vector3();
  q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), -ang); // local x -> (cos ang, 0, sin ang)
  const color = new THREE.Color(P.color);
  color.multiplyScalar(1 / Math.max(color.r, color.g, color.b));
  const cands = [];
  sites.forEach((st, i) => {
    m.compose(p.set(st.x, st.y, st.z), q, sc.set(P.bar_m, 1, 1));
    housings.setMatrixAt(i, m); diffusers.setMatrixAt(i, m);
    for (const k of [0, 1]) {
      const off = (k ? 0.4 : -0.4) * P.bar_m;
      p.set(st.x + Math.cos(ang) * off, st.y + 0.035, st.z + Math.sin(ang) * off);
      cables.setMatrixAt(i * 2 + k, m.compose(p, q0, sc.set(1, Math.max(0, st.ceil - p.y), 1)));
    }
    cands.push({ position: new THREE.Vector3(st.x, st.y - 0.4, st.z), floor: st.floor, color, strength: P.strength, group });
  });
  const root = new THREE.Group();
  root.name = 'look_lines';
  for (const im of [housings, diffusers, cables]) { im.frustumCulled = false; im.raycast = () => {}; root.add(im); }
  return { root, cands, sites };
}

// Toon outlines from the depth buffer. 1/z is linear across a plane in screen space, so its second
// difference is zero on flat faces and spikes at creases and silhouettes. Lines fade with distance
// and stay off pixels brighter than uSkip (emissive at night).
const InkShader = {
  uniforms: {
    tDiffuse: { value: null }, tDepth: { value: null },
    uTexel: { value: new THREE.Vector2() }, cameraNear: { value: 0.1 }, cameraFar: { value: 1000 },
    uInk: { value: new THREE.Color() }, uStrength: { value: 1 },
    uCrease: { value: 0.004 }, uSil: { value: 0.03 }, uFade: { value: new THREE.Vector2(45, 140) },
    uSkip: { value: new THREE.Vector2(1.2, 3) },
  },
  vertexShader: /* glsl */`
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`,
  fragmentShader: /* glsl */`
    #include <packing>
    uniform sampler2D tDiffuse;
    uniform sampler2D tDepth;
    uniform vec2 uTexel;
    uniform float cameraNear, cameraFar, uStrength, uCrease, uSil;
    uniform vec3 uInk;
    uniform vec2 uFade, uSkip;
    varying vec2 vUv;
    float viewZ( vec2 uv ) { return - perspectiveDepthToViewZ( texture2D( tDepth, uv ).x, cameraNear, cameraFar ); }
    void main() {
      vec4 col = texture2D( tDiffuse, vUv );
      float d = texture2D( tDepth, vUv ).x;
      #ifdef USE_REVERSED_DEPTH_BUFFER
      if ( d <= 0.0 ) { gl_FragColor = col; return; }
      #else
      if ( d >= 1.0 ) { gl_FragColor = col; return; }
      #endif
      float zc = viewZ( vUv );
      float zl = viewZ( vUv - vec2( uTexel.x, 0.0 ) ), zr = viewZ( vUv + vec2( uTexel.x, 0.0 ) );
      float zd = viewZ( vUv - vec2( 0.0, uTexel.y ) ), zu = viewZ( vUv + vec2( 0.0, uTexel.y ) );
      float wc = 1.0 / zc;
      float lap = ( abs( 1.0 / zl + 1.0 / zr - 2.0 * wc ) + abs( 1.0 / zd + 1.0 / zu - 2.0 * wc ) ) / wc;
      float crease = smoothstep( uCrease, uCrease * 3.0, lap );
      float far = max( max( zl, zr ), max( zd, zu ) );
      float sil = smoothstep( uSil, uSil * 2.0, lap ) * step( zc * 1.02, far );
      float edge = max( crease * 0.75, sil ) * ( 1.0 - smoothstep( uFade.x, uFade.y, zc ) ) * uStrength;
      float lum = dot( col.rgb, vec3( 0.2126, 0.7152, 0.0722 ) );
      edge *= 1.0 - smoothstep( uSkip.x, uSkip.y, lum );
      gl_FragColor = vec4( mix( col.rgb, uInk + col.rgb * 0.12, edge ), col.a );
    }`,
};

class InkPass extends ShaderPass {
  render(renderer, writeBuffer, readBuffer, dt, mask) {
    this.uniforms.tDepth.value = readBuffer.depthTexture;
    super.render(renderer, writeBuffer, readBuffer, dt, mask);
  }
}

// Display-referred grade after tone mapping: split tone (cool shadows, warm-pink highlights),
// lift toward the shadow tint, saturation (satDark below mid grey), contrast, vignette, film grain
// and an edge fringe.
const GradeShader = {
  uniforms: {
    tDiffuse: { value: null }, uTime: { value: 0 },
    uShadow: { value: new THREE.Color() }, uHigh: { value: new THREE.Color() },
    uSplit: { value: 0.08 }, uLift: { value: 0.02 }, uSat: { value: 1.1 }, uSatDark: { value: 1.1 }, uContrast: { value: 1.05 },
    uVignette: { value: 0.35 }, uGrain: { value: 0.03 }, uFringe: { value: 0.003 },
  },
  vertexShader: InkShader.vertexShader,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse;
    uniform float uTime, uSplit, uLift, uSat, uSatDark, uContrast, uVignette, uGrain, uFringe;
    uniform vec3 uShadow, uHigh;
    varying vec2 vUv;
    void main() {
      vec2 d = vUv - 0.5;
      float r2 = dot( d, d );
      vec2 off = d * r2 * uFringe * 4.0;
      vec3 c = vec3( texture2D( tDiffuse, vUv - off ).r, texture2D( tDiffuse, vUv ).g, texture2D( tDiffuse, vUv + off ).b );
      float l = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) );
      c += uSplit * ( uShadow - 0.5 ) * ( 1.0 - l ) * ( 1.0 - l ) + uSplit * ( uHigh - 0.5 ) * l * l;
      c = c * ( 1.0 - uLift ) + uLift * uShadow;
      c = mix( vec3( l ), c, mix( uSatDark, uSat, smoothstep( 0.08, 0.45, l ) ) );
      c = ( c - 0.5 ) * uContrast + 0.5;
      c *= 1.0 - uVignette * smoothstep( 0.08, 0.55, r2 );
      float n = fract( sin( dot( gl_FragCoord.xy + fract( uTime ) * 91.7, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 );
      c += ( n - 0.5 ) * uGrain;
      gl_FragColor = vec4( clamp( c, 0.0, 1.0 ), 1.0 );
    }`,
};

// Mip-chain bloom (the 13-tap down / tent up filter of Jimenez 2014). Replaces UnrealBloomPass, whose
// hard luminance cut let one- or two-pixel LED lines blink in and out of the glow as they moved.
// Here the threshold is a soft knee that only passes the excess (continuous in the input), and the
// first downsample is Karis-averaged, so a sub-pixel line's glow tracks its coverage smoothly.
const BloomDown = {
  uniforms: {
    tMap: { value: null }, uTexel: { value: new THREE.Vector2() },
    uPrefilter: { value: 0 }, uThreshold: { value: 1 }, uKnee: { value: 0.5 },
  },
  vertexShader: InkShader.vertexShader,
  fragmentShader: /* glsl */`
    uniform sampler2D tMap;
    uniform vec2 uTexel;
    uniform float uPrefilter, uThreshold, uKnee;
    varying vec2 vUv;
    vec3 tap( float x, float y ) { return min( texture2D( tMap, vUv + uTexel * vec2( x, y ) ).rgb, vec3( 64.0 ) ); }
    float karis( vec3 c ) { return 1.0 / ( 1.0 + dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ) ); }
    void main() {
      vec3 a = tap( -2.0, 2.0 ), b = tap( 0.0, 2.0 ), c = tap( 2.0, 2.0 );
      vec3 d = tap( -2.0, 0.0 ), e = tap( 0.0, 0.0 ), f = tap( 2.0, 0.0 );
      vec3 g = tap( -2.0, -2.0 ), h = tap( 0.0, -2.0 ), i = tap( 2.0, -2.0 );
      vec3 j = tap( -1.0, 1.0 ), k = tap( 1.0, 1.0 ), l = tap( -1.0, -1.0 ), m = tap( 1.0, -1.0 );
      vec3 g0 = ( j + k + l + m ) * 0.25;
      vec3 g1 = ( a + b + d + e ) * 0.25, g2 = ( b + c + e + f ) * 0.25;
      vec3 g3 = ( d + e + g + h ) * 0.25, g4 = ( e + f + h + i ) * 0.25;
      vec3 col;
      if ( uPrefilter > 0.5 ) {
        float w0 = 0.5 * karis( g0 ), w1 = 0.125 * karis( g1 ), w2 = 0.125 * karis( g2 );
        float w3 = 0.125 * karis( g3 ), w4 = 0.125 * karis( g4 );
        col = ( g0 * w0 + g1 * w1 + g2 * w2 + g3 * w3 + g4 * w4 ) / ( w0 + w1 + w2 + w3 + w4 );
        float br = max( col.r, max( col.g, col.b ) );
        float soft = clamp( br - uThreshold + uKnee, 0.0, 2.0 * uKnee );
        soft = soft * soft / ( 4.0 * uKnee + 1e-4 );
        col *= max( soft, br - uThreshold ) / max( br, 1e-4 );
      } else {
        col = g0 * 0.5 + ( g1 + g2 + g3 + g4 ) * 0.125;
      }
      gl_FragColor = vec4( col, 1.0 );
    }`,
};

const tent = /* glsl */`
    vec3 tent( sampler2D t, vec2 uv, vec2 s ) {
      vec3 c = texture2D( t, uv ).rgb * 4.0;
      c += ( texture2D( t, uv + vec2( s.x, 0.0 ) ).rgb + texture2D( t, uv - vec2( s.x, 0.0 ) ).rgb
           + texture2D( t, uv + vec2( 0.0, s.y ) ).rgb + texture2D( t, uv - vec2( 0.0, s.y ) ).rgb ) * 2.0;
      c += texture2D( t, uv + s ).rgb + texture2D( t, uv - s ).rgb
           + texture2D( t, uv + vec2( s.x, -s.y ) ).rgb + texture2D( t, uv + vec2( -s.x, s.y ) ).rgb;
      return c / 16.0;
    }`;

// up[i] = mix(down[i], tent(up[i + 1]), scatter): wider levels get more weight as scatter -> 1.
const BloomUp = {
  uniforms: { tCur: { value: null }, tLow: { value: null }, uTexel: { value: new THREE.Vector2() }, uScatter: { value: 0.7 } },
  vertexShader: InkShader.vertexShader,
  fragmentShader: /* glsl */`
    uniform sampler2D tCur, tLow;
    uniform vec2 uTexel;
    uniform float uScatter;
    varying vec2 vUv;
    ${tent}
    void main() { gl_FragColor = vec4( mix( texture2D( tCur, vUv ).rgb, tent( tLow, vUv, uTexel ), uScatter ), 1.0 ); }`,
};

const BloomComposite = {
  uniforms: { tDiffuse: { value: null }, tBloom: { value: null }, uTexel: { value: new THREE.Vector2() }, uStrength: { value: 1 } },
  vertexShader: InkShader.vertexShader,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse, tBloom;
    uniform vec2 uTexel;
    uniform float uStrength;
    varying vec2 vUv;
    ${tent}
    void main() {
      vec4 c = texture2D( tDiffuse, vUv );
      gl_FragColor = vec4( c.rgb + tent( tBloom, vUv, uTexel ) * uStrength, c.a );
    }`,
};

class MipBloomPass extends Pass {
  constructor(levels = 6) {
    super();
    this.strength = 1; this.scatter = 0.7; this.threshold = 1; this.knee = 0.5;
    const opts = { type: THREE.HalfFloatType, depthBuffer: false };
    this.down = Array.from({ length: levels }, () => new THREE.WebGLRenderTarget(1, 1, opts));
    this.up = Array.from({ length: levels - 1 }, () => new THREE.WebGLRenderTarget(1, 1, opts));
    const mat = (S) => new THREE.ShaderMaterial({
      uniforms: THREE.UniformsUtils.clone(S.uniforms), vertexShader: S.vertexShader, fragmentShader: S.fragmentShader,
      depthTest: false, depthWrite: false,
    });
    this.downMat = mat(BloomDown); this.upMat = mat(BloomUp); this.compMat = mat(BloomComposite);
    this.quad = new FullScreenQuad();
  }

  setSize(w, h) {
    for (let i = 0; i < this.down.length; i++) {
      w = Math.max(1, Math.ceil(w / 2)); h = Math.max(1, Math.ceil(h / 2));
      this.down[i].setSize(w, h);
      if (i < this.up.length) this.up[i].setSize(w, h);
    }
  }

  render(renderer, writeBuffer, readBuffer) {
    const D = this.downMat.uniforms, Up = this.upMat.uniforms, C = this.compMat.uniforms;
    let src = readBuffer;
    D.uThreshold.value = this.threshold; D.uKnee.value = Math.max(1e-3, this.knee);
    this.quad.material = this.downMat;
    for (let i = 0; i < this.down.length; i++) {
      D.tMap.value = src.texture; D.uTexel.value.set(1 / src.width, 1 / src.height); D.uPrefilter.value = i === 0 ? 1 : 0;
      renderer.setRenderTarget(this.down[i]); this.quad.render(renderer);
      src = this.down[i];
    }
    Up.uScatter.value = this.scatter;
    this.quad.material = this.upMat;
    for (let i = this.up.length - 1; i >= 0; i--) {
      Up.tCur.value = this.down[i].texture; Up.tLow.value = src.texture; Up.uTexel.value.set(1 / src.width, 1 / src.height);
      renderer.setRenderTarget(this.up[i]); this.quad.render(renderer);
      src = this.up[i];
    }
    C.tDiffuse.value = readBuffer.texture; C.tBloom.value = src.texture;
    C.uTexel.value.set(1 / src.width, 1 / src.height); C.uStrength.value = this.strength;
    this.quad.material = this.compMat;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  dispose() {
    for (const t of [...this.down, ...this.up]) t.dispose();
    for (const m of [this.downMat, this.upMat, this.compMat]) m.dispose();
    this.quad.dispose();
  }
}

export class Looks {
  // hemi, key: the scene's hemisphere and directional lights, re-tinted per look.
  constructor(renderer, scene, camera, level, { hemi, key }) {
    this.renderer = renderer;
    this.scene = scene;
    this.camera = camera;
    this.level = level;
    this.hemi = hemi;
    this.key = key;
    this.nightEnv = nightEnvironment(renderer);
    this.dayEnv = dayEnvironment(renderer);
    this.airportEnv = airportEnvironment(renderer);
    this.hallEnv = hallEnvironment(renderer);
    this.sky = null;
    this.id = null;
    this.cfg = null;
    this.fx = { bloom: false, led: false, grade: false, ink: false, reflect: false, air: false };
    this.air = null;            // src/fx.js Air, set by attachAir (null with ?fx=0)
    this._spots = new Map();    // part group -> down-facing light fixtures (emissiveSpots), for the light cones
    this.mode = 'walk';
    this.focus = new THREE.Vector3();
    this._scanT = SCAN_EVERY;
    this._poolT = 0;
    this._toonPairs = [];
    this._clusters = new Map(); // part group -> pool candidates
    this._gradient = null;
    this._decor = new Map();    // part group -> light fixtures
    this._decorOff = new Set(); // LOOKS.<id>.decor.zones_off (set())
    this._decorKeys = new Map(); // 4 m cell -> fixture centres [x, z] in it
    this.decorGroup = new THREE.Group();
    this.decorGroup.name = 'look_decor';
    scene.add(this.decorGroup);
    this._lineMats = {
      housing: new THREE.MeshBasicMaterial({ color: 0x8a9099 }),
      diffuser: new THREE.MeshBasicMaterial({ color: new THREE.Color(LINES.color).multiplyScalar(LINES.glow) }),
      cable: new THREE.MeshBasicMaterial({ color: 0x2a2c30 }),
    };

    // pool lights: a fixed set of POOL_MAX slots drawn by poolHook (uniform arrays, no scene lights),
    // so no look change recompiles a shader
    this.slots = [];
    for (let i = 0; i < POOL_MAX; i++) {
      const light = { visible: false, position: new THREE.Vector3(), color: new THREE.Color(), distance: 16, intensity: 0 };
      this.slots.push({ light, cand: null, level: 0, target: 0 });
    }
    this._v = new THREE.Vector3();

    // wet floor reflections: the pass draws the pool lights for its own (mirrored) camera
    this.reflect = new Reflection(renderer, scene, camera, { pools: (cam) => this._poolUniforms(cam) });

    // post chain
    const w = window.innerWidth, h = window.innerHeight;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
    rt.depthTexture = new THREE.DepthTexture(w, h, THREE.FloatType);
    this.composer = new EffectComposer(renderer, rt);
    this.composer.addPass(new RenderPass(scene, camera));
    this.ink = new InkPass(InkShader);
    this.bloom = new MipBloomPass();
    this.output = new OutputPass();
    this.grade = new ShaderPass(GradeShader);
    for (const p of [this.ink, this.bloom, this.output, this.grade]) this.composer.addPass(p);
    this.setSize(w, h);
  }

  get list() { return LOOK_IDS.map((id) => ({ id, label: LOOKS[id].label })); }

  setSize(w, h) {
    this.composer.setPixelRatio(this.renderer.getPixelRatio());
    this.composer.setSize(w, h);
    const pr = this.renderer.getPixelRatio();
    // whole pixels: the depth texture is sampled nearest, and an off-centre tap breaks the
    // second difference into stripes on flat walls
    const t = Math.max(1, Math.round((this.cfg?.ink?.thickness ?? 1) * Math.max(1, pr * 0.75)));
    this.ink.uniforms.uTexel.value.set(t / (w * pr), t / (h * pr));
  }

  // id: one of LOOK_IDS. Resets the effect toggles to the look's defaults.
  set(id) {
    if (!LOOKS[id] || id === 'default') id = LOOKS.default;
    const L = LOOKS[id];
    this.id = id;
    this.cfg = L;
    this.renderer.toneMapping = TONE[L.toneMapping];
    this.renderer.toneMappingExposure = L.exposure;
    if (L.sky) {
      this.sky?.dispose();
      this.sky = skyTexture(L.sky);
      this.scene.background = this.sky;
    } else {
      this.scene.background = new THREE.Color(L.background);
    }
    this.scene.fog.color.set(L.fog.color);
    this.setMode(this.mode);
    this.hemi.color.set(L.hemi.sky); this.hemi.groundColor.set(L.hemi.ground); this.hemi.intensity = L.hemi.intensity;
    this.key.color.set(L.key.color); this.key.intensity = L.key.intensity; this.key.position.set(...L.key.dir);
    U.rim.value = L.rim ?? 0;
    U.rimColor.value.set(L.rimColor ?? 0x8fe8ff);
    U.charLift.value = L.charLift ?? 0;
    U.specAA.value = L.specAA ?? 0;
    this.slots.forEach((s, i) => { s.light.visible = !!L.pools && i < L.pools.count; s.cand = null; s.level = 0; s.target = 0; s.light.intensity = 0; });
    U.poolNear.value = L.pools?.near_m ?? 0;
    this.decorGroup.visible = !!L.decor?.lines;
    // zones_off: zones whose ceilings are modelled get no generated fixtures, not even rows of a neighbouring part
    // that reach over their floor; fixtures are rebuilt when a look with another zones_off set comes in
    this._decorOff = new Set(L.decor?.zones_off ?? []);
    const offKey = [...this._decorOff].sort().join(',');
    if (this._decorFor !== offKey) { this._clearDecor(); this._decorFor = offKey; }
    setFloorDiffuse(L.floorDiffuse);
    const DL = L.decor?.lines ?? LINES; // fixtures are placed once; a look only re-colours their diffusers
    this._lineMats.diffuser.color.set(DL.color).multiplyScalar(DL.glow);
    this._poolTint = L.poolTint ? {
      warm: new THREE.Color(L.poolTint.warm), cool: new THREE.Color(L.poolTint.cool), coolGain: L.poolTint.coolGain ?? 1,
    } : null;
    this._poolT = 0;
    if (L.bands) { this._gradient?.dispose(); this._gradient = gradientTexture(L.bands); }
    if (L.bloom) Object.assign(this.bloom, L.bloom);
    if (L.grade) {
      const g = this.grade.uniforms, G = L.grade;
      g.uShadow.value.set(G.shadow).convertLinearToSRGB(); g.uHigh.value.set(G.high).convertLinearToSRGB();
      g.uSplit.value = G.split; g.uLift.value = G.lift; g.uSat.value = G.sat; g.uSatDark.value = G.satDark ?? G.sat; g.uContrast.value = G.contrast;
      g.uVignette.value = G.vignette; g.uGrain.value = G.grain; g.uFringe.value = G.fringe;
    }
    const ink = L.ink ?? LOOKS.toon.ink;
    this.ink.uniforms.uInk.value.set(ink.color);
    this.ink.uniforms.uStrength.value = ink.strength;
    this.ink.uniforms.uCrease.value = ink.crease;
    this.ink.uniforms.uSil.value = ink.silhouette;
    this.ink.uniforms.uFade.value.set(...ink.fade_m);
    this.ink.uniforms.uSkip.value.set(...(ink.skip ?? [1.2, 3]));
    const { air, ...toggles } = L.fx ?? {};
    this.fx = { ...toggles, reflect: !!L.reflect, air: !!(air && this.air) };
    this.air?.configure(air ?? null);
    this._applyFx();
    this.setSize(window.innerWidth, window.innerHeight);
    this._scan(true);
    return id;
  }

  // Toggle one post effect (bloom | led | grade | ink | reflect | air).
  setFx(key, on) {
    if (key === 'air' && !(this.air && this.cfg?.fx?.air)) on = false; // no air settings in this look / ?fx=0
    this.fx[key] = on;
    this._applyFx();
  }

  // src/fx.js: the air pass goes right after the ink pass (it reads the scene depth, ink lines stay off the steam).
  attachAir(air) {
    this.air = air;
    this.composer.insertPass(air.pass, this.composer.passes.indexOf(this.ink) + 1);
    air.configure(this.cfg?.fx?.air ?? null);
    this.fx.air = !!this.cfg?.fx?.air;
    this._applyFx();
  }

  // Down-facing light fixtures of a loaded part group (cached until it unloads); see emissiveSpots.
  spotsOf(group, S) {
    let s = this._spots.get(group);
    if (!s) this._spots.set(group, s = emissiveSpots(group, S));
    return s;
  }

  _applyFx() {
    this.ink.enabled = this.fx.ink;
    this.bloom.enabled = this.fx.bloom;
    this.grade.enabled = this.fx.grade;
    U.ledAmount.value = this.fx.led ? 1 : 0;
    this.reflect.set(this.cfg?.reflect, this.fx.reflect);
    if (this.air) this.air.pass.enabled = !!this.fx.air;
  }

  // 'walk' | 'overview': fog range.
  setMode(m) {
    this.mode = m;
    if (!this.cfg) return;
    const [near, far] = this.cfg.fog[m === 'overview' ? 'overview' : 'walk'];
    this.scene.fog.near = near; this.scene.fog.far = far;
  }

  // focus: the player (walk) or the overview view centre; pools follow it.
  update(dt, focus) {
    this.focus.copy(focus);
    U.ledTime.value += dt;
    this.grade.uniforms.uTime.value += dt;
    this._scanT += dt;
    if (this._scanT >= SCAN_EVERY) { this._scanT = 0; this._scan(false); }
    for (const [std, t] of this._toonPairs) {
      t.opacity = std.opacity; t.transparent = std.transparent; t.depthWrite = std.depthWrite;
      t.emissiveIntensity = std.emissiveIntensity;
    }
    if (this.cfg.pools) this._updatePools(dt);
    this.reflect.update(this.focus);
    if (this.air && this.fx.air) this.air.update(dt, this.focus);
    for (const [g, d] of this._decor) d.root.visible = g.visible;
  }

  // Pool slots -> view-space uniforms of `cam` (after the camera has moved this frame).
  _poolUniforms(cam = this.camera) {
    if (cam === this.camera) cam.updateMatrixWorld();
    const view = cam.matrixWorldInverse;
    this.slots.forEach((s, i) => {
      const L = s.light, p = U.poolPos.value[i], c = U.poolCol.value[i];
      if (!L.visible || L.intensity <= 0) { p.set(0, 0, 0, 0); c.set(0, 0, 0); return; }
      this._v.copy(L.position).applyMatrix4(view);
      p.set(this._v.x, this._v.y, this._v.z, L.distance);
      c.set(L.color.r * L.intensity, L.color.g * L.intensity, L.color.b * L.intensity);
    });
  }

  render() {
    this.reflect.render();
    this._poolUniforms();
    const air = this.air && this.fx.air;
    const useComposer = this.fx.bloom || this.fx.grade || this.fx.ink || air;
    if (!useComposer) { this.renderer.render(this.scene, this.camera); return; }
    this.ink.uniforms.cameraNear.value = this.camera.near;
    this.ink.uniforms.cameraFar.value = this.camera.far;
    // RenderPass draws into the composer's current read buffer: its depth is the scene depth the air pass reads
    if (air) this.air.pass.depthTexture = this.composer.readBuffer.depthTexture;
    this.composer.render();
  }

  // Bring every mesh in the scene to the current look (new parts / NPCs stream in any time).
  _scan(force) {
    const toon = this.cfg.shading === 'toon';
    this.scene.traverse((o) => {
      if (!o.isMesh || Array.isArray(o.material)) return;
      let std = o.userData.lookStd;
      const cur = o.material;
      if (!std || (cur !== std && cur !== std.userData.toon)) {
        if (!cur?.isMeshStandardMaterial) return; // basic / wire / custom materials stay as they are
        std = o.userData.lookStd = cur;
      }
      if (o.isSkinnedMesh) std.userData.skinned = true;
      this._applyStd(std, force);
      const want = toon ? this._toonOf(std) : std;
      if (o.material !== want) o.material = want;
    });
    // pool candidates for newly loaded parts; drop unloaded ones
    for (const p of this.level.parts) {
      for (const l of p.lods) {
        if (l.group && !this._clusters.has(l.group)) this._clusters.set(l.group, emissiveClusters(l.group, LOOKS.pbr.pools));
      }
    }
    for (const g of this._clusters.keys()) if (!g.parent) this._clusters.delete(g);
    for (const g of this._spots.keys()) if (!g.parent) this._spots.delete(g);
    if (this.cfg.decor?.lines) this._buildDecor();
  }

  // Drop every generated fixture (a look with another decor.zones_off set came in; _scan rebuilds them).
  _clearDecor() {
    for (const d of this._decor.values()) {
      for (const im of d.root.children) im.dispose();
      this.decorGroup.remove(d.root);
    }
    this._decor.clear();
    this._decorKeys.clear();
  }

  // Light fixtures for each shown, most detailed part LOD (built once, kept until it unloads).
  _buildDecor() {
    for (const p of this.level.parts) {
      const g = p.lods[0].group;
      if (!g || !g.visible || this._decor.has(g) || this._decorOff.has(p.def.zone)) continue;
      const ls = lineSites(g, this.level, LINES, this._decorKeys);
      const off = ZONES.filter((z) => this._decorOff.has(z.id));
      if (off.length) ls.sites = ls.sites.filter((st) => !off.some((z) => inPolygon(st.x, st.z, z.polygon)));
      const d = lineFixtures(ls, LINES, this._lineMats, g);
      d.sites.forEach((st) => { const l = this._decorKeys.get(st.key); if (l) l.push([st.x, st.z]); else this._decorKeys.set(st.key, [[st.x, st.z]]); });
      this._decor.set(g, d);
      this.decorGroup.add(d.root);
    }
    for (const [g, d] of this._decor) {
      if (g.parent) continue;
      for (const st of d.sites) {
        const l = this._decorKeys.get(st.key)?.filter(([x, z]) => x !== st.x || z !== st.z);
        if (l?.length) this._decorKeys.set(st.key, l); else this._decorKeys.delete(st.key);
      }
      for (const im of d.root.children) im.dispose();
      this.decorGroup.remove(d.root);
      this._decor.delete(g);
    }
  }

  _applyStd(std, force) {
    const ud = std.userData;
    const led = LOOKS.pbr.led;
    if (!ud.lookBase) {
      ud.lookBase = {
        envMap: std.envMap, envMapIntensity: std.envMapIntensity,
        roughness: std.roughness, emissiveIntensity: std.emissiveIntensity, color: std.color.clone(),
      };
      const pitch = ledPitch(std.name, led);
      if (pitch && std.emissiveMap) ledHook(std, pitch, led);
      if (ud.skinned) rimHook(std);
      specHook(std);
      poolHook(std);
      if (FLOOR.test(std.name || '')) patchFloor(std);
      ud.lookHooks = { led: pitch && std.emissiveMap ? pitch : 0, rim: !!ud.skinned, bias: depthBias(std, ud.skinned) };
      setBias(std, ud.lookHooks.bias);
    }
    if (ud.look === this.id && !force) return;
    ud.look = this.id;
    const b = ud.lookBase, L = this.cfg;
    std.envMap = b.envMap && ({ night: this.nightEnv, day: this.dayEnv, airport: this.airportEnv, hall: this.hallEnv })[L.env] || b.envMap;
    std.envMapIntensity = b.envMapIntensity * (L.envScale ?? 1);
    std.roughness = L.floorRoughness && FLOOR.test(std.name) ? b.roughness * L.floorRoughness : b.roughness;
    std.emissiveIntensity = b.emissiveIntensity * boostOf(std.name, L.emissiveBoost);
    const tint = tintOf(std.name, L.tint); // a factor, or linear [r, g, b] multipliers
    if (Array.isArray(tint)) std.color.copy(b.color).multiply(_tintCol.setRGB(...tint));
    else std.color.copy(b.color).multiplyScalar(tint);
  }

  _toonOf(std) {
    const ud = std.userData;
    if (ud.toon) {
      ud.toon.gradientMap = this._gradient;
      return ud.toon;
    }
    // normal maps are dropped: their noise breaks the cel bands into speckle
    const t = new THREE.MeshToonMaterial({
      name: std.name, color: (ud.lookBase?.color ?? std.color).clone(), map: std.map, gradientMap: this._gradient,
      aoMap: std.aoMap, aoMapIntensity: std.aoMapIntensity,
      emissive: std.emissive.clone(), emissiveMap: std.emissiveMap, emissiveIntensity: std.emissiveIntensity,
      alphaMap: std.alphaMap, alphaTest: std.alphaTest, alphaToCoverage: std.alphaToCoverage,
      transparent: std.transparent, opacity: std.opacity, depthWrite: std.depthWrite,
      side: std.side, fog: std.fog, vertexColors: std.vertexColors,
    });
    if (std.flatShading) t.flatShading = true;
    setBias(t, ud.lookHooks.bias);
    if (t.aoMap) aoDirect(t);
    if (ud.lookHooks.led) ledHook(t, ud.lookHooks.led, LOOKS.pbr.led);
    if (ud.lookHooks.rim) rimHook(t);
    poolHook(t);
    ud.toon = t;
    this._toonPairs.push([std, t]);
    return t;
  }

  // Keep the `count` candidates nearest the focus lit; lights fade in and out on reassignment.
  _updatePools(dt) {
    const P = this.cfg.pools;
    this._poolT -= dt;
    if (this._poolT <= 0) {
      this._poolT = POOL_EVERY;
      const near = [];
      const lists = [...this._clusters.values()];
      if (this.cfg.decor?.lines) for (const d of this._decor.values()) lists.push(d.cands);
      for (const list of lists) {
        for (const c of list) {
          if (!c.group.visible) continue;
          const d = c.position.distanceTo(this.focus);
          if (d <= P.range_m) near.push({ c, d });
        }
      }
      near.sort((p, q) => p.d - q.d);
      const want = new Set(near.slice(0, P.count).map((e) => e.c));
      for (const s of this.slots) if (s.cand) s.target = want.has(s.cand) ? 1 : 0;
      const held = new Set(this.slots.filter((s) => s.cand).map((s) => s.cand));
      for (const c of want) {
        if (held.has(c)) continue;
        const s = this.slots.find((x) => !x.cand && x.light.visible);
        if (!s) break;
        s.cand = c; s.level = 0; s.target = 1;
        s.light.position.copy(c.position);
        // decor_m: a fixture's pool light hangs this far above the floor (lower = a tighter, brighter pool)
        if (P.decor_m != null && c.floor != null) s.light.position.y = c.floor + P.decor_m;
        s.light.color.copy(c.color);
        s.gain = 1;
        if (this._poolTint) { // warm-white for lamps / fixtures / screens, cyan for the LED lines
          const cool = c.color.b > c.color.r * 1.2;
          s.light.color.copy(cool ? this._poolTint.cool : this._poolTint.warm);
          s.gain = cool ? this._poolTint.coolGain : 1;
        }
        // high (T-016): pools hung more than high.above_m over the focus (the +9.6 / +12.6 m ceiling fixtures) reach
        // the floor with their own wider range and power; the low ones (counter, stall, pod) keep distance_m / intensity
        const hi = P.high && s.light.position.y - this.focus.y > P.high.above_m;
        s.light.distance = hi ? P.high.distance_m : P.distance_m;
        s.power = hi ? P.high.intensity : P.intensity;
      }
    }
    for (const s of this.slots) {
      if (!s.cand) { s.light.intensity = 0; continue; }
      s.level += Math.sign(s.target - s.level) * Math.min(Math.abs(s.target - s.level), POOL_FADE * dt);
      if (s.target === 0 && s.level <= 0) { s.cand = null; s.light.intensity = 0; continue; }
      s.light.intensity = (s.power ?? P.intensity) * s.cand.strength * s.level * (s.gain ?? 1);
    }
  }
}
