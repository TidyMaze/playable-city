import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Pose } from './pose.ts';

const BLOCK_PITCH = 50;
const BLOCK_SIZE = 36;
const CURB_HEIGHT = 0.15;

/** Grey test ground: city blocks, curbs, an alley, stairs, a jump ramp, loose crates. */
export class TestGround {
  private readonly props: { pose: Pose; body: RAPIER.RigidBody; mesh: THREE.Mesh }[] = [];
  private readonly world: RAPIER.World;
  private readonly scene: THREE.Scene;

  constructor(world: RAPIER.World, scene: THREE.Scene) {
    this.world = world;
    this.scene = scene;

    this.box(0, -0.5, 0, 320, 1, 320, 0x6f7478);
    const grid = new THREE.GridHelper(320, 64, 0x8b9094, 0x7c8185);
    grid.position.y = 0.01;
    scene.add(grid);

    for (let i = -2; i <= 2; i++) {
      for (let j = -2; j <= 2; j++) {
        const x = i * BLOCK_PITCH;
        const z = j * BLOCK_PITCH;
        this.box(x, CURB_HEIGHT / 2, z, BLOCK_SIZE, CURB_HEIGHT, BLOCK_SIZE, 0xa9adb0);
        if (i !== 0 || j !== 0) this.buildings(x, z, Math.abs(i * 7 + j * 13));
      }
    }

    this.stairs(-10, CURB_HEIGHT, -8);
    this.ramp(BLOCK_PITCH / 2, 0, -30, 4, 1.2, 8);
    for (let i = 0; i < 8; i++) this.crate(-BLOCK_PITCH / 2 + (i % 2 ? 1.5 : -1.5), 0.4, -20 - i * 7);
  }

  capture() {
    for (const { pose, body } of this.props) pose.capture(body);
  }

  render(alpha: number) {
    for (const { pose, mesh } of this.props) pose.apply(mesh, alpha);
  }

  /** Two buildings per block with a 2 m alley between them, wide enough on foot only. */
  private buildings(x: number, z: number, seed: number) {
    const width = 13;
    const offset = width / 2 + 1;
    for (const side of [-1, 1]) {
      const height = 8 + ((seed * 5 + side * 3 + 20) % 15);
      const shade = 0xc9c4ba - ((seed + side + 1) % 4) * 0x080808;
      this.box(x + side * offset, CURB_HEIGHT + height / 2, z, width, height, 28, shade);
    }
  }

  private stairs(x: number, y: number, z: number) {
    const steps = 9;
    const rise = 0.17;
    const depth = 0.32;
    for (let i = 0; i < steps; i++) {
      const height = rise * (i + 1);
      this.box(x, y + height / 2, z - i * depth, 5, height, depth, 0xb9bcbe);
    }
    const top = rise * steps;
    this.box(x, y + top / 2, z - steps * depth - 2.84, 5, top, 6, 0xb9bcbe);
  }

  private ramp(x: number, y: number, z: number, width: number, height: number, length: number) {
    const w = width / 2;
    const l = length / 2;
    const corners = [-w, 0, l, w, 0, l, -w, 0, -l, w, 0, -l, -w, height, -l, w, height, -l];
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(corners, 3));
    geometry.setIndex([0, 1, 5, 0, 5, 4, 2, 4, 5, 2, 5, 3, 0, 4, 2, 1, 3, 5]);
    const flat = geometry.toNonIndexed();
    flat.computeVertexNormals();
    this.addMesh(flat, 0xd08a3c, x, y, z);
    const collider = RAPIER.ColliderDesc.convexHull(new Float32Array(corners));
    if (!collider) throw new Error('Ramp hull is degenerate');
    this.world.createCollider(collider.setTranslation(x, y, z));
  }

  private crate(x: number, y: number, z: number) {
    const mesh = this.addMesh(new THREE.BoxGeometry(0.8, 0.8, 0.8), 0xd9a441, x, y, z);
    const body = this.world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(x, y, z));
    this.world.createCollider(RAPIER.ColliderDesc.cuboid(0.4, 0.4, 0.4).setMass(15), body);
    this.props.push({ pose: new Pose(body), body, mesh });
  }

  private box(x: number, y: number, z: number, sx: number, sy: number, sz: number, color: number) {
    this.addMesh(new THREE.BoxGeometry(sx, sy, sz), color, x, y, z);
    this.world.createCollider(RAPIER.ColliderDesc.cuboid(sx / 2, sy / 2, sz / 2).setTranslation(x, y, z));
  }

  private addMesh(geometry: THREE.BufferGeometry, color: number, x: number, y: number, z: number) {
    const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color, roughness: 0.9 }));
    mesh.position.set(x, y, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    this.scene.add(mesh);
    return mesh;
  }
}
