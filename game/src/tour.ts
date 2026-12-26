export interface Place {
  name: string;
  /** One line shown on arrival. */
  about: string;
  x: number;
  y: number;
  z: number;
  /** Only counts on foot. */
  foot: boolean;
}

/** What is kept in the browser. Times in seconds. */
export interface Progress {
  next: number;
  /** Where the current leg began. Nothing at the very start. */
  from?: string;
  /** Time since the first place of this round. */
  round: number;
  /** Best time of each leg, by "from > to". */
  best: Record<string, number>;
}

export interface Arrival {
  place: Place;
  seconds: number;
  /** Best time before this one, if there was any. */
  best?: number;
  /** Total time, when this was the last place of the round. */
  round?: number;
}

export const REACH = 6; // metres

/** The one mechanic: reach a place, then the next one, round and round. */
export class Tour {
  seconds = 0;
  readonly progress: Progress;
  private readonly places: Place[];

  constructor(places: Place[], saved?: Progress) {
    this.places = places;
    this.progress = saved && places[saved.next] ? saved : { next: 0, round: 0, best: saved?.best ?? {} };
  }

  get place() {
    return this.places[this.progress.next];
  }

  get count() {
    return `${this.progress.next + 1} / ${this.places.length}`;
  }

  distance({ x, z }: { x: number; z: number }) {
    return Math.hypot(this.place.x - x, this.place.z - z);
  }

  /** The current leg begins here and now: the player did not travel. */
  leaveFrom(name: string) {
    this.progress.from = name;
    this.seconds = 0;
  }

  step(dt: number, position: { x: number; z: number }, driving: boolean): Arrival | undefined {
    this.seconds += dt;
    const { place, seconds, progress } = this;
    if (this.distance(position) > REACH || (driving && place.foot)) return;

    const leg = `${progress.from ?? ''} > ${place.name}`;
    const best = progress.best[leg];
    progress.best[leg] = Math.min(seconds, best ?? Infinity);
    progress.round += seconds;
    progress.from = place.name;
    progress.next = (progress.next + 1) % this.places.length;
    this.seconds = 0;
    if (progress.next > 0) return { place, seconds, best };
    const { round } = progress;
    progress.round = 0;
    return { place, seconds, best, round };
  }
}
