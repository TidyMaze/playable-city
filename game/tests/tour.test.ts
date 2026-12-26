import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Tour, type Place } from '../src/tour.ts';

const PLACES: Place[] = [
  { name: 'Square', about: '', x: 0, y: 0, z: 0, foot: false },
  { name: 'Stairs', about: '', x: 100, y: 0, z: 0, foot: true },
];
const HERE = { x: 1, z: 1 };
const THERE = { x: 100, z: 0 };

test('reaching a place gives its time and moves on to the next', () => {
  const tour = new Tour(PLACES);
  assert.equal(tour.step(2, THERE, true), undefined);
  assert.deepEqual(tour.step(3, HERE, true), { place: PLACES[0], seconds: 5, best: undefined });
  assert.equal(tour.place.name, 'Stairs');
  assert.equal(tour.seconds, 0);
});

test('going straight somewhere starts the leg again from there', () => {
  const tour = new Tour(PLACES, { next: 1, from: 'Square', round: 5, best: { 'Square > Stairs': 40 } });
  tour.step(30, HERE, false);
  tour.leaveFrom('Station');
  assert.equal(tour.step(2, THERE, false)!.seconds, 2);
  assert.deepEqual(tour.progress.best, { 'Square > Stairs': 40, 'Station > Stairs': 2 }, 'and leaves the other records alone');
});

test('a place reached on foot ignores the car', () => {
  const tour = new Tour(PLACES, { next: 1, from: 'Square', round: 5, best: {} });
  assert.equal(tour.step(1, THERE, true), undefined);
  assert.equal(tour.step(1, THERE, false)!.seconds, 2);
});

test('the last place ends the round and the best time of each leg is kept', () => {
  const tour = new Tour(PLACES);
  tour.step(5, HERE, false);
  assert.equal(tour.step(10, THERE, false)!.round, 15);
  tour.step(20, HERE, false); // from the stairs, not from the start: another leg
  assert.equal(tour.step(8, THERE, false)!.best, 10);
  assert.equal(tour.step(30, HERE, false)!.best, 20);
  assert.deepEqual(tour.progress.best, { ' > Square': 5, 'Square > Stairs': 8, 'Stairs > Square': 20 });
});

test('progress survives a reload, unless the list of places became shorter', () => {
  const saved = { next: 1, from: 'Square', round: 5, best: { ' > Square': 5 } };
  assert.equal(new Tour(PLACES, structuredClone(saved)).place.name, 'Stairs');
  const shorter = new Tour(PLACES.slice(0, 1), structuredClone(saved));
  assert.equal(shorter.place.name, 'Square');
  assert.deepEqual(shorter.progress.best, saved.best);
});
