// Flattens a city GLB (T-021 export: thousands of small mesh nodes, realised kit
// instances) into a few merged meshes for rendering and one world-space geometry
// for the BVH collider.
//
// Render buckets are keyed by material x layer:
//   solid    - everything else
//   roof     - root nodes with userData.bc_cat === 'roof' (and Z<NN>_ceilings); the
//              roof / ceiling cutaway toggle hides this layer
//   open     - openable parts (userData.bc_openable: pressure-door leaves, ticket-gate
//              paddles, one-off doors) and their descendants. Drawn as ghosts and
//              left out of the collider, so doors behave as open (D T-019.1)
//   backdrop - TETHER_upper, SITE_mountains / valley / river: never collide, drawn
//              without fog so the far tether reads from anywhere (its own far LOD)
import * as THREE from 'three';

const _v = new THREE.Vector3();
const _nm = new THREE.Matrix3();

// Baked ambient occlusion (art-pass zones): the GLB's occlusionTexture reads TEXCOORD_1 (uv1). Meshes in a
// bucket without uv1 sample this texel, which every AO atlas keeps white (ART-Z03_bake.py). AO_DIRECT is the
// share of the bake also applied to direct light: three.js applies aoMap to indirect light only, and the
// demo's sun lights interiors with no shadows.
const AO_WHITE_UV = [0.9993, 0.0007];
const AO_DIRECT = 0.75;

export function aoDirect(m) {
  m.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <aomap_fragment>', `#include <aomap_fragment>
#ifdef USE_AOMAP
	reflectedLight.directDiffuse *= mix( 1.0, ambientOcclusion, ${AO_DIRECT.toFixed(2)} );
	reflectedLight.directSpecular *= mix( 1.0, ambientOcclusion, ${AO_DIRECT.toFixed(2)} );
#endif`);
  };
  m.customProgramCacheKey = () => 'aoDirect';
}

export const DEFAULT_BACKDROP_NAMES = ['TETHER_upper', 'SITE_mountains', 'SITE_valley', 'SITE_river'];

// Textured (art-pass) materials keep their own alpha and get the shared environment map and
// anisotropic filtering; untextured greybox materials render exactly as before.
function layerMaterial(cache, base, layer, opts = {}) {
  const key = `${base.name || base.uuid}|${layer}`;
  if (cache[key]) return cache[key];
  const m = base.clone();
  m.side = THREE.DoubleSide;
  const textured = !!(base.map || base.normalMap || base.emissiveMap);
  if (/glass/i.test(base.name)) {
    m.transparent = true; m.depthWrite = false;
    if (!base.transparent) m.opacity = 0.35;
  }
  if (base.transparent) m.depthWrite = false;
  if (textured) {
    if (opts.envMap) { m.envMap = opts.envMap; m.envMapIntensity = opts.envMapIntensity ?? 0.6; }
    for (const t of [m.map, m.normalMap, m.roughnessMap, m.metalnessMap, m.emissiveMap]) {
      if (t && opts.anisotropy) t.anisotropy = opts.anisotropy;
    }
  }
  if (m.aoMap) aoDirect(m);
  if (layer === 'open') {
    m.transparent = true; m.opacity = 0.28; m.depthWrite = false;
    m.color = new THREE.Color(0xe0a040);
  }
  if (layer === 'backdrop') m.fog = false;
  cache[key] = m;
  return m;
}

// root: gltf.scene. opts: { materials (shared cache), backdropNames, roofTest(name), envMap,
//   envMapIntensity, anisotropy }.
export function prepareGltf(root, opts = {}) {
  const t0 = performance.now();
  const backdrop = new Set(opts.backdropNames || DEFAULT_BACKDROP_NAMES);
  const roofTest = opts.roofTest || (() => false);
  root.updateMatrixWorld(true);

  // pass 1: classify meshes, count sizes per bucket
  const buckets = new Map(); // key -> { material, layer, meshes: [], verts, idx }
  const col = { meshes: [], verts: 0, idx: 0 };
  // Anchors (D T-013.2): empty nodes whose glTF extras carry `fx` (steam emitters, T-013 / T-014 vents) or
  // `seat`. Merging drops the nodes, so their world position, up axis (node +Y) and extras are kept on
  // the merged group as userData.anchors (read by src/fx.js).
  const anchors = [];
  let meshCount = 0;
  const walk = (o, flags) => {
    const ud = o.userData || {};
    if (!o.isMesh && (ud.fx || ud.seat)) {
      anchors.push({
        name: o.name, extras: { ...ud },
        position: new THREE.Vector3().setFromMatrixPosition(o.matrixWorld),
        up: new THREE.Vector3(0, 1, 0).transformDirection(o.matrixWorld),
      });
    }
    const f = {
      roof: flags.roof || ud.bc_cat === 'roof' || roofTest(o.name),
      open: flags.open || ud.bc_openable === true,
      backdrop: flags.backdrop || backdrop.has(o.name),
    };
    if (o.isMesh && o.geometry && o.geometry.attributes.position) {
      meshCount++;
      const layer = f.backdrop ? 'backdrop' : f.open ? 'open' : f.roof ? 'roof' : 'solid';
      const mat = Array.isArray(o.material) ? o.material[0] : o.material;
      const key = `${mat.name || mat.uuid}|${layer}`;
      let b = buckets.get(key);
      if (!b) { b = { base: mat, layer, meshes: [], verts: 0, idx: 0, uv: false, uv1: false }; buckets.set(key, b); }
      const g = o.geometry;
      const nv = g.attributes.position.count;
      const ni = g.index ? g.index.count : nv;
      b.meshes.push(o); b.verts += nv; b.idx += ni;
      if (g.attributes.uv) b.uv = true;
      if (g.attributes.uv1) b.uv1 = true;
      if (!f.open && !f.backdrop) { col.meshes.push(o); col.verts += nv; col.idx += ni; }
    }
    for (const c of o.children) walk(c, f);
  };
  walk(root, { roof: false, open: false, backdrop: false });

  // pass 2: merge
  const group = new THREE.Group();
  group.name = root.name;
  group.userData.anchors = anchors;
  let renderTris = 0;
  for (const b of buckets.values()) {
    const pos = new Float32Array(b.verts * 3);
    const nrm = new Float32Array(b.verts * 3);
    const index = new Uint32Array(b.idx);
    const uvs = b.uv ? new Float32Array(b.verts * 2) : null; // meshes without UVs stay at (0, 0)
    const uv1 = b.uv1 ? new Float32Array(b.verts * 2) : null;
    let vo = 0, io = 0;
    for (const o of b.meshes) {
      const g = o.geometry;
      const p = g.attributes.position, n = g.attributes.normal;
      if (uvs && g.attributes.uv) {
        const t = g.attributes.uv;
        for (let i = 0; i < t.count; i++) { uvs[(vo + i) * 2] = t.getX(i); uvs[(vo + i) * 2 + 1] = t.getY(i); }
      }
      if (uv1) {
        const t = g.attributes.uv1;
        for (let i = 0; i < g.attributes.position.count; i++) {
          uv1[(vo + i) * 2] = t ? t.getX(i) : AO_WHITE_UV[0];
          uv1[(vo + i) * 2 + 1] = t ? t.getY(i) : AO_WHITE_UV[1];
        }
      }
      const m = o.matrixWorld;
      _nm.getNormalMatrix(m);
      for (let i = 0; i < p.count; i++) {
        _v.fromBufferAttribute(p, i).applyMatrix4(m);
        pos[(vo + i) * 3] = _v.x; pos[(vo + i) * 3 + 1] = _v.y; pos[(vo + i) * 3 + 2] = _v.z;
        if (n) {
          _v.fromBufferAttribute(n, i).applyMatrix3(_nm).normalize();
          nrm[(vo + i) * 3] = _v.x; nrm[(vo + i) * 3 + 1] = _v.y; nrm[(vo + i) * 3 + 2] = _v.z;
        }
      }
      if (g.index) { const gi = g.index.array; for (let i = 0; i < gi.length; i++) index[io + i] = gi[i] + vo; io += gi.length; }
      else { for (let i = 0; i < p.count; i++) index[io + i] = vo + i; io += p.count; }
      vo += p.count;
    }
    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geom.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
    if (uvs) geom.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    if (uv1) geom.setAttribute('uv1', new THREE.BufferAttribute(uv1, 2));
    geom.setIndex(new THREE.BufferAttribute(index, 1));
    geom.computeBoundingBox(); geom.computeBoundingSphere();
    const mesh = new THREE.Mesh(geom, layerMaterial(opts.materials || {}, b.base, b.layer, opts));
    mesh.name = `${root.name}:${b.base.name}:${b.layer}`;
    mesh.userData.layer = b.layer;
    mesh.userData.isRoof = b.layer === 'roof';
    if (b.layer === 'open') mesh.renderOrder = 2;
    group.add(mesh);
    renderTris += b.idx / 3;
  }

  // collider: positions only, world space, indexed
  let colliderGeom = null;
  if (col.meshes.length) {
    const pos = new Float32Array(col.verts * 3);
    const index = new Uint32Array(col.idx);
    let vo = 0, io = 0;
    for (const o of col.meshes) {
      const g = o.geometry, p = g.attributes.position, m = o.matrixWorld;
      for (let i = 0; i < p.count; i++) {
        _v.fromBufferAttribute(p, i).applyMatrix4(m);
        pos[(vo + i) * 3] = _v.x; pos[(vo + i) * 3 + 1] = _v.y; pos[(vo + i) * 3 + 2] = _v.z;
      }
      if (g.index) { const gi = g.index.array; for (let i = 0; i < gi.length; i++) index[io + i] = gi[i] + vo; io += gi.length; }
      else { for (let i = 0; i < p.count; i++) index[io + i] = vo + i; io += p.count; }
      vo += p.count;
    }
    colliderGeom = new THREE.BufferGeometry();
    colliderGeom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    colliderGeom.setIndex(new THREE.BufferAttribute(index, 1));
  }

  // free the per-node source geometry (never uploaded)
  root.traverse((o) => { if (o.isMesh) o.geometry.dispose(); });

  return {
    group, colliderGeom,
    stats: {
      meshNodes: meshCount, drawCalls: group.children.length, renderTris,
      colliderTris: col.idx / 3, openableMeshes: [...buckets.values()].filter((b) => b.layer === 'open').reduce((a, b) => a + b.meshes.length, 0),
      anchors: anchors.length, mergeMs: Math.round(performance.now() - t0),
    },
  };
}
