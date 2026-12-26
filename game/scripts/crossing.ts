/**
 * Carries the player across the city in a straight line, faster than the car's top speed, and records
 * every frame while tiles stream in and out. Usage: npm run crossing [-- hour]   (dev server must be running)
 */
import { setTimeout as sleep } from 'node:timers/promises';
import { play } from './chrome.ts';

const FROM = [-300, -600]; // game x and z: from north of the centre, across it and the Loire, to the island
const TO = [250, 1150];
const SPEED = 40; // m/s, 144 km/h

const hour = Number(process.argv[2] ?? 13);

await play(async (page) => {
  await page.evaluate(`daylight.hour = ${hour}; 0`);
  await page.evaluate(`game.walker.body.setTranslation({ x: ${FROM[0]}, y: 60, z: ${FROM[1]} }, true); game.walker.pose.reset(game.walker.body);`);
  await page.settle();
  await page.watchFrames();
  await page.evaluate(`window.most = { shown: 0, solid: 0, calls: 0, triangles: 0, late: 0 }; {
    const start = performance.now();
    const length = Math.hypot(${TO[0] - FROM[0]}, ${TO[1] - FROM[1]});
    requestAnimationFrame(function move(now) {
      const t = Math.min(1, ((now - start) / 1000) * ${SPEED} / length);
      const x = ${FROM[0]} + t * ${TO[0] - FROM[0]}, z = ${FROM[1]} + t * ${TO[1] - FROM[1]};
      game.walker.body.setTranslation({ x, y: 60, z }, true);
      game.walker.pose.reset(game.walker.body);
      const { shown, solid } = game.city.stats;
      const { calls, triangles } = renderer.info.render;
      for (const [key, value] of Object.entries({ shown, solid, calls, triangles })) most[key] = Math.max(most[key], value);
      if (!game.city.isSolid(game.focus)) most.late++;
      if (t < 1) requestAnimationFrame(move); else window.arrived = true;
    });
  } 0`);
  if (!(await page.until('window.arrived', 50000))) throw new Error('Crossing did not finish');
  console.log(`frame time at 1080p: ${await page.frameTimes()}`);
  console.log(`frames above 50 ms: ${await page.evaluate('frames_.filter((time) => time > 50).length')}, above 16.7 ms: ${await page.evaluate('frames_.filter((time) => time > 16.7).length')}`);
  console.log(`most at once: ${await page.evaluate('JSON.stringify(most)')} (late = frames with no solid ground below)`);
  await sleep(500);
  console.log(`memory: ${await page.evaluate('Math.round(performance.memory.usedJSHeapSize / 1e6)')} MB of JavaScript, ${await page.evaluate('renderer.info.memory.geometries')} meshes`);
}, { uncapped: false }); // at the display's own rate, as when playing
