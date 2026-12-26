import * as THREE from 'three';
import type RAPIER from '@dimforge/rapier3d-compat';

/** Last two physics states of a body, blended so motion stays smooth on any refresh rate. */
export class Pose {
  readonly position = new THREE.Vector3();
  readonly rotation = new THREE.Quaternion();
  private readonly previousPosition = new THREE.Vector3();
  private readonly previousRotation = new THREE.Quaternion();

  constructor(body: RAPIER.RigidBody) {
    this.reset(body);
  }

  /** Jump to the body's state without blending, after a teleport. */
  reset(body: RAPIER.RigidBody) {
    this.capture(body);
    this.capture(body);
  }

  capture(body: RAPIER.RigidBody) {
    this.previousPosition.copy(this.position);
    this.previousRotation.copy(this.rotation);
    this.position.copy(body.translation());
    this.rotation.copy(body.rotation());
  }

  apply(object: THREE.Object3D, alpha: number) {
    object.position.lerpVectors(this.previousPosition, this.position, alpha);
    object.quaternion.slerpQuaternions(this.previousRotation, this.rotation, alpha);
  }
}
