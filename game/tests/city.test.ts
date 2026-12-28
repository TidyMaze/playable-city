import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { before, test } from 'node:test';
import { gunzipSync } from 'node:zlib';
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Game, IDLE, STEP } from '../src/game.ts';
import { Tour } from '../src/tour.ts';
import { WALKER_CENTER } from '../src/walker.ts';

const FOLDER = new URL('../public/cities/nantes/', import.meta.url);
const skip = existsSync(FOLDER) ? false : 'tiles not generated';
const read = async (name: string) => {
  const data = await readFile(new URL(name, FOLDER));
  return new Uint8Array(name.endsWith('.gz') ? gunzipSync(data) : data).buffer;
};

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

test('trees stand on the ground and stop whoever walks into them', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const { x, z } = game.city!.index.spawn;
  const near = game.city!.trees().filter((tree) => Math.hypot(tree.x - x, tree.z - z) < 110);
  assert.ok(near.length > 0);
  game.world.step(); // registers the colliders for the queries
  let worst = 0;
  for (const tree of near) {
    const side = game.world.castRay(new RAPIER.Ray({ x: tree.x - 1.5, y: tree.y + 1.5, z: tree.z }, { x: 1, y: 0, z: 0 }), 3, true);
    assert.ok(side, 'solid trunk');
    const below = game.world.castRay(new RAPIER.Ray({ x: tree.x + 0.9, y: tree.y + 2, z: tree.z }, { x: 0, y: -1, z: 0 }), 30, true);
    worst = Math.max(worst, below ? Math.abs(2 - below.timeOfImpact) : 30);
  }
  t.diagnostic(`${near.length} trees, at most ${worst.toFixed(2)} m between trunk foot and ground`);
  assert.ok(worst < 1);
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

const full = skip || !existsSync(new URL('-4_-4.glb.gz', FOLDER)) ? 'whole city not generated' : false;

// Lambert-93 ends of the bridge deck, and a point on the road before and after it.
const BRIDGES: Record<string, [number, number][]> = {
  'Pont Anne de Bretagne': [[354546, 6688724], [354615, 6688598]],
  'Pont Haudaudine': [[355394, 6688516], [355374, 6688713]],
  'Pont Willy Brandt': [[356899, 6688795], [356842, 6689005]],
  'Pont Éric Tabarly': [[357403.5, 6688866], [357379, 6689052]],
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

// Lambert-93 points on the pavement in front of both entrances. The staircase in between goes down 8 m.
const PASSAGE = [[355040.4, 6689230], [355139.4, 6689179.4]].map(([east, north]) => [east - 355500, 6689500 - north] as const);

for (const [way, [from, to]] of Object.entries({ down: PASSAGE, up: PASSAGE.toReversed() })) {
  test(`walks ${way} Passage Pommeraye`, { skip }, async (t) => {
    const game = await Game.inCity(read);
    const start = new THREE.Vector3(from[0], 60, from[1]);
    while (!game.city!.isReady(start)) {
      game.city!.update(start);
      await new Promise((done) => setTimeout(done));
    }
    game.world.step();
    const ground = game.world.castRay(new RAPIER.Ray({ x: from[0], y: 200, z: from[1] }, { x: 0, y: -1, z: 0 }), 250, true)!;
    game.walker.body.setTranslation({ x: from[0], y: 200 - ground.timeOfImpact + 1, z: from[1] }, true);
    game.step(IDLE, 0);
    const first = game.walker.pose.position.y;
    const left = () => Math.hypot(to[0] - game.walker.pose.position.x, to[1] - game.walker.pose.position.z);
    const { places } = game.city!.index;
    const tour = new Tour(places, { next: places.findIndex(({ name }) => name === 'Passage Pommeraye'), round: 0, best: {} });
    let reached = false;
    let i = 0;
    for (; i < 45 / STEP && left() > 1; i++) {
      reached ||= tour.step(STEP, game.focus, game.driving) !== undefined;
      const { x, z } = game.walker.pose.position;
      game.step({ ...IDLE, forward: 1 }, Math.atan2(x - to[0], z - to[1]));
      if (i % 10 === 0) await new Promise((done) => setTimeout(done));
    }
    const climbed = game.walker.pose.position.y - first;
    t.diagnostic(`${(i * STEP).toFixed(0)} s, ${climbed.toFixed(1)} m of height`);
    assert.ok(left() <= 1, `stuck ${left().toFixed(0)} m from the other street`);
    assert.ok(Math.abs(climbed) > 6);
    assert.ok(reached, 'went through the beacon');
  });
}

test('walks through the station, over the tracks, from square to square', { skip }, async (t) => {
  const way = [[889.1, -83.4], [890.7, -76.5], [895.5, -55.1], [909.7, 0.2], [920.1, 55.2], [924.9, 76.7], [926.7, 84.5]];
  const game = await Game.inCity(read);
  const [[x, z]] = way;
  const start = new THREE.Vector3(x, 60, z);
  while (!game.city!.isReady(start)) {
    game.city!.update(start);
    await new Promise((done) => setTimeout(done));
  }
  game.world.step();
  const ground = game.world.castRay(new RAPIER.Ray({ x, y: 80, z }, { x: 0, y: -1, z: 0 }), 150, true)!;
  game.walker.body.setTranslation({ x, y: 81 - ground.timeOfImpact, z }, true);
  let next = 1;
  let highest = 0;
  let i = 0;
  for (; i < 60 / STEP && next < way.length; i++) {
    const { x, y, z } = game.focus;
    if (Math.hypot(way[next][0] - x, way[next][1] - z) < 0.6) next++;
    else game.step({ ...IDLE, forward: 1 }, Math.atan2(x - way[next][0], z - way[next][1]));
    highest = Math.max(highest, y);
    if (i % 10 === 0) await new Promise((done) => setTimeout(done));
  }
  t.diagnostic(`${(i * STEP).toFixed(0)} s, up to ${highest.toFixed(1)} m, down to ${game.focus.y.toFixed(1)} m`);
  assert.equal(next, way.length, `stuck at ${game.focus.x.toFixed(0)}, ${game.focus.z.toFixed(0)}`);
  assert.ok(highest - game.focus.y > 8, 'went over the tracks');
});

test('goes up to the lookout, cannot fall off, and comes back', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const { lookout } = game.city!.index;
  const walk = async (seconds: number, input = {}, yaw = 0) => {
    for (let i = 0; i < seconds / STEP; i++) {
      game.step({ ...IDLE, ...input }, yaw);
      if (i % 10 === 0) await new Promise((done) => setTimeout(done));
    }
  };
  const climb = async () => {
    game.step({ ...IDLE, climb: true }, 0);
    while (!game.city!.isReady(game.focus)) await walk(0.2);
  };
  await walk(1);
  const start = game.focus.clone();
  await climb();
  await walk(1);
  assert.ok(game.high && !game.driving);
  assert.ok(Math.abs(game.focus.y - WALKER_CENTER - lookout!.y) < 0.1, `stands on the roof, not ${game.focus.y - WALKER_CENTER - lookout!.y} m above`);
  let highest = 0;
  for (let turn = 0; turn < 12; turn++) { // runs and jumps at the rail in every direction
    for (let i = 0; i < 3 / STEP; i++) {
      game.step({ ...IDLE, forward: 1, sprint: true, jump: i % 7 === 0 }, (turn * Math.PI) / 6);
      highest = Math.max(highest, game.focus.y - WALKER_CENTER - lookout!.y);
      if (i % 10 === 0) await new Promise((done) => setTimeout(done));
    }
    assert.ok(game.high && game.focus.y > lookout!.y, `fell off, heading ${turn * 30} degrees`);
  }
  t.diagnostic(`jumped ${highest.toFixed(2)} m high`);
  assert.ok(highest < 1.4, 'jumping at a wall does not climb it');
  await climb();
  assert.ok(!game.high && game.focus.distanceTo(start) < 0.1, 'back where it began');

  game.step({ ...IDLE, use: true }, 0);
  assert.ok(game.driving);
  await walk(1.5, { forward: 1 });
  const left = game.focus.clone();
  await climb();
  await walk(1);
  assert.ok(game.high && !game.driving);
  await climb();
  assert.ok(game.driving && game.focus.distanceTo(left) < 1, 'back at the wheel, where the car stopped');
});

test('the car can be called from afar, but not up to the lookout', { skip }, async () => {
  const game = await Game.inCity(read);
  const settle = async () => {
    do game.step(IDLE, 0), await new Promise((done) => setTimeout(done)); while (game.waiting);
  };
  const call = () => game.step({ ...IDLE, recover: true }, 0);
  const away = () => game.car.pose.position.distanceTo(game.focus);

  game.car.place(new THREE.Vector3(3000, 20, 3000), 0); // where nothing is loaded
  for (let i = 0; i < 10; i++) game.step(IDLE, 0);
  assert.ok(away() > 1000);
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  call();
  assert.ok(game.high && away() > 1000, 'not on the tower');
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  call();
  for (let i = 0; i < 60; i++) game.step(IDLE, 0);
  assert.ok(away() < 22 && game.car.body.isEnabled());
});

test('goes straight to every sight, with the car close by', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const faults: string[] = [];
  for (const sight of game.city!.index.sights) {
    game.goTo(sight);
    const walk = async (seconds: number, input = {}) => {
      for (let i = 0; i < seconds / STEP; i++) {
        game.step({ ...IDLE, ...input }, sight.heading);
        if (i % 10 === 0) await new Promise((done) => setTimeout(done));
      }
    };
    while (game.waiting) await walk(STEP);
    await walk(1);
    const { x, y, z } = game.focus;
    const drop = y - WALKER_CENTER - sight.y;
    if (Math.hypot(x - sight.x, z - sight.z) > 0.5 || Math.abs(drop) > 1) faults.push(`${sight.name}: stands ${drop.toFixed(1)} m above the ground`);
    const away = game.car.pose.position.distanceTo(game.focus);
    if (away > 22) faults.push(`${sight.name}: the car is ${away.toFixed(0)} m away`);
    else if (new THREE.Vector3(0, 1, 0).applyQuaternion(game.car.pose.rotation).y < 0.95) faults.push(`${sight.name}: the car leans`);
    await walk(1, { forward: 1 });
    const walked = Math.hypot(game.focus.x - x, game.focus.z - z);
    if (walked < 2) faults.push(`${sight.name}: walks only ${walked.toFixed(1)} m towards it`);
  }
  // From the lookout to a place, and the shortcut pressed too early: neither mixes up the two.
  const [first, second] = game.city!.index.sights;
  const settle = async () => {
    do game.step(IDLE, 0), await new Promise((done) => setTimeout(done)); while (game.waiting);
  };
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  assert.ok(game.high);
  game.goTo(first);
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  assert.ok(!game.high && Math.hypot(game.focus.x - first.x, game.focus.z - first.z) < 1);
  game.goTo(second);
  await settle();
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  game.step({ ...IDLE, climb: true }, 0);
  await settle();
  assert.ok(!game.high && Math.hypot(game.focus.x - second.x, game.focus.z - second.z) < 1, 'the shortcut leads back to the new place');
  t.diagnostic(`${game.city!.index.sights.length} sights`);
  assert.deepEqual(faults, []);
});

/** Altitude of what a ray from above meets first at a Lambert-93 position. */
async function groundAt(game: Game, east: number, north: number, from = 60) {
  const point = new THREE.Vector3(east - 355500, from, 6689500 - north);
  while (!game.city!.isReady(point)) {
    game.city!.update(point);
    await new Promise((done) => setTimeout(done));
  }
  game.world.step(); // registers the new colliders for the query
  return from - game.world.castRay(new RAPIER.Ray(point, { x: 0, y: -1, z: 0 }), 100, true)!.timeOfImpact;
}

// The street below passes right beside the end of the bridge, where the ground cannot follow both.
test('there is room to drive under bridges', { skip: full }, async (t) => {
  const game = await Game.inCity(read);
  for (const [east, north] of [[354473.2, 6695292.9], [355611.2, 6690918.2], [357910.5, 6685720.8]]) {
    const deck = await groundAt(game, east, north);
    const room = deck - 0.8 - (await groundAt(game, east, north, deck - 0.9)); // a deck is 0.8 m thick
    t.diagnostic(`${room.toFixed(1)} m`);
    assert.ok(room > 2.5, `${room.toFixed(1)} m under the bridge at ${east} ${north}`);
  }
});

// Both sides of the roadway, where the surveyed ground tilts by 36 to 75% because it falls to a quay, a moat or the street below.
test('streets are level from side to side', { skip }, async (t) => {
  const game = await Game.inCity(read);
  for (const [name, left, right] of [
    ['Rue Prémion', [355848.2, 6689549.8], [355849.1, 6689546.5]],
    ['near Quai Malakoff', [356532.3, 6689088.5], [356534.8, 6689090.8]],
    ['near Allée Baco', [356087.1, 6689340.2], [356085, 6689339.1]],
    ["Allée de l'Ancienne Usine Électrique", [354240.3, 6689200.4], [354242.7, 6689200.6]],
    ['Parc des Chantiers', [354304.3, 6688400.1], [354304.9, 6688403.4]],
  ] as [string, [number, number], [number, number]][]) {
    const tilt = Math.abs((await groundAt(game, ...left)) - (await groundAt(game, ...right))) / Math.hypot(left[0] - right[0], left[1] - right[1]);
    t.diagnostic(`${name}: ${(tilt * 100).toFixed(1)}%`);
    assert.ok(tilt < 0.08, `${name} tilts by ${(tilt * 100).toFixed(0)}%`);
  }
});

test('the Erdre can be approached where a tile is nothing but water', { skip: full }, async () => {
  const game = await Game.inCity(read);
  game.goTo({ x: 8 * 250 - 60, y: 5, z: -(33 * 250 + 100), heading: 0 });
  for (let i = 0; i < 2000 && game.waiting; i++) {
    game.step(IDLE, 0);
    await new Promise((done) => setTimeout(done));
  }
  assert.ok(!game.waiting);
});

// These walls were missing: a neighbour touches part of them, or the ground dips below them. Whoever got in could not get out.
test('nobody walks into a building', { skip: full }, async () => {
  const game = await Game.inCity(read);
  for (const [name, foot, outside, from] of [
    ['longer than its neighbour, centre', [354451, 6689545.5], [354449.1, 6689545]],
    ['longer than its neighbour, north', [356113.5, 6692631.1], [356113.7, 6692633.1]],
    ['longer than its neighbour, west', [354624.8, 6689845], [354626.8, 6689845.4]],
    ['under the ridge of its roof', [357563.8, 6686772.2], [357563.6, 6686770.2]],
    ['above a dip', [355284.1, 6689787.9], [355284.9, 6689789.7]],
    ['beside the open hall of the station', [356435.9, 6689440], [356433.9, 6689439.5], 10], // under it
  ] as [string, number[], number[], number?][]) {
    const out = new THREE.Vector3(outside[0] - foot[0], 0, foot[1] - outside[1]).normalize();
    const wall = new THREE.Vector3(foot[0] - 355500, 0, 6689500 - foot[1]);
    const start = wall.clone().add(out);
    const inwards = Math.atan2(out.x, out.z);
    game.goTo({ x: start.x, y: await groundAt(game, start.x + 355500, 6689500 - start.z, from), z: start.z, heading: inwards });
    for (let i = 0; i < 2 / STEP; i++) game.step({ ...IDLE, forward: 1 }, inwards);
    const deep = -game.focus.clone().sub(wall).dot(out);
    assert.ok(deep < 0, `${name}: ${deep.toFixed(1)} m inside`);
  }
});

test('the steps of the theatre and of the museum can be climbed', { skip: full }, async (t) => {
  const game = await Game.inCity(read);
  for (const [name, from, to] of [
    ['Theatre Graslin', [354892.8, 6689191], [354894.4, 6689201.5]],
    ["Musee d'arts", [356074.8, 6689790.7], [356071.6, 6689797]],
  ] as [string, number[], number[]][]) {
    const heading = Math.atan2(from[0] - to[0], to[1] - from[1]);
    const ground = await groundAt(game, from[0], from[1]);
    game.goTo({ x: from[0] - 355500, y: ground, z: 6689500 - from[1], heading });
    for (let i = 0; i < 5 / STEP; i++) game.step({ ...IDLE, forward: 1 }, heading);
    const climbed = game.focus.y - WALKER_CENTER - ground;
    t.diagnostic(`${name}: ${climbed.toFixed(2)} m up`);
    assert.ok(climbed > 1.2 && climbed < 2.5, `${name}: ${climbed.toFixed(2)} m up`);
  }
});

// Road altitudes are metres too high here, far from any bridge: the ground must not follow them.
test('Place Maréchal-Foch is level', { skip }, async (t) => {
  const game = await Game.inCity(read);
  const heights: number[] = [];
  for (const [east, north] of [[355836, 6689790], [355842, 6689796], [355848, 6689790], [355858, 6689798], [355866, 6689797], [355872, 6689790]]) {
    heights.push(await groundAt(game, east, north));
  }
  const spread = Math.max(...heights) - Math.min(...heights);
  t.diagnostic(`${heights.map((y) => y.toFixed(1)).join(' ')} m`);
  assert.ok(spread < 0.8, `${spread.toFixed(1)} m between the highest and the lowest point`);
});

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
