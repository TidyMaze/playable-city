/** Plays a short scripted session. Usage: npm run check:browser   (dev server must be running) */
import { setTimeout as sleep } from 'node:timers/promises';
import { play } from './chrome.ts';

await play(async (page) => {
  await page.shot('1-on-foot');
  await page.expect('prompt offers the car', 'document.getElementById("prompt").textContent.includes("get in")');
  await page.hold(['KeyE'], 80);
  await page.expect('driver is inside', 'game.driving');

  await page.watchFrames();
  await page.hold(['KeyW'], 2000);
  await page.key('keyDown', 'KeyW');
  await page.expect('car moves', 'game.car.speed > 5');
  await page.shot('2-driving');
  await page.key('keyUp', 'KeyW');
  await page.hold(['KeyS'], 1200);
  await page.until('game.canExit');
  await page.hold(['KeyE'], 80);
  await sleep(400);
  await page.expect('driver got out', '!game.driving');
  await page.shot('3-back-on-foot');
  console.log(`frame time at 1080p: ${await page.frameTimes()}`);
  console.log(await page.evaluate(`JSON.stringify({ ...renderer.info.render, ...game.city?.stats })`));
});
