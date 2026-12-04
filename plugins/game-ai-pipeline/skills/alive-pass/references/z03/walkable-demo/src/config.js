// Player and camera numbers. The body numbers come straight from
// master/master.json -> build.player (bundled at build time by Vite);
// the rest are demo tuning values derived from them.
import { build, zones as masterZones } from '../../master/master.json';

const P = build.player;

// Gravity chosen so a running jump on flat ground clears exactly jump_gap_m:
//   airtime t = jump_gap / run_speed, peak h = g t^2 / 8  =>  g = 8 h / t^2
const RUN_SPEED = 4.0;
const AIRTIME = P.jump_gap_m / RUN_SPEED;
const GRAVITY = (8 * P.jump_up_m) / (AIRTIME * AIRTIME);

export const PLAYER = {
  height: P.height_m,            // 1.75
  radius: P.radius_m,            // 0.35
  eye: P.eye_m,                  // 1.6
  stepMax: P.step_max_m,         // 0.3
  slopeMaxDeg: P.slope_max_deg,  // 35
  jumpUp: P.jump_up_m,           // 1.0
  jumpGap: P.jump_gap_m,         // 2.5
  walkSpeed: 1.6,
  runSpeed: RUN_SPEED,
  gravity: GRAVITY,              // ~20.5 m/s^2
  jumpSpeed: Math.sqrt(2 * GRAVITY * P.jump_up_m),
  groundAccel: 14,               // m/s^2 toward target speed on the ground
  airAccel: 3,                   // reduced control in the air
  turnTime: 0.09,                // s, facing eases toward the move direction (~0.3 s for a U-turn)
  substeps: 5,
  maxFallSpeed: 40,
  skin: 0.02,                    // contact tolerance for "touching the ground"
};

export const CAMERA = {
  boom: 3.5,                     // metres behind the eye point
  eye: P.eye_m,                  // boom pivot height above the feet
  fov: 65,
  near: 0.05,
  far: 2500,
  minPitchDeg: -70,
  maxPitchDeg: 60,
  startPitchDeg: -12,
  wallMargin: 0.2,               // keep this far off any surface
  probeRadius: 0.15,             // spread of the extra near-plane rays
  minDistance: 0.35,
  mouseSensitivity: 0.0035,
  returnSpeed: 4,                // m/s the boom extends again after a pull-in
};

// Player character drawn over the capsule (src/character.js). Clip ground speeds are the
// planted-foot speeds of the in-place Unity clips (Walk ~1.1 m/s, Run ~2.0 m/s); walk and
// run play at speed / clipSpeed, clamped to minRate..maxRate.
export const CHARACTER = {
  url: '/city/blender/export/characters/fah.glb',
  scale: 1,                      // model's own size: 1.60 m to the top of the hair bun
  walkClipSpeed: 1.1,
  runClipSpeed: 2.0,
  minRate: 0.6,
  maxRate: 1.6,                  // the 4 m/s run would need 2x; past 1.6x it looks frantic
  idleBelow: 0.15,               // m/s
  blendTime: 0.12,               // s, weight easing time constant
  jumpTakeoffSpeed: 1.0,         // m/s upward on leaving the ground = a jump, else a fall
  fallAfter: 0.15,               // s in the air before a fall (not a jump) shows the air pose
  envMapIntensity: 0.5,
};

export const ZONES =masterZones.map((z) => {
  let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
  for (const [x, y] of z.polygon) {
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minZ = Math.min(minZ, y); maxZ = Math.max(maxZ, y);
  }
  return { id: z.id, slug: z.slug, name: z.name, polygon: z.polygon, bounds: { minX, maxX, minZ, maxZ } };
});

export const MECH = P.mech; // for later tickets (exo-suit controller)

// Depth bias against z-fighting (src/looks.js, every look). The zone 03 art pass models plates,
// floor LED strips, tactile and paint lines flush with (or 3-4 mm over) the floor, LED strips flush
// with their panels and trim flush with white prop shells; and the neighbouring greybox zones
// overlap its floor at the borders. At a distance the depth buffer can't separate these and they
// flicker. Materials whose name contains a `back` key are pushed back by that many steps of
// `units` depth units (+ `factor` x the depth slope); emissive materials are pulled forward one
// step. So greybox gives way to art, and overlays win over the floors and shells they sit on.
export const DEPTH_BIAS = {
  back: { GB_: 2, floor_rubber: 1, floor_vest: 1, vinyl_grey: 1, shell_white: 1 },
  factor: 1, units: 4,
};

// Wet floor reflections (src/reflect.js, T-006): a planar mirror of the scene across y = plane_y drawn
// into the floor materials (looks.js FLOOR set) that lie flat within band_m [full, none] of the plane.
// The pass runs only while the focus is inside zone `zone`'s bounds + margin_m and that floor is in view;
// it renders at `scale` x the canvas into a half-float target with `levels` blur levels, clipped
// clip_m above the plane. Per-look strength etc. are in LOOKS.<id>.reflect (null = off).
export const REFLECT = {
  zone: '03', margin_m: 12,
  plane_y: 0, clip_m: 0.02, band_m: [0.03, 0.1],
  scale: 0.5, levels: 5,
};

// Lighting looks (src/looks.js), picked in the HUD or with
// ?look=hall|bright|brightToon|airport|indoor|pbr|toon|original.
// original: the daylight blockout lighting, rendered straight to the canvas as before.
// bright / brightToon: stylized high-key daylight after Apex Legends (pbr) and Super Mecha
// Champions (toon): warm sun, sky-blue fill with a warm bounce, airy blue haze, saturated grade.
// airport: indoor, no sun, an airport terminal at night: even neutral-white light from above, lit
// ceilings, rows of hanging linear fixtures (`decor`) that join the light pools, a polished floor
// reflecting them and dark-blue night outside. Dim enough that the LED fittings still glow.
// indoor: the same light without the fixtures (the pools come from the emissive fittings only).
// pbr / toon: a night, neon mood after the Astral Chain reference: dim blue ambient, light pools
// from the emissive fittings, glossy floors (pbr) or cel bands + ink lines (toon).
// shading: 'pbr' keeps the standard materials, 'toon' swaps in cel-shaded twins.
// fx are the defaults of the HUD toggles: bloom (HDR above `threshold` glows; `knee` softens the
// cut, `scatter` 0..1 widens it), led (dot-matrix pixels on screens / board / signs), grade (split
// tone, vignette, grain, fringe) and ink (outlines from the depth buffer; pixels brighter than
// `skip` get none). specAA 0..1 widens highlights on fine normal detail (no floor sparkle).
// tint: albedo multipliers by material-name substring (hall darkens the roof deck into a void).
// floorDiffuse: linear rgb multipliers on the FLOOR materials' diffuse light only (hemi, key, pools; not specular).
// poolTint: pool light colour by the fitting's hue (cyan for blue-green fittings, else warm);
// pools.decor_m: a fixture's pool light hangs this far above the floor (tighter, brighter pools).
// pools.near_m: surfaces nearer a pool point than this are lit as if this far (no hot spot on the fitting's own panel).
// pools.high { above_m, distance_m, intensity }: pools more than above_m over the focus use this range and power.
// env: reflection map ('night' | 'airport' | 'hall' | 'day' | 'room').
// Colours are sRGB hex.
const NIGHT = {
  sky: [0x04060d, 0x1a1d3a],            // zenith, horizon
  fog: { color: 0x10162b, walk: [25, 300], overview: [600, 3200] },
  env: 'night',
  // emissive multipliers by material-name substring; the original look keeps 1
  emissiveBoost: { led_turq: 1.8, beacon_amber: 1.6, signs: 1.5, screens: 1.4, board_face: 1.3, lamp_white: 1.2 },
  // point lights placed on clusters of emissive geometry, nearest `count` to the player
  pools: { count: 10, range_m: 70, cell_m: 5, spacing_m: 7, distance_m: 12, intensity: 5, lift_m: 0.6 },
  led: { pitch: { screens: 4, board_face: 3, signs: 4 }, dark: 0.12, gain: 2.4 }, // pitch: texels per LED
};

// stylized day, shared by the two bright looks
const DAY = {
  sky: [0x2a78e4, 0xbfe2ff],
  fog: { color: 0xb8d8f2, walk: [40, 420], overview: [1200, 5000] },
  hemi: { sky: 0xd2e6ff, ground: 0xd6c6b0, intensity: 1.8 },     // cool sky fill, warm floor bounce
  key: { color: 0xfff0d8, intensity: 2.8, dir: [-0.45, 1, 0.35] },
  env: 'day',
  emissiveBoost: { led_turq: 1.5, beacon_amber: 1.4, signs: 1.3, screens: 1.3, board_face: 1.2, lamp_white: 1.0 },
  pools: null,
  toneMapping: 'neutral',
  specAA: 1,
};

// indoor terminal light at night, shared by airport (with hanging fixtures) and indoor (without)
const INDOOR = {
  ...NIGHT,
  shading: 'pbr',
  specAA: 1,
  sky: [0x050b1a, 0x14284a],            // night outside the glazing
  fog: { color: 0x1a2232, walk: [40, 380], overview: [800, 3600] },
  env: 'airport',
  hemi: { sky: 0xd8e2f0, ground: 0x9c958a, intensity: 0.9 },   // bright floor bounce lights the ceilings
  key: { color: 0xf4f7ff, intensity: 1.1, dir: [0.05, 1, 0.08] }, // the downlight field, near vertical
  toneMapping: 'neutral', exposure: 1.0, envScale: 1.2,
  floorRoughness: 0.5,                 // polished floor: reflects the lights
  rim: 0.06, rimColor: 0xeaf4ff, charLift: 0.03,
  pools: { ...NIGHT.pools, count: 12, intensity: 4 },
  bloom: { strength: 1.0, scatter: 0.65, threshold: 1.4, knee: 0.8 },
  grade: { shadow: 0x2c3a5a, high: 0xfff4e6, split: 0.04, lift: 0.02, sat: 1.08, contrast: 1.05, vignette: 0.2, grain: 0.01, fringe: 0.001 },
  fx: { bloom: true, led: true, grade: true, ink: false },
  // wet floor reflections (src/reflect.js, REFLECT): strength x the water film (Schlick, F0 f0, sharp at
  // coat_lod) where the floor's wetness map is above wet_edge [start, full]; base 0..1 of the
  // material's own glossy reflection replaced by the mirror image, blurred blur x roughness levels;
  // streak: the sheen's vertical stretch (screen uv per unit roughness); other: wetness of floors
  // without a map; distort: normal-map ripple (screen uv per unit); gain x image.
  reflect: { strength: 1.0, f0: 0.04, coat_lod: 0.4, wet_edge: [0.1, 0.7], base: 0.8, blur: 10, streak: 0.15, other: 0.15, distort: 0.03, gain: 1 },
};

// hanging linear fixtures, shared by airport (cool white) and hall (warm white); see LOOKS.airport.decor
const LINES = { walls: /wall/i, turn_deg: 0, row_m: 6, pitch_m: 6, bar_m: 5, height_m: 7, clear_m: 1.8, min_ceiling_m: 6, floor_y: 0, color: 0xf2f6ff, glow: 6, strength: 2 };

// Air (src/fx.js, T-015; LOOKS.<id>.fx.air, null / absent = off; ?fx=0 skips it entirely): drawn by one
// pass after the scene into a `scale` x canvas target, then laid over the scene with the haze.
// steam: soft particles from every glTF anchor with extras.fx = 'steam' (kind = extras.kind, default 'pot';
//   radius = extras.radius_m; direction = extras.dir or the anchor's up axis). A pot's plume rises to the
//   roof over it (raycast), runs under it to the nearest open edge and a second plume rises free from there
//   (`spill` x density); a vent's leaves along its direction for jet_m, then rises. Per kind: count
//   particles, life s, speed m/s (slowing to rest), size (x radius) and grow (m per m travelled), spread
//   (sideways m per m), density (peak alpha). soft_m: depth fade where a puff meets geometry; near_m: fade
//   at the camera; range_m: emitters farther away are off. light: the puffs' colour from the look
//   (hemisphere x ambient + key x key + pool lights x pool + fixtures within lamp_m x lamp) x gain, max.
// cones: additive light shafts under down-facing emissive fixtures (looks.js emissiveSpots: patches of
//   `materials` no wider than max_m): half-angle tan[0] for fixtures more than high_m over the floor
//   (x high_gain: faint shafts from the roof downlights), tan[1] below (pendants, soffit spots); boost: x
//   intensity by material-name substring (the warm counter pendants); brightest
//   where the shaft faces the camera, faded at its edges, along its axis, where it meets geometry (soft_m),
//   near the camera (near_m) and between fade_m camera distances; the `count` nearest are drawn.
// dust: `count` motes (mote_m wide) in a box_m box ahead of the camera, lit only inside the `cones` nearest
//   light cones (at their full fixture power, so the faint roof shafts still light motes) x intensity.
// haze: depth haze over the scene, max x (1 - exp(-density x (d - start_m))), x (1 + height x y / 16 m).
const AIR = {
  scale: 0.5,
  steam: {
    soft_m: 0.35, near_m: [0.25, 1.0], range_m: 90,
    light: { ambient: 0.35, key: 0.25, pool: 0.05, lamp: 0.2, lamp_m: 3.5, gain: 1.0, max: 2 },
    wind: [0.05, 0.03],
    kinds: {
      pot: { count: 32, life: 5, speed: 0.9, size: 2.2, grow: 0.35, spread: 0.15, density: 0.3, spill: 1.7, jet_m: 0 },
      vent: { count: 16, life: 7, speed: 0.4, size: 1.6, grow: 0.28, spread: 0.1, density: 0.2, jet_m: 0.35, radius_m: 0.12 },
    },
  },
  cones: {
    materials: /lamp_white|lamp_warm/, cell_m: 0.25, max_m: 0.9, min_area_m2: 0.004,
    tan: [0.16, 0.5], high_m: 6, high_gain: 0.08, max_len_m: 18,
    intensity: 0.06, boost: { lamp_warm: 2.2 }, soft_m: 0.8, near_m: [0.5, 2.5], fade_m: [35, 70], count: 160,
  },
  dust: { count: 8000, box_m: 12, mote_m: 0.01, intensity: 4, cones: 16 },
  haze: { color: 0x57534d, gain: 1.0, density: 0.012, start_m: 4, max: 0.15, height: 0.5 },
};

export const LOOKS = {
  default: 'hall',
  // hall: the zone 03 concept views (images/z03-concept-view1/2): indoor at night, warm-white
  // downlights and linear fixtures over a dark floor, warm light pools, cyan LED accents, a dark
  // ceiling void, mild warm haze in depth, strong bloom on the Board's light bar, high contrast.
  hall: {
    ...INDOOR,
    label: 'Hall (PBR, concept night)',
    sky: [0x05070c, 0x10141c],
    fog: { color: 0x57534d, walk: [30, 300], overview: [800, 3600] },  // warm grey haze from 30 m
    hemi: { sky: 0x8098c8, ground: 0x40342a, intensity: 2.1 },        // cool from above (floor), dim warm bounce up into the ceiling; 1.6 -> 2.1 for the darker steel floor (D T-005.3)
    key: { color: 0xffd4aa, intensity: 1.3, dir: [0.15, 1, 0.2] },    // ~3800 K downlight field
    env: 'hall', exposure: 1.8, envScale: 1.6, floorRoughness: 0.35,  // exposure 1.7 -> 1.8 (T-016 luma band)
    // x albedo; the roof deck is dark in the model itself since T-009 (was roof_deck 0.32); T-016: the steel floor a
    // little blue so its metal sheen mirrors warm light as neutral grey (the water film keeps the warm highlights)
    tint: { ceiling_panels: 0.45, floor_rubber: [0.9, 0.97, 1.1], floor_vest: [0.9, 0.97, 1.1] },
    emissiveBoost: { led_turq: 2.0, beacon_amber: 1.6, signs: 1.6, screens: 1.4, board_face: 1.4, lamp_white: 2.2 },
    // near_m (T-016): a pool's falloff treats surfaces nearer than this as this far, so the fitting's own fascia /
    // canopy / glass right beside the pool point gets no hot spot (Permit Counter window 3 glyph pool, waiting pod)
    // high (T-016, the T-009 "wider pools" option): pools hung more than above_m over the player (the modelled
    // +9.6 / +12.6 m ceiling fixtures) get their own range and power so they reach the floor; low ones keep 7 / 22
    pools: { ...NIGHT.pools, count: 16, distance_m: 7, intensity: 22, decor_m: 2.4, near_m: 1.5,
      high: { above_m: 6, distance_m: 13, intensity: 90 } },
    poolTint: { warm: 0xffcc98, cool: 0x2fd8f0, coolGain: 0.4 },      // pool colour by the fitting's hue; cyan 0.6 -> 0.4 (T-016)
    // generated warm linear fixtures in every zone but 03, whose ceiling fixtures are modelled (T-009 a03_ceil_led /
    // _down); zones_off: zone ids (levels.json part.zone) that get no generated fixtures (T-016)
    decor: { lines: { ...LINES, color: 0xffe2c0, glow: 2 }, zones_off: ['03'] },
    floorDiffuse: [1.5, 1.7, 2.0],                                     // T-016: lit blue-grey steel; only reflected lights stay warm (src/reflect.js)
    bloom: { strength: 1.3, scatter: 0.7, threshold: 1.1, knee: 0.8 },
    grade: { shadow: 0x1c2638, high: 0xfff0dc, split: 0.05, lift: 0.01, sat: 1.1, contrast: 1.12, vignette: 0.24, grain: 0.012, fringe: 0.001 },
    reflect: { ...INDOOR.reflect, strength: 1.4, base: 0.9 },          // the concept's mirror-wet steel floor
    fx: { ...INDOOR.fx, air: AIR },                                    // T-015 steam, light cones, dust, haze (src/fx.js)
  },
  original: {
    label: 'Original (day blockout)',
    background: 0x9fb3c4,
    fog: { color: 0x9fb3c4, walk: [150, 900], overview: [1500, 4000] },
    hemi: { sky: 0xe8eef5, ground: 0x4a4640, intensity: 1.4 },
    key: { color: 0xfff2dd, intensity: 1.6, dir: [-0.4, 1, 0.3] },
    toneMapping: 'none', exposure: 1, env: 'room', envScale: 1,
    pools: null, rim: 0, shading: 'pbr',
    fx: { bloom: false, led: false, grade: false, ink: false },
  },
  bright: {
    ...DAY,
    label: 'Bright (PBR, Apex-style day)',
    shading: 'pbr',
    exposure: 1.0, envScale: 1.8,
    rim: 0.08, rimColor: 0xfff4e0, charLift: 0.03,
    bloom: { strength: 0.35, scatter: 0.65, threshold: 2.2, knee: 1.0 },
    grade: { shadow: 0x6a88c0, high: 0xffd2a4, split: 0.06, lift: 0.035, sat: 1.25, satDark: 0.85, contrast: 1.04, vignette: 0.16, grain: 0.012, fringe: 0.0012 },
    fx: { bloom: true, led: true, grade: true, ink: false },
  },
  brightToon: {
    ...DAY,
    label: 'Bright toon (Super Mecha Champions-style)',
    shading: 'toon',
    hemi: { sky: 0xdaecff, ground: 0xe2d4c2, intensity: 2.3 },
    key: { color: 0xfff8ee, intensity: 2.4, dir: [-0.45, 1, 0.35] },
    exposure: 1.0, envScale: 0,
    bands: [0.62, 1.0],                  // two flat tones, a light shadow side
    rim: 0.3, rimColor: 0xffffff, charLift: 0.06,
    bloom: { strength: 0.3, scatter: 0.6, threshold: 2.4, knee: 1.0 },
    grade: { shadow: 0x7a8ad8, high: 0xfff6ea, split: 0.08, lift: 0.07, sat: 1.32, satDark: 0.85, contrast: 1.02, vignette: 0.12, grain: 0, fringe: 0 },
    ink: { color: 0x26203f, strength: 0.75, crease: 0.0006, silhouette: 0.02, thickness: 1.5, fade_m: [40, 160], skip: [8, 16] },
    fx: { bloom: true, led: true, grade: true, ink: true },
  },
  pbr: {
    ...NIGHT,
    label: 'Night (PBR, neon)',
    shading: 'pbr',
    specAA: 1,
    hemi: { sky: 0x34446e, ground: 0x120e1a, intensity: 0.9 },
    key: { color: 0x9db2ff, intensity: 0.2, dir: [0.25, 1, 0.15] },
    toneMapping: 'aces', exposure: 1.1, envScale: 1.0,
    floorRoughness: 0.6,                 // x the material's roughness on floors: wet sheen
    rim: 0.15,                           // fresnel rim on skinned characters
    charLift: 0.06,                      // + this x their albedo, so characters read in the dark
    bloom: { strength: 2.0, scatter: 0.7, threshold: 1.0, knee: 0.8 },
    grade: { shadow: 0x2a3d8f, high: 0xff9fd0, split: 0.08, lift: 0.02, sat: 1.12, contrast: 1.06, vignette: 0.38, grain: 0.03, fringe: 0.0035 },
    fx: { bloom: true, led: true, grade: true, ink: false },
    reflect: { ...INDOOR.reflect, strength: 1.2 },
  },
  airport: {
    ...INDOOR,
    label: 'Airport (PBR, indoor night)',
    decor: {
      // hanging linear fixtures in rows parallel to each part's walls (materials matching `walls`;
      // turn_deg rotates the rows):
      // bar_m long every pitch_m along a row, rows row_m apart, height_m above floor_y; only over
      // open floor (clear_m around head height) under a ceiling at least min_ceiling_m up.
      // Each bar is a pool candidate of `strength`.
      lines: LINES,
    },
  },
  indoor: {
    ...INDOOR,
    label: 'Indoor (PBR, airport light, no fixtures)',
    // a little more light from above and below for the missing fixtures, to match airport's brightness
    hemi: { ...INDOOR.hemi, intensity: 1.0 },
    key: { ...INDOOR.key, intensity: 1.25 },
  },
  toon: {
    ...NIGHT,
    label: 'Night toon (anime, neon)',
    shading: 'toon',
    hemi: { sky: 0x4a5594, ground: 0x2a1838, intensity: 1.0 },
    key: { color: 0xc4d2ff, intensity: 0.5, dir: [0.35, 1, 0.25] },
    toneMapping: 'neutral', exposure: 1.15, envScale: 0,
    bands: [0.42, 0.74, 1.0],            // cel steps of the key / pool lights (dark to lit)
    rim: 0.22,
    charLift: 0.2,
    bloom: { strength: 2.0, scatter: 0.65, threshold: 0.9, knee: 0.8 },
    grade: { shadow: 0x3a3a9a, high: 0xffb8d8, split: 0.1, lift: 0.03, sat: 1.22, contrast: 1.04, vignette: 0.32, grain: 0.02, fringe: 0.003 },
    ink: { color: 0x0b0d1c, strength: 0.9, crease: 0.0006, silhouette: 0.02, thickness: 1.5, fade_m: [45, 140] },
    fx: { bloom: true, led: true, grade: true, ink: true },
  },
};

// Billboard crowd (src/crowd.js, groups in public/crowd.json, atlas in public/crowd/; off with ?crowd=0).
// fade_m: people dither out between these camera distances. light: the per-person tint from the look
// = (hemisphere mid colour x ambient + key x key + pools x pool, inverse-square), capped at max, and
// x feet (at the floor) .. 1 (from feetTop_m up) in the shader. walk.cycle_m: metres per 4-frame
// walk cycle for a 1.75 m person (scaled by height); noMirror: identities whose frames 2/3 are not
// drawn mirrored (one-sided luggage). avoid: walkers sidestep (sidestep_m) when the player is within
// ahead_m in front and side_m across, and stop inside stop_m. shadow: blob under the feet.
// reflection: strength of the faint floor reflection for T-006 (crowd.setReflection / reflectables).
export const CROWD = {
  url: '/crowd.json',
  atlas: '/crowd/crowd_atlas.json',
  fade_m: [70, 80],
  light: { ambient: 0.28, key: 0.12, pool: 0.05, max: 1.0, feet: 0.45, feetTop_m: 1.1 },
  walk: { cycle_m: 1.5, noMirror: ['w04', 'w05', 'w06', 'w09', 'w11'] },
  avoid: { ahead_m: 1.8, side_m: 0.7, stop_m: 0.8, sidestep_m: 0.6 },
  shadow: { radius_m: 0.36, opacity: 0.5, far_m: 40 },
  reflection: { strength: 0.25 },
};
