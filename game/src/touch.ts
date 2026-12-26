const RIM = 56; // pixels from where the thumb landed to a full push
const SLACK = 0.14; // share of that distance that does nothing
const SPRINT = 1.3; // pushed this many times further than the rim
const STRETCH = 1.4; // so that a diagonal push means full throttle and full lock

export const touchScreen = matchMedia('(pointer: coarse)').matches;

interface Finger {
  id: number;
  x: number;
  y: number;
}

/** Fingers: a stick wherever the left thumb lands, the view under the right one. The buttons of the page stand for keys. */
export class TouchPad {
  /** -1 to 1. */
  forward = 0;
  left = 0;
  sprint = false;
  private thumb?: Finger;
  private viewer?: Finger;
  private readonly stick: HTMLElement;
  private readonly knob: HTMLElement;

  constructor(controls: HTMLElement, look: (x: number, y: number) => void) {
    controls.hidden = false;
    controls.addEventListener('contextmenu', (event) => event.preventDefault()); // a long press
    this.stick = controls.querySelector('#stick')!;
    this.knob = this.stick.querySelector('i')!;

    const pad = controls.querySelector<HTMLElement>('#pad')!;
    pad.addEventListener('pointerdown', ({ pointerId: id, clientX: x, clientY: y }) => {
      if (!this.thumb && x < innerWidth / 2) {
        this.thumb = { id, x, y };
        Object.assign(this.stick.style, { left: `${x}px`, bottom: `${innerHeight - y}px` });
      } else this.viewer ??= { id, x, y };
    });
    pad.addEventListener('pointermove', ({ pointerId, clientX: x, clientY: y }) => {
      if (pointerId === this.thumb?.id) this.push((x - this.thumb.x) / RIM, (y - this.thumb.y) / RIM);
      if (pointerId !== this.viewer?.id) return;
      look(x - this.viewer.x, y - this.viewer.y);
      Object.assign(this.viewer, { x, y });
    });
    for (const end of ['pointerup', 'pointercancel'] as const) {
      pad.addEventListener(end, ({ pointerId }) => {
        if (pointerId === this.viewer?.id) this.viewer = undefined;
        if (pointerId !== this.thumb?.id) return;
        this.thumb = undefined;
        this.push(0, 0);
        Object.assign(this.stick.style, { left: '', bottom: '' }); // back to its corner
      });
    }

    for (const button of controls.querySelectorAll('button')) {
      let code = '';
      const send = (type: string) => dispatchEvent(new KeyboardEvent(type, { code }));
      button.addEventListener('pointerdown', () => {
        code = button.dataset.key!; // may be another one by the time the finger leaves
        send('keydown');
      });
      for (const end of ['pointerup', 'pointercancel']) button.addEventListener(end, () => send('keyup'));
      button.addEventListener('touchend', (event) => event.preventDefault()); // no click: it would press what has just opened there
    }
  }

  private push(x: number, y: number) {
    const far = Math.hypot(x, y);
    const share = far > SLACK ? (Math.min(1, (far - SLACK) / (1 - SLACK)) * STRETCH) / far : 0;
    const limit = (value: number) => Math.max(-1, Math.min(1, value));
    this.forward = limit(-y * share);
    this.left = limit(-x * share);
    this.sprint = far > SPRINT;
    const shown = RIM / Math.max(1, far);
    this.knob.style.transform = `translate(${x * shown}px, ${y * shown}px)`;
    this.stick.classList.toggle('sprint', this.sprint);
  }
}
