// Overview mode: a free-fly camera to see the whole city. It shares yaw / pitch with
// the third-person camera (mouse drag and pointer lock keep working) and flies along
// the look direction: W/S forward/back, A/D strafe, E/Q up/down, Shift x4.
import * as THREE from 'three';

const _f = new THREE.Vector3();
const _r = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

export const OVERVIEW_HOME = {
  // south of the city centre (drum at 600, 400), high enough to see all ten zones
  position: [600, 560, 1080],
  target: [600, 0, 400],
};

export class FlyCamera {
  constructor(camera, thirdPerson) {
    this.camera = camera;
    this.tp = thirdPerson; // ThirdPersonCamera: yaw, pitch, lookDir()
    this.position = new THREE.Vector3();
    this.speed = 60;       // m/s
    this.home();
  }

  home() {
    const [x, y, z] = OVERVIEW_HOME.position;
    const [tx, ty, tz] = OVERVIEW_HOME.target;
    this.position.set(x, y, z);
    this.lookAt(tx, ty, tz);
  }

  lookAt(tx, ty, tz) {
    const dx = tx - this.position.x, dy = ty - this.position.y, dz = tz - this.position.z;
    this.tp.yaw = Math.atan2(-dx, -dz);
    this.tp.pitch = Math.atan2(dy, Math.hypot(dx, dz));
  }

  // Streaming focus in overview: where the view centre meets the street plane (y = 0),
  // at most 1200 m ahead; the camera's own x/z when looking up or level.
  focus(target = new THREE.Vector3()) {
    this.tp.lookDir(_f);
    const t = _f.y < -0.05 ? Math.min(this.position.y / -_f.y, 1200) : 0;
    return target.copy(this.position).addScaledVector(_f, t);
  }

  // input: { forward, right, up } in -1..1, run: bool
  update(dt, input) {
    this.tp.lookDir(_f);
    _r.crossVectors(_f, UP).normalize();
    const s = this.speed * (input.run ? 4 : 1) * dt;
    this.position.addScaledVector(_f, input.forward * s);
    this.position.addScaledVector(_r, input.right * s);
    this.position.y += input.up * s;
    this.camera.position.copy(this.position);
    this.camera.lookAt(_f.add(this.position));
  }
}
