import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { ChaseCamera } from './chase-camera.ts';
import { Game, STEP } from './game.ts';
import { Input } from './input.ts';

await RAPIER.init();

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.prepend(renderer.domElement);

const testing = new URLSearchParams(location.search).has('test-ground');
const game = testing ? Game.onTestGround() : await Game.inCity(async (name) => {
  const response = await fetch(`${import.meta.env.BASE_URL}cities/nantes/${name}`);
  if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
  return response.arrayBuffer();
});
const input = new Input(renderer.domElement);
const chase = new ChaseCamera(game.walker.heading);
const { scene } = game;

const sky = new THREE.Color(0xb9c9d6);
scene.background = sky;
scene.fog = new THREE.Fog(sky, 250, 750);
scene.add(new THREE.HemisphereLight(0xdfeaf5, 0x8d877f, 2.2));
const sun = new THREE.DirectionalLight(0xfff1dc, 3);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.normalBias = 0.05;
Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 220 });
scene.add(sun, sun.target);

const element = (id: string) => document.getElementById(id)!;
const hud = { speed: element('speed'), controls: element('controls'), prompt: element('prompt'), fps: element('fps'), street: element('street') };
const WALK_HELP = 'WASD / ZQSD  move\nShift  sprint\nSpace  jump\nClick  look with the mouse';
const DRIVE_HELP = 'WASD / ZQSD  drive\nSpace  handbrake\nR  put the car upright\nClick  look with the mouse';

function updateHud() {
  hud.speed.textContent = game.driving ? `${Math.round(Math.abs(game.car.speed) * 3.6)} km/h` : '';
  hud.controls.textContent = game.driving ? DRIVE_HELP : WALK_HELP;
  hud.prompt.textContent = game.canEnter ? 'E  get in' : game.canExit ? 'E  get out' : '';
}

function resize() {
  renderer.setSize(innerWidth, innerHeight);
  chase.camera.aspect = innerWidth / innerHeight;
}
addEventListener('resize', resize);
resize();

let last = performance.now();
let pending = 0;
let frames = 0;
let fpsSince = last;

renderer.setAnimationLoop((now: number) => {
  const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
  last = now;
  for (pending += dt; pending >= STEP; pending -= STEP) game.step(input.read(), chase.yaw);
  game.render(pending / STEP);

  chase.update(dt, game, input.yawDelta, input.pitchDelta);
  input.yawDelta = input.pitchDelta = 0;

  // Move the shadow area in 10 m jumps: following smoothly would make shadow edges crawl.
  sun.target.position.copy(game.focus).divideScalar(10).round().multiplyScalar(10);
  sun.position.copy(sun.target.position).add({ x: 60, y: 95, z: 40 });

  updateHud();
  renderer.render(scene, chase.camera);

  frames++;
  if (now - fpsSince > 500) {
    hud.fps.textContent = `${Math.round((frames * 1000) / (now - fpsSince))} fps`;
    hud.street.textContent = game.city?.streetAt(game.focus) ?? '';
    frames = 0;
    fpsSince = now;
  }
});

if (import.meta.env.DEV) Object.assign(window, { game, chase, renderer });
