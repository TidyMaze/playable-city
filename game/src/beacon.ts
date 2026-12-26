import * as THREE from 'three';
import { REACH, type Place } from './tour.ts';

const HEIGHT = 170;
const BURIED = 4; // metres below the surveyed ground, so the foot never floats

/** A column of light standing on the place to reach. */
export class Beacon {
  readonly mesh: THREE.Mesh<THREE.CylinderGeometry, THREE.MeshBasicMaterial>;

  constructor(scene: THREE.Scene) {
    const shape = new THREE.CylinderGeometry(REACH - 1, REACH - 1, HEIGHT, 48, 40, true).translate(0, HEIGHT / 2 - BURIED, 0);
    const { count } = shape.attributes.position;
    const colours = new Float32Array(count * 4).fill(1);
    for (let i = 0; i < count; i++) {
      const up = Math.max(0, shape.attributes.position.getY(i)) / HEIGHT;
      colours[i * 4 + 3] = 0.42 * (1 - up) ** 1.5 + 0.4 * Math.exp(-up * 40);
    }
    shape.setAttribute('color', new THREE.BufferAttribute(colours, 4));
    this.mesh = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({
      color: 0xffb21f, vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false, toneMapped: false,
    }));
    scene.add(this.mesh);
  }

  update({ x, y, z }: Place, seconds: number) {
    this.mesh.position.set(x, y, z);
    this.mesh.material.opacity = 0.85 + 0.15 * Math.sin(seconds * 3);
  }
}
