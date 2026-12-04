// Ambient NPCs from public/npcs.json: the zone 03 space Capybara at the gate line and the
// BeeBobo bots around the hall. Decoration only: they never touch the level colliders, they
// only stand on them (one downward ray), and the player is pushed out of their footprint.
//
// Behaviours
//   idle     stand facing look_at; now and then play Victory once (victory_every_s [min, max])
//   walk     loop a closed path at `speed`, walk clip rate = speed / walkClipSpeed; pause at
//            corners (pause_s [min, max]); wait while the player stands in the way
//   greeter  idle, turn toward the player within greet.turn_m (at most greet.max_turn_deg off
//            look_at), play Victory when the player first comes within greet.wave_m
// Models (npcs.json `models`): url, clips Idle / Walk / Victory (in place, front +Z), radius,
// walkClipSpeed; BeeBobo `faces` = emissive screen textures swapped per bot (`face`: 1-based).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';

const FADE = 0.3;            // s cross-fade between clips
const ACTIVE_M = 90;         // NPCs further than this from the player are hidden and not updated
const TURN_RATE = 2.5;       // rad/s top walking turn rate
const TURN_SMOOTH = 0.25;    // s, turns ease in and out (critically damped) instead of a constant-rate swing
const GROUND_PROBE_UP = 1.5; // ray starts this far above the current feet
const GROUND_PROBE_DOWN = 4; // and looks this far down

const _o = new THREE.Vector3();
const _down = new THREE.Vector3(0, -1, 0);

const rand = (r, [a, b]) => a + (b - a) * r();
const yawTo = (dx, dz) => Math.atan2(dx, dz); // front = +Z
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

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

class Npc {
  constructor(def, model, root, rng) {
    this.def = def;
    this.model = model;
    this.root = root;
    this.rng = rng;
    this.behavior = def.behavior;
    this.radius = def.radius ?? model.radius;
    const pos = def.pos ?? def.path[0]; // walkers start on their first waypoint
    this.position = new THREE.Vector3(pos[0], def.y ?? 0, pos[1]);
    this.grounded = false;
    this.baseYaw = def.look_at
      ? yawTo(def.look_at[0] - pos[0], def.look_at[1] - pos[1])
      : THREE.MathUtils.degToRad(def.yaw_deg ?? 0);
    this.yaw = this.baseYaw;
    this.yawVel = 0;   // rad/s, for the eased turns
    this.mixer = new THREE.AnimationMixer(root);
    this.actions = {};
    for (const clip of model.clips) {
      const a = this.mixer.clipAction(clip);
      if (clip.name === 'Victory') { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
      this.actions[clip.name] = a;
    }
    this.mixer.addEventListener('finished', (e) => { if (e.action === this.actions.Victory) this.play('Idle'); });
    this.current = null;
    this.play('Idle', 0);
    this.actions.Idle.time = rng() * model.clipsByName.Idle.duration; // not in step with the others
    // walk state
    this.leg = 0;      // index of the waypoint being walked to
    this.pause = 0;
    if (this.behavior === 'walk') {
      const p = def.path;
      this.leg = 1 % p.length;
      this.yaw = yawTo(p[this.leg][0] - p[0][0], p[this.leg][1] - p[0][1]);
      this.play('Walk', 0);
      this.actions.Walk.time = rng() * model.clipsByName.Walk.duration;
    }
    this.nextVictory = this.def.victory_every_s ? rand(rng, this.def.victory_every_s) : Infinity;
    this.greeted = false;
    this.sync();
  }

  play(name, fade = FADE) {
    const next = this.actions[name];
    if (this.current === next) return;
    next.reset().setEffectiveWeight(1).play();
    if (this.current && fade > 0) this.current.crossFadeTo(next, fade, false);
    else if (this.current) this.current.stop();
    this.current = next;
  }

  sync() {
    this.root.position.copy(this.position);
    this.root.rotation.y = this.yaw;
  }

  ground(level) {
    _o.set(this.position.x, this.position.y + GROUND_PROBE_UP, this.position.z);
    const hit = level.raycast(_o, _down, GROUND_PROBE_UP + GROUND_PROBE_DOWN);
    if (!hit) return false;
    this.position.y = hit.point.y;
    return true;
  }

  update(dt, level, player, others) {
    // stand on the floor (idle NPCs only need it once the level part under them is loaded)
    if (!this.grounded || this.behavior === 'walk') {
      if (!this.ground(level)) { this.root.visible = false; return; }
      this.grounded = true;
      this.root.visible = true;
    }
    const toPlayer = Math.hypot(player.position.x - this.position.x, player.position.z - this.position.z);
    if (this.behavior === 'walk') this._walk(dt, player, others);
    else if (this.behavior === 'greeter') this._greet(dt, player, toPlayer);
    else this._idle(dt);
    this.mixer.update(dt);
    this.sync();
  }

  _idle(dt) {
    this.nextVictory -= dt;
    if (this.nextVictory <= 0 && this.current === this.actions.Idle) {
      this.play('Victory');
      this.nextVictory = rand(this.rng, this.def.victory_every_s);
    }
  }

  _greet(dt, player, dist) {
    const g = this.def.greet;
    if (dist < g.turn_m) {
      const want = yawTo(player.position.x - this.position.x, player.position.z - this.position.z);
      const lim = THREE.MathUtils.degToRad(g.max_turn_deg);
      const off = THREE.MathUtils.clamp(wrap(want - this.baseYaw), -lim, lim);
      this._turnToward(this.baseYaw + off, dt, g.turn_rate ?? 1.5);
    } else {
      this._turnToward(this.baseYaw, dt, (g.turn_rate ?? 1.5) * 0.5);
    }
    if (dist < g.wave_m && !this.greeted) { this.greeted = true; this.play('Victory'); }
    if (dist > g.turn_m) this.greeted = false; // greets again after the player walks away
  }

  _walk(dt, player, others) {
    const path = this.def.path;
    if (this.pause > 0) {
      this.pause -= dt;
      if (this.pause <= 0) this.play('Walk');
      return;
    }
    const [tx, tz] = path[this.leg];
    const dx = tx - this.position.x, dz = tz - this.position.z;
    const d = Math.hypot(dx, dz);
    // wait while the player or another NPC stands in the way (within a body width ahead)
    if (this._blocked(player.position, player.cfg.radius) || others.some((o) => o !== this && o.root.visible && this._blocked(o.position, o.radius))) {
      this.play('Idle');
      this.pause = 0.6 + this.rng() * 0.6; // jittered, so two bots facing each other do not stay locked
      return;
    }
    this._turnToward(yawTo(dx, dz), dt, TURN_RATE);
    // only walk forward once roughly facing the next leg (no moonwalking round corners)
    const facing = Math.cos(wrap(yawTo(dx, dz) - this.yaw));
    const step = Math.min(d, this.def.speed * dt * Math.max(0, facing));
    this.position.x += Math.sin(this.yaw) * step;
    this.position.z += Math.cos(this.yaw) * step;
    this.actions.Walk.timeScale = this.def.speed / this.model.walkClipSpeed;
    if (d < 0.15) {
      this.leg = (this.leg + 1) % path.length;
      if (this.def.pause_s && this.rng() < (this.def.pause_chance ?? 0.5)) {
        this.pause = rand(this.rng, this.def.pause_s);
        this.play('Idle');
      }
    }
  }

  _blocked(p, r) {
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
    const px = p.x - this.position.x, pz = p.z - this.position.z;
    const ahead = px * fx + pz * fz, side = Math.abs(px * fz - pz * fx);
    return ahead > 0 && ahead < this.radius + r + 0.6 && side < this.radius + r;
  }

  // Critically damped turn (Unity SmoothDamp form, stable at any dt), top speed `rate` rad/s.
  _turnToward(target, dt, rate) {
    const omega = 2 / TURN_SMOOTH;
    const x = omega * dt;
    const decay = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x);
    const lim = rate * TURN_SMOOTH;
    const change = THREE.MathUtils.clamp(wrap(this.yaw - target), -lim, lim);
    const tmp = (this.yawVel + omega * change) * dt;
    this.yawVel = (this.yawVel - omega * tmp) * decay;
    this.yaw = wrap(this.yaw - change + (change + tmp) * decay);
  }
}

export class Npcs {
  constructor(scene, level) {
    this.scene = scene;
    this.level = level;
    this.group = new THREE.Group();
    this.group.name = 'npcs';
    scene.add(this.group);
    this.list = [];
    this.models = {};
  }

  async load(url, { envMap = null, envMapIntensity = 0.5 } = {}) {
    const cfg = await (await fetch(url)).json();
    const loader = new GLTFLoader();
    const tl = new THREE.TextureLoader();
    await Promise.all(Object.entries(cfg.models).map(async ([name, m]) => {
      const gltf = await loader.loadAsync(m.url);
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (envMap) { mat.envMap = envMap; mat.envMapIntensity = envMapIntensity; }
        }
      });
      // emissive face screens (glTF UVs: flipY false); one material per face, shared by the bots
      let faces = null;
      if (m.faces) {
        let base = null;
        gltf.scene.traverse((o) => { if (o.isMesh && o.material.name === m.face_material) base = o.material; });
        faces = await Promise.all(m.faces.map(async (f) => {
          const tex = await tl.loadAsync(f);
          tex.flipY = false;
          tex.colorSpace = THREE.SRGBColorSpace;
          const mat = base.clone();
          mat.emissiveMap = tex;
          return mat;
        }));
      }
      const clipsByName = Object.fromEntries(gltf.animations.map((c) => [c.name, c]));
      for (const need of ['Idle', 'Walk', 'Victory']) {
        if (!clipsByName[need]) throw new Error(`npcs: ${name} has no ${need} clip`);
      }
      this.models[name] = { ...m, scene: gltf.scene, clips: gltf.animations, clipsByName, faces };
    }));

    const rng = prng(cfg.seed ?? 1);
    for (const def of cfg.npcs) {
      const model = this.models[def.model];
      const root = SkeletonUtils.clone(model.scene);
      root.name = def.id;
      root.scale.setScalar(def.scale ?? model.scale ?? 1);
      root.traverse((o) => {
        if (!o.isMesh) return;
        // in-place clips stay near the bind pose: a padded bind-pose sphere is enough for culling
        o.computeBoundingSphere();
        o.boundingSphere.radius *= 1.5;
        if (model.faces && o.material.name === model.face_material) {
          o.material = model.faces[((def.face ?? 1) - 1) % model.faces.length];
        }
      });
      root.visible = false; // until it stands on loaded floor
      this.group.add(root);
      this.list.push(new Npc(def, model, root, rng));
    }
    this.config = cfg;
    return this;
  }

  update(dt, player) {
    for (const n of this.list) {
      const far = Math.hypot(player.position.x - n.position.x, player.position.z - n.position.z) > ACTIVE_M;
      if (far) { n.root.visible = false; continue; }
      n.update(dt, this.level, player, this.list);
    }
  }

  // Push the player's feet out of every NPC footprint (horizontal only). The player's own
  // collider pass next frame resolves anything this pushes into a wall.
  collide(player) {
    const pr = player.cfg.radius;
    for (const n of this.list) {
      if (!n.root.visible) continue;
      const dy = player.position.y - n.position.y;
      if (dy > n.model.height || dy < -player.cfg.height) continue;
      let dx = player.position.x - n.position.x, dz = player.position.z - n.position.z;
      let d = Math.hypot(dx, dz);
      const min = n.radius + pr;
      if (d >= min) continue;
      if (d < 1e-4) { dx = 1; dz = 0; d = 1; } // dead centre: push out along +X
      player.position.x = n.position.x + (dx / d) * min;
      player.position.z = n.position.z + (dz / d) * min;
    }
  }
}
