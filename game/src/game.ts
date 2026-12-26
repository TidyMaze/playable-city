import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Car } from './car.ts';
import { Level } from './level.ts';
import { Walker, WALKER_CENTER, WALKER_SHAPE } from './walker.ts';

export const STEP = 1 / 60;
const REACH = 3.2; // metres between walker and car centre
const EXIT_SPEED = 3; // m/s

export interface GameInput {
  forward: number; // -1 to 1
  left: number; // -1 to 1
  jump: boolean; // handbrake when driving
  sprint: boolean;
  use: boolean; // true on the step the key was pressed
  recover: boolean;
}

/** The whole simulation. No DOM here, so tests can run it without a browser. */
export class Game {
  readonly scene = new THREE.Scene();
  readonly world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  readonly car: Car;
  readonly walker: Walker;
  private readonly level: Level;
  driving = false;

  constructor() {
    this.world.timestep = STEP;
    this.level = new Level(this.world, this.scene);
    this.car = new Car(this.world, this.scene, 21, 0.7, 8, 0);
    this.walker = new Walker(this.world, this.scene, 14, 0.15, 10, -Math.PI / 2);
    this.world.step(); // registers colliders for the first queries
  }

  get canEnter() {
    return !this.driving && this.car.pose.position.distanceTo(this.walker.pose.position) < REACH;
  }

  get canExit() {
    return this.driving && Math.abs(this.car.speed) < EXIT_SPEED;
  }

  /** Advance one fixed step. `cameraYaw` makes walking relative to the view. */
  step(input: GameInput, cameraYaw: number) {
    if (input.use) {
      if (this.canEnter) this.enter();
      else if (this.canExit) this.exit();
    }
    if (input.recover && this.driving) this.car.recover();

    if (this.driving) {
      this.car.step(STEP, { throttle: input.forward, steer: input.left, handbrake: input.jump });
    } else {
      this.car.step(STEP);
      const direction = new THREE.Vector3(-input.left, 0, -input.forward).clampLength(0, 1);
      direction.applyAxisAngle(new THREE.Vector3(0, 1, 0), cameraYaw);
      this.walker.step(STEP, { direction, sprint: input.sprint, jump: input.jump });
    }

    this.world.step();
    this.car.pose.capture(this.car.body);
    if (!this.driving) this.walker.pose.capture(this.walker.body);
    this.level.capture();
  }

  /** Place meshes between the last two steps. */
  render(alpha: number) {
    this.car.render(alpha);
    if (!this.driving) this.walker.render(alpha);
    this.level.render(alpha);
  }

  private enter() {
    this.walker.hide();
    this.driving = true;
  }

  private exit() {
    const spot = this.findExit();
    if (!spot) return;
    const heading = new THREE.Euler().setFromQuaternion(this.car.pose.rotation, 'YXZ').y;
    this.driving = false;
    this.walker.appear(spot, heading);
  }

  /** First free standing spot around the car, driver's side first. */
  private findExit() {
    const shape = new RAPIER.Capsule(WALKER_SHAPE.halfHeight, WALKER_SHAPE.radius);
    for (const [x, z] of [[-1.5, 0], [1.5, 0], [0, 2.8], [0, -2.8]]) {
      const start = new THREE.Vector3(x, 0, z).applyQuaternion(this.car.pose.rotation).add(this.car.pose.position);
      start.y += 1;
      const hit = this.world.castRay(new RAPIER.Ray(start, { x: 0, y: -1, z: 0 }), 4, true);
      if (!hit) continue;
      const feet = start.clone().setY(start.y - hit.timeOfImpact);
      const center = { x: feet.x, y: feet.y + WALKER_CENTER + 0.05, z: feet.z };
      if (!this.world.intersectionWithShape(center, { x: 0, y: 0, z: 0, w: 1 }, shape)) return feet;
    }
    return null;
  }
}
