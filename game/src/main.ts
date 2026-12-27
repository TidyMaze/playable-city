import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Beacon } from './beacon.ts';
import { ChaseCamera } from './chase-camera.ts';
import type { City, Sight, Spawn } from './city.ts';
import { Daylight } from './daylight.ts';
import { Game, IDLE, STEP } from './game.ts';
import { Input } from './input.ts';
import { pixels, reach } from './lamps.ts';
import { Marker } from './marker.ts';
import { loadLook } from './material.ts';
import { LampMap, night } from './night.ts';
import { Sound } from './sound.ts';
import { touchScreen } from './touch.ts';
import { Tour, type Arrival, type Progress } from './tour.ts';

const element = (id: string) => document.getElementById(id)!;

/** A phone shows less of the city, with fewer pixels, smaller shadows and textures. Distances in metres, `farView` from the lookout. */
const quality = touchScreen
  ? { pixelRatio: 1.5, view: 600, farView: 1000, shadows: { reach: 90, texels: 2048 }, textures: 0.5 as const }
  : { pixelRatio: 2, view: 1000, farView: 2000, shadows: { reach: 170, texels: 4096 }, textures: 1 as const };
const HAZE = 0.98; // share of the view where the fog has hidden everything
const MIST = 250; // metres: the fog never comes closer

await RAPIER.init();

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, quality.pixelRatio));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.setClearColor(0, 0); // the lamp map starts from nothing
document.body.prepend(renderer.domElement);

const { look, sky, environment, sun, time } = await loadLook(`${import.meta.env.BASE_URL}textures/`, renderer, quality.textures);
const testing = new URLSearchParams(location.search).has('test-ground');
const read = async (name: string) => {
  const response = await fetch(`${import.meta.env.BASE_URL}cities/nantes/${name}`);
  if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
  const data = await response.arrayBuffer();
  const [first, second] = new Uint8Array(data, 0, 2);
  if (first !== 0x1f || second !== 0x8b) return data; // some servers let the browser unpack, others do not
  return new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
};
const saved = load<{ progress: Progress; car?: Spawn }>('nantes');
const game = testing ? Game.onTestGround()
  // The saved parking space may have become too narrow to get out of the car: then begin at the usual start.
  : await Game.inCity(read, look, saved?.car).catch(() => Game.inCity(read, look)).catch((error) => {
    element('play').textContent = 'The city could not be loaded. Reload the page to try again.';
    throw error;
  });
if (game.city) game.city.view = quality.view;
const tour = game.city && new Tour(game.city.index.places, saved?.progress);
const input = new Input(renderer.domElement, element('touch'));
const chase = new ChaseCamera(game.walker.heading);
const { scene } = game;

const START = 16; // o'clock, the first time
const daylight = new Daylight(scene, sky, environment, sun, START, quality.shadows);
Object.assign(daylight, load('time'));
const lampMap = new LampMap();

const beacon = tour && new Beacon(scene);
const markers = { goal: new Marker(element('goal-marker')), car: new Marker(element('car-marker')) };
const WALK_HELP = touchScreen ? 'Left thumb: move, push further to run\nRight thumb: look around'
  : 'WASD / ZQSD  move\nShift  sprint\nSpace  jump\nR  call the car\nG  go to a place\nV  the view from above\nH  the time of day\nClick  look with the mouse';
const DRIVE_HELP = touchScreen ? 'Left thumb: drive and steer, pull back to brake\nRight thumb: look around'
  : 'WASD / ZQSD  drive\nSpace  handbrake\nR  put the car upright\nG  go to a place\nV  the view from above\nH  the time of day\nClick  look with the mouse';
const HELP_TIME = 15; // seconds on foot, then again in the car
const CARD_TIME = 6;
const helped = { walking: 0, driving: 0 };
let playing = false;
let cardLeft = 0;
let sound: Sound | undefined;
let muted = localStorage.getItem('muted') === 'yes';

/** What the browser kept from last time, if it is still readable. */
function load<Kept>(name: string): Kept | undefined {
  try {
    return JSON.parse(localStorage.getItem(name) ?? 'null') ?? undefined;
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
  element('controls').hidden = !element('time').hidden; // same place on a phone
  element('card').classList.toggle('away', cardLeft <= 0);

  const action = game.high ? ['V', 'back down'] : game.overturned ? ['R', 'put the car upright'] : game.canEnter ? ['E', 'get in'] : game.canExit ? ['E', 'get out']
    : touchScreen && game.canCall ? ['R', 'call the car'] : undefined; // the keyboard has it in the help
  const word = game.waiting ? 'Loading…' : game.noRoom ? 'No room for the car here' : '';
  const onFoot = driving && !game.overturned && tour?.place.foot && tour.distance(game.focus) < 60;
  if (touchScreen) {
    element('prompt').textContent = onFoot ? 'This place is reached on foot' : word;
    element('jump').textContent = driving ? 'handbrake' : 'jump';
    element('view').hidden = game.high; // the way back is on the yellow button
    const button = element('act');
    button.hidden = !action;
    if (action) [button.dataset.key, button.textContent] = [`Key${action[0]}`, action[1]];
  } else element('prompt').textContent = onFoot ? 'This place is reached on foot:  E  get out' : word || (action?.join('  ') ?? '');

  const away = car.pose.position.distanceTo(walker.pose.position);
  if (!driving && !game.high && away > 15) markers.car.update(chase.camera, car.mesh.position.clone().setY(car.mesh.position.y + 2.2), `Car  ${metres(away)}`);
  else markers.car.hide();

  if (!tour) return;
  const { place, seconds, count } = tour;
  const name = document.createElement('b');
  name.textContent = place.name;
  element('goal').replaceChildren(name, `${count}  ·  ${clock(seconds)}`);
  markers.goal.update(chase.camera, new THREE.Vector3(place.x, place.y + 7, place.z), metres(tour.distance(game.focus)) + (place.foot ? ', on foot' : ''));
}

let haze = 0; // metres at which the fog hides everything
let high = false;
let yawBelow = 0;
const seenFrom = new THREE.Vector3();

/** The fog hides what is not loaded yet, then draws back. After a jump, it starts again from there. */
function clearUp(dt: number) {
  const clear = Math.max(MIST, (game.city ? Math.min(game.city.clear, game.city.view) : quality.view) * HAZE);
  const jumped = seenFrom.distanceTo(game.focus) > 50;
  seenFrom.copy(game.focus);
  haze = haze && !jumped ? haze + Math.max(0, clear - haze) * (1 - Math.exp(-1.5 * dt)) : Math.min(haze || clear, clear);
  reach.value = haze;
  daylight.setFog(haze * (high ? 0.45 : 0.2), haze);
}

/** From the lookout one sees further, and first of all what is worth seeing. */
function changeView(city: City) {
  high = game.high;
  if (high) [yawBelow, chase.yaw] = [chase.yaw, city.index.lookout!.heading];
  else chase.yaw = yawBelow;
  Object.assign(chase.camera, high ? { near: 0.3, far: quality.farView } : { near: 0.1, far: 900 });
  city.view = high ? quality.farView : quality.view;
}

function start() {
  playing = true;
  element('menu').hidden = true;
  element('playing').hidden = false;
  input.read(); // forget what was pressed in the menu
  input.look();
  if (touchScreen) document.documentElement.requestFullscreen?.().catch(() => {}); // not on iPhones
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
const PANELS: Record<string, string> = { KeyH: 'time', KeyG: 'sights' };
addEventListener('keydown', ({ code, repeat }) => {
  if (code === 'KeyT' && !(repeat && daylight.skipping)) daylight.skip(1); // held down: hour after hour, until released
  const panel = PANELS[code];
  if (panel && playing && !repeat) show(element(panel).hidden ? panel : undefined);
  if (code === 'Escape' && !element('sights').hidden) show();
  if (code !== 'KeyM' || repeat) return;
  muted = !muted;
  element('mute').classList.toggle('off', muted);
  localStorage.setItem('muted', muted ? 'yes' : 'no');
  if (sound) sound.muted = muted;
});

element('mute').classList.toggle('off', muted);

const hour = element('hour') as HTMLInputElement;
const pause = element('pause');

/** Open one panel, or none. The mouse belongs either to it or to the camera. */
function show(open?: string) {
  for (const panel of Object.values(PANELS)) element(panel).hidden = panel !== open;
  if (open) document.exitPointerLock?.(); // not on phones
  else input.look();
}
document.addEventListener('pointerlockchange', () => {
  if (document.pointerLockElement) for (const panel of Object.values(PANELS)) element(panel).hidden = true;
});

/** One button for each sight, and the best view first. */
function listSights({ lookout, sights }: { lookout?: Sight; sights: Sight[] }) {
  const add = (name: string, go: () => void) => {
    const button = Object.assign(document.createElement('button'), { textContent: name });
    button.addEventListener('click', () => {
      go();
      show();
    });
    element('list').append(button);
  };
  if (lookout) add(lookout.name, () => game.high || dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyV' })));
  for (const sight of sights) {
    add(sight.name, () => {
      game.goTo(sight);
      yawBelow = chase.yaw = sight.heading;
      tour!.leaveFrom(sight.name);
    });
  }
}
if (game.city) listSights(game.city.index);
element('leave').addEventListener('click', () => show());

hour.addEventListener('input', () => {
  daylight.set(Number(hour.value));
  showTime();
});
pause.addEventListener('click', () => {
  daylight.paused = !daylight.paused;
  showTime();
});
for (const control of [hour, pause]) control.addEventListener('pointerup', () => control.blur()); // the arrows and the space bar go back to the player
document.addEventListener('visibilitychange', () => localStorage.setItem('time', JSON.stringify({ hour: daylight.hour, paused: daylight.paused })));

function showTime() {
  const street = game.high ? game.city!.index.lookout!.name : game.city?.streetAt(game.focus);
  element('street').textContent = [touchScreen ? '' : daylight.clock, street].filter(Boolean).join('  ·  ');
  element('clock').textContent = daylight.clock;
  pause.textContent = daylight.paused ? 'Resume' : 'Pause';
  hour.value = String(daylight.hour);
}

function resize() {
  renderer.setSize(innerWidth, innerHeight);
  chase.camera.aspect = innerWidth / innerHeight;
  pixels.value = renderer.domElement.height;
}
addEventListener('resize', resize);
resize();

let last = performance.now();
let pending = 0;
let frames = 0;
let fpsSince = last;
let slow = 0; // half seconds in a row

/** Fewer pixels for a phone that cannot keep up. */
function keepUp(fps: number) {
  slow = playing && fps < 28 ? slow + 1 : 0;
  if (slow < 4 || renderer.getPixelRatio() <= 0.75) return;
  slow = 0;
  renderer.setPixelRatio(Math.max(0.75, renderer.getPixelRatio() * 0.85));
  resize();
}

renderer.setAnimationLoop((now: number) => {
  const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
  last = now;
  for (pending += dt; pending >= STEP; pending -= STEP) {
    game.step(playing ? input.read() : IDLE, chase.yaw);
    const arrival = playing && !game.high && tour?.step(STEP, game.focus, game.driving);
    if (arrival) arrived(arrival);
  }
  if (game.city && game.high !== high) changeView(game.city);
  clearUp(dt);
  game.render(pending / STEP);
  if (tour) beacon!.update(tour.place, now / 1000);

  if (playing) chase.update(dt, game, input.yawDelta, input.pitchDelta);
  else flyOver(now / 1000);
  input.yawDelta = input.pitchDelta = 0;
  sound?.update(game);

  daylight.update(dt, game.focus);
  game.car.headlights = game.driving ? night.dark.value : 0;
  if (game.city) lampMap.update(renderer, game.city.pools, game.city.lampChanges, game.focus);
  time.value = now / 1000;

  renderer.render(scene, chase.camera);
  if (playing) updateHud(dt);

  frames++;
  if (now - fpsSince > 500) {
    const fps = (frames * 1000) / (now - fpsSince);
    if (touchScreen) keepUp(fps);
    if (import.meta.env.DEV) element('fps').textContent = `${Math.round(fps)} fps`;
    showTime();
    frames = 0;
    fpsSince = now;
  }
});

if (import.meta.env.DEV) Object.assign(window, { game, chase, renderer, tour, daylight, listen: () => sound });
