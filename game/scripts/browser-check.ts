/**
 * Plays a short scripted session in headless Chrome with real key presses.
 * Usage: npm run check:browser [output folder]   (dev server must be running)
 */
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const URL_UNDER_TEST = 'http://localhost:5173/';
const CHROME = process.env.CHROME ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const output = resolve(process.argv[2] ?? 'browser-check');
await mkdir(output, { recursive: true });

const profile = await mkdtemp(join(tmpdir(), 'playable-city-'));
const chrome = spawn(CHROME, [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--window-size=1920,1080',
  '--no-first-run', '--disable-gpu-vsync', '--disable-frame-rate-limit', 'about:blank',
]);

try {
  const endpoint = await new Promise<string>((done, fail) => {
    const timer = setTimeout(() => fail(new Error('Chrome did not start within 15 s')), 15000);
    chrome.on('error', fail);
    chrome.stderr.on('data', (chunk) => {
      const match = /ws:\/\/([^/]+)\//.exec(String(chunk));
      if (match) { clearTimeout(timer); done(match[1]); }
    });
  });
  const pages = await (await fetch(`http://${endpoint}/json`)).json() as { type: string; webSocketDebuggerUrl: string }[];
  const socket = new WebSocket(pages.find((page) => page.type === 'page')!.webSocketDebuggerUrl);
  await new Promise((done) => socket.addEventListener('open', done));

  let id = 0;
  const waiting = new Map<number, (message: any) => void>();
  const problems: string[] = [];
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(String(data));
    if (message.id) waiting.get(message.id)?.(message);
    if (message.method === 'Runtime.exceptionThrown') problems.push(message.params.exceptionDetails.exception?.description ?? 'exception');
    if (message.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(message.params.type))
      problems.push(message.params.args.map((arg: any) => arg.value ?? arg.description).join(' '));
  });
  const send = (method: string, params = {}) => new Promise<any>((done, fail) => {
    waiting.set(++id, (message) => (message.error ? fail(new Error(message.error.message)) : done(message.result)));
    socket.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression: string) => {
    const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description);
    return result.value;
  };
  const key = (type: 'keyDown' | 'keyUp', code: string) => send('Input.dispatchKeyEvent', { type, code, key: code });
  const hold = async (codes: string[], ms: number) => {
    for (const code of codes) await key('keyDown', code);
    await sleep(ms);
    for (const code of codes) await key('keyUp', code);
  };
  const shot = async (name: string) => {
    const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: 88 });
    await writeFile(join(output, `${name}.jpg`), Buffer.from(data, 'base64'));
  };
  const expect = async (what: string, expression: string) => {
    const value = await evaluate(expression);
    console.log(`${value ? 'ok  ' : 'FAIL'} ${what}`);
    if (!value) process.exitCode = 1;
  };

  await send('Runtime.enable');
  await send('Page.enable');
  await send('Emulation.setFocusEmulationEnabled', { enabled: true }); // key presses need a focused page
  await send('Page.bringToFront');
  await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: URL_UNDER_TEST });
  for (let i = 0; i < 60 && !(await evaluate('typeof game === "object"')); i++) await sleep(250);
  await sleep(800);
  await shot('1-on-foot');

  const start = await evaluate('game.walker.pose.position.x');
  await hold(['KeyW'], 1300);
  await expect('keys move the walker', `game.walker.pose.position.x > ${start} + 2`);
  await expect('prompt offers the car', 'document.getElementById("prompt").textContent.includes("get in")');
  await hold(['KeyE'], 80);
  await expect('driver is inside', 'game.driving');

  await evaluate(`window.frames_ = []; let t = performance.now();
    requestAnimationFrame(function tick(now) { frames_.push(now - t); t = now; requestAnimationFrame(tick); }); 0`);
  await hold(['KeyW'], 2500);
  const speed = await evaluate('game.car.speed * 3.6');
  await key('keyDown', 'KeyW');
  await hold(['KeyA'], 450);
  await shot('2-driving');
  await key('keyUp', 'KeyW');
  await expect(`car reached ${Math.round(speed)} km/h`, `${speed} > 40`);
  await hold(['KeyS', 'Space'], 1400);
  const times: number[] = (await evaluate('frames_')).sort((a: number, b: number) => a - b);

  for (let i = 0; i < 20 && !(await evaluate('game.canExit')); i++) await sleep(150);
  await hold(['KeyE'], 80);
  await sleep(500);
  await expect('driver got out', '!game.driving');
  await shot('3-back-on-foot');

  const at = (ratio: number) => times[Math.floor((times.length - 1) * ratio)].toFixed(1);
  const gpu = await evaluate(`(() => { const gl = renderer.getContext(); const info = gl.getExtension('WEBGL_debug_renderer_info');
    return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown'; })()`);
  console.log(`frame time at 1080p, no frame cap: median ${at(0.5)} ms, 99% ${at(0.99)} ms, worst ${at(1)} ms (${times.length} frames)`);
  console.log(`draw calls ${await evaluate('renderer.info.render.calls')}, GPU ${gpu}`);
  console.log(problems.length ? `FAIL console:\n${problems.join('\n')}` : 'ok   no console errors');
  if (problems.length) process.exitCode = 1;
  await send('Browser.close').catch(() => {});
} finally {
  chrome.kill();
  await sleep(500);
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }).catch(() => {});
}
console.log(`screenshots in ${output}`);
process.exit();
