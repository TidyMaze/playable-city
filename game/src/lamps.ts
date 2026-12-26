import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { litByLamps, night, poolMaterial } from './night.ts';

/** Numbers per lamp in a tile: east, north, altitude and height lit in decimetres, bearing of the arm, then the kind. */
const COLUMNS = 6;
const TALL = 8; // metres: masts along wide roads. The others are lanterns.
const ARM = 1.3;

export interface Lamp {
  x: number; // from the tile's south-west corner
  z: number;
  y: number;
  height: number;
  heading: number;
  /** False for light without a visible source, such as floodlights. */
  post: boolean;
}

export function readLamps(numbers: number[]): Lamp[] {
  const lamps: Lamp[] = [];
  for (let i = 0; i < numbers.length; i += COLUMNS) {
    const [east, north, y, height] = numbers.slice(i, i + 4).map((value) => value / 10);
    lamps.push({ x: east, z: -north, y, height, heading: -THREE.MathUtils.degToRad(numbers[i + 4]), post: numbers[i + 5] === 0 });
  }
  return lamps;
}

function part(shape: THREE.BufferGeometry, hex: number, shines = false) {
  const { r, g, b } = new THREE.Color(hex);
  const colours = Array.from({ length: shape.attributes.position.count }, () => [r, g, b, shines ? 0 : 1]).flat();
  return shape.setAttribute('color', new THREE.Float32BufferAttribute(colours, 4));
}

const GREY = 0x3f4649;
const GREEN = 0x1f2b27;
const BULB = 0xffd9a0;
const MAST = mergeGeometries([
  part(new THREE.CylinderGeometry(0.05, 0.1, TALL, 7, 1, true).translate(0, TALL / 2, 0), GREY),
  part(new THREE.CylinderGeometry(0.04, 0.04, ARM, 5, 1, true).rotateX(Math.PI / 2).translate(0, TALL - 0.04, -ARM / 2), GREY),
  part(new THREE.BoxGeometry(0.26, 0.09, 0.62).translate(0, TALL, -ARM), GREY),
  part(new THREE.BoxGeometry(0.2, 0.03, 0.5).translate(0, TALL - 0.06, -ARM), BULB, true),
]);
const LANTERN = mergeGeometries([
  part(new THREE.CylinderGeometry(0.045, 0.075, 4.4, 7, 1, true).translate(0, 2.2, 0), GREEN),
  part(new THREE.CylinderGeometry(0.13, 0.17, 0.5, 8, 1, true).translate(0, 0.25, 0), GREEN),
  part(new THREE.CylinderGeometry(0.2, 0.11, 0.42, 6).translate(0, 4.63, 0), BULB, true),
  part(new THREE.CylinderGeometry(0.03, 0.27, 0.22, 6).translate(0, 4.95, 0), GREEN),
]);
const metal = litByLamps(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.3 }));

/** Height of the drawing in pixels: glows are sized in metres. */
export const pixels = { value: 1080 };
/** Metres at which the glows have faded away. */
export const reach = { value: 980 };

const glow = new THREE.ShaderMaterial({
  uniforms: { dark: night.dark, pixels, reach },
  vertexShader: /* glsl */ `
    uniform float dark, pixels, reach;
    varying float strength;
    void main() {
      vec4 seen = modelViewMatrix * vec4(position, 1.0);
      float away = length(seen.xyz);
      gl_Position = projectionMatrix * vec4(seen.xyz * (1.0 - min(0.6, away * 0.5) / away), 1.0); // in front of its own bulb
      gl_PointSize = max(2.5, 2.6 * pixels * projectionMatrix[1][1] * 0.5 / away);
      strength = dark * (1.0 - smoothstep(reach * 0.25, reach, away));
    }`,
  fragmentShader: /* glsl */ `
    varying float strength;
    void main() {
      float edge = max(0.0, 1.0 - 2.0 * length(gl_PointCoord - 0.5));
      gl_FragColor = vec4(vec3(1.0, 0.68, 0.34) * strength * (0.35 * edge * edge + 0.9 * pow(edge, 8.0)), 1.0);
      #include <colorspace_fragment>
    }`,
  blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, toneMapped: false,
});

/** Street lamps and floodlights of one tile. */
export class Lamps {
  readonly group = new THREE.Group();
  /** What to draw into the lamp map. */
  readonly pools: THREE.Points;
  private readonly posts: THREE.InstancedMesh[] = [];

  constructor(lamps: Lamp[]) {
    const standing = lamps.filter(({ post }) => post);
    const up = new THREE.Vector3(0, 1, 0);
    for (const [shape, chosen] of [[MAST, standing.filter(({ height }) => height >= TALL)], [LANTERN, standing.filter(({ height }) => height < TALL)]] as const) {
      if (!chosen.length) continue;
      const mesh = new THREE.InstancedMesh(shape, metal, chosen.length);
      chosen.forEach(({ x, y, z, heading }, i) => mesh.setMatrixAt(i, new THREE.Matrix4().makeRotationAxis(up, heading).setPosition(x, y - 0.05, z)));
      mesh.castShadow = mesh.receiveShadow = true;
      this.posts.push(mesh);
    }
    const heads = standing.flatMap(({ x, y, z, height, heading }) =>
      height >= TALL ? [x - Math.sin(heading) * ARM, y + TALL - 0.1, z - Math.cos(heading) * ARM] : [x, y + 4.65, z]);
    this.group.add(...this.posts, points(heads, glow));

    this.pools = points(lamps.flatMap(({ x, y, z }) => [x, y, z]), poolMaterial);
    this.pools.geometry.setAttribute('lamp', new THREE.Float32BufferAttribute(lamps.flatMap(({ height, post }) =>
      (post || height < TALL ? [height + 1, height * 2.7, 0.9, 4] : [height, Math.min(30, 11 + height * 0.2), 0.8, 1])), 4));
    this.pools.frustumCulled = false;
  }

  detail(near: boolean) {
    for (const mesh of this.posts) mesh.visible = near;
  }

  dispose() {
    for (const mesh of this.posts) mesh.dispose();
    for (const { geometry } of [this.pools, this.group.children.at(-1) as THREE.Points]) geometry.dispose();
  }
}

function points(numbers: number[], material: THREE.Material) {
  return new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(numbers, 3)), material);
}
