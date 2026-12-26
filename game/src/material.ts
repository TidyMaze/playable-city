import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { litByLamps } from './night.ts';

/** Everything the city is painted with. Plain materials are enough for tests, which have no images. */
export interface Look {
  city: THREE.Material;
  water: THREE.Material;
  leaves: THREE.Material;
  bark: THREE.Material;
}

export function plainLook(): Look {
  const plain = () => new THREE.MeshStandardMaterial({ vertexColors: true });
  return { city: plain(), water: plain(), leaves: plain(), bark: plain() };
}

/** Pixels of a tall image made of square layers. Halving the size keeps the layers apart. */
async function pixels(url: string, scale = 1) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  const bitmap = await createImageBitmap(await response.blob(), { colorSpaceConversion: 'none' });
  const [width, height] = [bitmap.width * scale, bitmap.height * scale];
  const context = new OffscreenCanvas(width, height).getContext('2d', { willReadFrequently: true })!;
  context.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();
  return context.getImageData(0, 0, width, height);
}

function layers(image: ImageData, colour: boolean) {
  const texture = new THREE.DataArrayTexture(new Uint8Array(image.data.buffer), image.width, image.width, image.height / image.width);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = 8;
  if (colour) texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

/** Load the sky and every texture. `scale`: 0.5 for ground, walls and roofs in a quarter of the memory. */
export async function loadLook(folder: string, renderer: THREE.WebGLRenderer, scale: 0.5 | 1) {
  const [surfaceColour, surfaceNormal, facadeColour, facadeNormal, facadeData, leaves, sky, light] = await Promise.all([
    pixels(`${folder}surface-colour.webp`, scale),
    pixels(`${folder}surface-normal.webp`, scale),
    pixels(`${folder}facade-colour.webp`),
    pixels(`${folder}facade-normal.webp`),
    pixels(`${folder}facade-data.webp`),
    new THREE.TextureLoader().loadAsync(`${folder}leaves.webp`),
    new THREE.TextureLoader().loadAsync(`${folder}sky.webp`),
    new HDRLoader().setDataType(THREE.FloatType).loadAsync(`${folder}sky.hdr`),
  ]);
  // Two spare channels of the facade images hold what the shader needs besides colour and normal.
  for (let i = 0; i < facadeColour.data.length; i += 4) {
    const [cover, occlusion, rough] = facadeData.data.subarray(i, i + 3);
    const accent = facadeNormal.data[i + 2];
    facadeColour.data[i + 3] = (cover + accent) / 2;
    facadeNormal.data[i + 2] = rough;
    facadeNormal.data[i + 3] = occlusion;
  }

  sky.colorSpace = THREE.SRGBColorSpace;
  sky.generateMipmaps = false; // would leave a seam where the picture closes
  sky.minFilter = THREE.LinearFilter;
  sky.wrapS = THREE.RepeatWrapping;
  light.mapping = THREE.EquirectangularReflectionMapping;
  // The sun is a separate light, placed where the picture shows it. The sky must not light the scene a second time.
  const values = light.image.data as Float32Array;
  const { width, height } = light.image as { width: number; height: number };
  let brightest = 0;
  for (let i = 0; i < values.length; i += 4) if (values[i] > values[brightest]) brightest = i;
  const turn = (((brightest / 4) % width) / width - 0.5) * 2 * Math.PI;
  const rise = (0.5 - Math.floor(brightest / 4 / width) / height) * Math.PI;
  const sun = new THREE.Vector3(Math.cos(rise) * Math.cos(turn), Math.sin(rise), Math.cos(rise) * Math.sin(turn));
  // Half floats: the graphics chips of most phones cannot smooth full ones, and would light nothing.
  Object.assign(light.image, { data: Uint16Array.from(values, (value) => THREE.DataUtils.toHalfFloat(Math.min(value, 6))) });
  light.type = THREE.HalfFloatType;
  const generator = new THREE.PMREMGenerator(renderer);
  const environment = generator.fromEquirectangular(light).texture;
  generator.dispose();
  light.dispose();

  leaves.colorSpace = THREE.SRGBColorSpace;
  leaves.anisotropy = 4;
  const time = { value: 0 };
  const look: Look = {
    city: litByLamps(cityMaterial({
      surfaceColour: { value: layers(surfaceColour, true) },
      surfaceNormal: { value: layers(surfaceNormal, false) },
      facadeColour: { value: layers(facadeColour, true) },
      facadeNormal: { value: layers(facadeNormal, false) },
    })),
    water: litByLamps(waterMaterial(time)),
    leaves: litByLamps(leafMaterial(leaves)),
    bark: litByLamps(new THREE.MeshStandardMaterial({ color: 0x5d5347, roughness: 0.95 })),
  };
  return { look, sky, environment, sun, time };
}

const NOISE = /* glsl */ `
float hash(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float noise(vec2 p) {
  vec2 cell = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(cell), hash(cell + vec2(1, 0)), f.x), mix(hash(cell + vec2(0, 1)), hash(cell + vec2(1, 1)), f.x), f.y);
}
`;

/** One material for the ground, walls and roofs. Tiles say which texture and facade style goes where. */
function cityMaterial(uniforms: Record<string, THREE.IUniform>) {
  const material = new THREE.MeshStandardMaterial({ vertexColors: true });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', /* glsl */ `#include <common>
        attribute vec4 _surface;
        attribute vec2 _bays;
        flat out vec4 vSurface;
        varying vec2 vBays;
        varying vec3 vPlace;
        varying vec3 vFace;`)
      .replace('#include <begin_vertex>', /* glsl */ `#include <begin_vertex>
        vSurface = _surface;
        vBays = _bays / 128.0;
        vPlace = (modelMatrix * vec4(position, 1.0)).xyz;
        vFace = normal;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <clipping_planes_pars_fragment>', `#include <clipping_planes_pars_fragment>\n${NOISE}${CITY}`)
      .replace('#include <map_fragment>', 'paint();\n diffuseColor.rgb = painted;')
      .replace('#include <color_fragment>', '')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = shine;')
      .replace('#include <normal_fragment_maps>', 'normal = normalize((viewMatrix * vec4(bent, 0.0)).xyz);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n totalEmissiveRadiance += inside;');
  };
  return material;
}

const CITY = /* glsl */ `
precision highp sampler2DArray;
uniform sampler2DArray surfaceColour, surfaceNormal, facadeColour, facadeNormal;
flat in vec4 vSurface;
varying vec2 vBays;
varying vec3 vPlace;
varying vec3 vFace;
vec3 painted, bent, inside;
float rough, shine;

const float AVERAGE = 0.4; // see models/pack.py
// Metres covered by one repeat. Layers: asphalt, slabs, setts, gravel, grass, ashlar, plaster, rubble, slate, tiles, concrete, roofing.
const float SIZES[12] = float[12](3.0, 3.0, 2.0, 2.5, 2.2, 2.2, 3.0, 2.4, 2.4, 2.4, 5.0, 3.0);
const float CONTRAST[12] = float[12](0.8, 0.8, 0.8, 0.9, 1.0, 0.45, 0.8, 0.9, 0.5, 1.0, 0.8, 0.9);
const float BUMPS[12] = float[12](0.6, 0.5, 0.9, 0.7, 0.8, 0.7, 0.5, 1.0, 0.6, 1.0, 0.4, 0.6);

float dice(float a, float b, float c) { return hash(vec2(a * 7.31 + c * 53.7 + 11.0, b * 13.17 + a * 0.71 + c * 3.1)); }

// Which facade module fills this bay of this floor. Module numbers: see MODULES in models/facades.py.
int module(int style, float bay, float level, float levels, float seed) {
  if (level < 0.0 || level >= levels) return -1;
  float building = dice(seed, 1.0, 0.0), other = dice(seed, 2.0, 0.0), here = dice(seed, bay, 3.0);
  bool ground = level < 0.5, last = level > levels - 1.5;
  float turn = mod(bay + seed, 5.0);
  switch (style) {
    case 1: // noble
      if (ground) return turn < 0.5 ? 6 : building < 0.55 ? 4 : 5;
      if (last && levels > 3.5) return 3;
      return level < 1.5 && other < 0.65 ? 0 : 1;
    case 2: // town
      if (ground) return turn < 0.5 ? 8 : building < 0.7 ? 5 : 7;
      if (last && levels > 2.5) return 3;
      return other < 0.4 ? 2 : 1;
    case 3: // house
      if (ground) return turn < 0.5 ? 8 : turn < 1.5 && levels < 2.5 ? 9 : 7;
      return 2;
    case 4: // modern housing
      if (ground) return building < 0.5 ? 13 : 5;
      return mod(bay + floor(seed / 3.0), 3.0) < 0.5 ? 10 : 11;
    case 5: return ground ? 13 : 12; // offices
    case 6: return 14; // church
    case 7: return ground && turn < 0.5 ? 9 : -1; // industrial
    case 8: // courtyard side
      if (ground) return turn < 0.5 ? 8 : 7;
      if (last) return 3;
      return here < 0.15 ? -1 : 11 - 9 * int(other < 0.8);
    case 9: return 15; // dormer
    case 10: return last ? 3 : 1; // palace: no shops
  }
  return -1;
}

vec3 accentOf(int which, float seed, float bay) {
  float pick = dice(seed, which == 5 ? floor(bay / 3.0) : 0.0, 5.0);
  if (which == 2) return pick < 0.35 ? vec3(0.62, 0.64, 0.62) : pick < 0.6 ? vec3(0.23, 0.31, 0.35) : pick < 0.8 ? vec3(0.25, 0.32, 0.24) : vec3(0.40, 0.18, 0.14);
  if (which == 9) return vec3(0.62);
  if (pick < 0.2) return vec3(0.03, 0.05, 0.08);
  if (pick < 0.36) return vec3(0.04, 0.10, 0.07);
  if (pick < 0.5) return vec3(0.18, 0.03, 0.03);
  if (pick < 0.64) return vec3(0.16, 0.09, 0.05);
  if (pick < 0.8) return vec3(0.05, 0.05, 0.05);
  return pick < 0.9 ? vec3(0.45, 0.43, 0.38) : vec3(0.06, 0.13, 0.20);
}

// Light behind the window of a room, at a spot of its bay counted from the top left. Two windows side by side share a room.
vec3 roomLight(int which, vec2 cell, vec2 spot, float seed) {
  if (which == 14) { // stained glass
    vec2 pane = floor(vec2(cell.x + spot.x, cell.y + spot.y) * vec2(26.0, 34.0));
    float hue = hash(pane + seed);
    vec3 tint = hue < 0.4 ? vec3(0.10, 0.16, 0.60) : hue < 0.65 ? vec3(0.62, 0.09, 0.05) : hue < 0.9 ? vec3(0.85, 0.50, 0.14) : vec3(0.12, 0.42, 0.16);
    return tint * dark * (0.35 + 0.65 * hash(pane + 9.0)) * 0.8;
  }
  float room = which == 5 ? floor(cell.x / 3.0) : floor(cell.x / 2.0);
  float share = which == 5 || which == 4 ? shops : which == 13 ? dark : which == 12 ? homes * 0.55 : homes;
  if (dice(room, cell.y + 17.0, seed + 5.0) >= share) return vec3(0);
  float pick = dice(room, cell.y + 31.0, seed + 9.0);
  vec3 tint = which == 5 || which == 12 || which == 13 ? mix(vec3(1.0, 0.74, 0.44), vec3(0.95, 0.95, 0.9), pick)
    : pick < 0.62 ? vec3(1.0, 0.56, 0.23) : pick < 0.93 ? vec3(1.0, 0.76, 0.46) : vec3(0.36, 0.5, 0.95);
  float curtains = 0.72 + 0.28 * noise(vec2((cell.x + spot.x) * 13.0, seed + cell.y * 5.0));
  if (which == 5) curtains = 0.75 * mix(1.0, 0.25 + 0.6 * noise(vec2((cell.x + spot.x) * 19.0, spot.y * 7.0 + seed)), smoothstep(0.45, 0.7, spot.y)); // things on display
  return tint * curtains * mix(1.15, 0.55, spot.y) * mix(0.35, 1.05, dice(room, cell.y + 43.0, seed));
}

void paint() {
  inside = vec3(0);
  int layer = int(vSurface.x + 0.5);
  vec3 face = normalize(vFace);
  bool flatland = layer <= 4 || abs(face.y) > 0.97;
  vec3 across = flatland ? vec3(1, 0, 0) : normalize(cross(vec3(0, 1, 0), face));
  vec3 upward = flatland ? vec3(0, 0, -1) : cross(face, across);
  vec2 place = vec2(dot(vPlace, across), -dot(vPlace, upward));
  if (vSurface.y < 0.5 && vSurface.w > 0.5) place = vec2(vBays.x, -vBays.y); // round: unrolled beforehand

  vec3 at = vec3(place / SIZES[layer], float(layer));
  vec3 colour = mix(vec3(1), texture(surfaceColour, at).rgb / AVERAGE, CONTRAST[layer]) * vColor.rgb;
  vec3 detail = texture(surfaceNormal, at).rgb;
  vec2 bump = (detail.xy * 2.0 - 1.0) * BUMPS[layer];
  rough = detail.z;
  shine = 0.0;
  // Large stains, so that repeats do not show from far away.
  float stain = noise(place * 0.11) * 0.6 + noise(place * 0.43 + 7.0) * 0.4;
  colour *= 0.84 + 0.32 * stain;

  int style = int(vSurface.y + 0.5);
  if (style > 0) {
    float levels = vSurface.z, seed = vSurface.w;
    vec2 cell = floor(vBays);
    int which = module(style, cell.x, cell.y, levels, seed);
    colour *= mix(0.78, 1.0, smoothstep(-0.05, 0.35, vBays.y));
    if (which >= 0) {
      vec2 dx = dFdx(vBays) * vec2(1, -1), dy = dFdy(vBays) * vec2(1, -1);
      vec3 spot = vec3(vBays.x - cell.x, 1.0 - (vBays.y - cell.y), float(which));
      vec4 picture = textureGrad(facadeColour, spot, dx, dy);
      vec4 relief = textureGrad(facadeNormal, spot, dx, dy);
      float cover = min(1.0, picture.a * 2.0), accent = clamp(picture.a * 2.0 - 1.0, 0.0, 1.0);
      vec3 front = picture.rgb * mix(vec3(1), accentOf(which, seed, cell.x) * 1.6, accent);
      float glass = cover * (1.0 - smoothstep(0.08, 0.3, relief.b));
      front *= mix(1.0, 0.5 + 1.5 * dice(cell.x, cell.y, seed), glass); // rooms differ
      colour = mix(colour, front, cover) * mix(1.0, relief.a, 0.85);
      rough = mix(rough, relief.b, cover);
      shine = glass * 0.7; // panes mirror part of the sky
      inside = glass * roomLight(which, cell, spot.xy, seed);
      colour = mix(colour, colour * 0.6 + (style == 5 ? vec3(0.27, 0.31, 0.34) : vec3(0.13, 0.145, 0.16)), glass);
      bump = mix(bump, (relief.xy * 2.0 - 1.0) * 1.0, cover);
    }
    if (style <= 2 || style == 8 || style == 10) { // cornice
      float under = levels - vBays.y;
      float band = 1.0 - smoothstep(0.10, 0.11, under);
      colour = mix(colour * (1.0 - 0.35 * (1.0 - smoothstep(0.11, 0.2, under))), vec3(0.62, 0.57, 0.47) * (0.75 + 0.5 * smoothstep(0.12, 0.0, under)), band);
    }
  }
  float size = length(bump);
  vec3 tangent = vec3(bump, sqrt(max(0.05, 1.0 - size * size)));
  bent = normalize(across * tangent.x + upward * tangent.y + face * tangent.z);
  painted = colour;
}
`;

function waterMaterial(time: THREE.IUniform<number>) {
  const material = new THREE.MeshStandardMaterial({ color: 0x4a5240, roughness: 0.12, metalness: 0.1 });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.time = time;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vPlace;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvPlace = (modelMatrix * vec4(position, 1.0)).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', /* glsl */ `#include <common>
        ${NOISE}
        varying vec3 vPlace;
        uniform float time;
        float waves(vec2 p) {
          return noise(p * 0.35 + time * vec2(0.25, 0.1)) * 1.6 + noise(p * 1.1 - time * vec2(0.3, 0.45)) * 0.55 + noise(p * 3.1 + time * vec2(0.9, -0.6)) * 0.16;
        }`)
      .replace('#include <normal_fragment_maps>', /* glsl */ `
        float far = clamp(length(vViewPosition) / 400.0, 0.0, 1.0);
        vec2 p = vPlace.xz;
        float middle = waves(p);
        vec2 slope = vec2(waves(p + vec2(0.12, 0)) - middle, waves(p + vec2(0, 0.12)) - middle) / 0.12 * mix(0.13, 0.03, far);
        normal = normalize((viewMatrix * vec4(-slope.x, 1.0, -slope.y, 0.0)).xyz);`);
  };
  return material;
}

/** Leaf cards are lit as if they were one round crown, from both sides. */
function leafMaterial(map: THREE.Texture) {
  const material = new THREE.MeshStandardMaterial({ map, alphaTest: 0.45, side: THREE.DoubleSide, roughness: 0.85 });
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal);\nvec3 nonPerturbedNormal = normal;');
  };
  return material;
}
