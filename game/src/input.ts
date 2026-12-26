import type { GameInput } from './game.ts';
import { TouchPad, touchScreen } from './touch.ts';

/** Keyboard and mouse, or fingers. Uses physical key positions, so WASD is ZQSD on a French keyboard. */
export class Input {
  yawDelta = 0;
  pitchDelta = 0;
  private readonly held = new Set<string>();
  private readonly pressed = new Set<string>();

  private readonly canvas: HTMLCanvasElement;
  private readonly touch?: TouchPad;

  /** `touchControls`: shown on touch screens only. */
  constructor(canvas: HTMLCanvasElement, touchControls: HTMLElement) {
    this.canvas = canvas;
    if (touchScreen) {
      this.touch = new TouchPad(touchControls, (x, y) => {
        this.yawDelta -= x * 0.0055;
        this.pitchDelta -= y * 0.0045;
      });
    }
    addEventListener('keydown', (event) => {
      if (event.code === 'Space' || event.code.startsWith('Arrow')) event.preventDefault();
      if (!event.repeat) this.pressed.add(event.code);
      this.held.add(event.code);
    });
    addEventListener('keyup', (event) => this.held.delete(event.code));
    addEventListener('blur', () => this.held.clear());
    canvas.addEventListener('click', () => this.look());
    addEventListener('mousemove', (event) => {
      if (document.pointerLockElement !== canvas) return;
      this.yawDelta -= event.movementX * 0.0024;
      this.pitchDelta -= event.movementY * 0.0024;
    });
  }

  /** Give the mouse to the camera. Refused when the page is not focused; the next click tries again. */
  look() {
    if (!this.touch) Promise.resolve(this.canvas.requestPointerLock()).catch(() => {});
  }

  /** State for one physics step. Presses are reported once, then cleared. */
  read(): GameInput {
    const axis = (plus: string[], minus: string[]) =>
      Number(plus.some((code) => this.held.has(code))) - Number(minus.some((code) => this.held.has(code)));
    const input = {
      forward: axis(['KeyW', 'ArrowUp'], ['KeyS', 'ArrowDown']) || (this.touch?.forward ?? 0),
      left: axis(['KeyA', 'ArrowLeft'], ['KeyD', 'ArrowRight']) || (this.touch?.left ?? 0),
      jump: this.held.has('Space'),
      sprint: this.held.has('ShiftLeft') || this.held.has('ShiftRight') || (this.touch?.sprint ?? false),
      use: this.pressed.has('KeyE'),
      recover: this.pressed.has('KeyR'),
      climb: this.pressed.has('KeyV'),
    };
    this.pressed.clear();
    return input;
  }
}
