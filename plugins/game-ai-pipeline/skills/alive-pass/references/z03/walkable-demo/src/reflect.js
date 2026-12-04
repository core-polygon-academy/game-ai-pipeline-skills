// Wet floor reflections (zone 03 alive pass, T-006): a planar mirror of the scene across the hall
// floor (y = REFLECT.plane_y), drawn into the floor materials.
//
// Pass (Reflection.render, before the main render): a virtual camera = the player camera mirrored in
// the plane and flipped in x (so it stays right-handed and the winding is unchanged), same projection,
// renders the scene into a half-resolution HDR target with a world clip plane clip_m above the floor
// (the floor, its flush overlays and anything under it stay out). A floor point P lies on the
// plane, so it shows in that image at the player's screen position mirrored in x: the floor samples
// it at (1 - u, v) of its own gl_FragCoord. A mip chain (dual-filter downsamples) gives blur levels.
// The pass only runs while the look has `reflect`, the HUD toggle is on, the focus is inside zone 03's
// bounds (+ margin_m) and its floor rectangle is in the view frustum; otherwise uReflOn = 0 and the
// floor shader skips it.
//
// Floor shader (patchFloor(), on the looks' FLOOR materials), only where the fragment is flat
// (geometry normal up) and within band_m of the plane:
//   base layer - the material's own image-based specular `radiance` (the look's env map) is replaced
//                by the planar image, blurred by the material roughness (x blur levels) and stretched
//                along screen y (three taps, streak x roughness in uv, like glossy reflections at a
//                grazing view), weight `base`; the material's BRDF (Fresnel, metalness, AO) then
//                applies to it: the soft dry sheen.
//   water film - wetness w = roughnessMap.r (T-005 contract, materials with userData.wet_tex; `other`
//                for floors without one), mask = smoothstep(wet_edge, w). A sharp (coat_lod) Schlick
//                coat with F0 `f0` on the flat geometry normal: outgoing = mix(outgoing, planar, F x mask
//                x strength). Puddles mirror sharply at grazing angles, dry plate keeps only the sheen.
//   distortion - the normal map's deviation from the geometry normal (view space) offsets the lookup
//                by `distort` (screen uv per unit), more on dry plate (studs) than in flattened puddles.
//   diffuse tint - setFloorDiffuse([r, g, b]) multiplies the floors' diffuse light (hemisphere, key and pool
//                lights; not their specular or the mirror image), on the art floors with a wetness map
//                (the zone 03 steel and paint; greybox floors elsewhere keep theirs) whether or not the pass runs: LOOKS.<id>.floorDiffuse (T-016: the hall cools the steel so only reflected lights
//                stay warm).
// Other passes may add meshes the scene does not hold (addSource: { reflectables, setReflection }).
import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { REFLECT, ZONES } from './config.js';

const LEVELS = REFLECT.levels;

// Shared uniforms: every patched floor material points at the same objects.
const U = {
  uReflOn: { value: 0 },
  uReflInvRes: { value: new THREE.Vector2(1, 1) },
  uReflPlaneY: { value: REFLECT.plane_y },
  uReflBand: { value: new THREE.Vector2(...REFLECT.band_m) },
  // strength, base, f0, distort
  uReflA: { value: new THREE.Vector4(1, 0.6, 0.04, 0.03) },
  // blur (lod per unit roughness), coat_lod, other (wetness without a map), max lod
  uReflB: { value: new THREE.Vector4(10, 0.3, 0.2, LEVELS - 1) },
  uReflWetEdge: { value: new THREE.Vector2(0.15, 0.8) },
  uReflGain: { value: 1 },
  uReflStreak: { value: 0 },
  uFloorDiffuse: { value: new THREE.Color(1, 1, 1) },
};

// The look's floor diffuse-light tint (linear rgb multipliers; [1, 1, 1] = off).
export function setFloorDiffuse(rgb) {
  U.uFloorDiffuse.value.setRGB(...(rgb ?? [1, 1, 1]));
}
for (let i = 0; i < LEVELS; i++) U[`uRefl${i}`] = { value: null };

// Dual-filter downsample: centre x 4 + four diagonal taps half a destination texel out, / 8.
const DownShader = {
  uniforms: { tMap: { value: null }, uTexel: { value: new THREE.Vector2() } },
  vertexShader: /* glsl */`
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tMap;
    uniform vec2 uTexel;
    varying vec2 vUv;
    void main() {
      vec3 c = texture2D( tMap, vUv ).rgb * 4.0;
      c += texture2D( tMap, vUv + uTexel * vec2( -1.0, -1.0 ) ).rgb;
      c += texture2D( tMap, vUv + uTexel * vec2( 1.0, -1.0 ) ).rgb;
      c += texture2D( tMap, vUv + uTexel * vec2( -1.0, 1.0 ) ).rgb;
      c += texture2D( tMap, vUv + uTexel * vec2( 1.0, 1.0 ) ).rgb;
      gl_FragColor = vec4( min( c / 8.0, vec3( 64.0 ) ), 1.0 );
    }`,
};

const samplers = Array.from({ length: LEVELS }, (_, i) => `uniform sampler2D uRefl${i};`).join('\n');
// levels from 2 up are read with four bilinear taps (a tent over 4 x 4 texels), so their large texels
// upsample smoothly instead of as bilinear diamonds
const levelFn = Array.from({ length: LEVELS }, (_, i) => `${i ? 'else ' : ''}if ( i == ${i} ) return ${i < 2 ? 'textureLod' : 'reflTent'}( uRefl${i}, uv, 0.0 ).rgb;`).join('\n\t\t');

const PARS = /* glsl */`
uniform float uReflOn;
uniform vec2 uReflInvRes;
uniform float uReflPlaneY;
uniform vec2 uReflBand;
uniform vec4 uReflA;
uniform vec4 uReflB;
uniform vec2 uReflWetEdge;
uniform float uReflGain;
uniform float uReflStreak;
uniform vec3 uFloorDiffuse;
${samplers}
varying float vReflY;
vec4 reflTent( sampler2D t, vec2 uv, float lod ) {
	vec2 h = 0.5 / vec2( textureSize( t, 0 ) );
	return 0.25 * ( textureLod( t, uv + vec2( -h.x, -h.y ), lod ) + textureLod( t, uv + vec2( h.x, -h.y ), lod )
		+ textureLod( t, uv + vec2( -h.x, h.y ), lod ) + textureLod( t, uv + vec2( h.x, h.y ), lod ) );
}
vec3 reflLevel( int i, vec2 uv ) {
		${levelFn}
		return vec3( 0.0 );
}
// lod 0 = the half-res image; between whole levels the two neighbours are blended
vec3 reflSample( vec2 uv, float lod ) {
	lod = clamp( lod, 0.0, uReflB.w );
	float l0 = floor( lod );
	float f = lod - l0;
	vec3 c = reflLevel( int( l0 ), uv );
	if ( f > 0.01 ) c = mix( c, reflLevel( int( l0 ) + 1, uv ), f );
	return c * uReflGain;
}`;

// Applied once per floor material (looks.js _applyStd). Chains after any existing hook.
export function patchFloor(m) {
  const prev = m.onBeforeCompile;
  const prevKey = m.customProgramCacheKey();
  const wetMap = !!m.userData.wet_tex && !!m.roughnessMap;
  m.onBeforeCompile = function (sh, r) {
    prev.call(this, sh, r);
    for (const [k, v] of Object.entries(U)) sh.uniforms[k] = v;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float vReflY;')
      .replace('#include <project_vertex>', `#include <project_vertex>
	vReflY = ( modelMatrix * vec4( transformed, 1.0 ) ).y;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>\n${PARS}`)
      .replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>
	float reflW = 0.0;
	vec3 reflCoat = vec3( 0.0 );
	float reflWet = 0.0;
	if ( uReflOn > 0.5 ) {
		vec3 reflUp = normalize( ( viewMatrix * vec4( 0.0, 1.0, 0.0, 0.0 ) ).xyz );
		reflW = smoothstep( 0.96, 0.99, dot( nonPerturbedNormal, reflUp ) )
			* ( 1.0 - smoothstep( uReflBand.x, uReflBand.y, abs( vReflY - uReflPlaneY ) ) );
	}
	if ( reflW > 0.0 ) {
		${wetMap ? 'reflWet = texture2D( roughnessMap, vRoughnessMapUv ).r;' : 'reflWet = uReflB.z;'}
		reflWet = smoothstep( uReflWetEdge.x, uReflWetEdge.y, reflWet );
		vec2 reflUv = gl_FragCoord.xy * uReflInvRes + ( normal.xy - nonPerturbedNormal.xy ) * uReflA.w;
		reflUv = clamp( vec2( 1.0 - reflUv.x, reflUv.y ), vec2( 0.001 ), vec2( 0.999 ) );
		#if defined( RE_IndirectSpecular )
		float reflLod = material.roughness * uReflB.x;
		vec2 reflSt = vec2( 0.0, material.roughness * uReflStreak );
		vec3 reflBase = reflSample( reflUv, reflLod ) * 0.5
			+ ( reflSample( clamp( reflUv + reflSt, 0.001, 0.999 ), reflLod ) + reflSample( clamp( reflUv - reflSt, 0.001, 0.999 ), reflLod ) ) * 0.25;
		radiance = mix( radiance, reflBase, reflW * uReflA.y );
		#endif
		reflCoat = reflSample( reflUv, uReflB.y );
	}`)
      .replace('#include <aomap_fragment>', wetMap ? `#include <aomap_fragment>
	reflectedLight.directDiffuse *= uFloorDiffuse;
	reflectedLight.indirectDiffuse *= uFloorDiffuse;` : '#include <aomap_fragment>')
      .replace('#include <opaque_fragment>', `if ( reflW > 0.0 ) {
		float reflNv = saturate( dot( nonPerturbedNormal, normalize( vViewPosition ) ) );
		float reflF = uReflA.z + ( 1.0 - uReflA.z ) * pow( 1.0 - reflNv, 5.0 );
		outgoingLight = mix( outgoingLight, reflCoat, saturate( reflF * reflWet * reflW * uReflA.x ) );
	}
	#include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => `${prevKey}|reflect${wetMap ? 'W' : ''}`;
  m.userData.reflect = true;
  m.needsUpdate = true;
}

export class Reflection {
  // hooks.pools(camera): write the look's pool-light uniforms for that camera (they are view space).
  constructor(renderer, scene, camera, hooks = {}) {
    this.renderer = renderer;
    this.scene = scene;
    this.camera = camera;
    this.hooks = hooks;
    this.enabled = false;   // the look has reflect settings and the HUD toggle is on
    this.active = false;    // the pass ran this frame
    this.cfg = null;
    this.sources = [];
    this.virt = new THREE.PerspectiveCamera();
    this.virt.matrixAutoUpdate = false;
    this.virt.matrixWorldAutoUpdate = false;
    this.plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(REFLECT.plane_y + REFLECT.clip_m));
    const opts = { type: THREE.HalfFloatType, depthBuffer: false };
    this.rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
    this.mips = Array.from({ length: LEVELS - 1 }, () => new THREE.WebGLRenderTarget(1, 1, opts));
    // bound in place of the target while it is drawn (a sampled render target is a feedback loop)
    this.black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
    this.black.needsUpdate = true;
    U.uRefl0.value = this.rt.texture;
    this.mips.forEach((t, i) => { U[`uRefl${i + 1}`].value = t.texture; });
    this.down = new THREE.ShaderMaterial({
      uniforms: THREE.UniformsUtils.clone(DownShader.uniforms),
      vertexShader: DownShader.vertexShader, fragmentShader: DownShader.fragmentShader,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.down);
    const z = ZONES.find((q) => q.id === REFLECT.zone)?.bounds;
    const m = REFLECT.margin_m;
    this.zone = z ? { minX: z.minX - m, maxX: z.maxX + m, minZ: z.minZ - m, maxZ: z.maxZ + m } : null;
    this.zoneBox = z ? new THREE.Box3(new THREE.Vector3(z.minX, REFLECT.plane_y - 0.2, z.minZ), new THREE.Vector3(z.maxX, REFLECT.plane_y + 0.2, z.maxZ)) : null;
    this.inZone = false;
    this._frustum = new THREE.Frustum();
    this._pv = new THREE.Matrix4();
    this._mirror = new THREE.Matrix4().set(1, 0, 0, 0, 0, -1, 0, 2 * REFLECT.plane_y, 0, 0, 1, 0, 0, 0, 0, 1);
    this._flipX = new THREE.Matrix4().makeScale(-1, 1, 1);
    this._size = new THREE.Vector2();
    this.stats = { ms: 0, frames: 0 };
  }

  // A pass that draws its own meshes (e.g. the billboard crowd, T-008): src.reflectables (meshes in
  // the scene that must be drawn in the reflection), src.setReflection(on, strength) and
  // src.reflectPass(inPass), called around the mirror render (the crowd dims itself there, T-016).
  addSource(src) {
    if (!src || this.sources.includes(src)) return;
    this.sources.push(src);
    src.setReflection?.(this.enabled, src.reflection?.strength);
  }

  // cfg: the look's `reflect` settings (null = off for that look); on: the HUD toggle.
  set(cfg, on) {
    this.cfg = cfg || null;
    this.enabled = !!cfg && !!on;
    if (cfg) {
      U.uReflA.value.set(cfg.strength, cfg.base, cfg.f0, cfg.distort);
      U.uReflB.value.set(cfg.blur, cfg.coat_lod, cfg.other, LEVELS - 1);
      U.uReflWetEdge.value.set(...cfg.wet_edge);
      U.uReflGain.value = cfg.gain ?? 1;
      U.uReflStreak.value = cfg.streak ?? 0;
    }
    for (const s of this.sources) s.setReflection?.(this.enabled, s.reflection?.strength);
    if (!this.enabled) { U.uReflOn.value = 0; this.active = false; }
  }

  // focus: the player (walk) or the overview centre.
  update(focus) {
    const z = this.zone;
    this.inZone = !!z && focus.x >= z.minX && focus.x <= z.maxX && focus.z >= z.minZ && focus.z <= z.maxZ;
  }

  setSize(w, h) {
    const s = REFLECT.scale;
    let rw = Math.max(1, Math.round(w * s)), rh = Math.max(1, Math.round(h * s));
    this.rt.setSize(rw, rh);
    for (const t of this.mips) { rw = Math.max(1, Math.ceil(rw / 2)); rh = Math.max(1, Math.ceil(rh / 2)); t.setSize(rw, rh); }
  }

  _visible() {
    const cam = this.camera;
    if (!this.enabled || !this.inZone || !this.zoneBox) return false;
    if (cam.position.y <= REFLECT.plane_y + 0.05) return false;
    cam.updateMatrixWorld();
    this._pv.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    this._frustum.setFromProjectionMatrix(this._pv, cam.coordinateSystem, cam.reversedDepth);
    return this._frustum.intersectsBox(this.zoneBox);
  }

  // Render the mirror image and its blur levels; sets uReflOn for the floors.
  render() {
    this.active = this._visible();
    U.uReflOn.value = this.active ? 1 : 0;
    if (!this.active) return;
    const t0 = performance.now();
    const r = this.renderer, cam = this.camera, v = this.virt;
    r.getDrawingBufferSize(this._size);
    if (this.rt.width !== Math.max(1, Math.round(this._size.x * REFLECT.scale)) || this.rt.height !== Math.max(1, Math.round(this._size.y * REFLECT.scale))) {
      this.setSize(this._size.x, this._size.y);
    }
    U.uReflInvRes.value.set(1 / this._size.x, 1 / this._size.y);

    // mirrored, x-flipped camera with the player camera's projection
    v.matrixWorld.multiplyMatrices(this._mirror, cam.matrixWorld).multiply(this._flipX);
    v.matrixWorldInverse.copy(v.matrixWorld).invert();
    v.projectionMatrix.copy(cam.projectionMatrix);
    v.projectionMatrixInverse.copy(cam.projectionMatrixInverse);
    v._reversedDepth = cam.reversedDepth; // the renderer would otherwise rebuild the projection
    v.near = cam.near; v.far = cam.far;
    this.hooks.pools?.(v);

    const prevTarget = r.getRenderTarget(), prevClip = r.clippingPlanes, prevAuto = r.autoClear;
    U.uReflOn.value = 0;
    U.uRefl0.value = this.black;
    r.clippingPlanes = [this.plane];
    r.autoClear = true;
    r.setRenderTarget(this.rt);
    for (const s of this.sources) s.reflectPass?.(true); // e.g. the crowd dims itself to CROWD.reflection.strength
    r.render(this.scene, v);
    // reflectables a source keeps outside the scene graph
    r.autoClear = false;
    for (const s of this.sources) for (const m of s.reflectables ?? []) if (!m.parent && m.visible) r.render(m, v);
    for (const s of this.sources) s.reflectPass?.(false);
    r.clippingPlanes = prevClip;
    U.uRefl0.value = this.rt.texture;
    U.uReflOn.value = 1;

    // blur levels
    let src = this.rt;
    for (const t of this.mips) {
      this.down.uniforms.tMap.value = src.texture;
      this.down.uniforms.uTexel.value.set(0.5 / t.width, 0.5 / t.height);
      r.setRenderTarget(t);
      this.quad.render(r);
      src = t;
    }
    r.setRenderTarget(prevTarget);
    r.autoClear = prevAuto;
    this.stats.ms = performance.now() - t0;
    this.stats.frames++;
  }

  dispose() {
    this.black.dispose();
    this.rt.dispose();
    for (const t of this.mips) t.dispose();
    this.down.dispose();
    this.quad.dispose();
  }
}
