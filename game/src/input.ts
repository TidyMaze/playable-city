import type { GameInput } from './game.ts';

/** Keyboard and mouse. Uses physical key positions, so WASD is ZQSD on a French keyboard. */
export class Input {
  yawDelta = 0;
  pitchDelta = 0;
  private readonly held = new Set<string>();
  private readonly pressed = new Set<string>();

  constructor(canvas: HTMLCanvasElement) {
    addEventListener('keydown', (event) => {
      if (event.code === 'Space' || event.code.startsWith('Arrow')) event.preventDefault();
      if (!event.repeat) this.pressed.add(event.code);
      this.held.add(event.code);
    });
    addEventListener('keyup', (event) => this.held.delete(event.code));
    addEventListener('blur', () => this.held.clear());
    canvas.addEventListener('click', () => {
      // Refused when the page is not focused; the next click tries again.
      Promise.resolve(canvas.requestPointerLock()).catch(() => {});
    });
    addEventListener('mousemove', (event) => {
      if (document.pointerLockElement !== canvas) return;
      this.yawDelta -= event.movementX * 0.0024;
      this.pitchDelta -= event.movementY * 0.0024;
    });
  }

  /** State for one physics step. Presses are reported once, then cleared. */
  read(): GameInput {
    const axis = (plus: string[], minus: string[]) =>
      Number(plus.some((code) => this.held.has(code))) - Number(minus.some((code) => this.held.has(code)));
    const input = {
      forward: axis(['KeyW', 'ArrowUp'], ['KeyS', 'ArrowDown']),
      left: axis(['KeyA', 'ArrowLeft'], ['KeyD', 'ArrowRight']),
      jump: this.held.has('Space'),
      sprint: this.held.has('ShiftLeft') || this.held.has('ShiftRight'),
      use: this.pressed.has('KeyE'),
      recover: this.pressed.has('KeyR'),
    };
    this.pressed.clear();
    return input;
  }
}
