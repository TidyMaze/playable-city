import * as THREE from 'three';
import { touchScreen } from './touch.ts';

/** Pixels kept free around the screen. */
const margins = () => (Math.min(innerWidth, innerHeight) < 500 ? { x: 84, top: 112, bottom: 60 } : { x: 110, top: 120, bottom: 130 });
const BUTTONS = { width: 170, height: 160 }; // upper right corner of touch screens

/** A label over a point of the world. Out of view, it waits at the edge of the screen on the side to turn to. */
export class Marker {
  private readonly element: HTMLElement;

  constructor(element: HTMLElement) {
    this.element = element;
  }

  /** Call after rendering: uses the camera as it was drawn. */
  update(camera: THREE.PerspectiveCamera, point: THREE.Vector3, text: string) {
    const margin = margins();
    const seen = point.clone().applyMatrix4(camera.matrixWorldInverse);
    const behind = seen.z > -0.1;
    const reach = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * Math.max(0.1, -seen.z);
    let x = behind ? Math.sign(seen.x || 1) * innerWidth : (seen.x / reach) * (innerHeight / 2);
    let y = behind ? 0 : (-seen.y / reach) * (innerHeight / 2);
    const side = innerWidth / 2 - margin.x;
    const out = Math.abs(x) > side;
    x = THREE.MathUtils.clamp(x, -side, side);
    const top = touchScreen && x > innerWidth / 2 - BUTTONS.width ? BUTTONS.height : margin.top;
    y = THREE.MathUtils.clamp(y, top - innerHeight / 2, innerHeight / 2 - margin.bottom);
    this.element.hidden = false;
    this.element.textContent = out ? (x < 0 ? `◀  ${text}` : `${text}  ▶`) : text;
    this.element.style.transform = `translate(${innerWidth / 2 + x}px, ${innerHeight / 2 + y}px) translate(-50%, -100%)`;
  }

  hide() {
    this.element.hidden = true;
  }
}
