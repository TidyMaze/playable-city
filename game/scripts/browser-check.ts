/** Plays a short scripted session. Usage: npm run check:browser   (dev server must be running) */
import { setTimeout as sleep } from 'node:timers/promises';
import { play } from './chrome.ts';

/** Put the walker down beside a place, as if he had come on foot. */
const goTo = (distance: number) => `(async () => {
  const { x, y, z } = tour.place;
  const body = game.walker.body;
  body.setTranslation({ x: x + ${distance}, y: y + 4, z }, true);
  game.walker.pose.reset(body);
  while (!game.city.isReady(game.focus)) await new Promise((done) => setTimeout(done, 30));
  const down = { origin: { x: x + ${distance}, y: y + 60, z }, dir: { x: 0, y: -1, z: 0 } };
  const hit = game.world.castRay(down, 200, true, undefined, undefined, undefined, body);
  body.setTranslation({ x: x + ${distance}, y: y + 61 - hit.timeOfImpact, z }, true);
  game.walker.pose.reset(body);
})()`;

await play(async (page) => {
  await page.expect('the menu says how to play', 'document.getElementById("menu").innerText.includes("golden light")');
  await page.shot('0-menu');
  await page.press('play');
  await page.expect('the menu is gone', 'document.getElementById("menu").hidden');
  await sleep(300);
  await page.shot('1-on-foot');
  await page.expect('prompt offers the car', 'document.getElementById("prompt").textContent.includes("get in")');
  await page.expect('the first place is named', 'document.getElementById("goal").textContent.includes(tour.place.name)');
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
  console.log(`frame time at 1080p: ${await page.frameTimes()}`);
  console.log(await page.evaluate(`JSON.stringify({ ...renderer.info.render, ...game.city?.stats })`));

  await page.expect('the clock is shown', '/^\\d+:\\d\\d/.test(document.getElementById("street").textContent)');
  await page.evaluate('window.hour_ = daylight.hour; 0');
  await page.hold(['KeyT'], 80);
  await sleep(1500);
  await page.expect('T makes it one hour later', 'daylight.hour - hour_ > 1 && daylight.hour - hour_ < 1.1');
  await page.hold(['KeyH'], 80);
  await page.press('hour');
  await page.expect('H opens the time of day, a click in the middle makes it noon', '!document.getElementById("time").hidden && !document.pointerLockElement && Math.abs(daylight.hour - 12) < 0.3');
  await page.press('pause');
  await page.evaluate('window.hour_ = daylight.hour; window.height_ = game.focus.y; 0');
  await page.shot('8-time');
  await page.hold(['Space'], 80);
  await sleep(200);
  await page.expect('the clock stands still, the space bar still jumps', 'daylight.paused && daylight.hour === hour_ && game.focus.y > height_ + 0.1');
  await page.hold(['KeyH'], 80);
  await page.expect('H closes it', 'document.getElementById("time").hidden');
  await page.evaluate('daylight.hour = 22; 0');
  await sleep(500);
  await page.shot('5-night');

  await page.evaluate('daylight.hour = 15; window.seconds_ = tour.seconds; window.from_ = game.focus.clone(); 0');
  await page.hold(['KeyV'], 80);
  await page.until('game.high && game.city.clear === game.city.view', 40000);
  await page.expect('V leads to the top of the tower', 'game.focus.y > 125 && document.getElementById("street").textContent.includes("Tour Bretagne")');
  await sleep(2500); // the fog draws back
  await page.watchFrames();
  await sleep(2000);
  console.log(`frame time up there: ${await page.frameTimes()}`);
  console.log(await page.evaluate(`JSON.stringify({ ...renderer.info.render, ...game.city?.stats })`));
  await page.shot('6-lookout');
  await page.expect('the time of the tour stands still', 'tour.seconds - seconds_ < 1');
  await page.evaluate('daylight.hour = 22; 0');
  await sleep(500);
  await page.shot('7-lookout-night');
  await page.hold(['KeyV'], 80);
  await sleep(500);
  await page.expect('V again leads back', '!game.high && game.focus.distanceTo(from_) < 0.5');

  await page.hold(['KeyG'], 80);
  await page.expect('G opens the list of places', '!document.getElementById("sights").hidden && document.querySelectorAll("#list button").length === game.city.index.sights.length + 1');
  await page.shot('9-sights');
  await page.evaluate('[...document.querySelectorAll("#list button")].find((b) => b.textContent === "Station").id = "pick_"; 0');
  await page.press('pick_');
  await page.until('!game.waiting && game.city.clear > 600', 20000);
  await sleep(1500);
  await page.expect('a button leads to the station, the car follows', 'document.getElementById("sights").hidden && Math.hypot(game.focus.x - 874, game.focus.z + 107) < 3 && game.car.pose.position.distanceTo(game.focus) < 22');
  await page.expect('the leg starts again from there', 'tour.progress.from === "Station" && tour.seconds < 25');
  await page.shot('10-station');

  await page.evaluate('window.first_ = tour.progress.next; 0');
  await page.evaluate(goTo(40));
  await sleep(600);
  await page.shot('3-beacon');
  await page.hold(['KeyR'], 80);
  await sleep(100);
  await page.expect('no car comes up to the roof of the cathedral', 'game.car.pose.position.distanceTo(game.focus) > 50 && document.getElementById("prompt").textContent.includes("No room")');
  await page.evaluate(goTo(2));
  await sleep(700);
  await page.expect('arriving moves on to the next place', 'tour.progress.next === first_ + 1');
  await page.expect('the card names the place', 'document.getElementById("card").innerText.includes(game.city.index.places[first_].name)');
  await page.shot('4-arrival');
  await page.expect('the car was left behind', 'game.car.pose.position.distanceTo(game.focus) > 50');
  await page.hold(['KeyR'], 80);
  await sleep(600);
  await page.expect('R calls it', 'game.car.pose.position.distanceTo(game.focus) < 22');
  await page.shot('11-called');
  await page.expect('progress is kept', 'JSON.parse(localStorage.getItem("nantes")).progress.next === first_ + 1');
  await page.evaluate('location.reload()');
  await sleep(500);
  await page.until('typeof game === "object" && !document.getElementById("play").disabled', 20000);
  await page.expect('the menu offers to continue', 'document.getElementById("play").textContent.startsWith("Continue")');
  await page.expect('the clock is as it was left', 'daylight.paused && daylight.hour === 22');
}, { menu: true });
