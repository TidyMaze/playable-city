import * as THREE from 'three';
import { litByLamps } from './night.ts';

/** A small three-door hatchback, built from its side view. Nose to -Z, wheels at ±1.3 m, body origin 0.5 m above the road. */
type Point = [z: number, y: number];

const HALF_WIDTH = 0.8;
const BELT = 0.42; // bottom of the windows
const ROOF = 0.92;

const paint = litByLamps(new THREE.MeshPhysicalMaterial({ color: 0xa3241f, roughness: 0.45, metalness: 0.2, clearcoat: 0.8, clearcoatRoughness: 0.12 }));
const glass = litByLamps(new THREE.MeshStandardMaterial({ color: 0x1a2126, roughness: 0.06, metalness: 0.5 }));
const dark = litByLamps(new THREE.MeshStandardMaterial({ color: 0x17191b, roughness: 0.85 }));
const steel = litByLamps(new THREE.MeshStandardMaterial({ color: 0xb9bdc1, roughness: 0.35, metalness: 0.7 }));
export const headlamp = new THREE.MeshStandardMaterial({ color: 0xf4f1e4, emissive: 0xfff0d2, emissiveIntensity: 0, roughness: 0.15, metalness: 0.3 });
export const tailLamp = new THREE.MeshStandardMaterial({ color: 0x8c0f10, emissive: 0xff1408, emissiveIntensity: 0, roughness: 0.2 });
const plate = litByLamps(new THREE.MeshStandardMaterial({ color: 0xe8e8e2, roughness: 0.6 }));

function add(geometry: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(x, y, z);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

/** Side view pushed across the car, with rounded edges. The top leans in above the belt line. */
function across(shape: THREE.Shape, halfWidth: number, bevel: number, lean = 0) {
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: 2 * (halfWidth - bevel), bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 3, curveSegments: 14,
  }).translate(0, 0, bevel - halfWidth);
  const position = geometry.getAttribute('position');
  for (let i = 0; i < position.count; i++) {
    const [z, y, x] = [position.getX(i), position.getY(i), position.getZ(i)];
    const taper = 1 - 0.05 * Math.max(0, Math.abs(z) - 1.3) - lean * Math.max(0, y - BELT);
    position.setXYZ(i, -x * taper, y, z); // a quarter turn, so faces keep pointing outwards
  }
  geometry.computeVertexNormals();
  return geometry;
}

/** Closed outline. A corner is rounded by the curve through its neighbours. */
function outline(points: Point[], round = 0.12) {
  const shape = new THREE.Shape();
  const at = (i: number) => new THREE.Vector2(...points[(i + points.length) % points.length]);
  points.forEach((_, i) => {
    const corner = at(i);
    const reach = (other: THREE.Vector2) => corner.clone().lerp(other, Math.min(0.45, round / corner.distanceTo(other)));
    const [from, to] = [reach(at(i - 1)), reach(at(i + 1))];
    if (i === 0) shape.moveTo(from.x, from.y);
    else shape.lineTo(from.x, from.y);
    shape.quadraticCurveTo(corner.x, corner.y, to.x, to.y);
  });
  return shape;
}

export function buildBodywork(wheelbase: number) {
  const [front, rear, sill, arch] = [-wheelbase / 2, wheelbase / 2, -0.2, 0.41];
  const lower = new THREE.Shape();
  lower.moveTo(-1.98, sill + 0.05);
  lower.lineTo(front - arch, sill);
  lower.absarc(front, -0.16, arch, Math.PI + 0.1, -0.1, true);
  lower.lineTo(rear - arch, sill);
  lower.absarc(rear, -0.16, arch, Math.PI + 0.1, -0.1, true);
  lower.lineTo(1.92, sill + 0.05);
  lower.quadraticCurveTo(2.02, 0.05, 1.96, 0.3);
  lower.quadraticCurveTo(1.93, 0.45, 1.8, BELT + 0.04);
  lower.lineTo(-0.72, BELT + 0.03);
  lower.quadraticCurveTo(-1.5, 0.37, -1.86, 0.24);
  lower.quadraticCurveTo(-2.06, 0.14, -1.98, sill + 0.05);

  const cabin: Point[] = [[-0.86, BELT - 0.05], [-0.16, ROOF], [1.32, ROOF - 0.02], [1.84, BELT - 0.05]];
  const frame = outline(cabin, 0.16);
  frame.holes.push(outline([[-0.52, BELT + 0.06], [-0.05, ROOF - 0.09], [0.52, ROOF - 0.08], [0.52, BELT + 0.06]], 0.05));
  frame.holes.push(outline([[0.62, BELT + 0.06], [0.62, ROOF - 0.08], [1.2, ROOF - 0.1], [1.5, BELT + 0.08]], 0.06));

  /** Windscreens lie on the slopes at both ends of the cabin. */
  const screen = (from: Point, to: Point, outward: number) => {
    const [a, b] = [0.12, 0.86].map((t) => [from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t]);
    const long = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const geometry = new THREE.PlaneGeometry(1.24, long, 6, 1);
    const position = geometry.getAttribute('position');
    for (let i = 0; i < position.count; i++) {
      const t = position.getY(i) / long + 0.5;
      const x = position.getX(i) * (1 - 0.14 * t);
      position.setXYZ(i, outward * x, a[1] + (b[1] - a[1]) * t + 0.012, a[0] + (b[0] - a[0]) * t + outward * 0.014);
    }
    geometry.computeVertexNormals();
    return add(geometry, glass);
  };

  const box = (material: THREE.Material, w: number, h: number, d: number, x: number, y: number, z: number) => add(new THREE.BoxGeometry(w, h, d), material, x, y, z);
  const parts = [
    add(across(lower, HALF_WIDTH + 0.06, 0.07), paint),
    add(across(frame, 0.74, 0.03, 0.3), paint),
    add(across(outline(cabin.map(([z, y]) => [z * 0.985 + 0.006, y - 0.02]), 0.16), 0.725, 0.02, 0.3), glass),
    screen(cabin[0], cabin[1], -1),
    screen(cabin[3], cabin[2], 1),
    box(dark, 1.5, 0.2, 3.6, 0, -0.12, 0), // floor, seen through the arches
    box(dark, 0.9, 0.12, 0.05, 0, 0.0, -1.985),
    box(plate, 0.5, 0.11, 0.03, 0, -0.1, -2.0),
    box(plate, 0.5, 0.11, 0.03, 0, 0.12, 1.985),
  ];
  for (const side of [-1, 1]) {
    parts.push(
      add(new THREE.SphereGeometry(1, 16, 10).scale(0.2, 0.075, 0.09), headlamp, side * 0.58, 0.14, -1.93),
      add(new THREE.SphereGeometry(1, 12, 8).scale(0.09, 0.14, 0.06), tailLamp, side * 0.68, 0.26, 1.93),
      add(new THREE.SphereGeometry(1, 10, 8).scale(0.09, 0.065, 0.05), paint, side * 0.92, BELT + 0.1, -0.52),
      box(dark, 0.015, 0.03, 0.14, side * 0.862, 0.3, 0.42), // door handle
    );
  }
  return parts;
}

export function buildWheel(radius: number, x: number, z: number) {
  const profile = [[0.6, -0.09], [0.93, -0.1], [1, -0.06], [1, 0.06], [0.93, 0.1], [0.6, 0.09]].map(([r, y]) => new THREE.Vector2(r * radius, y));
  const wheel = add(new THREE.LatheGeometry(profile, 28).rotateZ(Math.PI / 2), dark, x, 0, z);
  const side = Math.sign(x);
  wheel.add(add(new THREE.CylinderGeometry(radius * 0.63, radius * 0.63, 0.13, 24).rotateZ(Math.PI / 2), dark));
  for (let i = 0; i < 5; i++) {
    const spoke = add(new THREE.BoxGeometry(0.03, radius * 0.62, 0.075), steel);
    spoke.geometry.translate(side * 0.072, radius * 0.31, 0).rotateX((i * 2 * Math.PI) / 5);
    wheel.add(spoke);
  }
  wheel.add(add(new THREE.TorusGeometry(radius * 0.62, 0.018, 8, 28).rotateY(Math.PI / 2), steel, side * 0.075));
  return wheel;
}
