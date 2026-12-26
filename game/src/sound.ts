import type { Game } from './game.ts';

const GEARS = [0, 8, 15, 23, 31, 60]; // m/s where each gear begins
const IDLE = 850; // turns per minute
const CRASH = 2.5; // m/s lost at once

/** Every sound is made here, from oscillators and noise: nothing to download, nothing to credit. */
export class Sound {
  readonly context = new AudioContext();
  readonly output: AudioNode;
  private readonly volume: GainNode;
  private readonly noise: AudioBuffer;
  private readonly engine: { low: OscillatorNode; high: OscillatorNode; filter: BiquadFilterNode; gain: GainNode };
  private readonly wind: { filter: BiquadFilterNode; gain: GainNode };
  private readonly skid: { filter: BiquadFilterNode; gain: GainNode };
  private steps = 0;
  private driving = false;
  private velocity = { x: 0, y: 0, z: 0 };

  constructor() {
    const { context } = this;
    this.output = context.createDynamicsCompressor(); // keeps sudden sums from crackling
    this.output.connect(context.destination);
    this.volume = this.gain(1, this.output);

    this.noise = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
    const samples = this.noise.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;

    const gain = this.gain(0, this.volume);
    const filter = this.filter('lowpass', 400, 1, gain);
    this.engine = { low: this.oscillator('square', filter), high: this.oscillator('sawtooth', filter), filter, gain };
    this.wind = this.hiss('lowpass', 420, 0.5);
    this.skid = this.hiss('bandpass', 1050, 2.5);
    document.addEventListener('visibilitychange', () => void (document.hidden ? context.suspend() : context.resume()));
  }

  set muted(muted: boolean) {
    this.volume.gain.setTargetAtTime(muted ? 0 : 1, this.context.currentTime, 0.03);
  }

  /** Call every frame. */
  update({ car, walker, driving }: Game) {
    const speed = Math.abs(car.speed);
    const gear = GEARS.findLastIndex((from) => speed >= from);
    const part = (speed - GEARS[gear]) / (GEARS[gear + 1] - GEARS[gear]);
    const turns = IDLE + (gear ? 1700 + part * 2300 : part * 3800);
    const pedal = Math.abs(car.throttle);
    this.glide(this.engine.low.frequency, turns / 60, 0.05);
    this.glide(this.engine.high.frequency, turns / 30, 0.05);
    this.glide(this.engine.filter.frequency, 320 + turns * 0.24 + pedal * 700, 0.08);
    this.glide(this.engine.gain.gain, driving ? 0.035 + pedal * 0.03 : 0, 0.12);

    this.glide(this.wind.gain.gain, 0.05 + (driving ? Math.min(0.16, (speed / 38) ** 2 * 0.2) : 0), 0.3);
    this.glide(this.wind.filter.frequency, 300 + (driving ? speed * 22 : 0), 0.3);
    this.glide(this.skid.gain.gain, driving ? Math.min(0.2, Math.max(0, car.slide - 1.8) * 0.06) : 0, 0.05);

    const now = car.body.linvel();
    const lost = Math.hypot(now.x - this.velocity.x, now.y - this.velocity.y, now.z - this.velocity.z);
    if (driving && lost > CRASH) this.knock(130, 0.28, Math.min(0.9, lost * 0.08));
    this.velocity = { x: now.x, y: now.y, z: now.z };

    if (driving !== this.driving) this.knock(210, 0.12, 0.5); // the door
    this.driving = driving;
    if (walker.steps !== this.steps && !driving) this.knock(520, 0.05, walker.speed > 5 ? 0.6 : 0.4);
    this.steps = walker.steps;
  }

  /** Rising notes: more of them for a record, more still for a whole round. */
  arrive(notes: number) {
    [523, 659, 784, 1047, 1319, 1568].slice(0, notes).forEach((pitch, i) => {
      const start = this.context.currentTime + i * 0.11;
      const gain = this.gain(0, this.volume);
      gain.gain.setValueAtTime(0, start);
      gain.gain.linearRampToValueAtTime(0.2, start + 0.012);
      gain.gain.exponentialRampToValueAtTime(0.0005, start + 1.3);
      const note = this.context.createOscillator();
      note.type = 'triangle';
      note.frequency.value = pitch;
      note.connect(gain);
      note.start(start);
      note.stop(start + 1.4);
    });
  }

  /** A short dull blow. */
  private knock(pitch: number, seconds: number, loudness: number) {
    const start = this.context.currentTime;
    const gain = this.gain(0, this.volume);
    gain.gain.setValueAtTime(loudness, start);
    gain.gain.exponentialRampToValueAtTime(0.001, start + seconds);
    const source = this.context.createBufferSource();
    source.buffer = this.noise;
    source.connect(this.filter('lowpass', pitch, 1, gain));
    source.start(start, Math.random(), seconds);
  }

  private hiss(type: BiquadFilterType, frequency: number, sharpness: number) {
    const gain = this.gain(0, this.volume);
    const filter = this.filter(type, frequency, sharpness, gain);
    const source = this.context.createBufferSource();
    source.buffer = this.noise;
    source.loop = true;
    source.connect(filter);
    source.start();
    return { filter, gain };
  }

  private oscillator(type: OscillatorType, to: AudioNode) {
    const node = this.context.createOscillator();
    node.type = type;
    node.connect(to);
    node.start();
    return node;
  }

  private filter(type: BiquadFilterType, frequency: number, sharpness: number, to: AudioNode) {
    const node = this.context.createBiquadFilter();
    node.type = type;
    node.frequency.value = frequency;
    node.Q.value = sharpness;
    node.connect(to);
    return node;
  }

  private gain(value: number, to: AudioNode) {
    const node = this.context.createGain();
    node.gain.value = value;
    node.connect(to);
    return node;
  }

  private glide(parameter: AudioParam, value: number, seconds: number) {
    parameter.setTargetAtTime(value, this.context.currentTime, seconds);
  }
}
