/** Headless Chrome on the real GPU, driven with real key presses. No dependencies. */
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const CHROME = process.env.CHROME ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OUTPUT = resolve('browser-check');

/** What an iPhone lacks: a mouse to lock, full screen for a page, smoothing of 32-bit float textures. */
const LIKE_A_PHONE = `
  delete Element.prototype.requestPointerLock;
  delete Element.prototype.requestFullscreen;
  const { getExtension } = WebGL2RenderingContext.prototype;
  WebGL2RenderingContext.prototype.getExtension = function (name) { return name === 'OES_texture_float_linear' ? null : getExtension.call(this, name); };`;

export interface Phone {
  width: number;
  height: number;
}

/**
 * Opens the running game, waits until it is playable, runs the session, always closes Chrome.
 * `uncapped` shows what the machine could do. Frames then pile up on the graphics card, which stalls when another program uses it.
 * `menu`: stay on the start screen.
 * `phone`: a touch screen of this size, in CSS pixels.
 */
export async function play(session: (page: Page) => Promise<void>, { query = '', uncapped = true, menu = false, phone }: { query?: string; uncapped?: boolean; menu?: boolean; phone?: Phone } = {}) {
  await mkdir(OUTPUT, { recursive: true });
  const profile = await mkdtemp(join(tmpdir(), 'playable-city-'));
  const chrome = spawn(CHROME, [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--window-size=1920,1080',
    '--no-first-run', ...(uncapped ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : []), 'about:blank',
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
    const targets = await (await fetch(`http://${endpoint}/json`)).json() as { type: string; webSocketDebuggerUrl: string }[];
    const socket = new WebSocket(targets.find((target) => target.type === 'page')!.webSocketDebuggerUrl);
    await new Promise((done) => socket.addEventListener('open', done));
    const page = new Page(socket);
    if (phone) await page.imitate(phone);
    await page.open(`http://localhost:5173/${query}`);
    if (!menu) await page.press('play');
    await session(page);
    page.report();
    await page.send('Browser.close').catch(() => {});
  } finally {
    chrome.kill();
    await sleep(500);
    await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }).catch(() => {});
  }
  console.log(`screenshots in ${OUTPUT}`);
  process.exit();
}

export class Page {
  private id = 0;
  private readonly waiting = new Map<number, (message: any) => void>();
  private readonly problems: string[] = [];
  private readonly socket: WebSocket;
  private phone = false;

  constructor(socket: WebSocket) {
    this.socket = socket;
    socket.addEventListener('message', ({ data }) => {
      const message = JSON.parse(String(data));
      if (message.id) this.waiting.get(message.id)?.(message);
      if (message.method === 'Runtime.exceptionThrown')
        this.problems.push(message.params.exceptionDetails.exception?.description ?? 'exception');
      if (message.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(message.params.type))
        this.problems.push(message.params.args.map((arg: any) => arg.value ?? arg.description).join(' '));
    });
  }

  send(method: string, params = {}) {
    return new Promise<any>((done, fail) => {
      this.waiting.set(++this.id, (message) => (message.error ? fail(new Error(message.error.message)) : done(message.result)));
      this.socket.send(JSON.stringify({ id: this.id, method, params }));
    });
  }

  async imitate(phone: Phone) {
    this.phone = true;
    await this.send('Page.enable');
    await this.send('Page.addScriptToEvaluateOnNewDocument', { source: LIKE_A_PHONE });
    await this.send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    await this.turn(phone);
  }

  /** Another size of the phone's screen, such as when it is turned. */
  turn({ width, height }: Phone) {
    return this.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 3, mobile: true });
  }

  /** The fingers now on the screen, as [x, y]. Fewer than before: the last ones were lifted. */
  fingers(type: 'touchStart' | 'touchMove' | 'touchEnd', ...points: [number, number][]) {
    return this.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) });
  }

  async open(url: string) {
    await this.send('Runtime.enable');
    await this.send('Page.enable');
    await this.send('Emulation.setFocusEmulationEnabled', { enabled: true }); // key presses need a focused page
    await this.send('Page.bringToFront');
    if (!this.phone) await this.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
    const start = Date.now();
    await this.send('Page.navigate', { url });
    if (!(await this.until('typeof game === "object"', 20000))) throw new Error('The game did not start within 20 s');
    console.log(`playable after ${((Date.now() - start) / 1000).toFixed(1)} s`);
    await this.settle();
  }

  async evaluate(expression: string) {
    const { result, exceptionDetails } = await this.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description);
    return result.value;
  }

  async until(condition: string, timeout = 5000) {
    for (const end = Date.now() + timeout; Date.now() < end; await sleep(100)) if (await this.evaluate(condition)) return true;
    return false;
  }

  /** Wait for the surrounding tiles, then for a few frames. */
  async settle() {
    await sleep(150);
    await this.until('!game.city || (game.city.stats.loading === 0 && game.city.isReady(game.focus))', 15000);
    await sleep(350);
  }

  key(type: 'keyDown' | 'keyUp', code: string) {
    return this.send('Input.dispatchKeyEvent', { type, code, key: code });
  }

  async hold(codes: string[], ms: number) {
    for (const code of codes) await this.key('keyDown', code);
    await sleep(ms);
    for (const code of codes) await this.key('keyUp', code);
  }

  /** Click an element, for real: sound needs a genuine gesture. */
  async press(id: string) {
    const [x, y] = await this.evaluate(`(({ x, y, width, height }) => [x + width / 2, y + height / 2])(document.getElementById('${id}').getBoundingClientRect())`);
    if (this.phone) {
      await this.fingers('touchStart', [x, y]);
      await sleep(60);
      await this.fingers('touchEnd');
    } else for (const type of ['mousePressed', 'mouseReleased']) await this.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
    await sleep(200);
  }

  async shot(name: string) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'jpeg', quality: 88 });
    await writeFile(join(OUTPUT, `${name}.jpg`), Buffer.from(data, 'base64'));
  }

  async expect(what: string, expression: string) {
    const value = await this.evaluate(expression);
    console.log(`${value ? 'ok  ' : 'FAIL'} ${what}`);
    if (!value) process.exitCode = 1;
  }

  /** Record every frame time until `frameTimes` is called. */
  watchFrames() {
    return this.evaluate(`window.frames_ = []; { let t = performance.now();
      requestAnimationFrame(function tick(now) { frames_.push(now - t); t = now; requestAnimationFrame(tick); }); } 0`);
  }

  async frameTimes() {
    const times: number[] = (await this.evaluate('frames_')).sort((a: number, b: number) => a - b);
    const at = (ratio: number) => times[Math.floor((times.length - 1) * ratio)].toFixed(1);
    return `median ${at(0.5)} ms, 99% ${at(0.99)} ms, worst ${at(1)} ms (${times.length} frames)`;
  }

  report() {
    console.log(this.problems.length ? `FAIL console:\n${this.problems.join('\n')}` : 'ok   no console errors');
    if (this.problems.length) process.exitCode = 1;
  }
}
