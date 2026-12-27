import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Car, CAR_SHAPE } from './car.ts';
import { City, type ReadFile, type Spawn } from './city.ts';
import type { Look } from './material.ts';
import { TestGround } from './test-ground.ts';
import { Walker, WALKER_CENTER, WALKER_SHAPE } from './walker.ts';

export const STEP = 1 / 60;
const REACH = 3.2; // metres between walker and car centre
const EXIT_SPEED = 3; // m/s
const DROWNED = 4; // metres below the lowest ground
const CAR_HEIGHT = 0.7; // metres from the ground to the car's centre
const FALLEN = 3; // metres below the lookout
const NEARBY = [4, 5.5, 7, 9, 12, 16, 20]; // metres from the player to the car that follows
const REFUSED = 3; // seconds during which the player is told that the car cannot come
const REMEMBER = 1; // seconds between two remembered places

export interface GameInput {
  forward: number; // -1 to 1
  left: number; // -1 to 1
  jump: boolean; // handbrake when driving
  sprint: boolean;
  use: boolean; // true on the step the key was pressed
  recover: boolean; // the car upright when driving, beside the player when on foot
  climb: boolean; // up to the lookout, or back
}

export const IDLE: GameInput = { forward: 0, left: 0, jump: false, sprint: false, use: false, recover: false, climb: false };

/** The city, not what moves in it. */
const fixed = (collider: RAPIER.Collider) => collider.parent() === null || collider.parent()!.isFixed();

interface Place {
  point: THREE.Vector3;
  heading: number;
}

/** The whole simulation. No DOM here, so tests can run it without a browser. */
export class Game {
  readonly scene = new THREE.Scene();
  readonly world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  readonly car: Car;
  readonly walker: Walker;
  city?: City;
  private testGround?: TestGround;
  driving = false;
  /** Last places in a street, oldest first, to come back to after a fall into the water. */
  private carPlaces: Place[] = [];
  private walkerPlaces: Place[] = [];
  private sinceRemembered = 0;
  /** What the player left to go up to the lookout. */
  private below?: { driving: boolean; feet: THREE.Vector3; heading: number };
  private refused = 0;
  /** Where the player is going, until there is ground to stand on. */
  private landing?: Spawn;

  private constructor(spawn: Spawn) {
    this.world.timestep = STEP;
    this.car = new Car(this.world, this.scene, spawn.x, spawn.y + CAR_HEIGHT, spawn.z, spawn.heading);
    this.walker = new Walker(this.world, this.scene, spawn.x, spawn.y, spawn.z, spawn.heading);
  }

  /** Grey boxes for tuning the car and the character. */
  static onTestGround() {
    const game = new Game({ x: 21, y: 0, z: 8, heading: 0 });
    game.testGround = new TestGround(game.world, game.scene);
    game.start();
    return game;
  }

  /** `spawn`: somewhere else than the usual start. */
  static async inCity(read: ReadFile, look?: Look, spawn?: Spawn) {
    const index = JSON.parse(new TextDecoder().decode(await read('index.json')));
    const game = new Game(spawn ?? index.spawn);
    game.city = new City(index, game.world, game.scene, read, look);
    while (!game.city.isReady(game.focus)) {
      game.city.update(game.focus);
      await new Promise((done) => setTimeout(done));
    }
    game.start();
    return game;
  }

  /** Begin on foot, beside the car. */
  private start() {
    this.world.step(); // registers colliders for the first queries
    this.enter();
    this.exit();
    if (this.driving) throw new Error('No room beside the car at the start');
    this.carPlaces = [{ point: this.car.pose.position.clone(), heading: this.car.heading }];
    this.walkerPlaces = [{ point: this.walker.pose.position.clone(), heading: this.walker.heading }];
  }

  /** What the player controls. */
  get focus() {
    return (this.driving ? this.car : this.walker).pose.position;
  }

  /** Last street where the car stood on its wheels. */
  get parking(): Spawn {
    const { point, heading } = this.carPlaces.at(-1)!;
    return { x: point.x, y: point.y - CAR_HEIGHT, z: point.z, heading };
  }

  get overturned() {
    return this.driving && new THREE.Vector3(0, 1, 0).applyQuaternion(this.car.pose.rotation).y < 0.5;
  }

  get canEnter() {
    return !this.driving && this.car.pose.position.distanceTo(this.walker.pose.position) < REACH;
  }

  get canExit() {
    return this.driving && Math.abs(this.car.speed) < EXIT_SPEED;
  }

  /** The car can be called from anywhere on foot, except from the lookout. */
  get canCall() {
    return !this.driving && !this.high && !this.waiting;
  }

  /** The car was called a moment ago, where there is no room for it. */
  get noRoom() {
    return this.refused > 0;
  }

  /** On the lookout, for the view. */
  get high() {
    return this.below !== undefined;
  }

  /** Up to the lookout, or back to where the player was. */
  private climb({ x, y, z, heading }: Spawn) {
    const { below, driving, walker, car } = this;
    if (below) {
      this.below = undefined;
      if (below.driving) this.enter();
      else walker.appear(below.feet, below.heading);
      return;
    }
    const feet = walker.pose.position.clone();
    this.below = { driving, feet: feet.setY(feet.y - WALKER_CENTER), heading: walker.heading };
    if (driving) car.halt();
    this.driving = false;
    walker.appear(new THREE.Vector3(x, y, z), heading);
  }

  /** Straight to another place, on foot. The car follows if there is room for it. */
  goTo(spot: Spawn) {
    this.below = undefined;
    this.car.halt();
    this.driving = false;
    this.walker.appear(new THREE.Vector3(spot.x, spot.y, spot.z), spot.heading);
    this.landing = spot;
  }

  /** The ground is still loading: nothing moves. */
  get waiting() {
    return this.city !== undefined && !(this.landing ? this.city.isReady(this.focus) : this.city.isSolid(this.focus));
  }

  private land({ x, y, z, heading }: Spawn) {
    const { walker } = this;
    this.landing = undefined;
    this.world.step(); // registers the new colliders for the queries
    const feet = new THREE.Vector3(x, this.floor(x, y, z) ?? y, z);
    walker.appear(feet, heading);
    this.walkerPlaces = [{ point: walker.pose.position.clone(), heading }];
    this.bringCar(feet, heading);
  }

  /** Put the car down close to the player, wherever it was. False if there is no room. */
  private bringCar(feet: THREE.Vector3, heading: number) {
    const room = this.findRoom(feet, heading);
    if (!room) return false;
    this.car.body.setEnabled(true);
    this.car.place(room.point, room.heading);
    this.carPlaces = [room];
    return true;
  }

  /** Altitude of the ground near this one, the player and the car left out. */
  private floor(x: number, y: number, z: number) {
    const hit = this.world.castRay(new RAPIER.Ray({ x, y: y + 2, z }, { x: 0, y: -1, z: 0 }), 5, true, undefined, undefined, undefined, undefined, fixed);
    return hit && y + 2 - hit.timeOfImpact;
  }

  /** Level room for the car around the player, beside or behind, so that it does not hide the view. */
  private findRoom(feet: THREE.Vector3, heading: number): Place | undefined {
    const up = new THREE.Vector3(0, 1, 0);
    const shape = new RAPIER.Cuboid(CAR_SHAPE.x + 0.2, CAR_SHAPE.y, CAR_SHAPE.z + 0.2);
    for (const away of NEARBY) for (const side of [90, -90, 120, -120, 150, -150, 180]) for (const turned of [0, Math.PI / 2]) {
      const spot = new THREE.Vector3(0, 0, -away).applyAxisAngle(up, heading + THREE.MathUtils.degToRad(side)).add(feet);
      const rotation = new THREE.Quaternion().setFromAxisAngle(up, heading + turned);
      const wheels = [[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, z]) => {
        const wheel = new THREE.Vector3(x * CAR_SHAPE.x, 0, z * CAR_SHAPE.z).applyQuaternion(rotation).add(spot);
        return this.floor(wheel.x, feet.y, wheel.z) ?? NaN;
      });
      const [low, high] = [Math.min(...wheels), Math.max(...wheels)];
      if (!(high - low < 0.5)) continue; // too steep, or no ground
      const body = spot.clone().setY(high + 0.3 + CAR_SHAPE.y);
      if (this.world.intersectionWithShape(body, rotation, shape, undefined, undefined, undefined, this.car.body)) continue;
      const eyes = feet.clone().setY(feet.y + 1.5);
      const between = body.clone().sub(eyes);
      const wall = this.world.castRay(new RAPIER.Ray(eyes, between.clone().normalize()), between.length(), true, undefined, undefined, undefined, this.walker.body,
        (collider) => collider.parent() !== this.car.body);
      if (!wall) return { point: spot.setY((low + high) / 2 + CAR_HEIGHT), heading: heading + turned };
    }
  }

  /** Advance one fixed step. `cameraYaw` makes walking relative to the view. */
  step(input: GameInput, cameraYaw: number) {
    const lookout = this.city?.index.lookout;
    if (lookout && !this.landing && (input.climb || (this.high && this.focus.y < lookout.y - FALLEN))) this.climb(lookout);
    this.city?.update(this.focus);
    if (this.waiting) return; // rather than fall through
    if (this.landing) this.land(this.landing);
    this.refused -= STEP;
    if (input.recover && this.canCall) {
      const feet = this.focus.clone().setY(this.focus.y - WALKER_CENTER);
      this.refused = this.bringCar(feet, cameraYaw) ? 0 : REFUSED;
    }
    if (this.city) this.car.body.setEnabled(this.city.isSolid(this.car.pose.position)); // left behind: frozen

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
    this.testGround?.capture();
    if (this.city && !this.high) this.rescue(this.city);
  }

  /** There is nothing under the water or outside the city: whoever falls comes back to the last street. */
  private rescue(city: City) {
    const bottom = city.index.lowest - DROWNED;
    if (this.car.pose.position.y < bottom) this.car.place(this.carPlaces[0].point, this.carPlaces[0].heading);
    if (!this.driving && this.walker.pose.position.y < bottom) {
      const { point, heading } = this.walkerPlaces[0];
      this.walker.appear(point.clone().setY(point.y - WALKER_CENTER), heading);
    }

    this.sinceRemembered += STEP;
    if (this.sinceRemembered < REMEMBER || !city.streetAt(this.focus)) return;
    const { heading, body } = this.driving ? this.car : this.walker;
    const upright = new THREE.Vector3(0, 1, 0).applyQuaternion(body.rotation() as THREE.Quaternion).y > 0.9;
    const standing = this.world.castRay(new RAPIER.Ray(this.focus, { x: 0, y: -1, z: 0 }), 1.5, true, undefined, undefined, undefined, body);
    if (!upright || !standing) return;
    this.sinceRemembered = 0;
    const places = this.driving ? this.carPlaces : this.walkerPlaces;
    places.push({ point: this.focus.clone(), heading });
    if (places.length > 2) places.shift();
  }

  /** Place meshes between the last two steps. */
  render(alpha: number) {
    this.car.render(alpha);
    if (!this.driving) this.walker.render(alpha);
    this.testGround?.render(alpha);
  }

  private enter() {
    this.walker.hide();
    this.driving = true;
  }

  private exit() {
    const spot = this.findExit();
    if (!spot) return;
    this.driving = false;
    this.walker.appear(spot, this.car.heading);
  }

  /** First free standing spot around the car, driver's side first. */
  private findExit() {
    const shape = new RAPIER.Capsule(WALKER_SHAPE.halfHeight, WALKER_SHAPE.radius);
    for (const [x, z] of [[-1.5, 0], [1.5, 0], [0, 2.8], [0, -2.8]]) {
      const inside = this.car.pose.position.clone().setY(this.car.pose.position.y + 1);
      const start = new THREE.Vector3(x, 0, z).applyQuaternion(this.car.pose.rotation).add(inside);
      const door = start.clone().sub(inside);
      if (this.world.castRay(new RAPIER.Ray(inside, door.clone().normalize()), door.length(), true, undefined, undefined, undefined, undefined, fixed)) continue; // behind a wall
      const hit = this.world.castRay(new RAPIER.Ray(start, { x: 0, y: -1, z: 0 }), 4, true);
      if (!hit) continue;
      const feet = start.clone().setY(start.y - hit.timeOfImpact);
      const center = { x: feet.x, y: feet.y + WALKER_CENTER + 0.05, z: feet.z };
      if (!this.world.intersectionWithShape(center, { x: 0, y: 0, z: 0, w: 1 }, shape)) return feet;
    }
    return null;
  }
}
