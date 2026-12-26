import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Beacon } from './beacon.ts';
import { ChaseCamera } from './chase-camera.ts';
import type { Spawn } from './city.ts';
import { Game, IDLE, STEP } from './game.ts';
import { Input } from './input.ts';
import { Marker } from './marker.ts';
import { loadLook } from './material.ts';
import { Sound } from './sound.ts';
import { Tour, type Arrival, type Progress } from './tour.ts';

const element = (id: string) => document.getElementById(id)!;

await RAPIER.init();

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.prepend(renderer.domElement);

const { look, sky, environment, sun: sunward, time } = await loadLook(`${import.meta.env.BASE_URL}textures/`, renderer);
const testing = new URLSearchParams(location.search).has('test-ground');
const read = async (name: string) => {
  const response = await fetch(`${import.meta.env.BASE_URL}cities/nantes/${name}`);
  if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
  const data = await response.arrayBuffer();
  const [first, second] = new Uint8Array(data, 0, 2);
  if (first !== 0x1f || second !== 0x8b) return data; // some servers let the browser unpack, others do not
  return new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
};
const saved = load();
const game = testing ? Game.onTestGround()
  // The saved parking space may have become too narrow to get out of the car: then begin at the usual start.
  : await Game.inCity(read, look, saved?.car).catch(() => Game.inCity(read, look)).catch((error) => {
    element('play').textContent = 'The city could not be loaded. Reload the page to try again.';
    throw error;
  });
const tour = game.city && new Tour(game.city.index.places, saved?.progress);
const input = new Input(renderer.domElement);
const chase = new ChaseCamera(game.walker.heading);
const { scene } = game;

scene.background = sky;
scene.environment = environment;
scene.environmentIntensity = 0.7;
scene.fog = new THREE.Fog(0xb6bdcd, 200, 980);
const SHADOWS = 170; // metres around the player
const sun = new THREE.DirectionalLight(0xffedd2, 2.9);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.normalBias = 0.08;
Object.assign(sun.shadow.camera, { left: -SHADOWS, right: SHADOWS, top: SHADOWS, bottom: -SHADOWS, near: 1, far: 700 });
scene.add(sun, sun.target);

const beacon = tour && new Beacon(scene);
const markers = { goal: new Marker(element('goal-marker')), car: new Marker(element('car-marker')) };
const WALK_HELP = 'WASD / ZQSD  move\nShift  sprint\nSpace  jump\nClick  look with the mouse';
const DRIVE_HELP = 'WASD / ZQSD  drive\nSpace  handbrake\nR  put the car upright\nClick  look with the mouse';
const HELP_TIME = 15; // seconds on foot, then again in the car
const CARD_TIME = 6;
const helped = { walking: 0, driving: 0 };
let playing = false;
let cardLeft = 0;
let sound: Sound | undefined;
let muted = localStorage.getItem('muted') === 'yes';

/** What the browser kept from last time, if it is still readable. */
function load(): { progress: Progress; car?: Spawn } | undefined {
  try {
    return JSON.parse(localStorage.getItem('nantes') ?? 'null') ?? undefined;
  } catch {
    return undefined;
  }
}

function save(progress: Progress, car?: Spawn) {
  localStorage.setItem('nantes', JSON.stringify({ progress, car }));
}

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const metres = (distance: number) => (distance < 1000 ? `${Math.round(distance)} m` : `${(distance / 1000).toFixed(1)} km`);

function arrived({ place, seconds, best, round }: Arrival) {
  const record = best !== undefined && seconds < best;
  const time = record ? `${clock(seconds)}, your best` : best ? `${clock(seconds)}, best ${clock(best)}` : clock(seconds);
  const total = round && `All ${game.city!.index.places.length} places in ${clock(round)}`;
  const lines: [string, string][] = [['h2', place.name], ['strong', time], ['p', place.about]];
  if (total) lines.push(['strong', total]);
  element('card').replaceChildren(...lines.map(([tag, text]) => Object.assign(document.createElement(tag), { textContent: text })));
  cardLeft = CARD_TIME * (total ? 2 : 1);
  sound?.arrive(total ? 6 : record ? 5 : 3);
  save(tour!.progress, game.parking);
}

function updateHud(dt: number) {
  const { driving, walker, car } = game;
  const mode = driving ? 'driving' : 'walking';
  helped[mode] += dt;
  cardLeft -= dt;
  element('speed').textContent = driving ? `${Math.round(Math.abs(car.speed) * 3.6)} km/h` : '';
  element('controls').textContent = driving ? DRIVE_HELP : WALK_HELP;
  element('controls').style.opacity = helped[mode] < HELP_TIME ? '1' : '0';
  element('card').classList.toggle('away', cardLeft <= 0);

  const onFoot = driving && tour?.place.foot && tour.distance(game.focus) < 60;
  element('prompt').textContent = game.overturned ? 'R  put the car upright'
    : game.canEnter ? 'E  get in'
    : onFoot ? 'This place is reached on foot:  E  get out'
    : game.canExit ? 'E  get out' : '';

  const away = car.pose.position.distanceTo(walker.pose.position);
  if (!driving && away > 15) markers.car.update(chase.camera, car.mesh.position.clone().setY(car.mesh.position.y + 2.2), `Car  ${metres(away)}`);
  else markers.car.hide();

  if (!tour) return;
  const { place, seconds, count } = tour;
  const name = document.createElement('b');
  name.textContent = place.name;
  element('goal').replaceChildren(name, `${count}  ·  ${clock(seconds)}`);
  markers.goal.update(chase.camera, new THREE.Vector3(place.x, place.y + 7, place.z), metres(tour.distance(game.focus)) + (place.foot ? ', on foot' : ''));
}

function start() {
  playing = true;
  element('menu').hidden = true;
  element('playing').hidden = false;
  input.read(); // forget what was pressed in the menu
  input.look();
  const { x, z } = game.focus;
  if (tour) chase.yaw = Math.atan2(x - tour.place.x, z - tour.place.z); // facing the light
  sound = new Sound();
  sound.muted = muted;
}

/** The menu floats over the city, turning slowly. */
function flyOver(seconds: number) {
  const turn = 2.2 + seconds * 0.03;
  const { x, y, z } = game.focus;
  chase.camera.position.set(x + Math.sin(turn) * 120, y + 78, z + Math.cos(turn) * 120);
  chase.camera.lookAt(x, y + 8, z);
  chase.camera.updateProjectionMatrix();
}

const button = element('play') as HTMLButtonElement;
button.textContent = tour?.progress.from ? `Continue, ${tour.count}` : 'Play';
button.disabled = false;
button.focus();
button.addEventListener('click', start);
element('restart').hidden = !tour?.progress.from;
element('restart').addEventListener('click', () => {
  save({ next: 0, round: 0, best: tour!.progress.best });
  location.reload();
});
addEventListener('keydown', ({ code, repeat }) => {
  if (code !== 'KeyM' || repeat) return;
  muted = !muted;
  localStorage.setItem('muted', muted ? 'yes' : 'no');
  if (sound) sound.muted = muted;
});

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
  for (pending += dt; pending >= STEP; pending -= STEP) {
    game.step(playing ? input.read() : IDLE, chase.yaw);
    const arrival = playing && tour?.step(STEP, game.focus, game.driving);
    if (arrival) arrived(arrival);
  }
  game.render(pending / STEP);
  if (tour) beacon!.update(tour.place, now / 1000);

  if (playing) chase.update(dt, game, input.yawDelta, input.pitchDelta);
  else flyOver(now / 1000);
  input.yawDelta = input.pitchDelta = 0;
  sound?.update(game);

  // Move the shadow area in 10 m jumps: following smoothly would make shadow edges crawl.
  sun.target.position.copy(game.focus).divideScalar(10).round().multiplyScalar(10);
  sun.position.copy(sun.target.position).addScaledVector(sunward, 350);
  time.value = now / 1000;

  renderer.render(scene, chase.camera);
  if (playing) updateHud(dt);

  frames++;
  if (now - fpsSince > 500) {
    if (import.meta.env.DEV) element('fps').textContent = `${Math.round((frames * 1000) / (now - fpsSince))} fps`;
    element('street').textContent = game.city?.streetAt(game.focus) ?? '';
    frames = 0;
    fpsSince = now;
  }
});

if (import.meta.env.DEV) Object.assign(window, { game, chase, renderer, tour, listen: () => sound });
