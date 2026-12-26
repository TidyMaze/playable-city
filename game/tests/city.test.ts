import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { before, test } from 'node:test';
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Game, STEP, type GameInput } from '../src/game.ts';

const FOLDER = new URL('../public/cities/nantes/', import.meta.url);
const skip = existsSync(FOLDER) ? false : 'tiles not generated';
const IDLE: GameInput = { forward: 0, left: 0, jump: false, sprint: false, use: false, recover: false };
const read = async (name: string) => new Uint8Array(await readFile(new URL(name, FOLDER))).buffer;

before(() => RAPIER.init());

test('starts on foot, on the ground, beside the car', { skip }, async () => {
  const game = await Game.inCity(read);
  const { y } = game.city!.index.spawn;
  for (let i = 0; i < 120; i++) game.step(IDLE, 0);
  assert.ok(!game.driving && game.canEnter);
  assert.ok(Math.abs(game.walker.pose.position.y - y) < 1.8);
  assert.ok(Math.abs(game.car.pose.position.y - y) < 1.2, 'car rests on the road');
  assert.notEqual(game.city!.streetAt(game.focus), '', 'the street has a name');
});

test('the ground has no holes around the start', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const { x, z } = game.city!.index.spawn;
  let holes = 0;
  let count = 0;
  for (let dx = -110; dx <= 110; dx += 1.7) {
    for (let dz = -110; dz <= 110; dz += 1.7) {
      const ray = new RAPIER.Ray({ x: x + dx, y: 200, z: z + dz }, { x: 0, y: -1, z: 0 });
      count++;
      if (!game.world.castRay(ray, 250, false)) holes++;
    }
  }
  t.diagnostic(`${count} probes, ${holes} holes`);
  assert.equal(holes, 0);
});

test('making a tile solid is quick', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const city = game.city!;
  const costs: number[] = [];
  for (const [x, z] of [[-300, 300], [300, 300], [-300, -300]]) {
    const point = new THREE.Vector3(x, 0, z);
    while (!city.isReady(point)) {
      const { solid } = city.stats;
      const start = performance.now();
      city.update(point);
      if (city.stats.solid > solid) costs.push(performance.now() - start);
      await new Promise((done) => setTimeout(done));
    }
  }
  t.diagnostic(`${costs.length} tiles, worst ${Math.max(...costs).toFixed(1)} ms`);
  assert.ok(Math.max(...costs) < 50);
});

test('drives down the street without falling or bouncing', { skip }, async (t) => {
  const game = await Game.inCity(read);
  for (let i = 0; i < 30; i++) game.step(IDLE, 0);
  game.step({ ...IDLE, use: true }, 0);
  assert.ok(game.driving);
  const start = game.focus.clone();
  let bump = 0;
  for (let i = 0; i < 4 / STEP; i++) {
    game.step({ ...IDLE, forward: game.car.speed < 8 ? 0.6 : 0 }, 0);
    bump = Math.max(bump, Math.abs(game.car.body.linvel().y));
    if (i % 30 === 0) await new Promise((done) => setTimeout(done));
  }
  t.diagnostic(`${start.distanceTo(game.focus).toFixed(0)} m, vertical speed at most ${bump.toFixed(2)} m/s`);
  assert.ok(start.distanceTo(game.focus) > 10);
  assert.ok(bump < 2);
});

/** Drive along a line of game coordinates [x, z], steering at a point ahead. */
async function follow(game: Game, line: [number, number][]) {
  const heights: number[] = [];
  let next = 0;
  for (let i = 0; i < 60 / STEP && next < line.length; i++) {
    const { x, z } = game.car.pose.position;
    while (next < line.length && Math.hypot(line[next][0] - x, line[next][1] - z) < 9) next++;
    if (next === line.length) break;
    const wanted = Math.atan2(x - line[next][0], z - line[next][1]);
    const turn = Math.atan2(Math.sin(wanted - game.car.heading), Math.cos(wanted - game.car.heading));
    game.step({ ...IDLE, forward: game.car.speed < 11 ? 0.7 : 0, left: THREE.MathUtils.clamp(turn * 2, -1, 1) }, 0);
    heights.push(game.car.pose.position.y);
    if (i % 10 === 0) await new Promise((done) => setTimeout(done));
  }
  return { arrived: next === line.length, heights };
}

async function driveFrom(x: number, z: number, heading: number) {
  const game = await Game.inCity(read);
  game.step({ ...IDLE, use: true }, 0);
  const point = new THREE.Vector3(x, 60, z);
  while (!game.city!.isReady(point)) {
    game.city!.update(point);
    await new Promise((done) => setTimeout(done));
  }
  game.world.step(); // registers the new colliders for the query
  const hit = game.world.castRay(new RAPIER.Ray({ x, y: 200, z }, { x: 0, y: -1, z: 0 }), 250, true)!;
  game.car.place(point.setY(200 - hit.timeOfImpact + 0.7), heading);
  return game;
}

const full = skip || !existsSync(new URL('-4_-4.glb', FOLDER)) ? 'whole city not generated' : false;

// Lambert-93 ends of the bridge deck, and a point on the road before and after it.
const BRIDGES: Record<string, [number, number][]> = {
  'Pont Anne de Bretagne': [[354546, 6688724], [354615, 6688598]],
  'Pont Haudaudine': [[355394, 6688516], [355374, 6688713]],
  'Pont Willy Brandt': [[356899, 6688795], [356842, 6689005]],
};

for (const [name, ends] of Object.entries(BRIDGES)) {
  test(`drives across ${name} and onto the bank`, { skip: full }, async (t) => {
    const [[ax, az], [bx, bz]] = ends.map(([east, north]) => [east - 355500, 6689500 - north]);
    const length = Math.hypot(bx - ax, bz - az);
    const at = (d: number): [number, number] => [ax + ((bx - ax) * d) / length, az + ((bz - az) * d) / length];
    const game = await driveFrom(...at(6), Math.atan2(ax - bx, az - bz));
    const line: [number, number][] = [];
    for (let d = 15; d <= length + 12; d += 5) line.push(at(d));
    const { arrived, heights } = await follow(game, line);
    const settled = heights.slice(60);
    const drop = Math.max(...settled.slice(6).map((y, i) => Math.abs(y - settled[i])));
    t.diagnostic(`${length.toFixed(0)} m, largest height change in 0.1 s: ${drop.toFixed(2)} m`);
    assert.ok(arrived, 'reached the other bank');
    assert.ok(drop < 0.35, 'no ledge');
  });
}

test('falling into the river brings the car back to the street', { skip: full }, async () => {
  const game = await driveFrom(354546 - 355500, 6689500 - 6688724, 0);
  const point = game.car.pose.position.clone();
  for (let i = 0; i < 2.5 / STEP; i++) game.step(IDLE, 0); // long enough to remember this place twice
  game.car.place(new THREE.Vector3(354700 - 355500, 12, 6689500 - 6688700), 0); // over the Loire
  let lowest = Infinity;
  for (let i = 0; i < 300; i++) {
    game.step(IDLE, 0);
    lowest = Math.min(lowest, game.car.pose.position.y);
    if (i % 10 === 0) await new Promise((done) => setTimeout(done));
  }
  assert.ok(lowest < game.city!.index.lowest, 'water does not carry the car');
  assert.ok(game.driving && game.car.pose.position.distanceTo(point) < 25, 'back near the quay');
});
