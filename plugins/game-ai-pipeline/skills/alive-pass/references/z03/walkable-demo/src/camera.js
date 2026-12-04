// Third-person boom camera: pivots at the player's eye height, orbits with
// mouse drag (or pointer lock), and pulls in when the boom would cross geometry.
// Wall avoidance = 5 probe rays (centre + 4 near-plane offsets) from the pivot
// toward the camera, then a closest-point clearance pass that pulls in further
// until the camera keeps `wallMargin` from every surface.
import * as THREE from 'three';
import { CAMERA } from './config.js';

const _pivot = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _back = new THREE.Vector3();
const _right = new THREE.Vector3();
const _up = new THREE.Vector3();
const _o = new THREE.Vector3();
const _pos = new THREE.Vector3();

export class ThirdPersonCamera {
  constructor(camera, dom, level, cfg = CAMERA) {
    this.camera = camera;
    this.dom = dom;
    this.level = level;
    this.cfg = cfg;
    this.yaw = 0;
    this.pitch = THREE.MathUtils.degToRad(cfg.startPitchDeg);
    this.boom = cfg.boom;
    this.distance = cfg.boom;
    this.pivot = new THREE.Vector3();
    this.lastClearance = Infinity;
    this.pulledIn = false;
    this._dragging = false;
    this._bind();
  }

  _bind() {
    const d = this.dom;
    d.addEventListener('mousedown', (e) => { if (e.button === 0 || e.button === 2) this._dragging = true; });
    window.addEventListener('mouseup', () => { this._dragging = false; });
    window.addEventListener('mousemove', (e) => {
      if (this._dragging || document.pointerLockElement === d) this.orbit(e.movementX, e.movementY);
    });
    d.addEventListener('contextmenu', (e) => e.preventDefault());
    d.addEventListener('dblclick', () => { if (d.requestPointerLock) d.requestPointerLock(); });
    d.addEventListener('wheel', (e) => {
      e.preventDefault();
      this.boom = THREE.MathUtils.clamp(this.boom * (1 + Math.sign(e.deltaY) * 0.1), 1.2, 10);
    }, { passive: false });
  }

  orbit(dx, dy) {
    const s = this.cfg.mouseSensitivity;
    this.yaw -= dx * s;
    this.setPitch(this.pitch - dy * s);
  }

  setPitch(p) {
    this.pitch = THREE.MathUtils.clamp(p, THREE.MathUtils.degToRad(this.cfg.minPitchDeg), THREE.MathUtils.degToRad(this.cfg.maxPitchDeg));
  }

  // Look direction from yaw/pitch (pitch < 0 looks down).
  lookDir(target = _dir) {
    const cp = Math.cos(this.pitch);
    return target.set(-Math.sin(this.yaw) * cp, Math.sin(this.pitch), -Math.cos(this.yaw) * cp);
  }

  update(dt, playerPos, snap = false) {
    const c = this.cfg;
    _pivot.set(playerPos.x, playerPos.y + c.eye, playerPos.z);
    this.pivot.copy(_pivot);
    this.lookDir(_dir);
    _back.copy(_dir).negate();
    _right.crossVectors(_dir, this.camera.up).normalize();
    _up.crossVectors(_right, _dir).normalize();

    // 1) probe rays
    let allowed = this.boom;
    const offsets = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];
    for (const [a, b] of offsets) {
      _o.copy(_pivot).addScaledVector(_right, a * c.probeRadius).addScaledVector(_up, b * c.probeRadius);
      const hit = this.level.raycast(_o, _back, this.boom + c.wallMargin);
      if (hit) allowed = Math.min(allowed, hit.distance - c.wallMargin);
    }
    allowed = Math.max(allowed, 0.05);

    // 2) ease out again after a pull-in, snap in immediately
    if (snap || allowed < this.distance) this.distance = allowed;
    else this.distance = Math.min(allowed, this.distance + c.returnSpeed * dt);

    // 3) clearance pass: never park the camera closer than wallMargin to a surface
    let clearance = Infinity;
    for (let i = 0; i < 8; i++) {
      _pos.copy(_pivot).addScaledVector(_back, this.distance);
      clearance = this.level.clearance(_pos, c.wallMargin * 4);
      if (clearance >= c.wallMargin * 0.75 || this.distance <= 0.05) break;
      this.distance = Math.max(0.05, this.distance - Math.max(c.wallMargin - clearance, 0.05));
    }
    this.lastClearance = clearance;
    this.pulledIn = this.distance < this.boom - 1e-3;

    this.camera.position.copy(_pivot).addScaledVector(_back, this.distance);
    this.camera.lookAt(_o.copy(_pivot).add(_dir));
  }

  // For automated checks: is the camera clear of geometry with the pivot in sight?
  check() {
    const p = this.camera.position;
    const toCam = new THREE.Vector3().subVectors(p, this.pivot);
    const dist = toCam.length();
    const hit = dist > 1e-4 ? this.level.raycast(this.pivot.clone(), toCam.clone().normalize(), dist) : null;
    const clearance = this.level.clearance(p, 5);
    return {
      position: [p.x, p.y, p.z],
      distance: dist,
      clearance,
      lineOfSight: !hit,
      inside: !!hit || clearance < 0.01,
    };
  }
}
