// Capsule character controller on three-mesh-bvh colliders, after the
// three-mesh-bvh characterMovement example (segment-vs-triangle shapecast,
// push-out), extended with:
//   - slope limit: contacts whose normal is steeper than slopeMaxDeg act as walls
//   - step-up: triangle edges at most stepMax above the feet lift the capsule
//     vertically instead of blocking it (stairs, kerbs)
//   - ground snap: stays glued to stairs/ramps going down
//   - exact constant-gravity integration so the jump peak equals jumpUp
// position = the feet (bottom of the capsule), city metres.
import * as THREE from 'three';
import { PLAYER } from './config.js';

const UP = new THREE.Vector3(0, 1, 0);
const _seg = new THREE.Line3();
const _box = new THREE.Box3();
const _triPt = new THREE.Vector3();
const _capPt = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _n = new THREE.Vector3();
const _h = new THREE.Vector3();
const _push = new THREE.Vector3();
const _tmp = new THREE.Vector3();

export class Player {
  constructor(scene, level, cfg = PLAYER) {
    this.cfg = cfg;
    this.level = level;
    this.position = new THREE.Vector3();
    this.velocity = new THREE.Vector3();
    this.onGround = false;
    this.facing = 0;                     // yaw of the nose, radians (0 = facing +Z/south)
    this.input = { forward: 0, right: 0, run: false, jump: false };
    this.cosSlope = Math.cos(THREE.MathUtils.degToRad(cfg.slopeMaxDeg));
    this.lastContacts = { ground: false, wall: false, ceiling: false, step: false };
    this.mesh = this._buildMesh();
    scene.add(this.mesh);
  }

  _buildMesh() {
    const { radius: r, height: h, eye } = this.cfg;
    const g = new THREE.Group();
    g.name = 'player';
    const mat = new THREE.MeshStandardMaterial({ color: 0x9a9ea6, roughness: 0.6, transparent: true, opacity: 1 });
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(r, h - 2 * r, 6, 16), mat);
    body.position.y = h / 2;
    const nose = new THREE.Mesh(
      new THREE.BoxGeometry(0.12, 0.1, 0.22),
      new THREE.MeshStandardMaterial({ color: 0xe0b040, roughness: 0.5 }),
    );
    nose.position.set(0, eye - 0.08, r + 0.06); // front = local +Z
    g.add(body, nose);
    this.bodyMaterial = mat;
    this.capsuleParts = [body, nose];
    return g;
  }

  // The capsule is the stand-in until the character model loads (and with ?capsule=1).
  setCapsuleVisible(v) { for (const o of this.capsuleParts) o.visible = v; }

  spawn(pos, yawRad = 0) {
    this.position.copy(pos);
    this.velocity.set(0, 0, 0);
    this.facing = yawRad;
    this.onGround = false;
    // settle onto the floor below the spawn point
    const hit = this.level.raycast(_tmp.set(pos.x, pos.y + 1.0, pos.z), _dir.set(0, -1, 0), 50);
    if (hit) this.position.y = hit.point.y + 0.001;
    this._syncMesh();
  }

  // cameraYaw: camera heading (radians); forward = (-sin, 0, -cos).
  update(dt, cameraYaw) {
    const n = this.cfg.substeps;
    const h = Math.min(dt, 0.05) / n;
    for (let i = 0; i < n; i++) this._substep(h, cameraYaw);
    this.input.jump = false; // edge-triggered
    this._syncMesh();
  }

  _substep(dt, yaw) {
    const c = this.cfg;
    const wasGround = this.onGround;

    // desired horizontal velocity, camera-relative
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    const rx = Math.cos(yaw), rz = -Math.sin(yaw);
    let wx = fx * this.input.forward + rx * this.input.right;
    let wz = fz * this.input.forward + rz * this.input.right;
    const wl = Math.hypot(wx, wz);
    const speed = this.input.run ? c.runSpeed : c.walkSpeed;
    if (wl > 1e-6) { wx = (wx / wl) * speed; wz = (wz / wl) * speed; } else { wx = 0; wz = 0; }
    const accel = (wasGround ? c.groundAccel : c.airAccel) * dt;
    const dvx = wx - this.velocity.x, dvz = wz - this.velocity.z;
    const dl = Math.hypot(dvx, dvz);
    if (dl <= accel || dl < 1e-9) { this.velocity.x = wx; this.velocity.z = wz; }
    else { this.velocity.x += (dvx / dl) * accel; this.velocity.z += (dvz / dl) * accel; }
    // turn toward the move direction over ~turnTime instead of snapping (exponential ease,
    // frame-rate independent); the velocity itself still follows the input at once
    if (wl > 1e-6) {
      const want = Math.atan2(wx, wz);
      const diff = Math.atan2(Math.sin(want - this.facing), Math.cos(want - this.facing));
      this.facing += diff * (1 - Math.exp(-dt / c.turnTime));
      this.facing = Math.atan2(Math.sin(this.facing), Math.cos(this.facing));
    }

    // jump
    if (this.input.jump && wasGround) {
      this.velocity.y = c.jumpSpeed;
      this.onGround = false;
      this.input.jump = false;
      this._jumping = true;
    }

    // integrate (exact for constant gravity)
    const vy0 = this.velocity.y;
    this.position.x += this.velocity.x * dt;
    this.position.z += this.velocity.z * dt;
    this.position.y += vy0 * dt - 0.5 * c.gravity * dt * dt;
    this.velocity.y = Math.max(vy0 - c.gravity * dt, -c.maxFallSpeed);

    // collide
    const contacts = this._resolve(wasGround && !this._jumping);
    this._resolve(wasGround && !this._jumping, contacts);

    if (contacts.ground || contacts.step) {
      if (this.velocity.y <= 0) {
        this.velocity.y = 0;
        this.onGround = true;
        this._jumping = false;
      } else {
        this.onGround = false; // still rising from a jump
      }
    } else if (wasGround && !this._jumping && this.velocity.y <= 0 && this._snapDown()) {
      this.velocity.y = 0;
      this.onGround = true;
      contacts.ground = true;
    } else {
      this.onGround = false;
    }
    if (contacts.ceiling && this.velocity.y > 0) this.velocity.y = 0;
    this.lastContacts = contacts;
  }

  _segment(pos = this.position) {
    const r = this.cfg.radius;
    _seg.start.set(pos.x, pos.y + r, pos.z);
    _seg.end.set(pos.x, pos.y + this.cfg.height - r, pos.z);
    return _seg;
  }

  // Push the capsule out of every triangle it overlaps. Returns contact flags.
  _resolve(allowStep, contacts = { ground: false, wall: false, ceiling: false, step: false }) {
    const c = this.cfg;
    const r = c.radius;
    const seg = this._segment();
    _box.makeEmpty();
    _box.expandByPoint(seg.start);
    _box.expandByPoint(seg.end);
    _box.min.addScalar(-r - c.skin);
    _box.max.addScalar(r + c.skin);
    const feetY = this.position.y;

    for (const col of this.level.collidersFor(_box)) {
      col.bvh.shapecast({
        intersectsBounds: (box) => box.intersectsBox(_box),
        intersectsTriangle: (tri) => {
          const dist = tri.closestPointToSegment(seg, _triPt, _capPt);
          if (dist >= r + c.skin) return false;
          tri.getNormal(_n);
          if (dist > 1e-6) _dir.subVectors(_capPt, _triPt).divideScalar(dist);
          else { _dir.copy(_n); if (_dir.y < 0) _dir.negate(); }
          const depth = r - dist;
          const faceContact = Math.abs(_dir.dot(_n)) > 0.985;
          const sphereCenterY = seg.start.y;

          // 1) walkable surface
          if (_dir.y >= this.cosSlope) {
            contacts.ground = true;
            if (depth > 0) _push.set(0, Math.min(depth / _dir.y, c.stepMax), 0);
            else return false;
          // 2) step edge: an edge (not a face) below the sphere centre, within stepMax of the feet
          } else if (allowStep && !faceContact && _triPt.y < sphereCenterY - 1e-4 &&
                     _triPt.y - feetY <= c.stepMax + c.skin && _dir.y > 0) {
            contacts.step = true;
            if (depth <= 0) return false;
            const hd = Math.hypot(_capPt.x - _triPt.x, _capPt.z - _triPt.z);
            const need = _triPt.y + Math.sqrt(Math.max(r * r - hd * hd, 0)) - sphereCenterY;
            if (need <= 0) return false;
            _push.set(0, Math.min(need, c.stepMax), 0);
          // 3) ceiling
          } else if (_dir.y < -0.5) {
            contacts.ceiling = true;
            if (depth <= 0) return false;
            _push.copy(_dir).multiplyScalar(depth);
          // 4) wall or too-steep slope: horizontal push only
          } else {
            if (depth <= 0) return false;
            contacts.wall = true;
            _h.set(_dir.x, 0, _dir.z);
            const hl = _h.length();
            if (hl < 1e-4) return false;
            _h.divideScalar(hl);
            _push.copy(_h).multiplyScalar(Math.min(depth / Math.max(hl, 0.5), r));
            // kill velocity into the wall
            const into = this.velocity.x * _h.x + this.velocity.z * _h.z;
            if (into < 0) { this.velocity.x -= _h.x * into; this.velocity.z -= _h.z * into; }
          }
          this.position.add(_push);
          seg.start.add(_push);
          seg.end.add(_push);
          return false;
        },
      });
    }
    return contacts;
  }

  // Drop up to stepMax onto a walkable floor (stairs / ramps going down).
  _snapDown() {
    const c = this.cfg;
    const start = _tmp.copy(this.position);
    const hit = this.level.raycast(
      new THREE.Vector3(start.x, start.y + 0.05, start.z), new THREE.Vector3(0, -1, 0), c.stepMax + 0.05 + c.skin,
    );
    if (hit) {
      const nrm = hit.face ? hit.face.normal : UP;
      if (Math.abs(nrm.y) >= this.cosSlope) {
        this.position.y = hit.point.y;
        return true;
      }
    }
    // centre ray missed (standing on an edge): try a capsule drop
    const saveY = this.position.y;
    this.position.y -= c.stepMax;
    const ct = this._resolve(true);
    if (ct.ground || ct.step) return true;
    this.position.y = saveY;
    return false;
  }

  _syncMesh() {
    this.mesh.position.copy(this.position);
    this.mesh.rotation.y = this.facing;
  }

  setOpacity(a) {
    this.bodyMaterial.opacity = a;
    this.bodyMaterial.depthWrite = a > 0.99;
  }
}
