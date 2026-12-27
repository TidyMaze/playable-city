/** Plays with fingers on a phone-sized screen, held both ways. Usage: npm run check:phone   (dev server must be running) */
import { setTimeout as sleep } from 'node:timers/promises';
import { play, type Page } from './chrome.ts';

const FLAT = { width: 844, height: 390 };
const UPRIGHT = { width: 390, height: 844 };
const SMALL = { width: 667, height: 375 };

/** Everything to read or to press is on the screen, and no button covers another one or a text. */
const TIDY = `(() => {
  const shown = [...document.querySelectorAll('#playing > .hud:not(.marker):not(.away):not(#fps), #touch button, #stick, #time')]
    .filter((e) => e.offsetParent !== null || getComputedStyle(e).position === 'fixed')
    .filter((e) => e.checkVisibility() && (e.id === 'stick' || e.textContent.trim()) && getComputedStyle(e).opacity !== '0')
    .map((e) => { // of a text, only the letters count
      const range = document.createRange(); range.selectNodeContents(e);
      const box = (e.matches('button, #stick, #time') ? e : range).getBoundingClientRect();
      return { name: e.id, box };
    });
  const faults = shown.filter(({ box }) => box.left < 0 || box.top < 0 || box.right > innerWidth || box.bottom > innerHeight).map(({ name }) => name + ' leaves the screen');
  shown.forEach((a, i) => shown.slice(i + 1).forEach((b) => {
    if (a.box.left < b.box.right && b.box.left < a.box.right && a.box.top < b.box.bottom && b.box.top < a.box.bottom) faults.push(a.name + ' covers ' + b.name);
  }));
  if (faults.length) console.log(faults.join(', '));
  return faults.join(', ');
})()`;

async function tidy(page: Page, when: string) {
  const faults = await page.evaluate(TIDY);
  await page.expect(`${when}: nothing overlaps${faults && ` (${faults})`}`, String(!faults));
}

await play(async (page) => {
  await page.expect('it is taken for a touch screen', 'matchMedia("(pointer: coarse)").matches');
  await page.expect('the menu explains the thumbs', 'document.getElementById("menu").innerText.includes("Left thumb") && !document.getElementById("menu").innerText.includes("WASD")');
  for (const [name, size] of Object.entries({ flat: FLAT, upright: UPRIGHT, small: SMALL })) {
    await page.turn(size);
    await sleep(300);
    await page.expect(`Play can be reached, ${name}`, '(({ top, bottom }) => top >= 0 && bottom <= innerHeight)(document.getElementById("play").getBoundingClientRect())');
    await page.shot(`phone-0-menu-${name}`);
  }
  await page.turn(FLAT);
  await sleep(300);
  await page.press('play');
  await page.expect('the menu is gone', 'document.getElementById("menu").hidden');
  await tidy(page, 'on foot');
  await page.shot('phone-1-on-foot');

  await page.evaluate('window.start_ = game.focus.clone(); window.yaw_ = chase.yaw; 0');
  await page.fingers('touchStart', [150, 280]);
  await page.fingers('touchMove', [150, 240]);
  await sleep(700);
  await page.expect('a short push walks', 'game.walker.speed > 1 && game.walker.speed < 4.6');
  await page.fingers('touchMove', [150, 190]);
  await sleep(700);
  await page.expect('a long push sprints', 'game.walker.speed > 5');
  await page.fingers('touchStart', [150, 190], [600, 150]);
  await page.fingers('touchMove', [150, 190], [500, 150]);
  await sleep(200);
  await page.expect('the other thumb turns the view meanwhile', 'chase.yaw - yaw_ > 0.4 && game.walker.speed > 5');
  await page.shot('phone-2-two-thumbs');
  await page.fingers('touchEnd');
  await sleep(500);
  await page.expect('lifting the thumbs stops', 'game.walker.speed < 0.1');
  await page.press('jump');
  await page.expect('the button jumps', 'game.walker.pose.position.y > start_.y + 0.2 || !game.walker.grounded');

  await page.evaluate(`{ const body = game.walker.body; body.setTranslation(start_, true); game.walker.pose.reset(body); } 0`);
  await sleep(400);
  await page.press('act');
  await page.expect('the yellow button gets in', 'game.driving');
  await tidy(page, 'in the car');
  await page.watchFrames();
  await page.fingers('touchStart', [150, 280]);
  await page.fingers('touchMove', [150, 215]);
  await sleep(1800);
  await page.expect('pushing drives', 'game.car.speed > 5');
  await page.fingers('touchMove', [190, 230]);
  await sleep(250);
  await page.expect('and steers', 'game.car.vehicle.wheelSteering(0) < -0.02');
  await page.shot('phone-3-driving');
  await page.fingers('touchMove', [150, 340]);
  await page.until('game.canExit', 4000);
  await page.fingers('touchEnd');
  console.log(`frame time: ${await page.frameTimes()}`);
  console.log(await page.evaluate('JSON.stringify({ ...renderer.info.render, ...game.city?.stats, ratio: renderer.getPixelRatio() })'));

  await page.press('clock');
  await page.expect('the clock opens the time of day', '!document.getElementById("time").hidden');
  await tidy(page, 'choosing the time');
  const [left, right, middle] = await page.evaluate('(({ left, right, top, bottom }) => [left, right, (top + bottom) / 2])(document.getElementById("hour").getBoundingClientRect())');
  await page.fingers('touchStart', [(left + right) / 2, middle]);
  await page.fingers('touchMove', [left + (right - left) * 0.7, middle]);
  await page.fingers('touchMove', [left + (right - left) * 0.9, middle]);
  await page.fingers('touchEnd');
  await page.expect('a finger slides it to the evening', 'daylight.hour > 21.5 && daylight.hour < 23');
  await page.press('pause');
  await sleep(600);
  await page.shot('phone-7-time');
  await page.evaluate('window.hour_ = daylight.hour; 0');
  await sleep(600);
  await page.expect('and holds it there', 'daylight.paused && daylight.hour === hour_');
  await page.press('pause');
  await page.evaluate('daylight.set(17); 0');
  await page.press('clock');
  await page.expect('the clock closes it', '!daylight.paused && document.getElementById("time").hidden');
  await page.evaluate('chase.yaw = Math.atan2(game.focus.x - tour.place.x, game.focus.z - tour.place.z) + 1.6; 0');
  await sleep(100);
  await page.expect('what is to the right is told under the buttons', '((mark, button) => mark.left > innerWidth / 2 && mark.top > button.bottom)(document.getElementById("goal-marker").getBoundingClientRect(), document.getElementById("go").getBoundingClientRect())');
  await page.press('go');
  await page.expect('the list of places opens and can be read', '!document.getElementById("sights").hidden && (({ top, bottom, left, right }) => top >= 0 && left >= 0 && right <= innerWidth && bottom <= innerHeight)(document.getElementById("sights").getBoundingClientRect())');
  await page.shot('phone-8-sights');
  await page.fingers('touchStart', [400, 300]);
  for (const y of [260, 200, 140, 80]) { await page.fingers('touchMove', [400, y]); await sleep(30); }
  await page.fingers('touchEnd');
  await sleep(500);
  await page.expect('it scrolls under the finger, without going anywhere', 'document.getElementById("sights").scrollTop > 50 && !document.getElementById("sights").hidden');
  await page.evaluate('document.getElementById("sights").scrollTop = 0; 0');
  await page.press('leave');
  await page.expect('and closes', 'document.getElementById("sights").hidden');
  await page.press('view');
  await page.until('game.high && game.city.clear === game.city.view', 40000);
  await sleep(2500);
  await page.expect('the view button leads to the top of the tower', 'game.focus.y > 125 && document.getElementById("view").hidden');
  await tidy(page, 'on the tower');
  await page.watchFrames();
  await sleep(1500);
  console.log(`frame time up there: ${await page.frameTimes()}`);
  console.log(await page.evaluate('JSON.stringify({ ...renderer.info.render, ...game.city?.stats, ratio: renderer.getPixelRatio() })'));
  await page.shot('phone-6-lookout');
  await page.press('act');
  await sleep(500);
  await page.expect('and back to the car', '!game.high && game.driving');
  await page.press('mute');
  await page.expect('another one mutes', 'localStorage.getItem("muted") === "yes" && document.getElementById("mute").classList.contains("off")');

  await page.turn(UPRIGHT);
  await sleep(600);
  await page.evaluate('Object.defineProperty(game.car, "speed", { get: () => 38, configurable: true }); 0'); // the widest text
  await sleep(100);
  await tidy(page, 'held upright');
  await page.evaluate('delete game.car.speed; 0');
  await sleep(100);
  await page.shot('phone-4-upright');
  await page.evaluate('daylight.hour = 22; 0');
  await sleep(500);
  await page.shot('phone-5-night');
  await page.press('go');
  await page.shot('phone-9-sights-upright');
  await page.evaluate('[...document.querySelectorAll("#list button")].find((b) => b.textContent === "Tour Bretagne").id = "pick_"; 0');
  await page.press('pick_');
  await page.until('!game.waiting && game.city.clear > 300', 20000);
  await sleep(1000);
  await page.expect('a finger picks a place', 'document.getElementById("sights").hidden && !game.driving && Math.hypot(game.focus.x + 188, game.focus.z + 155) < 3');
  await tidy(page, 'over there');
  await page.evaluate('game.car.place(game.car.pose.position.clone().setY(game.focus.y + 30), 0); 0');
  await sleep(100);
  await page.expect('the yellow button offers to call the car', 'document.getElementById("act").textContent === "call the car"');
  await page.press('act');
  await sleep(300);
  await page.expect('and brings it', 'Math.abs(game.car.pose.position.y - game.focus.y) < 3 && game.car.pose.position.distanceTo(game.focus) < 22');

  await page.evaluate('window.frame_ = renderer.domElement.width; renderer.render = ((draw) => function (...all) { draw.apply(this, all); const end = performance.now() + 60; while (performance.now() < end); })(renderer.render); 0');
  await sleep(6000);
  await page.expect('a slow phone gets fewer pixels', 'renderer.domElement.width < frame_ && renderer.getPixelRatio() >= 0.75');
}, { menu: true, phone: FLAT });
