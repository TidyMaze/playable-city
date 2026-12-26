import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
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
  private readonly collider: RAPIER.Collider;
  private readonly controller: RAPIER.KinematicCharacterController;
  private readonly velocity = new THREE.Vector3();
  private readonly limbs: THREE.Object3D[] = [];
  private grounded = false;
  private stride = 0;
  private heading: number;

  constructor(world: RAPIER.World, scene: THREE.Scene, x: number, y: number, z: number, heading: number) {
    this.heading = heading;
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

  step(dt: number, { direction, sprint, jump }: WalkerControls) {
    const target = direction.clone().multiplyScalar(sprint ? SPRINT_SPEED : RUN_SPEED);
    const change = (this.grounded ? 32 : 10) * dt;
    const delta = target.sub(this.velocity).setY(0).clampLength(0, change);
    this.velocity.add(delta);

    if (this.grounded) this.velocity.y = jump ? JUMP_SPEED : -1;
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
    const block = (w: number, h: number, d: number, color: number) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color, roughness: 0.8 }));
      mesh.castShadow = true;
      return mesh;
    };
    const torso = block(0.42, 0.58, 0.24, 0x2f6f8f);
    torso.position.y = 0.2;
    const head = block(0.24, 0.26, 0.25, 0xd9a988);
    head.position.y = 0.66;
    const hair = block(0.28, 0.12, 0.29, 0x3b2a20);
    hair.position.set(0, 0.79, 0.015);
    // Order: left leg, right leg, left arm, right arm.
    for (const [x, y, w, h, color] of [
      [-0.11, -0.07, 0.17, 0.8, 0x2b3038],
      [0.11, -0.07, 0.17, 0.8, 0x2b3038],
      [-0.28, 0.45, 0.12, 0.6, 0x2f6f8f],
      [0.28, 0.45, 0.12, 0.6, 0x2f6f8f],
    ]) {
      const joint = new THREE.Group();
      joint.position.set(x, y, 0);
      const limb = block(w, h, 0.18, color);
      limb.position.y = -h / 2;
      joint.add(limb);
      this.limbs.push(joint);
    }
    return [torso, head, hair, ...this.limbs];
  }
}
