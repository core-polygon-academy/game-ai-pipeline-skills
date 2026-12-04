// Billboard crowd (zone 03 alive pass, T-008): ~150 people drawn as one InstancedMesh of Y-axis
// billboards from the T-007 sprite atlas (public/crowd/crowd_atlas.{webp,json}), placed by groups in
// public/crowd.json. Decoration only: they stand on the level colliders (one downward ray) but never
// block the player.
//
// Groups (city metres, x = plan x, z = plan y; `y` = the level the group stands on, default 0):
//   queue  people in a line that step forward now and then: the head is served (fades out), the rest
//          walk up one place, a newcomer fades in at the tail.  line [[x,z] head, ... tail], toward [x,z]
//          (what the head faces), count, spacing_m, jitter_m, serve_s [min, max]
//   walk   travellers on a path: loop (closed), pingpong, or fade (fade in at the start, out at the end,
//          then start again as someone new). path, mode, count, speed [min, max] m/s, lane_m (spread
//          across the path), both (half of them walk it the other way). They slow behind each other,
//          and sidestep (sidestep_m, default CROWD.avoid) or stop for the player.
//   stand  idle clusters: center + radius + count (or spots [[x,z,yaw_deg]]), face [x,z] | 'center';
//          a slow sway and an occasional turn.
//   sit    seated people: seats [[x,z,yaw_deg], ...] = the FEET position (in front of the seat), facing.
//   rail   people along a balustrade: line, count, back_m (how far behind the line they stand),
//          side 'left' | 'right' of the line direction, facing across the line.
// Every group: ids (atlas identities, full id or a unique prefix such as "w01"), enabled (default true),
// seed. A person's sprite is chosen per frame: front / back for walkers (by the angle between their
// heading and the camera), front / q34 / back for standing people, front for the seated. Walk frames
// advance with the distance walked; frames 2 and 3 are drawn mirrored (the generated cycle is really two
// poses) except for identities in CROWD.walk.noMirror (asymmetric luggage).
//
// Lighting: a sprite is unlit (MeshBasicMaterial, so the looks leave it alone) and tinted per person
// on the CPU from the current look: hemisphere + key light as the ambient, plus every lit pool light of
// the look (looks.slots) by inverse-square falloff, then darkened toward the feet in the shader.
// A soft blob shadow sits under each standing / walking person; beyond CROWD.fade_m people dither out.
//
// T-006 hook (floor reflections): `crowd.reflectables` lists the meshes a reflection pass should draw,
// and `crowd.setReflection(on, strength)` stores the state (CROWD.reflection) for that pass; the
// billboards face `cameraPosition`, so a mirrored reflection camera sees them correctly.
import * as THREE from 'three';
import { CROWD } from './config.js';

const _o = new THREE.Vector3();
const _d = new THREE.Vector3();
const _down = new THREE.Vector3(0, -1, 0);
const _c = new THREE.Color();
const _amb = new THREE.Color();
const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _s = new THREE.Vector3();
const _frustum = new THREE.Frustum();
const _pv = new THREE.Matrix4();

const rand = (r, [a, b]) => a + (b - a) * r();
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smooth = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };

// Small deterministic PRNG so every load looks the same (mulberry32).
function prng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Polyline helper: arc-length sampling, optional closed loop.
class Path {
  constructor(pts, closed = false) {
    this.p = pts.map(([x, z]) => new THREE.Vector2(x, z));
    if (closed) this.p.push(this.p[0].clone());
    this.closed = closed;
    this.cum = [0];
    for (let i = 1; i < this.p.length; i++) this.cum.push(this.cum[i - 1] + this.p[i].distanceTo(this.p[i - 1]));
    this.length = this.cum[this.cum.length - 1];
  }

  _clampS(s) {
    if (this.closed) return ((s % this.length) + this.length) % this.length;
    return Math.min(this.length, Math.max(0, s));
  }

  at(s, out = new THREE.Vector2()) {
    s = this._clampS(s);
    let i = 1;
    while (i < this.cum.length - 1 && this.cum[i] < s) i++;
    const a = this.p[i - 1], b = this.p[i];
    const seg = this.cum[i] - this.cum[i - 1] || 1;
    return out.copy(a).lerp(b, (s - this.cum[i - 1]) / seg);
  }

  // Unit tangent, smoothed over +-look m so lateral offsets turn round corners instead of jumping.
  tangent(s, look = 1.2, out = new THREE.Vector2()) {
    const a = this.at(s - look, new THREE.Vector2()), b = this.at(s + look, new THREE.Vector2());
    out.subVectors(b, a);
    const l = out.length();
    return l > 1e-6 ? out.multiplyScalar(1 / l) : out.set(1, 0);
  }
}

// Person sprite view by the angle between where they face (yaw) and the camera.
function viewOf(kind, yaw, x, z, cam, prev) {
  const fx = Math.sin(yaw), fz = Math.cos(yaw);
  let cx = cam.x - x, cz = cam.z - z;
  const l = Math.hypot(cx, cz) || 1; cx /= l; cz /= l;
  const dot = fx * cx + fz * cz;           // 1 = faces the camera
  const side = fx * cz - fz * cx;          // > 0: faces image-right (camera's right)
  if (kind === 'walker') {
    // hysteresis so a walker crossing the view does not flicker front / back
    if (prev === 'front' && dot > -0.15) return { view: 'front', flip: false };
    if (prev === 'back' && dot < 0.15) return { view: 'back', flip: false };
    return { view: dot >= 0 ? 'front' : 'back', flip: false };
  }
  if (kind === 'seated') return { view: 'front', flip: false };
  if (dot > 0.77) return { view: 'front', flip: false };      // within ~40 deg
  if (dot < -0.4) return { view: 'back', flip: false };       // beyond ~114 deg
  return { view: 'q34', flip: side < 0 };
}

const BILLBOARD_VERT_HEAD = /* glsl */`
attribute vec4 aPos;    // x, y (quad bottom), z, fade (0 hidden .. 1)
attribute vec4 aSize;   // width, height, pivot offset x (m), lean (m at the top)
attribute vec4 aUv;     // u0, v0 (top), u1, v1 (bottom), top-left origin; u0 > u1 = mirrored
attribute float aBase;  // height of the quad bottom above the floor (waist-up and stool sprites)
varying float vFade;
varying float vHgt;
`;

const BILLBOARD_PROJECT = /* glsl */`
	vec2 bbTo = cameraPosition.xz - aPos.xz;
	bbTo = length( bbTo ) > 1e-4 ? normalize( bbTo ) : vec2( 0.0, 1.0 );
	vec3 bbRight = vec3( bbTo.y, 0.0, -bbTo.x );
	float bbY = position.y;
	vec3 bbWorld = aPos.xyz + bbRight * ( position.x * aSize.x + aSize.z + aSize.w * bbY ) + vec3( 0.0, bbY * aSize.y, 0.0 );
	vec4 mvPosition = viewMatrix * vec4( bbWorld, 1.0 );
	gl_Position = projectionMatrix * mvPosition;
	vFade = aPos.w;
	vHgt = aBase + bbY * aSize.y;
`;

const BILLBOARD_FRAG_HEAD = /* glsl */`
uniform float uFeet;
uniform float uFeetTop;
uniform float uDim;
varying float vFade;
varying float vHgt;
float crowdBayer( vec2 p ) {
	ivec2 q = ivec2( mod( p, 4.0 ) );
	int i = q.x + q.y * 4;
	float m[ 16 ] = float[ 16 ]( 0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0 );
	return ( m[ i ] + 0.5 ) / 16.0;
}
`;

function billboardMaterial(map) {
  const mat = new THREE.MeshBasicMaterial({
    map, alphaTest: 0.5, alphaToCoverage: true, side: THREE.DoubleSide, fog: true,
  });
  mat.name = 'crowd_billboard';
  const uFeet = { value: CROWD.light.feet };
  const uFeetTop = { value: CROWD.light.feetTop_m };
  const uDim = { value: 1 };            // < 1 only while the floor reflection pass draws (reflectPass)
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uFeet = uFeet;
    sh.uniforms.uFeetTop = uFeetTop;
    sh.uniforms.uDim = uDim;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>\n${BILLBOARD_VERT_HEAD}`)
      .replace('#include <uv_vertex>', `#include <uv_vertex>
	vMapUv = vec2( mix( aUv.x, aUv.z, uv.x ), mix( aUv.w, aUv.y, uv.y ) );`)
      .replace('#include <project_vertex>', BILLBOARD_PROJECT);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\n${BILLBOARD_FRAG_HEAD}`)
      .replace('#include <alphatest_fragment>', `if ( vFade < 0.999 && crowdBayer( gl_FragCoord.xy ) >= vFade ) discard;
	#include <alphatest_fragment>
	diffuseColor.rgb *= mix( uFeet, 1.0, smoothstep( 0.0, uFeetTop, vHgt ) ) * uDim;`);
  };
  mat.customProgramCacheKey = () => 'crowd_billboard_v2';
  mat.userData.uniforms = { uFeet, uFeetTop, uDim };
  return mat;
}

function blobTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.45, 'rgba(255,255,255,0.6)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.NoColorSpace;
  return t;
}

class Person {
  constructor(index, group, ident, def, rng) {
    this.i = index;
    this.group = group;
    this.rng = rng;
    this.setIdent(ident, def);
    this.x = 0; this.z = 0;
    this.level = group.def.y ?? 0;  // the floor level the group stands on
    this.y = this.level;            // floor height under the feet (raycast)
    this.grounded = false;
    this.groundAt = null;           // [x, z] of the last ray
    this.yaw = 0;
    this.fade = 1;                  // behaviour fade (served, respawning)
    this.walked = rng() * 10;       // m walked (walk frames)
    this.moving = false;
    this.view = null;
    this.lean = 0;
    this.phase = rng() * Math.PI * 2;
    this.swayAmp = 0.006 + 0.012 * rng();
    this.swayRate = 0.25 + 0.35 * rng();
    this.drawn = false;
    this.dist = 0;
  }

  setIdent(ident, def) {
    this.ident = ident;
    this.def = def;
    this.kind = def.kind;
    this.base = def.bottom_m ?? 0;
  }
}

export class Crowd {
  constructor(scene, level, looks) {
    this.scene = scene;
    this.level = level;
    this.looks = looks;
    this.people = [];
    this.groups = [];
    this.mesh = null;
    this.blobs = null;
    this.enabled = true;
    this.reflection = { enabled: false, strength: CROWD.reflection.strength };
    this.drawn = 0;
    this.time = 0;
    this._groundIdx = 0;
    this.config = null;
    this.atlas = null;
  }

  get count() { return this.people.filter((p) => p.group.enabled).length; }
  get reflectables() { return this.mesh ? [this.mesh] : []; }
  setReflection(on, strength = this.reflection.strength) { this.reflection.enabled = !!on; this.reflection.strength = strength; }
  // T-016: called by the reflection pass around its mirror render: people show at reflection.strength there.
  reflectPass(inPass) {
    const u = this.mesh?.material?.userData?.uniforms?.uDim;
    if (u) u.value = inPass ? this.reflection.strength : 1;
  }

  async load(url = CROWD.url) {
    const [cfg, atlas] = await Promise.all([url, CROWD.atlas].map(async (u) => {
      const r = await fetch(u);
      if (!r.ok) throw new Error(`crowd: ${u}: HTTP ${r.status}`);
      return r.json();
    }));
    const base = CROWD.atlas.slice(0, CROWD.atlas.lastIndexOf('/') + 1);
    const tex = await new THREE.TextureLoader().loadAsync(base + atlas.image);
    tex.flipY = false;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = this.level.anisotropy ?? 1;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    this.atlas = atlas;
    this.config = cfg;
    const resolve = (id) => {
      if (atlas.identities[id]) return id;
      const hits = Object.keys(atlas.identities).filter((k) => k.startsWith(id));
      if (hits.length !== 1) throw new Error(`crowd: identity "${id}" matches ${hits.length} atlas entries`);
      return hits[0];
    };
    let seed = cfg.seed ?? 1;
    for (const def of cfg.groups) {
      const rng = prng(def.seed ?? seed++ * 7919);
      const ids = (def.ids ?? []).map(resolve);
      if (!ids.length) throw new Error(`crowd: group ${def.id} has no ids`);
      const g = { def, id: def.id, type: def.type, enabled: def.enabled !== false, rng, ids, people: [] };
      g.pick = (i) => ids[(def.shuffle === false ? i : Math.floor(rng() * ids.length)) % ids.length];
      this.groups.push(g);
      const builder = this[`_build_${def.type}`];
      if (!builder) throw new Error(`crowd: group ${def.id}: unknown type ${def.type}`);
      builder.call(this, g);
    }
    this._buildMeshes(tex);
    return this;
  }

  _add(g, ident) {
    const p = new Person(this.people.length, g, ident, this.atlas.identities[ident], g.rng);
    this.people.push(p);
    g.people.push(p);
    return p;
  }

  // ---- group builders -------------------------------------------------------------------------

  _build_queue(g) {
    const d = g.def;
    g.path = new Path(d.line);
    g.spacing = d.spacing_m ?? 0.8;
    g.slots = Math.min(d.count ?? 5, Math.floor(g.path.length / g.spacing) + 1);
    g.timer = rand(g.rng, d.serve_s ?? [8, 16]) * (0.3 + 0.7 * g.rng());
    for (let k = 0; k < g.slots; k++) {
      const p = this._add(g, g.pick(k));
      p.s = k * g.spacing;           // arc position along the line (0 = head)
      p.target = p.s;
      p.jitter = (g.rng() * 2 - 1) * (d.jitter_m ?? 0.12);
      p.state = 'wait';
    }
    this._placeQueue(g, 0);
  }

  _build_walk(g) {
    const d = g.def;
    const mode = d.mode ?? 'loop';
    g.path = new Path(d.path, mode === 'loop');
    g.mode = mode;
    const n = d.count ?? 6;
    const L = g.path.length;
    for (let k = 0; k < n; k++) {
      const p = this._add(g, g.pick(k));
      p.dir = d.both && k % 2 === 1 ? -1 : 1;
      p.s = ((k + 0.5 + (g.rng() - 0.5) * 0.6) / n) * L;
      this._newWalker(g, p, true);
    }
  }

  _newWalker(g, p, first) {
    const d = g.def;
    p.speed = rand(g.rng, d.speed ?? [1.0, 1.4]);
    p.vel = p.speed;
    p.offBase = (g.rng() * 2 - 1) * (d.lane_m ?? 1.5) / 2;
    p.off = p.offBase;
    p.pause = 0;
    if (!first) {
      const id = g.pick(p.i);
      p.setIdent(id, this.atlas.identities[id]);
      p.s = p.dir > 0 ? 0 : g.path.length;
      p.grounded = false;
    }
  }

  _build_stand(g) {
    const d = g.def;
    const spots = d.spots ?? this._scatter(g, d.center, d.radius ?? 1.5, d.count ?? 4, d.min_gap_m ?? 0.65);
    spots.forEach((s, k) => {
      const p = this._add(g, g.pick(k));
      p.x = s[0]; p.z = s[1];
      p.baseYaw = this._faceYaw(g, d, s);
      p.yaw = p.baseYaw;
      p.turnT = rand(g.rng, [6, 18]);
    });
  }

  _build_sit(g) {
    for (const [k, s] of g.def.seats.entries()) {
      const p = this._add(g, g.pick(k));
      p.x = s[0]; p.z = s[1];
      p.yaw = THREE.MathUtils.degToRad(s[2] ?? 0);
      p.baseYaw = p.yaw;
      p.swayAmp *= 0.3;
    }
  }

  _build_rail(g) {
    const d = g.def;
    const path = new Path(d.line);
    const n = d.count ?? 6;
    const gap = d.min_gap_m ?? 0.8;
    const used = [];
    for (let k = 0; k < n; k++) {
      let s = 0;
      for (let t = 0; t < 30; t++) {
        s = g.rng() * path.length;
        if (used.every((u) => Math.abs(u - s) > gap)) break;
      }
      used.push(s);
      const c = path.at(s), t = path.tangent(s, 0.5);
      // normal to the standing side (left of the line direction = (-tz, tx) in plan x/z)
      const side = d.side === 'right' ? -1 : 1;
      const nx = -t.y * side, nz = t.x * side;
      const back = (d.back_m ?? 0.45) + g.rng() * (d.depth_m ?? 0.2);
      const p = this._add(g, g.pick(k));
      p.x = c.x + nx * back; p.z = c.y + nz * back;
      p.baseYaw = Math.atan2(-nx, -nz) + (g.rng() - 0.5) * THREE.MathUtils.degToRad(d.spread_deg ?? 50);
      p.yaw = p.baseYaw;
      p.turnT = rand(g.rng, [8, 24]);
    }
  }

  _scatter(g, [cx, cz], r, n, gap) {
    const out = [];
    for (let k = 0; k < n; k++) {
      let best = null;
      for (let t = 0; t < 40; t++) {
        const a = g.rng() * Math.PI * 2, rr = r * Math.sqrt(g.rng());
        const c = [cx + Math.sin(a) * rr, cz + Math.cos(a) * rr];
        if (out.every((o) => Math.hypot(o[0] - c[0], o[1] - c[1]) >= gap)) { best = c; break; }
      }
      if (best) out.push(best);
    }
    return out;
  }

  _faceYaw(g, d, s) {
    if (s[2] != null) return THREE.MathUtils.degToRad(s[2]);
    const jit = THREE.MathUtils.degToRad(d.face_jitter_deg ?? 30) * (g.rng() - 0.5) * 2;
    if (d.face === 'center' && d.center) return Math.atan2(d.center[0] - s[0], d.center[1] - s[1]) + jit;
    if (Array.isArray(d.face)) return Math.atan2(d.face[0] - s[0], d.face[1] - s[1]) + jit;
    return THREE.MathUtils.degToRad(d.face_deg ?? 0) + jit;
  }

  // ---- meshes ---------------------------------------------------------------------------------

  _buildMeshes(tex) {
    const n = this.people.length;
    const geo = new THREE.PlaneGeometry(1, 1);
    geo.translate(0, 0.5, 0);
    this.aPos = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage);
    this.aSize = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage);
    this.aUv = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage);
    this.aBase = new THREE.InstancedBufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('aPos', this.aPos);
    geo.setAttribute('aSize', this.aSize);
    geo.setAttribute('aUv', this.aUv);
    geo.setAttribute('aBase', this.aBase);
    this.material = billboardMaterial(tex);
    this.mesh = new THREE.InstancedMesh(geo, this.material, n);
    this.mesh.name = 'crowd_billboards';
    this.mesh.frustumCulled = false;   // positions live in aPos, not in the instance matrices
    for (let i = 0; i < n; i++) this.mesh.setColorAt(i, _c.setRGB(1, 1, 1));
    this.mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.mesh.raycast = () => {};

    const bgeo = new THREE.PlaneGeometry(1, 1);
    bgeo.rotateX(-Math.PI / 2);
    this.blobMat = new THREE.MeshBasicMaterial({
      color: 0x000000, alphaMap: blobTexture(), transparent: true, opacity: CROWD.shadow.opacity, depthWrite: false, fog: true,
    });
    this.blobMat.name = 'crowd_blob';
    this.blobs = new THREE.InstancedMesh(bgeo, this.blobMat, n);
    this.blobs.name = 'crowd_blobs';
    this.blobs.frustumCulled = false;
    this.blobs.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.blobs.raycast = () => {};
    this.blobs.renderOrder = 1;

    this.root = new THREE.Group();
    this.root.name = 'crowd';
    this.root.add(this.mesh, this.blobs);
    this.scene.add(this.root);
  }

  setEnabled(v) { this.enabled = v; if (this.root) this.root.visible = v; }

  // ---- per frame ------------------------------------------------------------------------------

  update(dt, camera, player) {
    if (!this.mesh || !this.enabled) return;
    dt = Math.max(0, dt || 0); // the render loop's very first delta can be negative
    this.time += dt;
    const cam = camera.position;
    for (const g of this.groups) {
      if (!g.enabled) continue;
      if (g.type === 'queue') this._updateQueue(g, dt);
      else if (g.type === 'walk') this._updateWalk(g, dt, player);
      else this._updateIdle(g, dt);
    }
    this._regroundSome();
    this._write(cam);
  }

  _updateQueue(g, dt) {
    const d = g.def;
    g.timer -= dt;
    const head = g.people.find((p) => p.state === 'wait' && p.target === 0);
    if (g.timer <= 0 && head) {
      g.timer = rand(g.rng, d.serve_s ?? [8, 16]);
      head.state = 'leave';
      for (const p of g.people) if (p !== head) p.target = Math.max(0, p.target - g.spacing);
    }
    for (const p of g.people) {
      if (p.state === 'leave') {
        p.fade -= dt / 0.8;
        if (p.fade <= 0) { // served: comes back as a newcomer at the tail
          p.fade = 0;
          p.state = 'join';
          const id = g.pick(p.i);
          p.setIdent(id, this.atlas.identities[id]);
          p.s = p.target = (g.slots - 1) * g.spacing;
          p.jitter = (g.rng() * 2 - 1) * (d.jitter_m ?? 0.12);
          p.grounded = false;
        }
      } else if (p.state === 'join') {
        p.fade += dt / 0.8;
        if (p.fade >= 1) { p.fade = 1; p.state = 'wait'; }
      }
      // step up toward the target place
      const gap = p.s - p.target;
      p.moving = gap > 0.01;
      if (p.moving) {
        const step = Math.min(gap, (d.step_speed ?? 0.9) * dt);
        p.s -= step;
        p.walked += step;
      }
    }
    this._placeQueue(g, dt);
  }

  _placeQueue(g) {
    const d = g.def;
    for (const p of g.people) {
      const c = g.path.at(p.s), t = g.path.tangent(p.s, 0.4);
      p.x = c.x + -t.y * p.jitter; p.z = c.y + t.x * p.jitter;
      // face up the line (toward the head); the head faces `toward`
      let yaw = Math.atan2(-t.x, -t.y);
      if (p.s < g.spacing * 0.5 && d.toward) yaw = Math.atan2(d.toward[0] - p.x, d.toward[1] - p.z);
      if (p.state === 'leave') yaw += Math.PI * 0.5 * (1 - p.fade);
      p.yaw = yaw;
      if (!p.moving) this._sway(p);
      else p.lean = 0;
    }
  }

  _updateWalk(g, dt, player) {
    const d = g.def;
    const A = CROWD.avoid;
    const L = g.path.length;
    const lane = (d.lane_m ?? 1.5) / 2;
    const side = d.sidestep_m ?? A.sidestep_m;   // narrow paths (gate aisles) set 0: stop instead
    const c = new THREE.Vector2(), t = new THREE.Vector2();
    for (const p of g.people) {
      if (p.pause > 0) { p.pause -= dt; p.moving = false; continue; }
      g.path.tangent(p.s, 1.2, t);
      const hx = t.x * p.dir, hz = t.y * p.dir;   // heading
      const nx = -t.y, nz = t.x;                  // lateral axis (path left)
      // the player: sidestep, or stop when right in front
      let want = p.speed, offWant = p.offBase;
      if (player) {
        const rx = player.position.x - p.x, rz = player.position.z - p.z;
        const ahead = rx * hx + rz * hz, lat = rx * nx + rz * nz;
        const latSelf = lat;                      // player's lateral position relative to the walker
        if (ahead > -0.3 && ahead < A.ahead_m && Math.abs(latSelf) < A.side_m + 0.35 && Math.abs(player.position.y - p.y) < 2) {
          offWant = THREE.MathUtils.clamp(p.off - Math.sign(latSelf || 1) * side, -lane - side, lane + side);
          if (ahead < A.stop_m && Math.abs(latSelf) < A.side_m) want = 0;
          else want = p.speed * 0.6;
        }
      }
      // the person ahead in the same lane sets the pace
      for (const o of g.people) {
        if (o === p || o.dir !== p.dir || o.fade < 0.5) continue;
        const ds = (o.s - p.s) * p.dir;
        if (ds > 0 && ds < 1.1 && Math.abs(o.off - p.off) < 0.5) want = Math.min(want, o.vel * 0.95);
      }
      p.vel += THREE.MathUtils.clamp(want - p.vel, -3 * dt, 1.5 * dt);
      p.vel = Math.max(0, p.vel);
      p.off += THREE.MathUtils.clamp(offWant - p.off, -0.8 * dt, 0.8 * dt);
      const step = p.vel * dt;
      p.s += step * p.dir;
      p.walked += step;
      p.moving = p.vel > 0.05;
      // ends of the path
      if (g.mode === 'fade') {
        const into = p.dir > 0 ? p.s : L - p.s;
        p.fade = Math.min(clamp01(into / 1.5), clamp01((L - into) / 1.5));
        if (into >= L) this._newWalker(g, p, false);
      } else if (g.mode === 'pingpong') {
        if (p.s >= L || p.s <= 0) {
          p.s = THREE.MathUtils.clamp(p.s, 0, L);
          p.dir = -p.dir;
          p.pause = d.pause_s ? rand(g.rng, d.pause_s) : 0.4;
        }
      } else if (p.s >= L || p.s < 0) {
        p.s = ((p.s % L) + L) % L;
      }
      g.path.at(p.s, c);
      g.path.tangent(p.s, 1.2, t);
      p.x = c.x + -t.y * p.off;
      p.z = c.y + t.x * p.off;
      const targetYaw = Math.atan2(t.x * p.dir, t.y * p.dir);
      p.yaw = wrap(p.yaw + wrap(targetYaw - p.yaw) * Math.min(1, dt * 6));
      p.lean = 0;
    }
  }

  _updateIdle(g, dt) {
    for (const p of g.people) {
      if (p.turnT != null) {
        p.turnT -= dt;
        if (p.turnT <= 0) {
          p.turnT = rand(g.rng, [8, 22]);
          p.turnTo = p.baseYaw + (g.rng() - 0.5) * THREE.MathUtils.degToRad(g.def.turn_deg ?? 60);
        }
        if (p.turnTo != null) p.yaw = wrap(p.yaw + wrap(p.turnTo - p.yaw) * Math.min(1, dt * 1.5));
      }
      this._sway(p);
    }
  }

  _sway(p) {
    p.lean = p.swayAmp * Math.sin(this.time * p.swayRate * Math.PI * 2 + p.phase) * (p.kind === 'seated' ? 0.4 : 1);
  }

  // Stand on the floor: one ray down when a person was not grounded yet or moved > 0.4 m since the
  // last ray; a few static people are re-checked every frame (the zone part may swap its LOD).
  _ground(p) {
    _o.set(p.x, p.level + 1.5, p.z);
    const hit = this.level.raycast(_o, _down, 4);
    p.groundAt = [p.x, p.z];
    if (!hit) { p.grounded = false; return false; }
    p.y = hit.point.y;
    p.grounded = true;
    return true;
  }

  _regroundSome() {
    const n = this.people.length;
    for (let k = 0; k < 6 && n; k++) {
      const p = this.people[this._groundIdx++ % n];
      if (p.group.enabled) this._ground(p);
    }
    if (this._groundIdx > 1e9) this._groundIdx = 0;
  }

  _write(cam) {
    const F = CROWD.fade_m;
    const W = CROWD.walk;
    const Lc = CROWD.light;
    const pos = this.aPos.array, size = this.aSize.array, uv = this.aUv.array, base = this.aBase.array;
    // ambient from the look: hemisphere (mid sky/ground for an upright surface) + a share of the key
    const hemi = this.looks?.hemi, key = this.looks?.key;
    _amb.setRGB(0, 0, 0);
    if (hemi) _amb.add(_c.copy(hemi.color).lerp(hemi.groundColor, 0.5).multiplyScalar(hemi.intensity * Lc.ambient));
    if (key) _amb.add(_c.copy(key.color).multiplyScalar(key.intensity * Lc.key));
    const slots = (this.looks?.slots ?? []).filter((s) => s.light.visible && s.light.intensity > 0);
    let drawn = 0;
    for (const p of this.people) {
      const i = p.i;
      let show = p.group.enabled && p.fade > 0;
      if (show && (!p.grounded || (p.groundAt && Math.hypot(p.x - p.groundAt[0], p.z - p.groundAt[1]) > 0.4))) show = this._ground(p) && show;
      const dist = Math.hypot(cam.x - p.x, cam.z - p.z, cam.y - p.y);
      p.dist = dist;
      const fd = 1 - smooth(F[0], F[1], dist);
      const fade = show ? p.fade * fd : 0;
      p.drawn = fade > 0;
      if (!p.drawn) {
        size[i * 4] = 0; size[i * 4 + 1] = 0; pos[i * 4 + 3] = 0;
        _m.makeScale(0, 0, 0); this.blobs.setMatrixAt(i, _m);
        continue;
      }
      drawn++;
      // sprite frame
      const v = viewOf(p.kind, p.yaw, p.x, p.z, cam, p.view);
      p.view = v.view;
      const frames = p.def.views[v.view] ?? p.def.views.front;
      let f = frames[0], flip = v.flip;
      if (p.kind === 'walker') {
        let k = 1; // standing still: the passing pose
        if (p.moving) k = (Math.floor((p.walked / (W.cycle_m * (p.def.height_m / 1.75))) * 4) % 4 + 4) % 4;
        f = frames.find((x) => x.frame === k) ?? frames[k % frames.length];
        if (p.moving && k >= 2 && !W.noMirror.some((m) => p.ident.startsWith(m))) {
          f = frames.find((x) => x.frame === k - 2) ?? f;
          flip = true;
        }
      }
      const [u0, v0, u1, v1] = f.uv;
      uv[i * 4] = flip ? u1 : u0; uv[i * 4 + 1] = v0; uv[i * 4 + 2] = flip ? u0 : u1; uv[i * 4 + 3] = v1;
      const w = f.width_m, h = f.height_m;
      const px = f.pivot[0];
      size[i * 4] = w; size[i * 4 + 1] = h;
      size[i * 4 + 2] = (flip ? px - 0.5 : 0.5 - px) * w;
      size[i * 4 + 3] = p.lean * h;
      pos[i * 4] = p.x; pos[i * 4 + 1] = p.y + p.base; pos[i * 4 + 2] = p.z; pos[i * 4 + 3] = fade;
      base[i] = p.base;
      // light: ambient + pools at chest height
      _c.copy(_amb);
      const cy = p.y + Math.min(1.3, p.base + h * 0.6);
      for (const s of slots) {
        const L = s.light;
        const dx = L.position.x - p.x, dy = L.position.y - cy, dz = L.position.z - p.z;
        const d2 = dx * dx + dy * dy + dz * dz;
        const dd = Math.sqrt(d2);
        if (dd >= L.distance) continue;
        const r = dd / L.distance;
        const win = (1 - r * r * r * r) ** 2;
        const k = (L.intensity * Lc.pool * win) / Math.max(d2, 0.25);
        _c.r += L.color.r * k; _c.g += L.color.g * k; _c.b += L.color.b * k;
      }
      _c.r = Math.min(Lc.max, _c.r); _c.g = Math.min(Lc.max, _c.g); _c.b = Math.min(Lc.max, _c.b);
      this.mesh.setColorAt(i, _c);
      // contact shadow (on the floor, for people whose feet touch it)
      if (p.base < 0.2 && dist < CROWD.shadow.far_m) {
        const r = CROWD.shadow.radius_m * (p.def.height_m / 1.75) * (p.kind === 'seated' ? 1.25 : 1);
        const sf = fade * (1 - smooth(CROWD.shadow.far_m * 0.7, CROWD.shadow.far_m, dist));
        _s.set(r * 2 * sf, 1, r * 1.6 * sf);
        _q.setFromAxisAngle(THREE.Object3D.DEFAULT_UP, p.yaw);
        _o.set(p.x, p.y + 0.015, p.z);
        _m.compose(_o, _q, _s);
      } else {
        _m.makeScale(0, 0, 0);
      }
      this.blobs.setMatrixAt(i, _m);
    }
    this.drawn = drawn;
    this.aPos.needsUpdate = true; this.aSize.needsUpdate = true; this.aUv.needsUpdate = true; this.aBase.needsUpdate = true;
    this.mesh.instanceColor.needsUpdate = true;
    this.blobs.instanceMatrix.needsUpdate = true;
  }

  // ---- checks (evidence) ----------------------------------------------------------------------

  // People in view of `camera`: drawn, inside the frustum (feet or head), and not hidden behind the
  // level (a ray from the camera to the chest). byGroup counts per group id.
  inView(camera) {
    camera.updateMatrixWorld();
    _pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    _frustum.setFromProjectionMatrix(_pv);
    const out = { inView: 0, byGroup: {} };
    const cam = camera.position;
    for (const p of this.people) {
      if (!p.drawn) continue;
      const top = p.y + p.base + p.def.views.front[0].height_m * 0.75;
      _o.set(p.x, top, p.z);
      if (!_frustum.containsPoint(_o)) continue;
      _d.subVectors(_o, cam);
      const len = _d.length();
      _d.normalize();
      const hit = this.level.raycast(cam, _d, len);
      if (hit && hit.distance < len - 0.35) continue;
      out.inView++;
      out.byGroup[p.group.id] = (out.byGroup[p.group.id] ?? 0) + 1;
    }
    return out;
  }

  // Feet check: every placed person's feet against a fresh ray to the floor and the group's level
  // (|dy| <= tol). Path check: every walk path segment (centre and both lane edges incl. the sidestep)
  // and every queue line, as horizontal rays at knee, waist and head height: hits = walls / props.
  check({ tol = 0.05, heights = [0.3, 1.0, 1.6] } = {}) {
    const feet = [];
    for (const p of this.people) {
      if (!p.group.enabled) continue;
      _o.set(p.x, p.level + 1.5, p.z);
      const hit = this.level.raycast(_o, _down, 4);
      const floor = hit ? hit.point.y : null;
      const feetY = p.y; // sprite bottom = feetY + bottom_m
      feet.push({
        group: p.group.id, ident: p.ident, x: +p.x.toFixed(2), z: +p.z.toFixed(2),
        feet: +feetY.toFixed(3), floor: floor == null ? null : +floor.toFixed(3),
        dy: floor == null ? null : +(feetY - floor).toFixed(3), dLevel: floor == null ? null : +(floor - p.level).toFixed(3),
      });
    }
    const bad = feet.filter((f) => f.dy == null || Math.abs(f.dy) > tol || Math.abs(f.dLevel) > tol);
    const segs = [];
    const A = CROWD.avoid;
    const testLine = (g, pts, offs) => {
      const path = new Path(pts);
      for (const off of offs) {
        for (let i = 1; i < path.p.length; i++) {
          const a = path.p[i - 1], b = path.p[i];
          const tx = b.x - a.x, tz = b.y - a.y, len = Math.hypot(tx, tz);
          if (len < 1e-3) continue;
          const nx = -tz / len, nz = tx / len;
          for (const h of heights) {
            _o.set(a.x + nx * off, (g.def.y ?? 0) + h, a.y + nz * off);
            _d.set(tx / len, 0, tz / len);
            const hit = this.level.raycast(_o, _d, len);
            segs.push({ group: g.id, seg: i, off: +off.toFixed(2), h, len: +len.toFixed(2), hit: hit ? { d: +hit.distance.toFixed(2), at: hit.point.toArray().map((v) => +v.toFixed(2)) } : null });
          }
        }
      }
    };
    for (const g of this.groups) {
      if (!g.enabled) continue;
      if (g.type === 'walk') {
        const half = (g.def.lane_m ?? 1.5) / 2;
        const pts = g.mode === 'loop' ? [...g.def.path, g.def.path[0]] : g.def.path;
        const side = g.def.sidestep_m ?? A.sidestep_m;
        testLine(g, pts, [...new Set([-half - side, -half, 0, half, half + side])]);
      } else if (g.type === 'queue') {
        const j = g.def.jitter_m ?? 0.12;
        testLine(g, g.def.line, [-j, 0, j]);
      }
    }
    const hits = segs.filter((s) => s.hit);
    return {
      count: this.count, people: feet.length, feetMaxAbsDy: Math.max(0, ...feet.filter((f) => f.dy != null).map((f) => Math.abs(f.dy))),
      feetBad: bad, segments: segs.length, segmentHits: hits.length, hits,
    };
  }
}
