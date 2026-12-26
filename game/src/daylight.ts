import * as THREE from 'three';
import { night } from './night.ts';

const NOON = 13; // hours: the sun is highest, due south
const LATITUDE = THREE.MathUtils.degToRad(47.2);
const HOUR = 60; // seconds of play for one hour
const HURRY = 1.2; // seconds for one hour when skipping ahead
const DISTANCE = 350; // metres from the player to the light that casts shadows

/** The look of the sky for a height of the sun in degrees. Colours are sRGB, `tint` multiplies the picture of the sky. */
const MOODS = [
  { at: -14, sun: 0xff7a3c, sunlight: 0, reflected: 0.02, ambient: 0.62, fog: 0x1b1b25, tint: 0x20242f, glow: 0, dark: 1, stars: 1 },
  { at: -6, sun: 0xff7a3c, sunlight: 0, reflected: 0.06, ambient: 0.55, fog: 0x2a2d42, tint: 0x464a62, glow: 0.35, dark: 1, stars: 0.35 },
  { at: -1, sun: 0xff7a3c, sunlight: 0, reflected: 0.2, ambient: 0.4, fog: 0x7d6a78, tint: 0x9a8596, glow: 0.9, dark: 0.55, stars: 0 },
  { at: 4, sun: 0xff9d55, sunlight: 1.5, reflected: 0.38, ambient: 0.1, fog: 0xb89a90, tint: 0xddbfb4, glow: 0.7, dark: 0, stars: 0 },
  { at: 13, sun: 0xffcf9a, sunlight: 2.5, reflected: 0.58, ambient: 0, fog: 0xbdb8bd, tint: 0xf8ede6, glow: 0.15, dark: 0, stars: 0 },
  { at: 30, sun: 0xffedd2, sunlight: 2.9, reflected: 0.7, ambient: 0, fog: 0xb6bdcd, tint: 0xffffff, glow: 0, dark: 0, stars: 0 },
];
type Mood = (typeof MOODS)[number];

/** Share of the lights that are on, by hour. */
const HOMES = [[0, 0.24], [1, 0.1], [3, 0.05], [5.5, 0.07], [7, 0.34], [8.5, 0.12], [9.5, 0], [17, 0], [18.5, 0.35], [20, 0.56], [22, 0.5], [24, 0.24]];
const SHOPS = [[0, 0.22], [6, 0.22], [8, 0.9], [9.5, 0], [17, 0], [18, 0.95], [20, 0.9], [22, 0.45], [24, 0.22]];

/** Where a value lies in a sorted list: the index before it and how far it is to the next. */
function locate(steps: number[], value: number): [number, number] {
  const next = THREE.MathUtils.clamp(steps.findIndex((step) => step > value), 1, steps.length - 1);
  const before = steps.at(-1)! <= value ? steps.length - 2 : next - 1;
  return [before, THREE.MathUtils.clamp((value - steps[before]) / (steps[before + 1] - steps[before]), 0, 1)];
}

function share(table: number[][], hour: number) {
  const [i, t] = locate(table.map(([at]) => at), hour);
  return THREE.MathUtils.lerp(table[i][1], table[i + 1][1], t);
}

/** Direction to the sun at the equinox: x is east, z is south. */
export function sunAt(hour: number) {
  const angle = ((hour - NOON) / 12) * Math.PI;
  return new THREE.Vector3(-Math.sin(angle), Math.cos(LATITUDE) * Math.cos(angle), Math.sin(LATITUDE) * Math.cos(angle));
}

/** The time of day, and everything it lights. */
export class Daylight {
  hour: number;
  /** The clock stands still, but can be moved. */
  paused = false;
  private ahead = 0; // hours left to skip
  private readonly light = new THREE.DirectionalLight();
  private readonly ambient = new THREE.HemisphereLight(0x6f86c8, 0x4a3a2c);
  private readonly fog: THREE.Fog;
  private readonly scene: THREE.Scene;
  private readonly sky: THREE.ShaderMaterial;
  private readonly pictured: THREE.Vector3;

  /** `pictured`: direction to the sun in the picture of the sky. `shadows`: metres around the player, and texels across. */
  constructor(scene: THREE.Scene, picture: THREE.Texture, environment: THREE.Texture, pictured: THREE.Vector3, hour: number, shadows: { reach: number; texels: number }) {
    this.scene = scene;
    this.hour = hour;
    this.pictured = pictured;
    this.fog = scene.fog = new THREE.Fog(0);
    scene.environment = environment;

    const { light } = this;
    light.castShadow = true;
    light.shadow.mapSize.setScalar(shadows.texels);
    light.shadow.normalBias = 0.08;
    const { reach } = shadows;
    Object.assign(light.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 1, far: 2 * DISTANCE });

    this.sky = skyMaterial(picture, Math.asin(pictured.y));
    const dome = new THREE.Mesh(new THREE.BoxGeometry(), this.sky);
    dome.frustumCulled = false;
    dome.renderOrder = 1; // behind everything already drawn
    scene.add(light, light.target, this.ambient, dome);
  }

  /** "18:05" */
  get clock() {
    const minutes = Math.floor(this.hour * 60);
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
  }

  /** Metres at which the fog begins, and at which it hides everything. */
  setFog(near: number, far: number) {
    Object.assign(this.fog, { near, far });
  }

  skip(hours: number) {
    this.ahead += hours;
  }

  get skipping() {
    return this.ahead > 0;
  }

  /** Go straight to an hour of the day. */
  set(hour: number) {
    this.hour = hour;
    this.ahead = 0;
  }

  update(dt: number, focus: THREE.Vector3) {
    const hurried = Math.min(this.ahead, dt / HURRY);
    this.ahead -= hurried;
    this.hour = (this.hour + (this.paused ? 0 : dt / HOUR) + hurried) % 24;

    const sun = sunAt(this.hour);
    const height = THREE.MathUtils.radToDeg(Math.asin(sun.y));
    const [i, t] = locate(MOODS.map(({ at }) => at), height);
    const mix = (key: keyof Mood) => THREE.MathUtils.lerp(MOODS[i][key], MOODS[i + 1][key], t);
    const blend = (target: THREE.Color, key: keyof Mood) => target.set(MOODS[i][key]).lerp(new THREE.Color(MOODS[i + 1][key]), t);

    night.dark.value = mix('dark');
    night.homes.value = share(HOMES, this.hour);
    night.shops.value = share(SHOPS, this.hour);
    blend(this.fog.color, 'fog');
    this.ambient.intensity = mix('ambient');
    this.scene.environmentIntensity = mix('reflected');
    const turn = Math.atan2(this.pictured.z, this.pictured.x) - Math.atan2(sun.z, sun.x);
    this.scene.environmentRotation.y = turn;

    // The full moon stands opposite to the sun and takes over its shadows.
    const { light } = this;
    const moon = height < -1;
    if (moon) light.color.set(0xa9bdf0);
    else blend(light.color, 'sun');
    light.intensity = moon ? 0.4 * THREE.MathUtils.smoothstep(-height, 3, 16) : mix('sunlight');
    // Move the shadow area in 10 m jumps: following smoothly would make shadow edges crawl.
    light.target.position.copy(focus).divideScalar(10).round().multiplyScalar(10);
    light.position.copy(light.target.position).addScaledVector(sun, moon ? -DISTANCE : DISTANCE);

    const { uniforms } = this.sky;
    uniforms.sun.value.copy(sun);
    uniforms.turn.value = turn;
    uniforms.fog.value.copy(this.fog.color);
    blend(uniforms.tint.value, 'tint');
    uniforms.glow.value = mix('glow');
    uniforms.stars.value = mix('stars');
  }
}

/** The picture of a day sky, turned and stretched so that its sun is where it should be, then darkened. Stars and a moon behind its clouds. */
function skyMaterial(picture: THREE.Texture, pictured: number) {
  return new THREE.ShaderMaterial({
    uniforms: {
      picture: { value: picture }, pictured: { value: pictured }, sun: { value: new THREE.Vector3() }, turn: { value: 0 },
      fog: { value: new THREE.Color() }, tint: { value: new THREE.Color() }, glow: { value: 0 }, stars: { value: 0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 ray;
      void main() {
        ray = position;
        gl_Position = (projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0)).xyww;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D picture;
      uniform float pictured, turn, glow, stars;
      uniform vec3 sun, fog, tint;
      varying vec3 ray;
      float dice(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
      void main() {
        vec3 to = normalize(ray);
        float up = asin(to.y);
        float high = max(asin(sun.y), 0.24);
        float shown = up < 0.0 ? up : up < high ? up / high * pictured : pictured + (up - high) / (PI_HALF - high) * (PI_HALF - pictured);
        vec3 day = texture2D(picture, vec2((atan(to.z, to.x) + turn) * RECIPROCAL_PI * 0.5 + 0.5, shown * RECIPROCAL_PI + 0.5)).rgb;
        float cloud = smoothstep(0.25, 0.7, day.r);
        vec3 colour = day * tint;

        float toSun = dot(to, sun);
        float beside = max(0.0, dot(normalize(to.xz + 1e-5), normalize(sun.xz)));
        float low = max(0.0, to.y);
        colour += glow * (vec3(1.0, 0.36, 0.10) * (0.12 + 0.75 * pow(beside, 4.0)) * exp(-low * 7.0) + vec3(0.30, 0.09, 0.12) * exp(-low * 3.0) * (0.3 + 0.7 * beside)) * (0.5 + 0.5 * cloud);
        colour += glow * vec3(1.0, 0.62, 0.3) * 2.0 * smoothstep(0.99986, 0.99993, toSun);

        vec3 grid = to * 170.0;
        float star = dice(floor(grid));
        colour += stars * (1.0 - cloud) * smoothstep(0.03, 0.3, to.y) * step(0.9965, star) * (star - 0.9965) * 280.0 * smoothstep(0.45, 0.05, length(fract(grid) - 0.5));
        float moon = smoothstep(0.99979, 0.99984, -toSun);
        float marks = 0.82 + 0.18 * sin(to.x * 420.0) * sin(to.y * 510.0 + to.z * 300.0);
        colour += max(stars, 0.3 * step(sun.y, -0.03)) * (1.0 - 0.6 * cloud) * vec3(0.9, 0.92, 0.86) * (moon * marks + 0.12 * pow(max(0.0, -toSun), 900.0));

        gl_FragColor = vec4(mix(fog, colour, smoothstep(-0.005, 0.09, to.y)), 1.0);
        #include <colorspace_fragment>
        gl_FragColor.rgb += (dice(vec3(gl_FragCoord.xy, 7.0)) - 0.5) / 255.0; // hides the steps of dark gradients
      }`,
    side: THREE.BackSide, depthWrite: false, toneMapped: false, fog: false,
    defines: { PI_HALF: '1.5707963', RECIPROCAL_PI: '0.31830988' },
  });
}
