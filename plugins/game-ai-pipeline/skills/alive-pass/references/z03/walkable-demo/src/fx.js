// Air (T-015 of the zone 03 alive pass): steam plumes, light cones, dust motes and a depth haze.
// Settings: LOOKS.<id>.fx.air in config.js (the hall look has them; looks without them draw none).
// Off entirely with ?fx=0 (main.js never creates it); the HUD's "air" toggle turns the pass off.
//
// One post pass (AirPass), inserted by looks.attachAir() right after the ink pass, reads the scene's
// colour and depth (the depth texture of the composer target RenderPass drew into):
//   1. renders its own scene (steam, cones, dust) at `scale` x the canvas into a half-float target,
//      depth-testing every fragment by hand against the scene depth: steam fades out over soft_m in
//      front of geometry (soft particles, no hard intersection lines), cones over their own soft_m;
//   2. lays the haze over the scene from the depth, then the fx target over that (premultiplied).
// So nothing here is in the main scene: the planar reflection pass (reflect.js) does not draw it, the
// crowd's alpha-tested billboards (depth-writing, D T-008.2) occlude steam behind them by depth, and
// transparent glass (no depth) is drawn over by steam behind it.
//
// steam: every glTF anchor with extras.fx = 'steam' (gltfmerge.js keeps them as group.userData.anchors),
//   kind = extras.kind ('pot' default, 'vent'), radius = extras.radius_m, direction = extras.dir [x, y, z]
//   or the anchor's up axis. Particles are stateless (position from time + seed in the vertex shader),
//   so __demo.advance() and the live loop show the same plume. Each plume follows up to two legs found by
//   raycasting once: a pot's steam rises to the roof over it and runs under the roof to its nearest open
//   edge, where a second plume (spill) rises free; a vent's leaves along its direction for jet_m, then rises. Colour: lit by the look
//   (hemisphere, key, the pool light slots, nearby emissive fixtures), updated 4x a second.
// cones: additive truncated cones under the down-facing fixtures looks.js finds (looks.spotsOf), down to
//   the floor below (raycast). Bright where the shaft faces the camera, faded at its silhouette, along
//   its axis, near the camera, with distance and where it meets geometry.
// dust: points wrapped in a box around the camera, lit only inside the nearest light cones.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const UP = new THREE.Vector3(0, 1, 0);
const SCAN_EVERY = 0.5;    // s between scans for newly loaded / unloaded parts
const LIGHT_EVERY = 0.25;  // s between steam colour / cone selection updates
const DUST_CONES = 16;     // uniform array size (dust.cones is clamped to it)

function mulberry32(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// 2 x 2 atlas of soft, lumpy puffs (fbm value noise under a radial falloff), density in the red channel.
function puffTexture() {
  const N = 128, L = 8;
  const rnd = mulberry32(15);
  const lat = Float32Array.from({ length: L * L * 4 }, rnd);
  const sm = (t) => t * t * (3 - 2 * t);
  const noise = (x, y, o) => {
    const xi = Math.floor(x), yi = Math.floor(y), fx = sm(x - xi), fy = sm(y - yi);
    const at = (i, j) => lat[o + (((j % L) + L) % L) * L + (((i % L) + L) % L)];
    const a = at(xi, yi), b = at(xi + 1, yi), c = at(xi, yi + 1), d = at(xi + 1, yi + 1);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  };
  const cv = document.createElement('canvas');
  cv.width = cv.height = N * 2;
  const g = cv.getContext('2d');
  const img = g.createImageData(N * 2, N * 2);
  for (let cell = 0; cell < 4; cell++) {
    const ox = (cell % 2) * N, oy = Math.floor(cell / 2) * N, o = cell * L * L;
    for (let y = 0; y < N; y++) {
      for (let x = 0; x < N; x++) {
        const u = (x + 0.5) / N * 2 - 1, v = (y + 0.5) / N * 2 - 1;
        const r = Math.hypot(u, v);
        let n = 0, amp = 0.5, f = 1.8;
        for (let k = 0; k < 5; k++) { n += amp * noise((u + 1) * f + k * 3.1, (v + 1) * f + k * 1.7, o); amp *= 0.5; f *= 2.1; }
        const fall = Math.max(0, 1 - r);
        const wisp = Math.min(1, Math.max(0, (n - 0.28) / 0.45));   // lumpy, wispy edges
        const dens = Math.min(1, fall * fall * (3 - 2 * fall) * wisp * wisp * 1.6);
        const i = ((oy + y) * N * 2 + ox + x) * 4;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = Math.round(dens * 255);
        img.data[i + 3] = 255;
      }
    }
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.NoColorSpace;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  return t;
}

// Scene distance at this fragment (positive metres) from the scene depth texture.
const DEPTH_GLSL = /* glsl */`
  #include <packing>
  uniform sampler2D tDepth;
  uniform vec2 uInvRes;
  uniform float uNear, uFar;
  float sceneDist() { return - perspectiveDepthToViewZ( texture2D( tDepth, gl_FragCoord.xy * uInvRes ).x, uNear, uFar ); }`;

const STEAM_VS = /* glsl */`
  attribute vec3 aOrigin;  // start point of this particle (anchor + offset in the pot)
  attribute vec4 aLeg1;    // direction, length (m)
  attribute vec4 aLeg2;    // direction (horizontal), length (m)
  attribute vec4 aSeed;    // phase 0..1, speed m/s, life s, start size m
  attribute vec4 aShape;   // grow m/m, spread m/m, density, random 0..1
  attribute vec4 aTint;    // linear colour, on 0..1
  uniform float uTime;
  uniform vec2 uWind;
  varying vec2 vUv;
  varying float vAlpha, vDist;
  varying vec3 vTint;
  void main() {
    float life = aSeed.z;
    float t = fract( uTime / life + aSeed.x );
    float age = t * life;
    float s = 0.5 * aSeed.y * life * ( 1.0 - ( 1.0 - t ) * ( 1.0 - t ) );   // starts at speed, slows to rest
    float s1 = min( s, aLeg1.w ), s2 = clamp( s - aLeg1.w, 0.0, aLeg2.w ), s3 = max( s - aLeg1.w - aLeg2.w, 0.0 );
    vec3 p = aOrigin + aLeg1.xyz * s1 + aLeg2.xyz * s2 + vec3( 0.0, s3, 0.0 );
    float r = aShape.w * 6.2832, k = aSeed.x * 37.0;
    vec3 side = vec3( cos( r + 0.5 * sin( age * 0.9 + k ) ), 0.3 * sin( r * 1.7 + age * 1.3 ), sin( r + 0.5 * cos( age * 0.8 + k ) ) );
    p += side * aShape.y * s + vec3( uWind.x, 0.0, uWind.y ) * age;
    float size = aSeed.w + aShape.x * s;
    vec4 mv = modelViewMatrix * vec4( p, 1.0 );
    float rot = r + age * ( aShape.w - 0.5 ) * 0.8;
    vec2 q = mat2( cos( rot ), sin( rot ), - sin( rot ), cos( rot ) ) * ( position.xy * size );
    mv.xy += q;
    gl_Position = projectionMatrix * mv;
    vDist = - mv.z;
    float cell = floor( aShape.w * 4.0 );
    vUv = ( uv + vec2( mod( cell, 2.0 ), floor( cell / 2.0 ) ) ) * 0.5;
    vAlpha = aShape.z * aTint.w * smoothstep( 0.0, 0.1, t ) * ( 1.0 - smoothstep( 0.4, 1.0, t ) ) / ( 1.0 + 0.5 * s );
    vTint = aTint.rgb * ( 1.0 + 0.25 * ( 1.0 - t ) );
  }`;

const STEAM_FS = /* glsl */`
  ${DEPTH_GLSL}
  uniform sampler2D tPuff;
  uniform float uSoft;
  uniform vec2 uNearFade;
  varying vec2 vUv;
  varying float vAlpha, vDist;
  varying vec3 vTint;
  void main() {
    float soft = clamp( ( sceneDist() - vDist ) / uSoft, 0.0, 1.0 );
    float a = texture2D( tPuff, vUv ).r * vAlpha * soft * smoothstep( uNearFade.x, uNearFade.y, vDist );
    if ( a < 0.002 ) discard;
    gl_FragColor = vec4( vTint * a, a );
  }`;

const CONE_VS = /* glsl */`
  attribute vec4 aApex;   // lamp position, shaft length (m)
  attribute vec4 aCone;   // radius at the lamp, radius at the floor, intensity
  attribute vec3 aColor;
  varying vec3 vWorld, vNormal, vColor;
  varying float vV, vDist;
  void main() {
    float v = 0.5 - position.y;            // 0 at the lamp, 1 at the floor
    float rad = mix( aCone.x, aCone.y, v );
    vec2 d = normalize( position.xz );
    vec3 w = aApex.xyz + vec3( d.x * rad, - v * aApex.w, d.y * rad );
    vNormal = normalize( vec3( d.x, ( aCone.y - aCone.x ) / aApex.w, d.y ) );
    vWorld = w; vV = v; vColor = aColor * aCone.z;
    vec4 mv = viewMatrix * vec4( w, 1.0 );
    vDist = - mv.z;
    gl_Position = projectionMatrix * mv;
  }`;

const CONE_FS = /* glsl */`
  ${DEPTH_GLSL}
  uniform float uSoft;
  uniform vec2 uFade, uNearFade;
  varying vec3 vWorld, vNormal, vColor;
  varying float vV, vDist;
  void main() {
    vec3 V = normalize( cameraPosition - vWorld );
    float facing = abs( dot( normalize( vNormal ), V ) );
    float axial = 1.0 - pow( abs( V.y ), 6.0 );
    float along = pow( 1.0 - vV, 1.5 ) * smoothstep( 0.0, 0.05, vV );
    float soft = clamp( ( sceneDist() - vDist ) / uSoft, 0.0, 1.0 );
    float f = facing * facing * facing * axial * along * soft * smoothstep( uNearFade.x, uNearFade.y, vDist )
      * ( 1.0 - smoothstep( uFade.x, uFade.y, vDist ) );
    gl_FragColor = vec4( vColor * f * 0.5, 0.0 );
  }`;

const DUST_VS = /* glsl */`
  attribute vec4 aSeed;   // position in the box 0..1, phase
  uniform vec3 uCam;   // box centre
  uniform float uBox, uTime, uPx, uIntensity, uMote;
  uniform vec4 uConeA[ ${DUST_CONES} ];   // lamp xyz, length (0 = unused)
  uniform vec4 uConeB[ ${DUST_CONES} ];   // radius at the lamp, tan, intensity
  uniform vec3 uConeC[ ${DUST_CONES} ];
  varying vec3 vCol;
  varying float vDist;
  void main() {
    float ph = aSeed.w * 6.2832;
    vec3 p = aSeed.xyz * uBox + vec3( 0.5 * sin( uTime * 0.07 + ph ), - 0.03 * uTime + 0.3 * sin( uTime * 0.05 + ph * 3.0 ), 0.5 * cos( uTime * 0.06 + ph * 2.0 ) );
    p = uCam + mod( p - uCam + 0.5 * uBox, uBox ) - 0.5 * uBox;
    vec3 light = vec3( 0.0 );
    for ( int i = 0; i < ${DUST_CONES}; i ++ ) {
      vec4 A = uConeA[ i ];
      float h = A.y - p.y;
      if ( A.w <= 0.0 || h < 0.0 || h > A.w ) continue;
      vec4 B = uConeB[ i ];
      float rad = B.x + h * B.y;
      float d = length( p.xz - A.xz );
      light += uConeC[ i ] * B.z * ( 1.0 - smoothstep( rad * 0.4, rad, d ) ) * sqrt( 1.0 - h / A.w );
    }
    float tw = 0.55 + 0.45 * sin( uTime * ( 0.6 + aSeed.w * 1.4 ) + aSeed.w * 40.0 );
    vec4 mv = viewMatrix * vec4( p, 1.0 );
    vDist = - mv.z;
    float edge = 1.0 - smoothstep( 0.35 * uBox, 0.5 * uBox, length( p - uCam ) );
    float px = uMote * uPx / max( vDist, 0.05 );
    gl_PointSize = clamp( px, 1.5, 4.0 );
    vCol = light * tw * edge * uIntensity * min( 1.0, px / 1.5 ) * step( 0.3, vDist );
    gl_Position = projectionMatrix * mv;
  }`;

const DUST_FS = /* glsl */`
  ${DEPTH_GLSL}
  varying vec3 vCol;
  varying float vDist;
  void main() {
    if ( sceneDist() < vDist ) discard;
    float r = length( gl_PointCoord - 0.5 ) * 2.0;
    gl_FragColor = vec4( vCol * ( 1.0 - smoothstep( 0.3, 1.0, r ) ), 0.0 );
  }`;

// Haze from the depth, then the fx target (premultiplied) over it.
const COMPOSITE = {
  uniforms: {
    tDiffuse: { value: null }, tFx: { value: null }, tDepth: { value: null },
    uNear: { value: 0.1 }, uFar: { value: 1000 }, uTan: { value: new THREE.Vector2(1, 1) },
    uCamWorld: { value: new THREE.Matrix4() }, uFxSize: { value: new THREE.Vector2(1, 1) },
    uHazeColor: { value: new THREE.Color() }, uHaze: { value: new THREE.Vector4() },
  },
  vertexShader: /* glsl */`
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`,
  fragmentShader: /* glsl */`
    #include <packing>
    uniform sampler2D tDiffuse, tFx, tDepth;
    uniform float uNear, uFar;
    uniform vec2 uTan;
    uniform mat4 uCamWorld;
    uniform vec2 uFxSize;
    uniform vec3 uHazeColor;
    uniform vec4 uHaze;   // density, start m, max, height gain
    varying vec2 vUv;
    void main() {
      vec4 c = texture2D( tDiffuse, vUv );
      float dep = texture2D( tDepth, vUv ).x;
      #ifdef USE_REVERSED_DEPTH_BUFFER
      float sky = step( dep, 0.0 );
      #else
      float sky = step( 1.0, dep );
      #endif
      float z = - perspectiveDepthToViewZ( dep, uNear, uFar );
      vec3 vp = vec3( ( vUv * 2.0 - 1.0 ) * uTan * z, - z );
      float wy = ( uCamWorld * vec4( vp, 1.0 ) ).y;
      float h = uHaze.z * ( 1.0 - exp( - uHaze.x * max( length( vp ) - uHaze.y, 0.0 ) ) ) * ( 1.0 + uHaze.w * clamp( wy / 16.0, 0.0, 1.0 ) ) * ( 1.0 - sky );   // the sky has its own gradient
      vec3 col = mix( c.rgb, uHazeColor, h );
      // joint-bilateral upsample of the fx target: its 4 texels weighted by bilinear x depth likeness to this
      // pixel, so steam drawn at half resolution does not bleed a blocky halo over a nearer silhouette
      vec2 fp = vUv * uFxSize - 0.5, f0 = floor( fp ), fr = fp - f0;
      vec4 fx = vec4( 0.0 );
      float ws = 0.0;
      for ( int i = 0; i < 4; i ++ ) {
        vec2 o = vec2( float( i - ( i / 2 ) * 2 ), float( i / 2 ) );
        vec2 tuv = ( f0 + o + 0.5 ) / uFxSize;
        float zi = - perspectiveDepthToViewZ( texture2D( tDepth, tuv ).x, uNear, uFar );
        float w = mix( 1.0 - fr.x, fr.x, o.x ) * mix( 1.0 - fr.y, fr.y, o.y ) * exp( - abs( zi - z ) / ( 0.03 * z + 0.05 ) ) + 1e-5;
        fx += texture2D( tFx, tuv ) * w; ws += w;
      }
      fx /= ws;
      gl_FragColor = vec4( col * ( 1.0 - fx.a ) + fx.rgb, c.a );
    }`,
};

class AirPass extends Pass {
  constructor(air) {
    super();
    this.air = air;
    this.needsSwap = true;
    this.depthTexture = null;  // set by looks.render() each frame: the scene depth
    this.scale = 0.5;
    this.target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
    this.material = new THREE.ShaderMaterial({
      uniforms: THREE.UniformsUtils.clone(COMPOSITE.uniforms),
      vertexShader: COMPOSITE.vertexShader, fragmentShader: COMPOSITE.fragmentShader,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.material);
    this._w = 1; this._h = 1;
    this._clear = new THREE.Color();
  }

  setSize(w, h) {
    this._w = w; this._h = h;
    this.target.setSize(Math.max(1, Math.round(w * this.scale)), Math.max(1, Math.round(h * this.scale)));
  }

  render(renderer, writeBuffer, readBuffer) {
    const air = this.air, cam = air.camera, depth = this.depthTexture || readBuffer.depthTexture;
    air.setDepth(depth, this.target.width, this.target.height);
    renderer.getClearColor(this._clear);
    const alpha = renderer.getClearAlpha(), auto = renderer.autoClear;
    renderer.setRenderTarget(this.target);
    renderer.setClearColor(0x000000, 0);
    renderer.clear(true, false, false);
    renderer.autoClear = false;
    renderer.render(air.scene, cam);
    renderer.autoClear = auto;
    renderer.setClearColor(this._clear, alpha);
    const u = this.material.uniforms;
    u.tDiffuse.value = readBuffer.texture; u.tFx.value = this.target.texture; u.tDepth.value = depth;
    u.uNear.value = cam.near; u.uFar.value = cam.far;
    const ty = Math.tan(THREE.MathUtils.degToRad(cam.fov) / 2) / cam.zoom;
    u.uTan.value.set(ty * cam.aspect, ty);
    u.uCamWorld.value.copy(cam.matrixWorld);
    u.uFxSize.value.set(this.target.width, this.target.height);
    u.uHazeColor.value.copy(air.hazeColor);
    u.uHaze.value.copy(air.haze);
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  dispose() { this.target.dispose(); this.material.dispose(); this.quad.dispose(); }
}

export class Air {
  // opts.soft: false draws the steam with a hard depth test (for the soft-particle comparison, ?fxsoft=0).
  constructor(camera, level, looks, opts = {}) {
    this.camera = camera;
    this.level = level;
    this.looks = looks;
    this.soft = opts.soft !== false;
    this.cfg = null;
    this.scene = new THREE.Scene();
    this.scene.name = 'air';
    this.scene.matrixWorldAutoUpdate = true;
    this.time = 0;
    this.hazeColor = new THREE.Color();
    this.haze = new THREE.Vector4();
    this.emitters = [];          // { group, anchor, kind, pos, first, count, on }
    this.cones = [];             // { group, mesh, apex, len, r0, r1, color, power }
    this._groups = new Map();    // part group -> { emitters, cones }
    this._scanT = SCAN_EVERY;
    this._lightT = 0;
    this._v = new THREE.Vector3();
    this._c = new THREE.Color();
    this.puff = puffTexture();

    const depthU = () => ({ tDepth: { value: null }, uInvRes: { value: new THREE.Vector2(1, 1) }, uNear: { value: 0.1 }, uFar: { value: 1000 } });
    const blendPremul = { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor };
    const blendAdd = { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
    const base = { transparent: true, depthTest: false, depthWrite: false };

    this.steamMat = new THREE.ShaderMaterial({
      ...base, ...blendPremul,
      uniforms: { ...depthU(), tPuff: { value: this.puff }, uTime: { value: 0 }, uWind: { value: new THREE.Vector2() }, uSoft: { value: 0.35 }, uNearFade: { value: new THREE.Vector2(0.25, 1) } },
      vertexShader: STEAM_VS, fragmentShader: STEAM_FS,
    });
    this.coneMat = new THREE.ShaderMaterial({
      ...base, ...blendAdd, side: THREE.DoubleSide,
      uniforms: { ...depthU(), uSoft: { value: 0.8 }, uFade: { value: new THREE.Vector2(35, 70) }, uNearFade: { value: new THREE.Vector2(0.5, 2.5) } },
      vertexShader: CONE_VS, fragmentShader: CONE_FS,
    });
    this.dustMat = new THREE.ShaderMaterial({
      ...base, ...blendAdd,
      uniforms: {
        ...depthU(), uCam: { value: new THREE.Vector3() }, uBox: { value: 14 }, uTime: { value: 0 }, uPx: { value: 500 }, uIntensity: { value: 1 }, uMote: { value: 0.012 },
        uConeA: { value: Array.from({ length: DUST_CONES }, () => new THREE.Vector4()) },
        uConeB: { value: Array.from({ length: DUST_CONES }, () => new THREE.Vector4()) },
        uConeC: { value: Array.from({ length: DUST_CONES }, () => new THREE.Vector3()) },
      },
      vertexShader: DUST_VS, fragmentShader: DUST_FS,
    });

    this.steam = null; this.coneMesh = null; this.dust = null;
    this.pass = new AirPass(this);
  }

  // cfg: LOOKS.<id>.fx.air or null. Steam / cones are rebuilt on the next scan.
  configure(cfg) {
    if (cfg === this.cfg) return;
    this.cfg = cfg;
    if (!cfg) return;
    this.pass.scale = cfg.scale ?? 0.5;
    this.pass.setSize(this.pass._w, this.pass._h);
    const S = cfg.steam, C = cfg.cones, D = cfg.dust, H = cfg.haze;
    this.steamMat.uniforms.uSoft.value = this.soft ? S.soft_m : 0.001;
    this.steamMat.uniforms.uNearFade.value.set(...S.near_m);
    this.steamMat.uniforms.uWind.value.set(...S.wind);
    this.coneMat.uniforms.uSoft.value = C.soft_m;
    this.coneMat.uniforms.uFade.value.set(...C.fade_m);
    this.coneMat.uniforms.uNearFade.value.set(...C.near_m);
    this.dustMat.uniforms.uBox.value = D.box_m;
    this.dustMat.uniforms.uIntensity.value = D.intensity;
    this.dustMat.uniforms.uMote.value = D.mote_m ?? 0.012;
    this.hazeColor.set(H.color).multiplyScalar(H.gain);
    this.haze.set(H.density, H.start_m, H.max, H.height);
    for (const g of [...this._groups.keys()]) this._drop(g);
    this._buildDust(D);
    this._scanT = SCAN_EVERY;
  }

  setDepth(tex, w, h) {
    for (const m of [this.steamMat, this.coneMat, this.dustMat]) {
      const u = m.uniforms;
      u.tDepth.value = tex; u.uInvRes.value.set(1 / w, 1 / h);
      u.uNear.value = this.camera.near; u.uFar.value = this.camera.far;
    }
    // pixels per metre at 1 m in the fx target (dust point size)
    this.dustMat.uniforms.uPx.value = h / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov) / 2));
  }

  update(dt, focus) {
    if (!this.cfg) return;
    this.time += dt;
    this.steamMat.uniforms.uTime.value = this.time;
    this.dustMat.uniforms.uTime.value = this.time;
    // the motes' box sits ahead of the camera (where they can be seen), 0.35 box lengths along the view
    this.camera.getWorldDirection(this._v);
    this.dustMat.uniforms.uCam.value.copy(this.camera.position).addScaledVector(this._v, 0.35 * this.cfg.dust.box_m);
    this._scanT += dt;
    if (this._scanT >= SCAN_EVERY) { this._scanT = 0; this._scan(); }
    this._lightT -= dt;
    if (this._lightT <= 0) { this._lightT = LIGHT_EVERY; this._light(); }
  }

  stats() {
    return {
      emitters: this.emitters.length, on: this.emitters.filter((e) => e.on > 0).length,
      kinds: this.emitters.reduce((o, e) => { o[e.kind] = (o[e.kind] || 0) + 1; return o; }, {}),
      particles: this.steam?.geometry.instanceCount ?? 0,
      cones: this.cones.length, conesDrawn: this.coneMesh?.geometry.instanceCount ?? 0,
      dust: this.dust?.geometry.attributes.aSeed.count ?? 0,
      anchors: this.emitters.map((e) => ({ name: e.anchor.name, kind: e.kind, spill: !!e.spill, pos: e.pos.toArray().map((x) => +x.toFixed(2)), life: +e.life.toFixed(2), legs: e.legs })),
    };
  }

  // --- parts -------------------------------------------------------------------------------------

  _scan() {
    let changed = false;
    for (const p of this.level.parts) {
      for (const l of p.lods) {
        const g = l.group;
        // raycasts need the part's collider: register a group once it is the shown LOD
        if (!g || !g.visible || this._groups.has(g)) continue;
        this._groups.set(g, { emitters: this._emittersOf(g), cones: this._conesOf(g) });
        changed = true;
      }
    }
    for (const g of [...this._groups.keys()]) if (!g.parent) { this._drop(g); changed = true; }
    if (changed) {
      this.emitters = [...this._groups.values()].flatMap((r) => r.emitters);
      this.cones = [...this._groups.values()].flatMap((r) => r.cones);
      this._buildSteam();
      this._buildCones();
      this._lightT = 0;
    }
  }

  _drop(g) {
    this._groups.delete(g);
    this.emitters = [...this._groups.values()].flatMap((r) => r.emitters);
    this.cones = [...this._groups.values()].flatMap((r) => r.cones);
  }

  _emittersOf(group) {
    const S = this.cfg.steam, out = [];
    for (const a of group.userData.anchors || []) {
      if (a.extras.fx !== 'steam') continue;
      const kind = S.kinds[a.extras.kind] ? a.extras.kind : 'pot';
      const K = S.kinds[kind];
      const radius = a.extras.radius_m ?? K.radius_m ?? 0.2;
      let dir = Array.isArray(a.extras.dir) ? new THREE.Vector3(...a.extras.dir).normalize() : a.up.clone().normalize();
      if (!(dir.lengthSq() > 0.5) || dir.y < -0.3) dir = UP.clone();
      const legs = this._legs(a.position, dir, K);
      const e = { group, anchor: a, kind, K, radius, pos: a.position.clone(), dir, legs, life: K.life, on: 0, first: 0, count: K.count };
      out.push(e);
      if (legs.l2 > 0) {
        // under a roof: this part of the plume dies at the roof edge, where a second plume rises free
        e.life = Math.min(K.life * 1.5, (2 * (legs.l1 + legs.l2)) / K.speed);
        const q = a.position.clone().addScaledVector(UP, legs.l1).addScaledVector(new THREE.Vector3(...legs.d2), legs.l2);
        out.push({ group, anchor: a, kind, K: { ...K, density: K.density * (K.spill ?? 1) }, radius: radius * 1.2, pos: q, dir: UP.clone(), legs: { d1: [0, 1, 0], l1: 0, d2: [1, 0, 0], l2: 0 }, life: K.life, on: 0, first: 0, count: K.count, spill: true });
      }
    }
    return out;
  }

  // Plume path: leg 1 along `dir` (a vent's jet), or up to just under a roof over the anchor; leg 2 under
  // that roof to its nearest open edge: the nearest point (16 directions, 0.2 m steps up to 3.6 m) with
  // nothing above it for 2.5 m and nothing within 0.4 m (no narrow slots); a path blocked at roof height
  // (a wall, a lantern) is only taken when no clear one exists. _emittersOf adds the free-rising spill there.
  _legs(p, dir, K) {
    const L = this.level, o = new THREE.Vector3(), h = new THREE.Vector3();
    if (K.jet_m > 0) return { d1: dir.toArray(), l1: K.jet_m, d2: [1, 0, 0], l2: 0 };
    const roof = L.raycast(o.copy(p).addScaledVector(UP, 0.02), UP, 4);
    if (!roof) return { d1: [0, 1, 0], l1: 0, d2: [1, 0, 0], l2: 0 };
    const gap = Math.max(0, roof.distance - 0.2);
    const y = p.y + gap;
    let best = null;
    for (let k = 0; k < 16; k++) {
      const a = (k / 16) * Math.PI * 2;
      h.set(Math.cos(a), 0, Math.sin(a));
      for (let d = 0.2; d <= 3.601; d += 0.2) {
        o.set(p.x, y, p.z).addScaledVector(h, d);
        if (L.raycast(o, UP, 2.5) || L.clearance(o, 0.4) < 0.4) continue; // roofed, or a slot too narrow to vent
        const cost = d + (L.raycast(o.set(p.x, y, p.z), h, d) ? 10 : 0);
        if (!best || cost < best.cost) best = { cost, d, dir: h.toArray() };
        break;
      }
    }
    return best
      ? { d1: [0, 1, 0], l1: gap, d2: best.dir, l2: best.d + 0.3 }
      : { d1: [0, 1, 0], l1: gap, d2: [1, 0, 0], l2: 0 };
  }

  _conesOf(group) {
    const C = this.cfg.cones, out = [];
    const o = new THREE.Vector3(), down = new THREE.Vector3(0, -1, 0);
    for (const s of this.looks.spotsOf(group, C)) {
      const hit = this.level.raycast(o.copy(s.position).addScaledVector(down, 0.03), down, C.max_len_m);
      const len = Math.max(0.5, hit ? hit.distance + 0.03 : C.max_len_m);
      const high = len > C.high_m;
      const tan = high ? C.tan[0] : C.tan[1];
      const r0 = Math.min(s.radius, 0.35);
      const name = s.mesh.userData.lookStd?.name || s.mesh.material.name || '';
      const boost = Object.entries(C.boost || {}).find(([k]) => name.includes(k))?.[1] ?? 1;
      out.push({ group, mesh: s.mesh, apex: s.position.clone(), len, r0, r1: r0 + len * tan, tan, color: s.color, power: s.power * (high ? C.high_gain : 1) * boost, lamp: s.power });
    }
    return out;
  }

  // --- geometry ----------------------------------------------------------------------------------

  _buildSteam() {
    if (this.steam) { this.scene.remove(this.steam); this.steam.geometry.dispose(); this.steam = null; }
    const n = this.emitters.reduce((s, e) => s + e.count, 0);
    if (!n) return;
    const plane = new THREE.PlaneGeometry(1, 1);
    const g = new THREE.InstancedBufferGeometry();
    g.index = plane.index;
    g.setAttribute('position', plane.attributes.position);
    g.setAttribute('uv', plane.attributes.uv);
    const A = (k) => new THREE.InstancedBufferAttribute(new Float32Array(n * k), k);
    const origin = A(3), leg1 = A(4), leg2 = A(4), seed = A(4), shape = A(4), tint = A(4);
    tint.setUsage(THREE.DynamicDrawUsage);
    let i = 0;
    const t1 = new THREE.Vector3(), t2 = new THREE.Vector3();
    for (const e of this.emitters) {
      const rnd = mulberry32(Math.round(e.pos.x * 1000) ^ Math.round(e.pos.z * 7919));
      const K = e.K, L = e.legs;
      // start offsets in the disc across the first leg
      t1.set(1, 0, 0); if (Math.abs(e.dir.x) > 0.9) t1.set(0, 0, 1);
      t2.crossVectors(e.dir, t1).normalize(); t1.crossVectors(t2, e.dir).normalize();
      e.first = i;
      for (let k = 0; k < e.count; k++, i++) {
        const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * e.radius * 0.7;
        origin.setXYZ(i, e.pos.x + (t1.x * Math.cos(a) + t2.x * Math.sin(a)) * r, e.pos.y + (t1.y * Math.cos(a) + t2.y * Math.sin(a)) * r, e.pos.z + (t1.z * Math.cos(a) + t2.z * Math.sin(a)) * r);
        leg1.setXYZW(i, ...L.d1, L.l1);
        leg2.setXYZW(i, ...L.d2, L.l2);
        seed.setXYZW(i, (k + rnd() * 0.8) / e.count, K.speed * (0.8 + 0.4 * rnd()), e.life * (0.85 + 0.3 * rnd()), e.radius * K.size * (0.8 + 0.4 * rnd()));
        shape.setXYZW(i, K.grow * (0.8 + 0.4 * rnd()), K.spread * (0.6 + 0.8 * rnd()), K.density * (0.7 + 0.6 * rnd()), rnd());
      }
    }
    for (const [k, v] of Object.entries({ aOrigin: origin, aLeg1: leg1, aLeg2: leg2, aSeed: seed, aShape: shape, aTint: tint })) g.setAttribute(k, v);
    g.instanceCount = n;
    this.steam = new THREE.Mesh(g, this.steamMat);
    this.steam.frustumCulled = false;
    this.steam.name = 'air_steam';
    this.scene.add(this.steam);
  }

  _buildCones() {
    if (this.coneMesh) { this.scene.remove(this.coneMesh); this.coneMesh.geometry.dispose(); this.coneMesh = null; }
    const n = Math.min(this.cones.length, this.cfg.cones.count);
    if (!n) return;
    const cyl = new THREE.CylinderGeometry(1, 1, 1, 20, 1, true);
    const g = new THREE.InstancedBufferGeometry();
    g.index = cyl.index;
    g.setAttribute('position', cyl.attributes.position);
    for (const [k, s] of [['aApex', 4], ['aCone', 4], ['aColor', 3]]) {
      const at = new THREE.InstancedBufferAttribute(new Float32Array(n * s), s);
      at.setUsage(THREE.DynamicDrawUsage);
      g.setAttribute(k, at);
    }
    g.instanceCount = 0;
    this.coneMesh = new THREE.Mesh(g, this.coneMat);
    this.coneMesh.frustumCulled = false;
    this.coneMesh.name = 'air_cones';
    this.scene.add(this.coneMesh);
  }

  _buildDust(D) {
    if (this.dust) { this.scene.remove(this.dust); this.dust.geometry.dispose(); this.dust = null; }
    if (!D?.count) return;
    const rnd = mulberry32(31);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(D.count * 3), 3));
    g.setAttribute('aSeed', new THREE.BufferAttribute(Float32Array.from({ length: D.count * 4 }, rnd), 4));
    this.dust = new THREE.Points(g, this.dustMat);
    this.dust.frustumCulled = false;
    this.dust.name = 'air_dust';
    this.scene.add(this.dust);
  }

  // --- lighting / selection ----------------------------------------------------------------------

  // Steam colour per emitter from the look; nearest light cones for the cone mesh and the dust.
  _light() {
    const cam = this.camera.position, S = this.cfg.steam, SL = S.light, C = this.cfg.cones, looks = this.looks;
    const hemi = looks.hemi, key = looks.key;
    const amb = this._c.copy(hemi.color).lerp(hemi.groundColor, 0.5).multiplyScalar(hemi.intensity * SL.ambient);
    const base = amb.clone().add(key.color.clone().multiplyScalar(key.intensity * SL.key));
    const col = new THREE.Color();
    const tint = this.steam?.geometry.attributes.aTint;
    const shown = (o) => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };
    for (const e of this.emitters) {
      const on = e.group.visible && e.group.parent && e.pos.distanceTo(cam) < S.range_m ? 1 : 0;
      e.on = on;
      col.copy(base);
      for (const s of looks.slots) {
        const L = s.light;
        if (!L.visible || L.intensity <= 0) continue;
        const d = L.position.distanceTo(e.pos);
        if (d >= L.distance) continue;
        const w = Math.pow(Math.max(0, 1 - Math.pow(d / L.distance, 4)), 2) / Math.max(d * d, 0.01);
        col.r += L.color.r * L.intensity * w * SL.pool; col.g += L.color.g * L.intensity * w * SL.pool; col.b += L.color.b * L.intensity * w * SL.pool;
      }
      for (const c of this.cones) {
        if (c.group !== e.group) continue;
        const d = c.apex.distanceTo(e.pos);
        if (d > SL.lamp_m) continue;
        const w = c.power * SL.lamp * (1 - d / SL.lamp_m) / (d * d + 0.5);
        col.r += c.color.r * w; col.g += c.color.g * w; col.b += c.color.b * w;
      }
      col.multiplyScalar(SL.gain);
      const mx = Math.max(col.r, col.g, col.b);
      if (mx > SL.max) col.multiplyScalar(SL.max / mx);
      if (tint) for (let i = e.first; i < e.first + e.count; i++) tint.setXYZW(i, col.r, col.g, col.b, on);
    }
    if (tint) tint.needsUpdate = true;

    // cones: nearest `count` shown ones; dust: nearest DUST_CONES of those, by distance to the shaft
    const near = [];
    const v = this._v;
    for (const c of this.cones) {
      if (!c.group.visible || !c.group.parent || !shown(c.mesh)) continue;
      v.copy(c.apex); v.y = THREE.MathUtils.clamp(cam.y, c.apex.y - c.len, c.apex.y);
      const d = v.distanceTo(cam);
      if (d < C.fade_m[1] + 5) near.push({ c, d });
    }
    near.sort((p, q) => p.d - q.d);
    if (this.coneMesh) {
      const g = this.coneMesh.geometry, A = g.attributes.aApex, B = g.attributes.aCone, Cc = g.attributes.aColor;
      const n = Math.min(near.length, A.count);
      for (let i = 0; i < n; i++) {
        const c = near[i].c;
        A.setXYZW(i, c.apex.x, c.apex.y, c.apex.z, c.len);
        B.setXYZW(i, c.r0, c.r1, C.intensity * c.power, 0);
        Cc.setXYZ(i, c.color.r, c.color.g, c.color.b);
      }
      g.instanceCount = n;
      A.needsUpdate = B.needsUpdate = Cc.needsUpdate = true;
    }
    const D = this.cfg.dust, U = this.dustMat.uniforms;
    const k = Math.min(DUST_CONES, D.cones ?? DUST_CONES);
    for (let i = 0; i < DUST_CONES; i++) {
      const c = i < k ? near[i]?.c : null;
      if (!c) { U.uConeA.value[i].set(0, 0, 0, 0); continue; }
      U.uConeA.value[i].set(c.apex.x, c.apex.y, c.apex.z, c.len);
      U.uConeB.value[i].set(c.r0, c.tan, C.intensity * c.lamp, 0);   // motes light up in faint shafts too
      U.uConeC.value[i].set(c.color.r, c.color.g, c.color.b);
    }
  }
}
