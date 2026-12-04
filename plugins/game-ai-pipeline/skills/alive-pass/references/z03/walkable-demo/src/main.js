// Central City walkable demo: entry point.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { PLAYER, CAMERA, CHARACTER } from './config.js';
import { Level } from './level.js';
import { Player } from './player.js';
import { Character } from './character.js';
import { Npcs } from './npcs.js';
import { ThirdPersonCamera } from './camera.js';
import { Hud } from './hud.js';
import { FlyCamera } from './flycam.js';
import { loadSpawns } from './spawns.js';
import { Looks } from './looks.js';
import { Crowd } from './crowd.js';
import { Air } from './fx.js';

const canvas = document.getElementById('view');
// Reversed depth (where EXT_clip_control exists): with the looks' float depth buffer it keeps
// mm-scale gaps apart at a distance, so flush trim and strips don't z-fight (see DEPTH_BIAS).
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, reversedDepthBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9fb3c4);
scene.fog = new THREE.Fog(0x9fb3c4, 150, 900);
const hemi = new THREE.HemisphereLight(0xe8eef5, 0x4a4640, 1.4);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff2dd, 1.6);
sun.position.set(-0.4, 1, 0.3);
scene.add(sun);

const camera = new THREE.PerspectiveCamera(CAMERA.fov, window.innerWidth / window.innerHeight, CAMERA.near, CAMERA.far);

const level = new Level(scene);
// Environment reflections for the textured art-pass materials only (greybox materials keep none).
const pmrem = new THREE.PMREMGenerator(renderer);
level.envMap = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
level.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
// Lighting looks (pbr / toon night neon, original day) and their post chain; ?look= picks one.
const looks = new Looks(renderer, scene, camera, level, { hemi, key: sun });
looks.set(new URLSearchParams(location.search).get('look') || 'default');
const player = new Player(scene, level, PLAYER);
const character = new Character(CHARACTER);
const npcs = new Npcs(scene, level);
const crowd = new Crowd(scene, level, looks);
const cam = new ThirdPersonCamera(camera, canvas, level, CAMERA);
const fly = new FlyCamera(camera, cam);
let mode = 'walk'; // 'walk' | 'overview'
let walkView = null;

// keyboard (event.code so layouts do not matter)
const keys = new Set();
const onKey = (down) => (e) => {
  if (e.target && (e.target.tagName === 'SELECT' || e.target.tagName === 'INPUT')) return;
  if (down) {
    if (e.code === 'Space' && !keys.has('Space')) player.input.jump = true;
    if (e.code === 'KeyR' && !keys.has('KeyR')) respawn();
    if (e.code === 'KeyH' && !keys.has('KeyH')) hud?.toggle();
    if (e.code === 'KeyO' && !keys.has('KeyO')) setMode(mode === 'walk' ? 'overview' : 'walk');
    keys.add(e.code);
    if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
  } else {
    keys.delete(e.code);
  }
};
window.addEventListener('keydown', onKey(true));
window.addEventListener('keyup', onKey(false));
window.addEventListener('blur', () => keys.clear());

// Wet floor reflections (src/reflect.js): the billboard crowd's reflection hook (reflectables / setReflection).
looks.reflect.addSource(crowd);

// Air (src/fx.js, T-015): steam, light cones, dust and haze in looks with LOOKS.<id>.fx.air; ?fx=0 leaves it
// out entirely, ?fxsoft=0 draws the steam with a hard depth test (soft-particle comparison shots).
const qa = new URLSearchParams(location.search);
const air = qa.get('fx') === '0' ? null : new Air(camera, level, looks, { soft: qa.get('fxsoft') !== '0' });
if (air) looks.attachAir(air);

function readInput() {
  const k = (c) => (keys.has(c) ? 1 : 0);
  player.input.forward = k('KeyW') + k('ArrowUp') - k('KeyS') - k('ArrowDown');
  player.input.right = k('KeyD') + k('ArrowRight') - k('KeyA') - k('ArrowLeft');
  player.input.forward = Math.max(-1, Math.min(1, player.input.forward));
  player.input.right = Math.max(-1, Math.min(1, player.input.right));
  player.input.run = keys.has('ShiftLeft') || keys.has('ShiftRight');
  player.input.up = k('KeyE') - k('KeyQ');
}

// Overview (free-fly) mode: the player sim pauses, streaming follows the camera.
function setMode(m) {
  if (m === mode) return;
  if (m === 'overview') {
    walkView = { yaw: cam.yaw, pitch: cam.pitch };
    fly.home();
  } else {
    if (walkView) { cam.yaw = walkView.yaw; cam.pitch = walkView.pitch; }
    cam.update(0, player.position, true);
  }
  mode = m;
  looks.setMode(m);
  player.input.jump = false;
  hud?.setMode(m);
}

let spawns = [];
let currentSpawn = null;
let hud = null;

// Radius (m) around a spawn that must be loaded before the player is placed; the
// rest of the 250 m load radius streams in afterwards.
const SPAWN_READY_RADIUS = 30;

// id: a spawn id ('05:X-D', 'link:F') or a zone id ('05' = that zone's default point).
async function spawnAt(id) {
  const s = spawns.find((p) => p.id === id) || spawns.find((p) => p.zone === id && p.default) || spawns[0];
  currentSpawn = s;
  hud?.select(s.id);
  await teleport(s.position, THREE.MathUtils.degToRad(s.yaw_deg ?? 0));
  return s;
}

// Place the player at [x, floor y, z] facing yaw (radians, atan2(dx, dz)).
async function teleport(pos, yaw = 0) {
  if (mode !== 'walk') setMode('walk');
  const [x, y, z] = pos;
  await level.ensureAround(x, z, SPAWN_READY_RADIUS);
  player.spawn(new THREE.Vector3(x, y, z), yaw);
  character.reset();
  // camera behind the nose: player faces atan2(vx, vz) = yaw  =>  camera yaw = yaw + PI
  cam.yaw = yaw + Math.PI;
  cam.setPitch(THREE.MathUtils.degToRad(CAMERA.startPitchDeg));
  cam.update(0, player.position, true);
  return player.position.clone();
}
function respawn() { if (currentSpawn) spawnAt(currentSpawn.id); }

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  looks.setSize(window.innerWidth, window.innerHeight);
});

async function start() {
  const q0 = new URLSearchParams(location.search);
  // The character streams in beside the level; the capsule shows until it is ready.
  demo.characterReady = q0.get('capsule') === '1'
    ? Promise.resolve(null)
    : character.load(player.mesh, { envMap: level.envMap })
      .then(() => { player.setCapsuleVisible(false); return character; })
      .catch((err) => { console.warn('character failed to load, keeping the capsule:', err); return null; });
  // Ambient NPCs (public/npcs.json) also stream in beside the level; off with ?npcs=0.
  demo.npcsReady = q0.get('npcs') === '0'
    ? Promise.resolve(null)
    : npcs.load('/npcs.json', { envMap: level.envMap, envMapIntensity: CHARACTER.envMapIntensity })
      .catch((err) => { console.warn('NPCs failed to load:', err); return null; });
  // Billboard crowd (public/crowd.json + public/crowd/ atlas); off with ?crowd=0.
  demo.crowdReady = q0.get('crowd') === '0'
    ? Promise.resolve(null)
    : crowd.load().catch((err) => { console.warn('crowd failed to load:', err); return null; });
  await level.init('/levels.json', { greybox: q0.get('greybox') === '1' });
  spawns = await loadSpawns(level.manifestUrl || '/city/blender/export/manifest.json');
  hud = new Hud(document.getElementById('hud'), {
    spawns,
    onSpawn: (id) => spawnAt(id),
    onOverview: (v) => setMode(v ? 'overview' : 'walk'),
    onRoof: (v) => level.setRoofVisible(v),
    onColliders: (v) => level.setDebugColliders(v),
    onDoors: (v) => level.setDoorsVisible(v),
    looks: looks.list,
    look: looks.id,
    fx: looks.fx,
    onLook: (id) => { looks.set(id); hud.setLook(looks.id, looks.fx); },
    onFx: (k, v) => { looks.setFx(k, v); hud.setLook(looks.id, looks.fx); },
  });
  const q = new URLSearchParams(location.search);
  await spawnAt(q.get('spawn') || spawns[0].id);
  if (q.get('mode') === 'overview') setMode('overview');
  await demo.crowdReady;
  document.getElementById('loading').classList.add('hidden');

  const timer = new THREE.Timer();
  timer.connect(document); // resets the delta after the tab was hidden
  renderer.setAnimationLoop((t) => {
    timer.update(t);
    frame(Math.min(timer.getDelta(), 0.1));
    looks.render();
  });
}

let zoneT = 0;
const _focus = new THREE.Vector3();
// One simulation frame; shared by the render loop and __demo.advance().
function frame(dt) {
  readInput();
  if (mode === 'walk') {
    player.update(dt, cam.yaw);
    npcs.collide(player);
    npcs.update(dt, player);
    character.update(dt, player);
    level.update(player.position);
    cam.update(dt, player.position);
    const opacity = cam.distance < 1.0 ? 0.35 : 1;
    player.setOpacity(opacity);
    character.setOpacity(opacity);
  } else {
    fly.update(dt, player.input);
    level.update(fly.focus(_focus));
  }
  crowd.update(dt, camera, mode === 'walk' ? player : null);
  looks.update(dt, mode === 'walk' ? player.position : fly.focus(_focus));
  zoneT += dt;
  if (zoneT > 0.25 || demo.zone === undefined) { demo.zone = level.zoneAt(player.position.x, player.position.z); zoneT = 0; }
  demo.time += dt;
  hud.update(dt, {
    player, cam, zone: demo.zone, mode, fly, anim: character.loaded ? character.state : null,
    parts: `${level.colliders.length}/${level.parts.length} loaded`,
    crowd: crowd.mesh ? `${crowd.count} (${crowd.drawn} drawn)` : 'off',
  });
}

// Advance the simulation by `seconds` in fixed steps (works in hidden tabs,
// where requestAnimationFrame is paused). onStep(t) is called after each step.
function advance(seconds, fps = 60, onStep = null) {
  const n = Math.round(seconds * fps);
  for (let i = 0; i < n; i++) { frame(1 / fps); if (onStep) onStep((i + 1) / fps); }
  looks.render();
  return player.position.clone();
}

// Debug / test surface. Positions are live THREE.Vector3 objects.
const demo = {
  THREE, scene, renderer, camera, level, player, character, npcs, crowd, cam, keys, looks, air,
  characterReady: null, // promise: the Character once loaded, or null (capsule only)
  npcsReady: null,      // promise: the Npcs once loaded, or null (?npcs=0 or a load failure)
  crowdReady: null,     // promise: the Crowd once loaded, or null (?crowd=0 or a load failure)
  get spawns() { return spawns; },
  zone: undefined,
  time: 0,
  advance,
  press: (code) => { keys.add(code); if (code === 'Space') player.input.jump = true; },
  release: (code) => keys.delete(code),
  spawn: (id) => spawnAt(id),
  teleport: (pos, yaw) => teleport(pos, yaw),
  fly,
  get mode() { return mode; },
  setMode: (m) => setMode(m),
  // Wait until every part inside the load radius of the current focus is loaded.
  settle: async () => {
    const f = mode === 'walk' ? player.position : fly.focus(_focus);
    level.update(f);
    await level.ensureAround(f.x, f.z);
  },
  // Render one frame and return the canvas as a PNG Blob (for screenshots).
  snapshot: () => { looks.render(); return new Promise((r) => renderer.domElement.toBlob(r, 'image/png')); },
  fps: () => hud.fps,
  cameraCheck: () => cam.check(),
  ready: false,
};
window.__demo = demo;

start().then(() => { demo.ready = true; }).catch((err) => {
  console.error(err);
  document.getElementById('loading').textContent = `Failed to start: ${err.message}`;
});
