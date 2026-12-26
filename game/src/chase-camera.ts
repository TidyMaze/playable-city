import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { Game } from './game.ts';

const RECENTER_DELAY = 1.2; // seconds without mouse movement
const BREADTH = 0.42; // tangent of the angle seen on each side, at least: matters on a phone held upright

/** Third-person camera: free orbit, drifts back behind the car, never enters walls. */
export class ChaseCamera {
  readonly camera = new THREE.PerspectiveCamera(60, 1, 0.1, 900);
  yaw: number;
  private pitch = -0.22;
  private distance = 4;
  private angle = 60; // degrees from bottom to top
  private idle = RECENTER_DELAY;

  constructor(yaw: number) {
    this.yaw = yaw;
  }

  update(dt: number, game: Game, yawDelta: number, pitchDelta: number) {
    const { driving, car, walker } = game;
    this.yaw += yawDelta;
    this.pitch = THREE.MathUtils.clamp(this.pitch + pitchDelta, -1.2, 0.35);
    this.idle = yawDelta || pitchDelta ? 0 : this.idle + dt;

    if (driving && this.idle > RECENTER_DELAY && Math.abs(car.speed) > 1.5) {
      const heading = new THREE.Euler().setFromQuaternion(car.mesh.quaternion, 'YXZ').y;
      const turn = Math.atan2(Math.sin(heading - this.yaw), Math.cos(heading - this.yaw));
      this.yaw += turn * (1 - Math.exp(-3.5 * dt));
      this.pitch += (-0.2 - this.pitch) * (1 - Math.exp(-2 * dt));
    }

    const target = (driving ? car.mesh : walker.mesh).position.clone();
    target.y += driving ? 1.3 : 0.75;
    const back = new THREE.Vector3(0, 0, 1).applyEuler(new THREE.Euler(this.pitch, this.yaw, 0, 'YXZ'));

    const wanted = driving ? 6.2 + Math.abs(car.speed) * 0.05 : 3.8;
    const own = new Set([car.body.handle, walker.body.handle]);
    const hit = game.world.castRay(new RAPIER.Ray(target, back), wanted + 0.3, true, undefined, undefined, undefined, undefined, (collider) => {
      const body = collider.parent();
      return !body || (!own.has(body.handle) && !body.isDynamic());
    });
    const free = hit ? Math.max(0.6, hit.timeOfImpact - 0.3) : wanted;
    // Pull in at once to avoid clipping, ease back out.
    this.distance = free < this.distance ? free : this.distance + (free - this.distance) * (1 - Math.exp(-5 * dt));

    this.camera.position.copy(target).addScaledVector(back, this.distance);
    this.camera.lookAt(target);
    const fov = 60 + (driving ? Math.min(14, Math.abs(car.speed) * 0.4) : 0);
    this.angle += (fov - this.angle) * (1 - Math.exp(-4 * dt));
    this.camera.fov = 2 * THREE.MathUtils.radToDeg(Math.atan(Math.max(Math.tan(THREE.MathUtils.degToRad(this.angle / 2)), BREADTH / this.camera.aspect)));
    this.camera.updateProjectionMatrix();
  }
}
