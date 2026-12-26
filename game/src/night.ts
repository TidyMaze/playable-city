import * as THREE from 'three';

const SIZE = 2048; // metres covered by the lamp map
const TEXELS = 1024;
const MOVED = 64; // metres before the map is drawn again around the player

/** What every shader knows about the night. */
export const night = {
  /** 0 in daylight, 1 when the street lamps are fully on. */
  dark: { value: 0 },
  /** Share of the homes, and of the shops, with their lights on. */
  homes: { value: 0 },
  shops: { value: 0 },
  lampMap: { value: null as THREE.Texture | null },
  lampCentre: { value: new THREE.Vector2(Infinity, Infinity) },
};

const LAMPS = /* glsl */ `
uniform float dark, homes, shops;
uniform sampler2D lampMap;
uniform vec2 lampCentre;
vec3 lampLight(vec3 place, vec3 facing) {
  vec2 spot = (place.xz - lampCentre) / ${SIZE}.0 + 0.5;
  vec4 lamp = texture2D(lampMap, spot);
  if (lamp.r < 0.002 || spot != clamp(spot, 0.0, 1.0)) return vec3(0);
  float top = lamp.a / lamp.r;
  float light = max(0.0, dot(facing, vec3(lamp.g, lamp.r * 0.6, lamp.b))) + 0.07 * lamp.r;
  return vec3(0.62, 0.43, 0.235) * light * (1.0 - smoothstep(top - 4.0, top + 2.0, place.y));
}
`;

/** Makes a standard material receive the light of the street lamps. Where its vertex colours have no opacity, it shines at night. */
export function litByLamps<T extends THREE.MeshStandardMaterial>(material: T): T {
  const before = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    before.call(material, shader, renderer);
    Object.assign(shader.uniforms, night);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${LAMPS}`)
      .replace('#include <emissivemap_fragment>', /* glsl */ `#include <emissivemap_fragment>
        if (dark > 0.0) {
          vec3 lampPlace = cameraPosition - (vec4(vViewPosition, 0.0) * viewMatrix).xyz;
          totalEmissiveRadiance += dark * diffuseColor.rgb * lampLight(lampPlace, inverseTransformDirection(normal, viewMatrix));
          #ifdef USE_COLOR_ALPHA
            if (vColor.a < 0.5) totalEmissiveRadiance += dark * 3.0 * vColor.rgb;
          #endif
        }`);
  };
  material.customProgramCacheKey = () => `lamps ${before}`; // three.js would only compare the function above, the same for all
  return material;
}

/**
 * Draws one lamp into the map: how much light, times where it comes from (x and z), times the altitude it reaches.
 * `lamp`: height lit, radius on the ground, strength, height of the lamp itself.
 */
export const poolMaterial = new THREE.ShaderMaterial({
  uniforms: { lampCentre: night.lampCentre },
  vertexShader: /* glsl */ `
    attribute vec4 lamp;
    uniform vec2 lampCentre;
    varying vec4 vLamp;
    varying float vTop;
    void main() {
      vec3 place = (modelMatrix * vec4(position, 1.0)).xyz;
      vLamp = lamp;
      vTop = place.y + lamp.x;
      gl_Position = vec4((place.xz - lampCentre) / ${SIZE / 2}.0, 0.0, 1.0);
      gl_PointSize = lamp.y * ${(2 * TEXELS) / SIZE}.0;
    }`,
  fragmentShader: /* glsl */ `
    varying vec4 vLamp;
    varying float vTop;
    void main() {
      vec2 away = vec2(gl_PointCoord.x - 0.5, 0.5 - gl_PointCoord.y) * 2.0;
      float fall = max(0.0, 1.0 - dot(away, away));
      float light = vLamp.z * fall * fall;
      vec2 from = -away * vLamp.y / length(vec3(away * vLamp.y, vLamp.w));
      gl_FragColor = light * vec4(1.0, from, vTop);
    }`,
  blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, depthTest: false, depthWrite: false, transparent: true,
});

/** The light of every lamp around the player in one image seen from above, so that a thousand lamps cost one texture read. */
export class LampMap {
  private readonly target = new THREE.WebGLRenderTarget(TEXELS, TEXELS, { type: THREE.HalfFloatType, depthBuffer: false });
  private readonly camera = new THREE.Camera();
  private drawn = -1;

  /** `version` changes whenever the lamps do. */
  update(renderer: THREE.WebGLRenderer, lamps: THREE.Scene, version: number, focus: THREE.Vector3) {
    const centre = night.lampCentre.value;
    if (night.dark.value === 0 || (version === this.drawn && Math.hypot(focus.x - centre.x, focus.z - centre.y) < MOVED)) return;
    this.drawn = version;
    centre.set(focus.x, focus.z).divideScalar(SIZE / TEXELS).round().multiplyScalar(SIZE / TEXELS);
    renderer.setRenderTarget(this.target);
    renderer.render(lamps, this.camera);
    renderer.setRenderTarget(null);
    night.lampMap.value = this.target.texture;
  }
}
