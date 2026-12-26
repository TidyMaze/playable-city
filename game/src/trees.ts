import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Look } from './material.ts';

/** Numbers per tree in a tile: east, north, altitude, height and crown width in decimetres, then the kind. */
const COLUMNS = 6;
const KINDS = 2; // broad leaves, needles

export interface Tree {
  x: number; // from the tile's south-west corner
  z: number;
  y: number;
  height: number;
  crown: number;
  kind: number;
}

export function readTrees(numbers: number[]): Tree[] {
  const trees: Tree[] = [];
  for (let i = 0; i < numbers.length; i += COLUMNS) {
    const [east, north, y, height, crown] = numbers.slice(i, i + 5).map((value) => value / 10);
    trees.push({ x: east, z: -north, y, height, crown, kind: numbers[i + 5] });
  }
  return trees;
}

/** Same tree every time, whatever the order of loading. */
function dice(seed: number) {
  let state = seed;
  return () => {
    state = (state * 16807) % 2147483647;
    return state / 2147483647;
  };
}

/** A crown one metre wide and tall around the origin, made of leaf cards facing every way. */
function crown(kind: number, cards: number) {
  const random = dice(kind * 100 + cards);
  const parts: THREE.BufferGeometry[] = [];
  for (let i = 0; i < cards; i++) {
    const turn = i * 2.39996;
    const place = new THREE.Vector3();
    let size: number;
    if (kind) {
      const rise = (i + 0.5) / cards;
      const reach = 0.42 * (1 - rise) * (0.55 + 0.45 * random());
      place.set(Math.cos(turn) * reach, rise * 0.9 - 0.45, Math.sin(turn) * reach);
      size = (0.62 - 0.4 * rise) * Math.min(1.5, Math.sqrt(34 / cards));
    } else {
      const y = 1 - (2 * (i + 0.5)) / cards;
      const lumps = 0.86 + 0.14 * Math.sin(turn * 3 + y * 5) * Math.cos(turn * 2 - y * 4);
      const reach = (0.7 + 0.3 * random()) * lumps * 0.42;
      const ring = Math.sqrt(1 - y * y) * reach;
      place.set(Math.cos(turn) * ring, y * reach, Math.sin(turn) * ring);
      size = 0.27 * Math.min(2.4, Math.sqrt(130 / cards));
    }
    const card = new THREE.PlaneGeometry(size, size * (kind ? 0.5 : 0.9));
    card.rotateZ(random() * 6.28).rotateX((random() - 0.5) * 2.2).rotateY(random() * 6.28).translate(place.x, place.y, place.z);
    const uv = card.getAttribute('uv');
    const position = card.getAttribute('position');
    const normal = card.getAttribute('normal');
    const outward = new THREE.Vector3();
    for (let k = 0; k < 4; k++) {
      uv.setX(k, (uv.getX(k) + kind) / 2);
      outward.fromBufferAttribute(position, k).normalize().add({ x: 0, y: 0.35, z: 0 }).normalize();
      normal.setXYZ(k, outward.x, outward.y, outward.z);
    }
    parts.push(card);
  }
  return mergeGeometries(parts);
}

const NEAR = [crown(0, 150), crown(1, 70)];
const FAR = [crown(0, 24), crown(1, 14)];
const TRUNK = new THREE.CylinderGeometry(0.018, 0.034, 1, 7, 1, true).translate(0, 0.5, 0);

/** Instanced trees of one tile, detailed when near. */
export class Grove {
  readonly group = new THREE.Group();
  private readonly near: THREE.Object3D[] = [];
  private readonly far: THREE.Object3D[] = [];

  constructor(trees: Tree[], look: Look) {
    const matrix = new THREE.Matrix4();
    const spin = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    const tint = new THREE.Color();
    for (let kind = 0; kind < KINDS; kind++) {
      const chosen = trees.filter((tree) => tree.kind === kind);
      if (!chosen.length) continue;
      const add = (geometry: THREE.BufferGeometry, material: THREE.Material, list?: THREE.Object3D[]) => {
        const mesh = new THREE.InstancedMesh(geometry, material, chosen.length);
        chosen.forEach((tree, i) => {
          const random = dice(Math.round(tree.x * 10 + tree.z * 7919) + 100003);
          random();
          spin.setFromAxisAngle(up, random() * 6.28);
          const wide = Math.max(tree.crown, tree.height * 0.38) * 1.1;
          const tall = kind ? tree.height * 0.88 : Math.min(tree.height * 0.78, wide * 1.35);
          if (list) matrix.compose(new THREE.Vector3(tree.x, tree.y + tree.height - tall / 2, tree.z), spin, new THREE.Vector3(wide, tall, wide));
          else matrix.compose(new THREE.Vector3(tree.x, tree.y - 0.1, tree.z), spin, new THREE.Vector3(tree.height * 0.8, tree.height - tall * 0.6, tree.height * 0.8));
          mesh.setMatrixAt(i, matrix);
          if (list) mesh.setColorAt(i, tint.setHSL(0.2 + 0.07 * random(), 0.12 + 0.2 * random(), 0.72 + 0.2 * random()));
        });
        mesh.castShadow = mesh.receiveShadow = true;
        this.group.add(mesh);
        list?.push(mesh);
      };
      add(NEAR[kind], look.leaves, this.near);
      add(FAR[kind], look.leaves, this.far);
      add(TRUNK, look.bark);
    }
    this.detail(false);
  }

  detail(near: boolean) {
    for (const mesh of this.near) mesh.visible = near;
    for (const mesh of this.far) mesh.visible = !near;
  }

  dispose() {
    for (const mesh of this.group.children) (mesh as THREE.InstancedMesh).dispose();
  }
}
