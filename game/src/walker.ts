import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { litByLamps } from './night.ts';
import { Pose } from './pose.ts';

export interface WalkerControls {
  /** Wanted direction on the ground, in world space, length 0 to 1. */
  direction: THREE.Vector3;
  sprint: boolean;
  jump: boolean;
}

const RADIUS = 0.3;
const HALF_HEIGHT = 0.57;
export const WALKER_CENTER = RADIUS + HALF_HEIGHT; // feet to capsule centre
export const WALKER_SHAPE = { halfHeight: HALF_HEIGHT, radius: RADIUS };
const RUN_SPEED = 4.5;
const SPRINT_SPEED = 7.5;
const JUMP_SPEED = 5.5;
const GRAVITY = 18; // stronger than real, for a crisp jump

export class Walker {
  readonly mesh = new THREE.Group();
  readonly body: RAPIER.RigidBody;
  readonly pose: Pose;
  private readonly world: RAPIER.World;
  private readonly collider: RAPIER.Collider;
  private readonly controller: RAPIER.KinematicCharacterController;
  private readonly velocity = new THREE.Vector3();
  private readonly limbs: THREE.Object3D[] = [];
  private grounded = false;
  private stride = 0;
  heading: number;

  constructor(world: RAPIER.World, scene: THREE.Scene, x: number, y: number, z: number, heading: number) {
    this.heading = heading;
    this.world = world;
    this.body = world.createRigidBody(
      RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(x, y + WALKER_CENTER, z),
    );
    this.collider = world.createCollider(RAPIER.ColliderDesc.capsule(HALF_HEIGHT, RADIUS), this.body);
    this.controller = world.createCharacterController(0.02);
    this.controller.enableAutostep(0.35, 0.15, false);
    this.controller.enableSnapToGround(0.35);
    this.controller.setMaxSlopeClimbAngle(THREE.MathUtils.degToRad(48));
    this.controller.setMinSlopeSlideAngle(THREE.MathUtils.degToRad(55));

    this.mesh.add(...this.buildFigure());
    scene.add(this.mesh);
    this.pose = new Pose(this.body);
  }

  get speed() {
    return Math.hypot(this.velocity.x, this.velocity.z);
  }

  /** Footsteps taken so far. */
  get steps() {
    return Math.floor(this.stride / Math.PI);
  }

  step(dt: number, { direction, sprint, jump }: WalkerControls) {
    const target = direction.clone().multiplyScalar(sprint ? SPRINT_SPEED : RUN_SPEED);
    const change = (this.grounded ? 32 : 10) * dt;
    const delta = target.sub(this.velocity).setY(0).clampLength(0, change);
    this.velocity.add(delta);

    if (this.grounded) this.velocity.y = jump && this.onFeet() ? JUMP_SPEED : -1;
    else this.velocity.y -= GRAVITY * dt;

    this.controller.computeColliderMovement(this.collider, this.velocity.clone().multiplyScalar(dt));
    const moved = this.controller.computedMovement();
    this.grounded = this.controller.computedGrounded() && this.velocity.y <= 0;
    const position = this.body.translation();
    this.body.setNextKinematicTranslation({
      x: position.x + moved.x,
      y: position.y + moved.y,
      z: position.z + moved.z,
    });

    if (direction.lengthSq() > 0.01) {
      const wanted = Math.atan2(-direction.x, -direction.z);
      const turn = Math.atan2(Math.sin(wanted - this.heading), Math.cos(wanted - this.heading));
      this.heading += turn * Math.min(1, 14 * dt);
    }
    this.stride += (Math.hypot(moved.x, moved.z) / 0.72) * (Math.PI / 2);
  }

  /** The controller also feels grounded when it falls along a wall: jumping from there would climb it. */
  private onFeet() {
    const slim = RADIUS * 0.7;
    const reach = WALKER_CENTER - slim + 0.3;
    return this.world.castShape(this.body.translation(), this.body.rotation(), { x: 0, y: -1, z: 0 }, new RAPIER.Ball(slim), 0, reach, true,
      undefined, undefined, this.collider) !== null;
  }

  /** Leave the world while driving. */
  hide() {
    this.body.setEnabled(false);
    this.mesh.visible = false;
  }

  /** Come back standing with the feet at this position. */
  appear(feet: THREE.Vector3, heading: number) {
    this.body.setEnabled(true);
    this.body.setTranslation({ x: feet.x, y: feet.y + WALKER_CENTER + 0.03, z: feet.z }, true);
    this.velocity.set(0, 0, 0);
    this.heading = heading;
    this.mesh.visible = true;
    this.pose.reset(this.body);
  }

  render(alpha: number) {
    this.pose.apply(this.mesh, alpha);
    this.mesh.rotation.set(0, this.heading, 0);
    const swing = Math.sin(this.stride) * Math.min(1, this.speed / RUN_SPEED) * 0.75;
    this.limbs.forEach((limb, i) => (limb.rotation.x = i === 0 || i === 3 ? swing : -swing));
  }

  private buildFigure() {
    const round = (w: number, h: number, d: number, color: number) => {
      const shape = new THREE.CapsuleGeometry(w / 2, Math.max(0.001, h - w), 6, 14).scale(1, 1, d / w);
      const mesh = new THREE.Mesh(shape, litByLamps(new THREE.MeshStandardMaterial({ color, roughness: 0.85 })));
      mesh.castShadow = true;
      return mesh;
    };
    const torso = round(0.36, 0.68, 0.22, 0x2f5f7a);
    torso.position.y = 0.18;
    const head = round(0.2, 0.27, 0.22, 0xc99a7c);
    head.position.y = 0.68;
    const neck = round(0.11, 0.2, 0.11, 0xc99a7c);
    neck.position.y = 0.55;
    const hair = round(0.225, 0.226, 0.24, 0x33251c);
    hair.position.set(0, 0.735, 0.022);
    // Order: left leg, right leg, left arm, right arm.
    for (const [x, y, w, h, color] of [
      [-0.11, -0.07, 0.17, 0.8, 0x2b3038],
      [0.11, -0.07, 0.17, 0.8, 0x2b3038],
      [-0.225, 0.44, 0.11, 0.6, 0x2f6f8f],
      [0.225, 0.44, 0.11, 0.6, 0x2f6f8f],
    ]) {
      const joint = new THREE.Group();
      joint.position.set(x, y, 0);
      const limb = round(w, h, w * 1.05, color);
      limb.position.y = -h / 2;
      joint.add(limb);
      if (y < 0) {
        const shoe = round(0.11, 0.27, 0.1, 0x1d1a18);
        shoe.rotation.x = Math.PI / 2;
        shoe.position.set(0, 0.05 - h, -0.05);
        joint.add(shoe);
      }
      this.limbs.push(joint);
    }
    return [torso, neck, head, hair, ...this.limbs];
  }
}
