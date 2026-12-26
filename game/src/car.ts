import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Pose } from './pose.ts';

export interface CarControls {
  /** -1 (brake, then reverse) to 1 (accelerate). */
  throttle: number;
  /** -1 (right) to 1 (left). */
  steer: number;
  handbrake: boolean;
}

const MASS = 1200;
const WHEEL_RADIUS = 0.34;
const WHEELBASE = 2.6;
const TRACK = 1.56;
const TOP_SPEED = 38; // m/s, about 137 km/h
const REVERSE_SPEED = 9;
const DRIVE_FORCE = 2300; // newtons per wheel, all four driven
const GRIP = 1.7;
const DRIFT_GRIP = 0.75;
const MAX_STEER = 0.6; // radians
const UP = new THREE.Vector3(0, 1, 0);

/** Real units (metres, kilograms, seconds). The car's nose points to -Z. */
export class Car {
  readonly mesh = new THREE.Group();
  readonly body: RAPIER.RigidBody;
  readonly pose: Pose;
  private readonly vehicle: RAPIER.DynamicRayCastVehicleController;
  private readonly wheels: THREE.Object3D[] = [];
  private steering = 0;

  constructor(world: RAPIER.World, scene: THREE.Scene, x: number, y: number, z: number, heading: number) {
    const rotation = new THREE.Quaternion().setFromAxisAngle(UP, heading);
    this.body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic()
        .setTranslation(x, y, z)
        .setRotation(rotation)
        // Low centre of mass: the car slides before it rolls over.
        .setAdditionalMassProperties(MASS, { x: 0, y: -0.3, z: 0 }, { x: 1900, y: 2100, z: 600 }, { x: 0, y: 0, z: 0, w: 1 })
        .setAngularDamping(0.6)
        .setCanSleep(false)
        .setCcdEnabled(true),
    );
    world.createCollider(
      RAPIER.ColliderDesc.roundCuboid(0.8, 0.45, 2, 0.08).setTranslation(0, 0.3, 0).setDensity(0).setFriction(0.3),
      this.body,
    );

    this.vehicle = world.createVehicleController(this.body);
    for (const [wx, wz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      const i = this.wheels.length;
      const mount = { x: (wx * TRACK) / 2, y: 0.05, z: (wz * WHEELBASE) / 2 };
      this.vehicle.addWheel(mount, { x: 0, y: -1, z: 0 }, { x: 1, y: 0, z: 0 }, 0.35, WHEEL_RADIUS);
      this.vehicle.setWheelSuspensionStiffness(i, 32);
      this.vehicle.setWheelSuspensionCompression(i, 3.5);
      this.vehicle.setWheelSuspensionRelaxation(i, 5);
      this.vehicle.setWheelMaxSuspensionTravel(i, 0.25);
      this.vehicle.setWheelMaxSuspensionForce(i, 30000);
      this.vehicle.setWheelFrictionSlip(i, GRIP);
      this.wheels.push(buildWheel(mount.x, mount.z));
    }

    this.mesh.add(...buildBodywork(), ...this.wheels);
    scene.add(this.mesh);
    this.pose = new Pose(this.body);
  }

  /** Signed speed along the nose, in m/s. */
  get speed() {
    const forward = new THREE.Vector3(0, 0, -1).applyQuaternion(this.body.rotation() as THREE.Quaternion);
    return forward.dot(this.body.linvel() as THREE.Vector3);
  }

  /** Call before each world step. Without controls the car is parked. */
  step(dt: number, controls?: CarControls) {
    const speed = this.speed;
    const { throttle, steer, handbrake } = controls ?? { throttle: 0, steer: 0, handbrake: false };

    // Full lock when slow; when fast, only slightly more than the tyres can hold.
    const limit = Math.min(MAX_STEER, Math.atan((WHEELBASE * GRIP * 9.81 * 1.1) / Math.max(speed * speed, 1)));
    const rate = (steer === 0 ? 4 : 2.4) * dt;
    this.steering += THREE.MathUtils.clamp(steer * limit - this.steering, -rate, rate);

    let force = 0;
    let brake = controls ? 1.5 : 60; // engine braking, or parked
    if (throttle > 0 && speed > -1) {
      force = DRIVE_FORCE * throttle * Math.max(0, 1 - speed / TOP_SPEED);
      brake = 0;
    } else if (throttle < 0 && speed < 1) {
      force = DRIVE_FORCE * throttle * 0.7 * Math.max(0, 1 + speed / REVERSE_SPEED);
      brake = 0;
    } else if (throttle !== 0) {
      brake = 50; // pedal opposes the current motion
    }

    for (let i = 0; i < 4; i++) {
      const rear = i >= 2;
      this.vehicle.setWheelEngineForce(i, handbrake && rear ? 0 : force);
      this.vehicle.setWheelBrake(i, handbrake && rear ? 40 : brake);
      this.vehicle.setWheelFrictionSlip(i, handbrake && rear ? DRIFT_GRIP : GRIP);
      if (!rear) this.vehicle.setWheelSteering(i, this.steering);
    }
    this.vehicle.updateVehicle(dt, RAPIER.QueryFilterFlags.EXCLUDE_KINEMATIC);
  }

  /** Put the car down somewhere, at rest. */
  place(point: THREE.Vector3, heading: number) {
    this.body.setTranslation(point, true);
    this.body.setRotation(new THREE.Quaternion().setFromAxisAngle(UP, heading), true);
    this.body.setLinvel({ x: 0, y: 0, z: 0 }, true);
    this.body.setAngvel({ x: 0, y: 0, z: 0 }, true);
    this.pose.reset(this.body);
  }

  /** Put the car back on its wheels where it stands. */
  recover() {
    this.place(this.pose.position.clone().setY(this.pose.position.y + 1), this.heading);
  }

  get heading() {
    return new THREE.Euler().setFromQuaternion(this.pose.rotation, 'YXZ').y;
  }

  render(alpha: number) {
    this.pose.apply(this.mesh, alpha);
    this.wheels.forEach((wheel, i) => {
      wheel.position.y = 0.05 - (this.vehicle.wheelSuspensionLength(i) ?? 0.35);
      wheel.rotation.set(this.vehicle.wheelRotation(i) ?? 0, this.vehicle.wheelSteering(i) ?? 0, 0, 'YXZ');
    });
  }
}

function part(sx: number, sy: number, sz: number, y: number, z: number, color: number, roughness = 0.5) {
  const mesh = new THREE.Mesh(
    new THREE.BoxGeometry(sx, sy, sz),
    new THREE.MeshStandardMaterial({ color, roughness, metalness: 0.1 }),
  );
  mesh.position.set(0, y, z);
  mesh.castShadow = true;
  return mesh;
}

function buildBodywork() {
  return [
    part(1.76, 0.5, 4.16, 0.1, 0, 0xb3322b),
    part(1.5, 0.5, 2.1, 0.58, 0.25, 0x20262c, 0.15),
    part(1.44, 0.06, 1.8, 0.86, 0.25, 0xb3322b),
    part(1.5, 0.14, 0.05, 0.2, -2.08, 0xfff4d0),
    part(1.5, 0.12, 0.05, 0.22, 2.08, 0x7a0f0c),
  ];
}

function buildWheel(x: number, z: number) {
  const tyre = new THREE.CylinderGeometry(WHEEL_RADIUS, WHEEL_RADIUS, 0.22, 24).rotateZ(Math.PI / 2);
  const wheel = new THREE.Mesh(tyre, new THREE.MeshStandardMaterial({ color: 0x17191b, roughness: 0.9 }));
  const rim = new THREE.Mesh(
    new THREE.BoxGeometry(0.24, 0.1, 0.42),
    new THREE.MeshStandardMaterial({ color: 0xc4c8cc, roughness: 0.4 }),
  );
  wheel.add(rim);
  wheel.position.set(x, 0, z);
  wheel.castShadow = true;
  return wheel;
}
