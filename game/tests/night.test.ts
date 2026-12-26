import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { gunzipSync } from 'node:zlib';
import * as THREE from 'three';
import { Daylight, sunAt } from '../src/daylight.ts';
import { readLamps } from '../src/lamps.ts';
import { night } from '../src/night.ts';

const HERE = new THREE.Vector3();
const at = (hour: number) => new Daylight(new THREE.Scene(), new THREE.Texture(), new THREE.Texture(), new THREE.Vector3(0.6, 0.5, 0.6).normalize(), hour, 90);

test('the sun rises in the east, stands in the south at noon and sets in the west', () => {
  assert.ok(sunAt(7).x > 0.99 && Math.abs(sunAt(7).y) < 0.01);
  assert.ok(sunAt(13).z > 0.7 && sunAt(13).y > 0.65 && Math.abs(sunAt(13).x) < 0.01);
  assert.ok(sunAt(19).x < -0.99 && Math.abs(sunAt(19).y) < 0.01);
  assert.ok(sunAt(1).y < -0.65);
});

test('lamps and windows are off by day and on by night', () => {
  at(13).update(0, HERE);
  assert.deepEqual([night.dark.value, night.homes.value, night.shops.value], [0, 0, 0]);
  at(21).update(0, HERE);
  assert.equal(night.dark.value, 1);
  assert.ok(night.homes.value > 0.4);
  at(3).update(0, HERE);
  assert.ok(night.homes.value < 0.1, 'most people sleep');
});

test('the clock turns, runs past midnight, can skip an hour, be set and stand still', () => {
  const day = at(23.5);
  assert.equal(day.clock, '23:30');
  for (let i = 0; i < 60 * 60; i++) day.update(1 / 60, HERE);
  assert.ok(Math.abs(day.hour - 0.5) < 0.01, 'one hour per minute of play');
  day.skip(1);
  for (let i = 0; i < 2 * 60; i++) day.update(1 / 60, HERE);
  assert.ok(day.hour > 1.5 && day.hour < 1.6);
  day.paused = true;
  day.set(18.25);
  for (let i = 0; i < 2 * 60; i++) day.update(1 / 60, HERE);
  assert.equal(day.clock, '18:15', 'stands still');
  day.skip(1);
  assert.ok(day.skipping);
  for (let i = 0; i < 2 * 60; i++) day.update(1 / 60, HERE);
  assert.ok(!day.skipping && Math.abs(day.hour - 19.25) < 0.001, 'an hour can be skipped all the same');
});

const TILE = new URL('../public/cities/nantes/-2_-2.glb.gz', import.meta.url); // around Place Royale

test('the streets of the centre have lamps, standing on the ground', { skip: existsSync(TILE) ? false : 'tiles not generated' }, async () => {
  const data = gunzipSync(await readFile(TILE));
  const { extras } = JSON.parse(data.subarray(20, 20 + data.readUInt32LE(12)).toString()).scenes[0];
  const lamps = readLamps(extras.lamps);
  assert.ok(lamps.filter(({ post }) => post).length > 20);
  for (const { x, y, z, height } of lamps) assert.ok(x >= 0 && x <= 250 && z <= 0 && z >= -250 && y > -2 && y < 60 && height >= 5.5);
});
