// Level: loads OBJ / GLB parts from a list, builds one three-mesh-bvh collider
// per part, and streams parts in and out by the player's distance to their
// footprint. A part may have detail levels (LODs): a full version near the player
// and a lighter stand-in further out; only one is shown and collides at a time.
// All coordinates are city metres (X east, Y up, Z south).
import * as THREE from 'three';
import { OBJLoader } from 'three/addons/loaders/OBJLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { MeshBVH } from 'three-mesh-bvh';
import { prepareGltf } from './gltfmerge.js';
import { ZONES } from './config.js';

// Greybox palette (build/greybox.mtl), keyed by the OBJ material / group kind.
const KIND_COLORS = {
  surface: 0xccc9bf, wall: 0x8c8c8c, structure: 0x595961, volume: 0xb3ad9e,
  vertical: 0x4da666, kit: 0x2b8fa3, oneoff: 0xd9822b, prop: 0x7a709c,
  water: 0x6699cc, ceiling: 0xe6e6e0,
};
// Group names the roof/ceiling toggle hides (OBJ: z03_ceiling_*, roof surfaces *-RF*).
const DEFAULT_ROOF_PATTERN = '_ceiling_|[-_]RF([-_]|$)|roof|ceiling';
const DEFAULT_NOCOLLIDE_PATTERN = '_water_|nocollide';

const _box = new THREE.Box3();
const _v = new THREE.Vector3();
const _m = new THREE.Matrix4();
const _mi = new THREE.Matrix4();

function kindOf(name) {
  const m = /^z\d+_([a-z]+)_/.exec(name || '');
  return m ? m[1] : null;
}

function pointInPolygon(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i];
    const [xj, zj] = poly[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

function rectDistance(x, z, b) {
  const dx = Math.max(b.minX - x, 0, x - b.maxX);
  const dz = Math.max(b.minZ - z, 0, z - b.maxZ);
  return Math.hypot(dx, dz);
}

// Merge every collidable mesh under `root` into one world-space, position-only geometry.
function buildColliderGeometry(root, noCollide) {
  root.updateMatrixWorld(true);
  const chunks = [];
  let total = 0;
  const pushMesh = (geom, matrix) => {
    const pos = geom.attributes.position;
    if (!pos) return;
    const index = geom.index;
    const count = index ? index.count : pos.count;
    const out = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const vi = index ? index.getX(i) : i;
      _v.fromBufferAttribute(pos, vi).applyMatrix4(matrix);
      out[i * 3] = _v.x; out[i * 3 + 1] = _v.y; out[i * 3 + 2] = _v.z;
    }
    chunks.push(out);
    total += out.length;
  };
  root.traverse((o) => {
    if (!o.isMesh || o.userData.noCollide) return;
    if (noCollide && noCollide.test(o.name)) return;
    if (o.isInstancedMesh) {
      for (let k = 0; k < o.count; k++) {
        o.getMatrixAt(k, _mi);
        _m.multiplyMatrices(o.matrixWorld, _mi);
        pushMesh(o.geometry, _m);
      }
    } else {
      pushMesh(o.geometry, o.matrixWorld);
    }
  });
  const merged = new Float32Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }
  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.BufferAttribute(merged, 3));
  return geom;
}

export class Level {
  constructor(scene) {
    this.scene = scene;
    this.parts = [];          // { def, bounds, lods: [lod], active, state, group, collider }
    this.colliders = [];      // loaded collider records { id, bvh, mesh, box }
    this.roofVisible = true;
    this.doorsVisible = false; // openable leaves / paddles: open (hidden) by default
    this.debugColliders = false;
    this.loadMargin = 250;
    this.unloadMargin = 400;
    this.objLoader = new OBJLoader();
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setMeshoptDecoder(MeshoptDecoder);
    this.materials = {};
    this.gltfMaterials = {};  // shared GLB material clones per material x layer
    this.maxConcurrent = 2;   // parallel part loads (keeps parse / merge spikes and memory down)
    this._active = 0;
    this._queue = [];
    this.log = [];            // per-part load timings { id, fetchMs, mergeMs, bvhMs, ... }
    this.envMap = null;       // set by main.js: environment for textured (art-pass) materials
    this.anisotropy = 1;
    this.wireMaterial = new THREE.MeshBasicMaterial({ color: 0x00ff88, wireframe: true, transparent: true, opacity: 0.35, depthTest: true });
  }

  // opts.greybox: load each part's greybox_url (when it has one) instead of its art-pass url.
  async init(url, opts = {}) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`levels list ${url}: HTTP ${res.status}`);
    const cfg = await res.json();
    this.loadMargin = cfg.load_margin_m ?? this.loadMargin;
    this.unloadMargin = cfg.unload_margin_m ?? this.unloadMargin;
    this.roofPattern = new RegExp(cfg.roof_pattern || DEFAULT_ROOF_PATTERN, 'i');
    this.noCollidePattern = new RegExp(cfg.nocollide_pattern || DEFAULT_NOCOLLIDE_PATTERN, 'i');
    this.backdropNames = cfg.backdrop_names || undefined;
    this.manifestUrl = cfg.manifest || null;
    for (const def of cfg.parts) {
      if (opts.greybox && def.greybox_url) def.url = def.greybox_url;
      let bounds = null;
      if (def.bounds) bounds = def.bounds;
      else if (def.zone) bounds = ZONES.find((z) => z.id === def.zone)?.bounds ?? null;
      // lods[0] is the most detailed. Each loads within load_m of the footprint and
      // unloads past unload_m; the coarsest uses the global load / unload margins.
      const lods = [];
      if (def.lod && !opts.greybox) {
        lods.push(this._lodSlot('near', def.url, def.lod.near_m, def.lod.out_m));
        lods.push(this._lodSlot('far', def.lod.far_url || def.greybox_url, this.loadMargin, this.unloadMargin));
      } else {
        lods.push(this._lodSlot('full', def.url, this.loadMargin, this.unloadMargin));
      }
      this.parts.push({ def, bounds, lods, active: null, state: 'idle', group: null, collider: null });
    }
  }

  _lodSlot(name, url, loadM, unloadM) {
    return { name, url, loadM, unloadM, state: 'idle', group: null, collider: null, promise: null };
  }

  // Most detailed LOD whose load range covers distance d (the coarsest if none does).
  _targetLod(p, d) {
    return p.lods.find((l) => d <= l.loadM) ?? p.lods[p.lods.length - 1];
  }

  // Load every part whose footprint is within `radius` (default: the load margin) of
  // (x, z), plus the always-loaded parts; resolves when they are in. The rest of the
  // load radius streams in afterwards through update().
  async ensureAround(x, z, radius = this.loadMargin) {
    const jobs = [];
    for (const p of this.parts) {
      const d = this._streamDistance(p, x, z);
      if (d <= radius) jobs.push(this._load(p, this._targetLod(p, d), true));
    }
    await Promise.all(jobs);
  }

  // Distance used for streaming; parts without zone / bounds in levels.json are always loaded.
  _streamDistance(p, x, z) {
    if (!p.def.zone && !p.def.bounds) return 0;
    return rectDistance(x, z, p.bounds);
  }

  // Called every frame (cheap): starts loads / unloads by distance with hysteresis.
  // A finer LOD only unloads once a coarser one is loaded to take over, so a part
  // never blinks out while the player walks away from it.
  update(playerPos) {
    for (const p of this.parts) {
      const d = this._streamDistance(p, playerPos.x, playerPos.z);
      const n = p.lods.length;
      const gone = d > p.lods[n - 1].unloadM; // past every LOD: drop them all
      for (let i = 0; i < n; i++) {
        const l = p.lods[i];
        if (l.state === 'idle' && d <= l.loadM) this._load(p, l);
        else if (l.state === 'loaded' && d > l.unloadM) {
          const coarser = p.lods.slice(i + 1);
          if (gone || coarser.some((c) => c.state === 'loaded')) this._unload(p, l);
          else for (const c of coarser) this._load(p, c);
        }
      }
    }
  }

  // Show and collide with the most detailed loaded LOD only.
  _refresh(p) {
    const active = p.lods.find((l) => l.state === 'loaded') ?? null;
    for (const l of p.lods) {
      if (l.group) l.group.visible = l === active;
      if (l.collider) {
        const on = l === active;
        const i = this.colliders.indexOf(l.collider);
        if (on && i < 0) this.colliders.push(l.collider);
        if (!on && i >= 0) this.colliders.splice(i, 1);
        l.collider.mesh.visible = on && this.debugColliders;
      }
    }
    p.active = active;
    p.group = active?.group ?? null;
    p.collider = active?.collider ?? null;
    p.state = active ? 'loaded' : p.lods.some((l) => l.state === 'loading') ? 'loading' : 'idle';
  }

  _material(kind) {
    const key = kind || 'default';
    if (!this.materials[key]) {
      this.materials[key] = new THREE.MeshStandardMaterial({
        color: KIND_COLORS[kind] ?? 0xb0b0b0, roughness: 0.9, metalness: 0.0,
        side: THREE.DoubleSide, flatShading: true,
      });
    }
    return this.materials[key];
  }

  _load(p, lod, urgent = false) {
    if (lod.state !== 'idle') return lod.promise;
    lod.state = 'loading';
    if (!p.active) p.state = 'loading';
    lod.promise = new Promise((resolve) => {
      const job = () => this._doLoad(p, lod).then(resolve);
      if (urgent) this._queue.unshift(job); else this._queue.push(job);
      this._pump();
    });
    return lod.promise;
  }

  _pump() {
    while (this._active < this.maxConcurrent && this._queue.length) {
      const job = this._queue.shift();
      this._active++;
      job().finally(() => { this._active--; this._pump(); });
    }
  }

  _doLoad(p, lod) {
    const url = lod.url;
    const isObj = /\.obj(\?|$)/i.test(url);
    const t0 = performance.now();
    const rec = { id: p.def.id, lod: lod.name };
    return (async () => {
      let root;
      let colliderGeom = null;
      if (isObj) {
        root = await this.objLoader.loadAsync(url);
        rec.fetchMs = Math.round(performance.now() - t0);
        root.traverse((o) => {
          if (!o.isMesh) return;
          const matName = Array.isArray(o.material) ? o.material[0]?.name : o.material?.name;
          const kind = kindOf(o.name) || matName;
          o.material = this._material(kind);
          o.userData.kind = kind;
        });
        root.name = p.def.id;
        root.traverse((o) => {
          if (o.isMesh) o.userData.isRoof = this.roofPattern.test(o.name) || this.roofPattern.test(o.parent?.name || '');
        });
        if (p.def.collide !== false) colliderGeom = buildColliderGeometry(root, this.noCollidePattern);
      } else {
        const gltf = await this.gltfLoader.loadAsync(url);
        rec.fetchMs = Math.round(performance.now() - t0);
        gltf.scene.name = p.def.id;
        const out = prepareGltf(gltf.scene, {
          materials: this.gltfMaterials,
          backdropNames: this.backdropNames,
          roofTest: (n) => /^Z\d+_ceilings$/i.test(n || ''),
          envMap: this.envMap,
          anisotropy: this.anisotropy,
        });
        root = out.group;
        if (p.def.collide !== false) colliderGeom = out.colliderGeom;
        Object.assign(rec, out.stats);
      }
      let collider = null;
      if (colliderGeom) {
        const tb = performance.now();
        const bvh = new MeshBVH(colliderGeom, { targetLeafSize: 10 });
        rec.bvhMs = Math.round(performance.now() - tb);
        colliderGeom.boundsTree = bvh;
        const mesh = new THREE.Mesh(colliderGeom, this.wireMaterial);
        mesh.name = `${p.def.id}_collider`;
        mesh.visible = this.debugColliders;
        mesh.raycast = () => {}; // never picked by generic raycasters
        const box = new THREE.Box3();
        bvh.getBoundingBox(box);
        const triangles = colliderGeom.index ? colliderGeom.index.count / 3 : colliderGeom.attributes.position.count / 3;
        collider = { id: p.def.id, lod: lod.name, bvh, mesh, box, triangles };
        mesh.visible = false; // _refresh shows it when this LOD becomes active
        this.scene.add(mesh);
      }
      if (!p.bounds) {
        const b = new THREE.Box3().setFromObject(root);
        p.bounds = { minX: b.min.x, maxX: b.max.x, minZ: b.min.z, maxZ: b.max.z };
      }
      root.visible = false;
      this.scene.add(root);
      lod.group = root;
      lod.collider = collider;
      lod.state = 'loaded';
      this._applyRoof(root);
      this._refresh(p);
      rec.totalMs = Math.round(performance.now() - t0);
      this.log.push(rec);
      return p;
    })().catch((err) => {
      lod.state = 'error';
      this._refresh(p);
      if (!p.active && p.lods.every((l) => l.state === 'error')) p.state = 'error';
      console.warn(`level part ${p.def.id} (${lod.name}) failed: ${err.message}`);
      return p;
    });
  }

  _unload(p, lod) {
    if (lod.state !== 'loaded') return; // let an in-flight load finish; next update decides
    lod.state = 'idle';
    this._refresh(p);
    this.scene.remove(lod.group);
    lod.group.traverse((o) => { if (o.isMesh) o.geometry.dispose(); });
    if (lod.collider) {
      this.scene.remove(lod.collider.mesh);
      lod.collider.mesh.geometry.dispose();
    }
    lod.group = null; lod.collider = null; lod.promise = null;
  }

  _applyRoof(root) {
    root.traverse((o) => {
      if (!o.isMesh) return;
      if (o.userData.isRoof) o.visible = this.roofVisible;
      if (o.userData.layer === 'open') o.visible = this.doorsVisible;
    });
  }

  // Show the openable parts (door leaves, gate paddles) as ghosts; they never collide.
  setDoorsVisible(v) {
    this.doorsVisible = v;
    for (const p of this.parts) for (const l of p.lods) if (l.group) this._applyRoof(l.group);
  }

  setRoofVisible(v) {
    this.roofVisible = v;
    for (const p of this.parts) for (const l of p.lods) if (l.group) this._applyRoof(l.group);
  }

  setDebugColliders(v) {
    this.debugColliders = v;
    for (const c of this.colliders) c.mesh.visible = v;
  }

  // Colliders whose bounds overlap `box`.
  collidersFor(box) {
    return this.colliders.filter((c) => c.box.intersectsBox(box));
  }

  // Closest hit along a ray across all loaded colliders, or null. far in metres.
  raycast(origin, dir, far = Infinity) {
    const ray = new THREE.Ray(origin, dir);
    let best = null;
    for (const c of this.colliders) {
      const hit = c.bvh.raycastFirst(ray, THREE.DoubleSide, 0, far);
      if (hit && hit.distance <= far && (!best || hit.distance < best.distance)) best = hit;
    }
    return best;
  }

  // Distance from a point to the nearest collider surface (Infinity if none within maxDist).
  clearance(point, maxDist = 50) {
    let best = Infinity;
    _box.min.copy(point).addScalar(-maxDist);
    _box.max.copy(point).addScalar(maxDist);
    for (const c of this.collidersFor(_box)) {
      const hit = c.bvh.closestPointToPoint(point, {}, 0, maxDist);
      if (hit && hit.distance < best) best = hit.distance;
    }
    return best;
  }

  zoneAt(x, z) {
    for (const zone of ZONES) if (pointInPolygon(x, z, zone.polygon)) return zone.id;
    return null;
  }

  stats() {
    return {
      parts: this.parts.map((p) => ({
        id: p.def.id, state: p.state, lod: p.active?.name ?? null,
        lods: p.lods.map((l) => ({ name: l.name, state: l.state })),
      })),
      loads: this.log,
      colliders: this.colliders.map((c) => ({ id: c.id, triangles: c.triangles })),
    };
  }
}
