// Skinned player character (Fah) on top of the capsule controller. The capsule stays the
// collider; this only draws. The GLB (blender/scripts/char_fah_export.py) carries the clips
// Idle, Walk, Run and Jump, all in place, front = +Z like the capsule's nose.
//
// Locomotion: every looping clip keeps playing and its weight eases toward its target, so
// idle / walk / run blend instead of popping. Walk and run play faster or slower with the
// horizontal speed (clip ground speed in CHARACTER, rate capped), so the feet roughly match
// the ground. Jump plays once from the start on take-off and holds its last frame in the air;
// walking off an edge jumps straight to that held pose.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { CHARACTER } from './config.js';

const LOOPS = ['Idle', 'Walk', 'Run'];

export class Character {
  constructor(cfg = CHARACTER) {
    this.cfg = cfg;
    this.root = null;        // gltf scene, a child of the player mesh group
    this.mixer = null;
    this.actions = {};
    this.weights = { Idle: 1, Walk: 0, Run: 0, Jump: 0 };
    this.materials = [];
    this.state = 'loading';  // shown in the HUD
    this._air = false;       // in the jump / fall pose
    this._airTime = 0;
  }

  // Snap to idle (after a spawn or teleport).
  reset() {
    this._air = false;
    this._airTime = 0;
    for (const name in this.weights) this.weights[name] = name === 'Idle' ? 1 : 0;
    if (!this.loaded) return;
    for (const name in this.actions) this.actions[name].setEffectiveWeight(this.weights[name]);
    this.mixer.update(0); // pose now, not on the next frame (no bind-pose flash)
  }

  async load(parent, { envMap = null } = {}) {
    const gltf = await new GLTFLoader().loadAsync(this.cfg.url);
    const root = gltf.scene;
    root.scale.setScalar(this.cfg.scale);
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.frustumCulled = false; // bind-pose bounds do not cover the animated pose
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (envMap) { m.envMap = envMap; m.envMapIntensity = this.cfg.envMapIntensity; }
        if (m.alphaTest > 0) m.alphaToCoverage = true; // hair and lashes: softer cut-out edges with MSAA
        m.userData.baseTransparent = m.transparent;
        this.materials.push(m);
      }
    });
    this.mixer = new THREE.AnimationMixer(root);
    for (const clip of gltf.animations) {
      const a = this.mixer.clipAction(clip);
      if (clip.name === 'Jump') { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
      a.play();
      a.setEffectiveWeight(this.weights[clip.name] ?? 0);
      this.actions[clip.name] = a;
    }
    for (const name of [...LOOPS, 'Jump']) {
      if (!this.actions[name]) throw new Error(`character: clip "${name}" missing from ${this.cfg.url}`);
    }
    parent.add(root);
    this.root = root;
    this.state = 'idle';
    return this;
  }

  get loaded() { return this.root !== null; }

  // player: Player (onGround, velocity, cfg.walkSpeed / runSpeed). Call after player.update.
  update(dt, player) {
    if (!this.loaded) return;
    const c = this.cfg;
    const speed = Math.hypot(player.velocity.x, player.velocity.z);
    const target = { Idle: 0, Walk: 0, Run: 0, Jump: 0 };
    const jump = this.actions.Jump;

    this._airTime = player.onGround ? 0 : this._airTime + dt;
    const takeoff = player.velocity.y > c.jumpTakeoffSpeed;
    // A kerb or stair edge leaves the ground for a few frames (the legs keep walking through
    // it); only a jump or a fall longer than fallAfter switches to the air pose.
    if (player.onGround) this._air = false;
    else if (!this._air && (takeoff || this._airTime > c.fallAfter)) {
      jump.reset().play();
      // walked off an edge (no upward take-off): go straight to the held mid-air pose
      if (!takeoff) jump.time = jump.getClip().duration;
      this._air = true;
    }

    if (this._air) {
      target.Jump = 1;
      this.state = 'jump';
    } else if (speed < c.idleBelow) {
      target.Idle = 1;
      this.state = 'idle';
    } else {
      // 0 at walk speed, 1 at run speed
      const { walkSpeed, runSpeed } = player.cfg;
      const k = THREE.MathUtils.clamp((speed - walkSpeed) / (runSpeed - walkSpeed), 0, 1);
      target.Walk = 1 - k;
      target.Run = k;
      this.state = k < 0.5 ? 'walk' : 'run';
      const rate = (clipSpeed) => THREE.MathUtils.clamp(speed / clipSpeed, c.minRate, c.maxRate);
      this.actions.Walk.timeScale = rate(c.walkClipSpeed);
      this.actions.Run.timeScale = rate(c.runClipSpeed);
    }

    // ease weights toward the target (exponential, frame-rate independent)
    const ease = 1 - Math.exp(-dt / c.blendTime);
    for (const name in target) {
      const w = this.weights[name] + (target[name] - this.weights[name]) * ease;
      this.weights[name] = w;
      this.actions[name].setEffectiveWeight(w);
    }
    this.mixer.update(dt);
  }

  // Fade when the camera boom is pulled in close (same rule as the capsule).
  setOpacity(a) {
    if (a === this._opacity) return;
    this._opacity = a;
    for (const m of this.materials) {
      const fade = a < 0.99;
      m.opacity = a;
      m.transparent = fade || m.userData.baseTransparent;
      m.depthWrite = !fade;
    }
  }
}
