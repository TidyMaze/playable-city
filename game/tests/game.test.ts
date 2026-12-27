import assert from 'node:assert/strict';
import { before, test } from 'node:test';
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Game, STEP, type GameInput } from '../src/game.ts';

const IDLE: GameInput = { forward: 0, left: 0, jump: false, sprint: false, use: false, recover: false };
const seconds = (time: number) => Math.round(time / STEP);

/** Run until `done` or timeout; returns elapsed simulated seconds. */
function run(game: Game, time: number, input: Partial<GameInput> = {}, done: () => boolean = () => false, yaw = 0) {
  for (let i = 0; i < seconds(time); i++) {
    if (done()) return i * STEP;
    game.step({ ...IDLE, ...input }, yaw);
  }
  return time;
}

/** Car alone in the middle of a long street, driver inside. */
function onTheRoad(x = 25, z = 120) {
  const game = Game.onTestGround();
  game.car.body.setTranslation({ x, y: 0.7, z }, true);
  game.walker.body.setTranslation({ x: x - 1.6, y: 0.9, z }, true);
  run(game, 1);
  run(game, STEP, { use: true });
  assert.ok(game.driving, 'driver should be inside');
  return game;
}

const tilt = (game: Game) =>
  THREE.MathUtils.radToDeg(new THREE.Vector3(0, 1, 0).applyQuaternion(game.car.pose.rotation).angleTo(new THREE.Vector3(0, 1, 0)));

before(() => RAPIER.init());

test('parked car stays put and level', () => {
  const game = Game.onTestGround();
  run(game, 1);
  const start = game.car.pose.position.clone();
  run(game, 5);
  assert.ok(start.distanceTo(game.car.pose.position) < 0.02);
  assert.ok(tilt(game) < 1);
});

test('acceleration, straight line and braking', (t) => {
  const game = onTheRoad(-75, 140);
  const x = game.car.pose.position.x;
  const to50 = run(game, 10, { forward: 1 }, () => game.car.speed > 50 / 3.6);
  const to80 = to50 + run(game, 15, { forward: 1 }, () => game.car.speed > 80 / 3.6);
  const drift = Math.abs(game.car.pose.position.x - x);
  const brakeFrom = game.car.pose.position.clone();
  run(game, 10, { forward: -1 }, () => game.car.speed < 0.5);
  const braking = brakeFrom.distanceTo(game.car.pose.position);
  t.diagnostic(`0-50 ${to50.toFixed(1)} s, 0-80 ${to80.toFixed(1)} s, 80-0 ${braking.toFixed(1)} m, drift ${drift.toFixed(2)} m`);
  assert.ok(to50 > 1.5 && to50 < 4);
  assert.ok(braking > 15 && braking < 45);
  assert.ok(drift < 0.3);
});

test('steering turns the right way and never rolls the car', (t) => {
  for (const left of [1, -1]) {
    const game = onTheRoad(25, 120);
    run(game, 2.2, { forward: 1 });
    const x = game.car.pose.position.x;
    let worst = 0;
    run(game, 1, { forward: 1, left }, () => ((worst = Math.max(worst, tilt(game))), false));
    const moved = game.car.pose.position.x - x;
    t.diagnostic(`${left > 0 ? 'left' : 'right'}: moved ${moved.toFixed(1)} m sideways, body tilt ${worst.toFixed(1)} deg`);
    assert.equal(Math.sign(moved), -left, 'nose is -Z, so left is -X');
    assert.ok(worst < 15);
  }
});

test('tight turn at low speed fits a street corner', (t) => {
  const game = onTheRoad(25, 0);
  const xs: number[] = [];
  for (let i = 0; i < seconds(14); i++) {
    game.step({ ...IDLE, forward: game.car.speed < 4 ? 0.6 : 0, left: 1 }, 0);
    xs.push(game.car.pose.position.x);
  }
  const diameter = Math.max(...xs) - Math.min(...xs);
  t.diagnostic(`turning circle ${diameter.toFixed(1)} m`);
  assert.ok(diameter > 6 && diameter < 12);
});

test('reverse works', () => {
  const game = onTheRoad(25, 0);
  run(game, 2, { forward: -1 });
  assert.ok(game.car.speed < -2);
});

test('walking speed, sprint, jump height', (t) => {
  const game = Game.onTestGround();
  game.walker.body.setTranslation({ x: 14, y: 1.1, z: 10 }, true);
  run(game, 1);
  const z = game.walker.pose.position.z;
  run(game, 1, { forward: 1 });
  const walked = z - game.walker.pose.position.z;
  run(game, 1);
  const floor = game.walker.pose.position.y;
  let top = floor;
  run(game, 0.1, { jump: true });
  run(game, 1.5, {}, () => ((top = Math.max(top, game.walker.pose.position.y)), false));
  t.diagnostic(`1 s run ${walked.toFixed(2)} m, jump ${(top - floor).toFixed(2)} m`);
  assert.ok(walked > 3.8 && walked < 4.8);
  assert.ok(top - floor > 0.6 && top - floor < 1.2);
  assert.ok(Math.abs(game.walker.pose.position.y - floor) < 0.05, 'lands back on the floor');
});

test('climbs stairs, is stopped by walls', () => {
  const game = Game.onTestGround();
  game.walker.body.setTranslation({ x: -10, y: 1.1, z: -4 }, true);
  run(game, 0.5);
  const y = game.walker.pose.position.y;
  run(game, 2, { forward: 1 });
  assert.ok(game.walker.pose.position.y - y > 1.4, 'top of the stairs is 1.53 m up');

  game.walker.body.setTranslation({ x: 7.5, y: 1.1, z: -30 }, true);
  run(game, 4, { forward: 1 });
  assert.ok(game.walker.pose.position.z > -36.1, 'building front is at z = -36');
});

test('gets in and out, and not at speed', () => {
  const game = onTheRoad();
  run(game, 2, { forward: 1 });
  run(game, STEP, { use: true });
  assert.ok(game.driving, 'cannot leave a moving car');
  run(game, 5, { forward: -1 }, () => game.car.speed < 1);
  run(game, STEP, { use: true });
  assert.ok(!game.driving);
  run(game, 1);
  const gap = game.walker.pose.position.distanceTo(game.car.pose.position);
  assert.ok(gap > 1.1 && gap < 3.2, `stands beside the car (${gap.toFixed(2)} m)`);
});

test('driver leaves by the free side when a wall blocks the door', () => {
  const game = onTheRoad();
  // Nose to the east, driver's door towards the building front at z = -36.
  game.car.body.setTranslation({ x: 8, y: 0.85, z: -33.2 }, true);
  game.car.body.setRotation(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -Math.PI / 2), true);
  game.car.body.setLinvel({ x: 0, y: 0, z: 0 }, true);
  run(game, 1);
  run(game, STEP, { use: true });
  assert.ok(!game.driving);
  run(game, 0.5);
  assert.ok(game.walker.pose.position.z > -35.8, 'not inside the building');
});

test('the car comes when called, back on its wheels', () => {
  const game = Game.onTestGround();
  game.walker.body.setTranslation({ x: 25, y: 1.1, z: 120 }, true);
  game.car.body.setRotation({ x: 0, y: 0, z: 1, w: 0 }, true); // on its roof, far away
  run(game, 1);
  assert.ok(tilt(game) > 90 && game.car.pose.position.distanceTo(game.walker.pose.position) > 50);
  run(game, STEP, { recover: true });
  run(game, 1);
  const gap = game.walker.pose.position.distanceTo(game.car.pose.position);
  assert.ok(gap > 2 && gap < 6, `close by (${gap.toFixed(2)} m)`);
  assert.ok(tilt(game) < 2 && !game.driving && !game.noRoom);
});

test('the car stays where it is when there is no room beside the player', () => {
  const game = Game.onTestGround();
  game.walker.body.setTranslation({ x: 25, y: 1.1, z: 120 }, true);
  for (const [x, z] of [[2, 0], [-2, 0], [0, 2], [0, -2]]) { // a tiny courtyard
    game.world.createCollider(RAPIER.ColliderDesc.cuboid(x ? 0.1 : 2, 3, z ? 0.1 : 2).setTranslation(25 + x, 3, 120 + z));
  }
  run(game, 1);
  const place = game.car.pose.position.clone();
  run(game, STEP, { recover: true });
  assert.ok(game.noRoom);
  run(game, 4);
  assert.ok(!game.noRoom && game.car.pose.position.distanceTo(place) < 0.1);
});

test('nobody gets out through a wall', () => {
  const game = onTheRoad(25, 120);
  const { x, z } = game.car.pose.position;
  game.world.createCollider(RAPIER.ColliderDesc.cuboid(0.02, 3, 20).setTranslation(x - 1.05, 3, z)); // against the driver's door
  run(game, 0.2);
  run(game, STEP, { use: true });
  assert.ok(!game.driving && game.walker.pose.position.x > x - 1, 'on the side of the street');
});

test('one step is far cheaper than a frame', (t) => {
  const game = onTheRoad();
  const start = performance.now();
  run(game, 10, { forward: 1, left: 0.2 });
  const cost = (performance.now() - start) / seconds(10);
  t.diagnostic(`${cost.toFixed(3)} ms per step`);
  assert.ok(cost < 3);
});
